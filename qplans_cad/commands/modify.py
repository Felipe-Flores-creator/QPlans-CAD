"""Pestaña Inicio > panel Modificar (y DESHACER/REHACER)."""
import json
import math

from qgis.core import Qgis, QgsGeometry, QgsPointXY

from . import command, alias, FULL, PARTIAL, INFO
from ._util import (is_kw, apply_transform, transformed_outline, outline_pts, replace_with_segs, all_segs,
                    poly_from_closed, ensure, new_id, geom_to_rings)
from ..core import entities as E
from ..core import geom as G
from ..engine.engine import CommandError
from ..engine import selection as SEL
from ..engine.requests import GetPoint, GetDist, GetAngle, GetNumber, GetKeyword, GetString, Kw


# ------------------------------------------------------------------ DESHACER / REHACER
@command('UNDO', ['U', 'H', 'DESHACER'], undo=False, es='DESHACER',
         note='Deshace comandos completos (hasta 200). U deshace uno; UNDO pide cuántos.')
def UNDO(ctx):
    n = 1
    if ctx.name == 'UNDO' and not ctx.args:
        v = yield GetNumber('Indique el número de operaciones que desea deshacer', options=['Todo'], default=1,
                            integer=True)
        if is_kw(v, 'TODO'):
            n = 10 ** 6
        else:
            n = v or 1
    for _ in range(n):
        name = ctx.doc.undo()
        if not name:
            ctx.msg('Todo se ha deshecho.')
            break
        ctx.msg('Deshacer: %s' % name)
    ctx.engine.selection = []


alias('U', 'UNDO')


@command('REDO', ['REHACER'], undo=False, es='REHACER')
def REDO(ctx):
    name = ctx.doc.redo()
    ctx.msg('Rehacer: %s' % name if name else 'No hay nada que rehacer.')


@command('MREDO', [], undo=False, es='REHACERM')
def MREDO(ctx):
    n = yield GetNumber('Indique el número de acciones', options=['Todo'], default=1, integer=True)
    n = 10 ** 6 if is_kw(n, 'TODO') else n
    for _ in range(n):
        if not ctx.doc.redo():
            break


# ------------------------------------------------------------------ MOVE / COPY / ROTATE / SCALE / MIRROR
@command('MOVE', ['M', 'DESPLAZA'], es='DESPLAZA')
def MOVE(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    b = yield GetPoint('Precise punto base', options=['Desplazamiento'], default='Desplazamiento')
    if is_kw(b, 'DESPLAZAMIENTO') or b == 'Desplazamiento':
        d = yield GetPoint('Precise desplazamiento', default=(0.0, 0.0))
        d = tuple(d) if d else (0.0, 0.0)
        return apply_transform(ctx, ents, G.Affine.translate(*d))
    p2 = yield GetPoint('Precise segundo punto o <usar primer punto como desplazamiento>', base=b, allow_none=True,
                        preview=lambda p: transformed_outline(ents, G.Affine.translate(p[0] - b[0], p[1] - b[1])))
    if p2 is None:
        p2 = (b[0] * 2, b[1] * 2)
    apply_transform(ctx, ents, G.Affine.translate(p2[0] - b[0], p2[1] - b[1]))


# ------------------------------------------------------------------ DESPLAZAR A OBJETO
_NO_SHAPE = ('HATCH', 'GRADIENT', 'WIPEOUT', 'SOLID', 'DIMARROW', 'LEADER', 'MLEADER')
_ALIGN_MAX = math.radians(20.0)   # hasta este desvío, el objeto se gira para quedar paralelo


def _is_shape(e):
    """Cuenta para juntar: líneas, contornos y símbolos (no textos, cotas ni rellenos)."""
    k = e.kind
    return k not in E.TEXT_KINDS and not k.startswith('DIM') and k not in _NO_SHAPE


def _shape_parts(ents):
    """(contornos como listas de puntos, puntos sueltos) de las entidades."""
    lines, pts = [], []
    for e in ents:
        g = e.geom
        if g is None or g.isEmpty():
            continue
        if g.type() == Qgis.GeometryType.Point:
            pts.extend((p.x(), p.y()) for p in (g.asMultiPoint() if g.isMultipart() else [g.asPoint()]))
            continue
        for part in E.geom_lines(g):
            if len(part) >= 2:
                lines.append(part)
            elif part:
                pts.append(part[0])
    return lines, pts


def _shape_geoms(lines, pts, M=None):
    f = M.apply if M else (lambda p: p)
    gs = []
    if lines:
        gs.append(QgsGeometry.fromMultiPolylineXY([[QgsPointXY(*f(p)) for p in part] for part in lines]))
    if pts:
        gs.append(QgsGeometry.fromMultiPointXY([QgsPointXY(*f(p)) for p in pts]))
    return gs


def _closest(A, B):
    """(distancia, punto en A, punto en B) entre dos formas."""
    best = None
    for a in A:
        for b in B:
            sl = a.shortestLine(b)
            if sl is None or sl.isEmpty():
                continue
            pl = sl.asPolyline()
            if len(pl) < 2:
                continue
            d = sl.length()
            if best is None or d < best[0]:
                best = (d, (pl[0].x(), pl[0].y()), (pl[-1].x(), pl[-1].y()))
    return best


def _segs_at(lines, p, eps):
    """Ángulos de los segmentos que pasan por p."""
    out = []
    for part in lines:
        for q1, q2 in zip(part, part[1:]):
            dx, dy = q2[0] - q1[0], q2[1] - q1[1]
            L2 = dx * dx + dy * dy
            if L2 < 1e-18:
                continue
            t = max(0.0, min(1.0, ((p[0] - q1[0]) * dx + (p[1] - q1[1]) * dy) / L2))
            if math.hypot(q1[0] + t * dx - p[0], q1[1] + t * dy - p[1]) <= eps:
                out.append(math.atan2(dy, dx))
    return out


def _areas(lines):
    """Superficie que encierran los contornos (None si son solo líneas abiertas)."""
    if not lines:
        return None
    polys = QgsGeometry.polygonize([QgsGeometry.unaryUnion(
        [QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in part]) for part in lines])])
    if polys is None or polys.isEmpty() or polys.area() <= 0:
        return None
    return polys


def _overlaps(sl, tl, eps):
    """True si los objetos se montan uno sobre otro (no basta con que se toquen)."""
    sa, ta = _areas(sl), _areas(tl)
    if sa is not None and ta is not None:
        inter = sa.intersection(ta)
        return inter is not None and not inter.isEmpty() and inter.area() > eps * eps
    if not sl or not tl:
        return False
    sg, tg = _shape_geoms(sl, [])[0], _shape_geoms(tl, [])[0]
    if sa is not None or ta is not None:
        area, lin = (sa, tg) if sa is not None else (ta, sg)
        inter = lin.intersection(area.buffer(-eps, 2))
        return inter is not None and not inter.isEmpty() and inter.length() > eps
    return sg.crosses(tg)


def _hull(lines, pts):
    allp = [p for part in lines for p in part] + list(pts)
    g = QgsGeometry.fromMultiPointXY([QgsPointXY(*p) for p in allp]).convexHull()
    if g.type() == Qgis.GeometryType.Polygon:
        return [(p.x(), p.y()) for p in g.asPolygon()[0]]
    pl = [(p.x(), p.y()) for p in g.asPolyline()] if g.type() == Qgis.GeometryType.Line else allp[:1]
    return pl + pl[:1]


def _push_out(A, B):
    """Traslado mínimo que separa el contorno convexo A del B hasta dejarlos tocándose."""
    best = None
    for poly in (A, B):
        for (x1, y1), (x2, y2) in zip(poly, poly[1:]):
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 1e-12:
                continue
            nx, ny = (y2 - y1) / L, -(x2 - x1) / L
            pa = [x * nx + y * ny for x, y in A]
            pb = [x * nx + y * ny for x, y in B]
            fwd, back = max(pb) - min(pa), max(pa) - min(pb)    # mover A hacia +n o hacia -n
            if fwd <= 0 or back <= 0:
                return None                                    # ya están separados
            v = (nx * fwd, ny * fwd) if fwd < back else (-nx * back, -ny * back)
            if best is None or math.hypot(*v) < math.hypot(*best):
                best = v
    return best


def _target_name(doc, e):
    rec = (doc.meta.get('urbanos') or {}).get(e.a.get('inst') or '')
    what = (rec or {}).get('tipo') or e.kind.lower() or 'objeto'
    return '%s (capa %s)' % (what, e.a.get('capa', ''))


def nearest_target(doc, ents):
    """Objeto más cercano a la selección: (entidad, distancia, punto en la selección, punto en él)."""
    sel = {e.uid for e in ents}
    shape = [e for e in ents if _is_shape(e)] or ents
    sl, sp = _shape_parts(shape)
    S = _shape_geoms(sl, sp)
    if not S:
        return None, sl, sp
    bb = S[0].boundingBox()
    for g in S[1:]:
        bb.combineExtentWith(g.boundingBox())
    full = doc.extent()
    span = max(full.width(), full.height(), 1.0) if not full.isNull() else 1.0
    r = max(bb.width(), bb.height(), 1.0)
    while True:
        last = r >= span * 2
        rect = None if last else bb.buffered(r)
        best = None
        for e in doc.entities(rect=rect):
            if e.uid in sel or not _is_shape(e):
                continue
            res = _closest(S, _shape_geoms(*_shape_parts([e])))
            if res and (best is None or res[0] < best[1]):
                best = (e,) + res
        # lo que queda fuera de la ventana está a más de r: si el mejor está a menos, es el más cercano
        if best is not None and (last or best[1] <= r):
            return best, sl, sp
        if last:
            return None, sl, sp
        r *= 4


def move_to_object(ctx, ents):
    """Desplaza los objetos hasta dejarlos junto al objeto más cercano, girándolos para quedar
    paralelos si están casi alineados. Devuelve el objeto al que se juntaron."""
    ents = SEL.expand(ctx.doc, ents)
    best, sl, sp = nearest_target(ctx.doc, ents)
    ensure(best is not None, 'No hay otro objeto en el dibujo al que juntar la selección.')
    tgt, d, ps, pt = best
    group = [e for e in ctx.doc.related(tgt) if _is_shape(e)] or [tgt]
    tl, tp = _shape_parts([tgt])
    size = max([abs(c) for part in sl for p in part for c in p] + [abs(c) for p in sp for c in p] + [1.0])
    eps = max(1e-6, size * 1e-9)    # tolerancia numérica según el tamaño de las coordenadas
    if d <= eps:
        gl, gp = _shape_parts(group)
        if not _overlaps(sl, gl, eps):
            ctx.msg('Ya está junto a %s.' % _target_name(ctx.doc, tgt))
            return tgt
        v = _push_out(_hull(sl, sp), _hull(gl, gp))
        ensure(v is not None, 'No se pudo separar la selección de %s.' % _target_name(ctx.doc, tgt))
        M = G.Affine.translate(*v)
    else:
        M = G.Affine()
        sa, ta = _segs_at(sl, ps, eps * 10), _segs_at(tl, pt, eps * 10)
        pairs = [(((b - a + math.pi / 2) % math.pi) - math.pi / 2) for a in sa for b in ta]
        if pairs:
            turn = min(pairs, key=abs)
            if 1e-9 < abs(turn) <= _ALIGN_MAX:
                M = G.Affine.rotate(turn, ps)          # queda paralelo a la cara del otro objeto
        res = _closest(_shape_geoms(sl, sp, M), _shape_geoms(tl, tp))
        if res:
            M = G.Affine.translate(res[2][0] - res[1][0], res[2][1] - res[1][1]) * M
    apply_transform(ctx, ents, M)
    ctx.msg('Desplazado junto a %s.' % _target_name(ctx.doc, tgt))
    return tgt


@command('MOVETOOBJECT', ['DESPLAZARAOBJETO', 'DESPLAZAOBJETO', 'JUNTARAOBJETO'], es='DESPLAZARAOBJETO',
         note='Lleva la selección junto al objeto más cercano (lo toca y, si están casi alineados, queda paralela).')
def MOVETOOBJECT(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    move_to_object(ctx, ents)


@command('COPY', ['CO', 'CP', 'COPIA'], es='COPIA', note='Modo Múltiple, Desplazamiento y Matriz.')
def COPY(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    ctx.msg('Configuración actual:  Modo de copia = Múltiple')
    b = yield GetPoint('Precise punto base', options=['Desplazamiento', 'mOdo'], default='Desplazamiento')
    if is_kw(b, 'MODO'):
        ctx.msg('QPlans-CAD copia siempre en modo Múltiple; pulse Intro para terminar.')
        b = yield GetPoint('Precise punto base', options=['Desplazamiento'])
    if is_kw(b, 'DESPLAZAMIENTO') or b == 'Desplazamiento':
        d = yield GetPoint('Precise desplazamiento', default=(0.0, 0.0))
        return apply_transform(ctx, ents, G.Affine.translate(*d), copy=True)
    while True:
        p2 = yield GetPoint('Precise segundo punto', base=b, options=['Matriz', 'Salir', 'Deshacer'], allow_none=True,
                            preview=lambda p: transformed_outline(ents, G.Affine.translate(p[0] - b[0], p[1] - b[1])))
        if p2 is None or is_kw(p2, 'SALIR'):
            return
        if is_kw(p2, 'DESHACER'):
            ctx.msg('Use U al terminar para deshacer copias.')
            continue
        if is_kw(p2, 'MATRIZ'):
            n = yield GetNumber('Indique el número de elementos para la matriz', integer=True, minimum=2, default=3)
            p3 = yield GetPoint('Precise segundo punto', base=b, options=['Ajustar'])
            fit = False
            if is_kw(p3, 'AJUSTAR'):
                fit = True
                p3 = yield GetPoint('Precise segundo punto', base=b)
            dx, dy = p3[0] - b[0], p3[1] - b[1]
            for i in range(1, n):
                k = i / (n - 1.0) if fit else float(i)
                apply_transform(ctx, ents, G.Affine.translate(dx * k, dy * k), copy=True)
            return
        apply_transform(ctx, ents, G.Affine.translate(p2[0] - b[0], p2[1] - b[1]), copy=True)


@command('ROTATE', ['RO', 'GIRA'], es='GIRA', note='Opciones Copia y Referencia.')
def ROTATE(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    ctx.msg('Ángulo positivo actual en SCP:  ANGDIR=en sentido contrario a las agujas del reloj  ANGBASE=0')
    b = yield GetPoint('Precise punto base')
    copy = False
    while True:
        a = yield GetAngle('Precise ángulo de rotación', base=b, options=['Copia', 'Referencia'], default=0.0,
                           preview=lambda p: transformed_outline(ents, G.Affine.rotate(G.angle_of(b, p), b)))
        if is_kw(a, 'COPIA'):
            copy = True
            ctx.msg('Girando una copia de los objetos designados.')
            continue
        if is_kw(a, 'REFERENCIA'):
            r1 = yield GetAngle('Precise el ángulo de referencia', base=b, default=0.0)
            r2 = yield GetAngle('Precise el nuevo ángulo', base=b,
                                preview=lambda p: transformed_outline(ents, G.Affine.rotate(G.angle_of(b, p) - r1, b)))
            a = r2 - r1
        break
    apply_transform(ctx, ents, G.Affine.rotate(a, b), copy=copy)


@command('SCALE', ['SC', 'ESCALA'], es='ESCALA', note='Opciones Copia y Referencia.')
def SCALE(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    b = yield GetPoint('Precise punto base')
    copy = False
    ref = G.dist(b, ctx.engine.cursor) if ctx.engine.cursor else 1.0
    while True:
        k = yield GetDist('Precise factor de escala', base=b, options=['Copia', 'Referencia'], default=1.0,
                          preview=lambda p: transformed_outline(ents, G.Affine.scale_about(max(G.dist(b, p), 1e-9), b)))
        if is_kw(k, 'COPIA'):
            copy = True
            continue
        if is_kw(k, 'REFERENCIA'):
            r1 = yield GetDist('Precise longitud de referencia', base=b, default=1.0)
            r2 = yield GetDist('Precise nueva longitud', base=b, options=['Puntos'])
            if is_kw(r2, 'PUNTOS'):
                q1 = yield GetPoint('Precise primer punto')
                q2 = yield GetPoint('Precise segundo punto', base=q1)
                r2 = G.dist(q1, q2)
            ensure(r1, 'La longitud de referencia no puede ser cero.')
            k = r2 / r1
        break
    ensure(k and k > 0, 'El factor de escala debe ser positivo.')
    apply_transform(ctx, ents, G.Affine.scale_about(k, b), copy=copy)


@command('MIRROR', ['MI', 'SIMETRIA', 'SIMETRÍA'], es='SIMETRÍA', note='MIRRTEXT=0 mantiene el texto legible.')
def MIRROR(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    p1 = yield GetPoint('Precise primer punto de línea de simetría')
    p2 = yield GetPoint('Precise segundo punto de línea de simetría', base=p1,
                        preview=lambda p: transformed_outline(ents, G.Affine.mirror(p1, p)) if not G.same(p, p1) else [])
    k = yield GetKeyword('¿Desea borrar los objetos de origen?', options=['Sí', 'No'], default='No')
    erase = str(k).upper().startswith('S')
    apply_transform(ctx, ents, G.Affine.mirror(p1, p2), copy=not erase)


alias('MIRROR3D', 'MIRROR', PARTIAL, 'En QPlans-CAD la simetría 3D se hace en planta (plano XY).')
alias('3DMOVE', 'MOVE', PARTIAL, 'Desplaza en planta (XY); la elevación se cambia en Propiedades.')
alias('3DROTATE', 'ROTATE', PARTIAL, 'Gira alrededor del eje Z (en planta).')
alias('3DSCALE', 'SCALE', PARTIAL, 'Escala en planta; la altura de extrusión no cambia.')


# ------------------------------------------------------------------ STRETCH
@command('STRETCH', ['S', 'ESTIRA'], es='ESTIRA',
         note='Use una ventana de captura (de derecha a izquierda). Mueve los vértices que quedan dentro.')
def STRETCH(ctx):
    ctx.msg('Designe los objetos a estirar con ventana de captura o polígono de captura...')
    p1 = yield GetPoint('Precise primera esquina de la ventana de captura', rubber=False)
    from ..engine.requests import GetCorner
    p2 = yield GetCorner('Precise esquina opuesta', base=p1)
    from ..engine import selection as SEL
    ents = [e for e in SEL.window_select(ctx.doc, p1, p2, True) if e.a['capa'] not in ctx.doc.locked_layers()]
    if not ents:
        ctx.msg('No se ha encontrado ningún objeto.')
        return
    ctx.engine.set_highlight(ents)
    xmin, xmax = min(p1[0], p2[0]), max(p1[0], p2[0])
    ymin, ymax = min(p1[1], p2[1]), max(p1[1], p2[1])

    def inside(p):
        return xmin <= p[0] <= xmax and ymin <= p[1] <= ymax
    from . import urban as U
    axes, ents = U.axes_in(ctx.doc, ents)       # muros, calles...: se estira su eje y se regeneran
    axes = [ax for ax in axes if any(inside(v[:2]) for v in ax.d['v'])]
    whole, shapes, ents = U.split_stretch(ctx.doc, ents, inside)   # puertas, escaleras y bloques: enteros o nada

    def axis_moved(ax, dx, dy):
        return [[v[0] + dx, v[1] + dy, v[2]] if inside(v[:2]) else list(v) for v in ax.d['v']]

    def preview(q):
        dx, dy = q[0] - b[0], q[1] - b[1]
        out = _stretch_preview(ents, inside, dx, dy)
        for ax in axes[:50]:
            out.extend(U.preview_lines(ax.with_verts(axis_moved(ax, dx, dy), ax.d['closed'])))
        out.extend(transformed_outline(whole, G.Affine.translate(dx, dy)))
        for _i, rec in shapes:
            out.extend(U.preview_lines(U.stretched(rec, inside, dx, dy)))
        return out
    b = yield GetPoint('Precise punto base', options=['Desplazamiento'])
    if is_kw(b, 'DESPLAZAMIENTO'):
        d = yield GetPoint('Precise desplazamiento')
        dx, dy = d
    else:
        q = yield GetPoint('Precise segundo punto', base=b, preview=preview)
        dx, dy = q[0] - b[0], q[1] - b[1]
    for e in ents:
        _stretch_entity(ctx, e, inside, dx, dy)
    if whole:
        apply_transform(ctx, whole, G.Affine.translate(dx, dy))
    for inst, rec in shapes:
        U.rebuild(ctx, inst, U.stretched(rec, inside, dx, dy))
    for ax in axes:
        ax.set_verts(ctx, axis_moved(ax, dx, dy), ax.d['closed'])


def _stretch_geom(e, inside, dx, dy):
    """Devuelve (geom, cambios) o None si la entidad no cambia."""
    M = G.Affine.translate(dx, dy)
    full_in = all(inside(p) for part in E.geom_lines(E.outline_geom(e)) for p in part) if e.key != 'pto' \
        else inside(E.point_of(e.geom))
    if full_in:
        return E.transform_entity(e, M)
    if e.key == 'pto':
        return None
    d = dict(e.d)
    if e.kind in ('CIRCLE', 'ELLIPSE', 'DONUT'):
        return None
    if e.kind == 'ARC':
        segs = E.entity_segs(e)
        s = segs[0]
        ps, pe = G.seg_start(s), G.seg_end(s)
        pm = G.seg_mid(s)
        ps2 = G.add(ps, (dx, dy)) if inside(ps) else ps
        pe2 = G.add(pe, (dx, dy)) if inside(pe) else pe
        arc = G.arc_3p(ps2, pm, pe2)
        if not arc:
            return None
        kind, data, g = E.segs_to_entity_data([arc])
        return g, {'datos': json.dumps(data)}
    if E.has_verts(d):
        nv = []
        for v in d['v']:
            if inside((v[0], v[1])):
                nv.append([v[0] + dx, v[1] + dy, v[2] if len(v) > 2 else 0])
            else:
                nv.append(list(v))
        d['v'] = nv
        return E.curve_geom('PLINE', d), {'datos': json.dumps(d)}
    for key in ('fit', 'ctrl'):
        if key in d:
            d[key] = [[p[0] + dx, p[1] + dy] if inside(p) else p for p in d[key]]
            return E.curve_geom(e.kind, d), {'datos': json.dumps(d)}
    parts = [[(p[0] + dx, p[1] + dy) if inside(p) else p for p in part] for part in E.geom_lines(e.geom)]
    if e.key == 'pol':
        return QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in r] for r in parts]), {}
    return E.geom_from_parts(parts), {}


def _stretch_preview(ents, inside, dx, dy):
    out = []
    for e in ents[:200]:
        r = _stretch_geom(e, inside, dx, dy)
        if r:
            out.extend(E.geom_lines(r[0]) if e.key != 'pto' else [[E.point_of(r[0])] * 2])
    return out


def _stretch_entity(ctx, e, inside, dx, dy):
    r = _stretch_geom(e, inside, dx, dy)
    if r:
        ctx.update(e, r[0], **r[1])


alias('MSTRETCH', 'STRETCH', PARTIAL, 'Estira con una ventana de captura (MSTRETCH de Express Tools admite varias).')


# ------------------------------------------------------------------ TRIM / EXTEND
def _intersection_params(segs, cutters, closed):
    params = []
    acc = 0.0
    for s in segs:
        L = G.seg_length(s)
        for c in cutters:
            for p in G.seg_intersections(s, c):
                t = acc + min(max(G.seg_param(s, p), 0.0), L)
                params.append(t)
        acc += L
    total = acc
    params = sorted(set(round(t, 9) for t in params))
    if not closed:
        params = [t for t in params if 1e-7 < t < total - 1e-7]
    return params, total


def _is_closed(ent):
    if ent.kind == 'CIRCLE':
        return True
    if ent.kind == 'ELLIPSE':
        return abs(ent.d.get('a1', G.TAU) - ent.d.get('a0', 0.0)) >= G.TAU - 1e-9
    return bool(ent.d.get('closed'))


def trim_entity(ctx, ent, pick, cutters):
    segs = E.entity_segs(ent)
    if not segs:
        return False
    closed = _is_closed(ent)
    params, total = _intersection_params(segs, cutters, closed)
    t = G.segs_param(segs, pick)
    if not params:
        if int(ctx.var('TRIMEXTENDMODE', 1)):
            ctx.delete([ent])
            return True
        ctx.msg('El objeto no interseca con una arista de corte.')
        return False
    if closed:
        if len(params) < 2:
            ctx.msg('Un objeto cerrado necesita al menos dos intersecciones para recortarse.')
            return False
        if t < params[0] or t > params[-1]:
            pieces = [G.segs_sub(segs, params[0], params[-1])]
        else:
            a = max(p for p in params if p <= t)
            b = min(p for p in params if p >= t)
            pieces = [G.segs_sub(segs, b, total) + G.segs_sub(segs, 0, a)]
    else:
        a = max([p for p in params if p < t] or [0.0])
        b = min([p for p in params if p > t] or [total])
        pieces = []
        if a > 1e-9:
            pieces.append(G.segs_sub(segs, 0, a))
        if b < total - 1e-9:
            pieces.append(G.segs_sub(segs, b, total))
    replace_with_segs(ctx, ent, pieces)
    return True


def _extend_end(segs, at_start, boundaries):
    """Alarga el primer o último segmento hasta el límite más cercano."""
    if at_start:
        segs = G.segs_reverse(segs)
    s = segs[-1]
    end = G.seg_end(s)
    best = None
    if s[0] == 'L':
        L = G.seg_length(s)
        for b in boundaries:
            for p in G.seg_intersections(s, b, ext1=True):
                t = G.seg_param(s, p)
                if t > L + 1e-9 and (best is None or t < best[0]):
                    best = (t, p)
        if best:
            segs = segs[:-1] + [('L', s[1], best[1])]
    else:
        full = ('A', s[1], s[2], 0, G.TAU)
        sgn = 1 if s[4] > 0 else -1
        for b in boundaries:
            for p in G.seg_intersections(full, b):
                a = G.angle_of(s[1], p)
                da = G.norm_ang(sgn * (a - (s[3] + s[4])))
                if da > 1e-9 and abs(s[4]) + da < G.TAU and (best is None or da < best[0]):
                    best = (da, p)
        if best:
            segs = segs[:-1] + [('A', s[1], s[2], s[3], s[4] + sgn * best[0])]
    if at_start:
        segs = G.segs_reverse(segs)
    return segs if best else None


def extend_entity(ctx, ent, pick, boundaries):
    if ent.kind not in ('LINE', 'ARC', 'PLINE', 'XLINE', 'RAY') or _is_closed(ent):
        ctx.msg('No se puede alargar este objeto.')
        return False
    segs = E.entity_segs(ent)
    total = G.segs_length(segs)
    at_start = G.segs_param(segs, pick) < total / 2
    new = _extend_end(segs, at_start, boundaries)
    if not new:
        ctx.msg('El objeto no interseca con un contorno de alargamiento.')
        return False
    _set_segs(ctx, ent, new)
    return True


def _set_segs(ctx, ent, segs):
    kind, data, g = E.segs_to_entity_data(segs)
    if ent.kind == 'PLINE' or kind == 'PLINE':
        verts, closed = G.segs_to_verts(segs)
        d = dict(ent.d)
        d['v'] = verts
        d['closed'] = closed
        ctx.update(ent, E.curve_geom('PLINE', d), datos=d, entidad='PLINE' if ent.kind not in ('MLINE',) else ent.kind)
    else:
        ctx.update(ent, g, datos=data, entidad=kind)


def _own(ent):
    """Identificadores que no sirven de arista para `ent` (en un muro o calle, sus propias líneas)."""
    return {ent.uid} | set(getattr(ent, 'own_uids', ()))


def _edges(ctx, ents_selected, exclude, rect):
    if ents_selected is not None:
        out = []
        for e in ents_selected:
            if e.uid not in exclude:
                out.extend(E.entity_segs(e))
        return out
    return all_segs(ctx.doc, exclude_uids=exclude, rect=rect)


def _trim_extend(ctx, mode):
    quick = bool(int(ctx.var('TRIMEXTENDMODE', 1)))
    edges = None
    ctx.msg('Parámetros actuales: Proyección=SCP, Arista=Ninguno, Modo de %s=%s' %
            ('recorte' if mode == 'T' else 'alargamiento', 'Rápido' if quick else 'Estándar'))
    if not quick:
        edges = yield from ctx.select('Designe %s' % ('aristas de corte' if mode == 'T' else 'contornos de alargamiento'),
                                      pickfirst=False)
    while True:
        prompt = 'Designe objeto que desea %s o [aRistas de corte/Borde/Modo/Deshacer]' % \
                 ('recortar' if mode == 'T' else 'alargar')
        r = yield from ctx.entity(prompt.split(' o [')[0], keys=('lin',),
                                  options=['aRistas de corte' if mode == 'T' else 'contornos', 'Borde', 'Modo', 'Deshacer'],
                                  allow_none=True, axis=True)
        if r is None:
            return
        if isinstance(r, Kw):
            k = str(r)
            if k in ('ARISTAS DE CORTE', 'CONTORNOS'):
                edges = yield from ctx.select('Designe objetos', pickfirst=False)
            elif k == 'MODO':
                m = yield GetKeyword('Indique una opción de modo', options=['Rápido', 'Estándar'],
                                     default='Rápido' if quick else 'Estándar')
                quick = str(m).upper().startswith('R')
                ctx.set_var('TRIMEXTENDMODE', 1 if quick else 0)
                if not quick:
                    edges = yield from ctx.select('Designe objetos', pickfirst=False)
                else:
                    edges = None
            elif k == 'DESHACER':
                if not ctx.doc.undo_in_command(ctx.name):
                    ctx.msg('Nada que deshacer en este comando.')
            elif k == 'BORDE':
                pts = []
                while True:
                    p = yield GetPoint('Precise punto de borde' + (' siguiente' if pts else ''),
                                       base=pts[-1] if pts else None, allow_none=True)
                    if p is None:
                        break
                    pts.append(p)
                if len(pts) < 2:
                    continue
                fence = [('L', pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
                from ..engine import selection as SEL
                from . import urban as U
                done = set()
                for e in SEL.fence_select(ctx.doc, pts):
                    if e.key != 'lin' or e.a['capa'] in ctx.doc.locked_layers():
                        continue
                    e2 = ctx.doc.get('lin', e.uid)
                    e2 = U.axis_of(ctx.doc, e2) or e2 if e2 else None
                    if e2 is None or e2.uid in done:
                        continue
                    hits = G.segs_intersections(E.entity_segs(e2), fence)
                    if hits:
                        done.add(e2.uid)
                        if e2:
                            ed = _edges(ctx, edges, _own(e2), e2.geom.boundingBox())
                            (trim_entity if mode == 'T' else extend_entity)(ctx, e2, hits[0], ed)
            continue
        ent, pick = r
        rect = None
        if mode == 'T':
            rect = ent.geom.boundingBox()
            rect.grow(ctx.tol())
        ed = _edges(ctx, edges, _own(ent), rect)
        if mode == 'T':
            trim_entity(ctx, ent, pick, ed)
        else:
            extend_entity(ctx, ent, pick, ed)


@command('TRIM', ['TR', 'RECORTA'], es='RECORTA',
         note='Modo Rápido (todo es arista de corte; sin intersecciones borra el objeto) y Estándar; opción Borde.')
def TRIM(ctx):
    yield from _trim_extend(ctx, 'T')


@command('EXTEND', ['EX', 'ALARGA'], es='ALARGA', note='Líneas, arcos y polilíneas abiertas.')
def EXTEND(ctx):
    yield from _trim_extend(ctx, 'E')


@command('EXTRIM', [], status=PARTIAL, es='EXTRIM', note='Recorta todo lo que cruza un contorno cerrado, por el lado indicado.')
def EXTRIM(ctx):
    r = yield from ctx.entity('Designe polilínea, línea, círculo o arco de corte', keys=('lin',))
    if not r:
        return
    cutter = r[0]
    side = yield GetPoint('Precise el lado que desea recortar')
    poly = poly_from_closed(cutter)
    csegs = E.entity_segs(cutter)
    rect = cutter.geom.boundingBox()
    for e in list(ctx.doc.entities(rect=rect, keys=('lin',))):
        if e.uid == cutter.uid or e.a['capa'] in ctx.doc.locked_layers():
            continue
        segs = E.entity_segs(e)
        closed = _is_closed(e)
        params, total = _intersection_params(segs, csegs, closed)
        if not params:
            continue
        cuts = [0.0] + params + [total]
        keep = []
        side_in = poly is not None and poly.contains(QgsGeometry.fromPointXY(QgsPointXY(*side)))
        for a, b in zip(cuts[:-1], cuts[1:]):
            if b - a < 1e-9:
                continue
            m = G.segs_point_at(segs, (a + b) / 2)
            inside = poly.contains(QgsGeometry.fromPointXY(QgsPointXY(*m))) if poly is not None else False
            if inside != side_in:
                keep.append(G.segs_sub(segs, a, b))
        replace_with_segs(ctx, e, keep)


# ------------------------------------------------------------------ FILLET / CHAMFER
def _line_of(ent, pick):
    segs = E.entity_segs(ent)
    if not segs:
        return None, None
    i = min(range(len(segs)), key=lambda k: G.seg_nearest(segs[k], pick)[1])
    return segs, i


def _corner(s1, p1, s2, p2):
    """Intersección de dos rectas y direcciones hacia el lado designado."""
    X = G._line_line(s1[1], s1[2], s2[1], s2[2])
    if X is None:
        return None
    u1 = G.norm(G.sub(G.seg_nearest(s1, p1)[0], X)) if G.dist(G.seg_nearest(s1, p1)[0], X) > 1e-9 else \
        G.norm(G.sub(s1[2] if G.dist(s1[2], X) > G.dist(s1[1], X) else s1[1], X))
    u2 = G.norm(G.sub(G.seg_nearest(s2, p2)[0], X)) if G.dist(G.seg_nearest(s2, p2)[0], X) > 1e-9 else \
        G.norm(G.sub(s2[2] if G.dist(s2[2], X) > G.dist(s2[1], X) else s2[1], X))
    return X, u1, u2


def _far_end(s, X, u):
    return s[1] if G.dot(G.sub(s[1], X), u) > G.dot(G.sub(s[2], X), u) else s[2]


def fillet_corner(X, u1, u2, r):
    """Puntos de tangencia y arco de empalme en una esquina."""
    cosang = max(-1.0, min(1.0, G.dot(u1, u2)))
    ang = math.acos(cosang)
    if ang < 1e-9 or abs(ang - math.pi) < 1e-9:
        return None
    d = r / math.tan(ang / 2)
    t1 = G.add(X, G.mul(u1, d))
    t2 = G.add(X, G.mul(u2, d))
    if r <= 0:
        return X, X, None
    bis = G.norm(G.add(u1, u2))
    c = G.add(X, G.mul(bis, r / math.sin(ang / 2)))
    a1 = G.angle_of(c, t1)
    a2 = G.angle_of(c, t2)
    sw = math.atan2(math.sin(a2 - a1), math.cos(a2 - a1))
    return t1, t2, ('A', c, r, a1, sw)


def _pline_corners(ctx, ent, op, a, b=None):
    """Aplica empalme o chaflán a todos los vértices de una polilínea."""
    d = dict(ent.d)
    verts = [list(v) for v in d.get('v', [])]
    closed = d.get('closed', False)
    n = len(verts)
    if n < 3:
        return 0
    out = []
    count = 0
    rng = range(n)
    for i in rng:
        v = verts[i]
        if not closed and (i == 0 or i == n - 1):
            out.append(list(v))
            continue
        prev = verts[i - 1]
        nxt = verts[(i + 1) % n]
        if (prev[2] if len(prev) > 2 else 0) or (v[2] if len(v) > 2 else 0):
            out.append(list(v))
            continue
        X = (v[0], v[1])
        u1 = G.norm(G.sub((prev[0], prev[1]), X))
        u2 = G.norm(G.sub((nxt[0], nxt[1]), X))
        if op == 'F':
            res = fillet_corner(X, u1, u2, a)
            if not res or res[2] is None:
                out.append(list(v))
                continue
            t1, t2, arc = res
            out.append([t1[0], t1[1], G.arc_bulge(arc)])
            out.append([t2[0], t2[1], 0.0])
        else:
            t1 = G.add(X, G.mul(u1, a))
            t2 = G.add(X, G.mul(u2, b))
            out.append([t1[0], t1[1], 0.0])
            out.append([t2[0], t2[1], 0.0])
        count += 1
    d['v'] = out
    ctx.update(ent, E.curve_geom('PLINE', d), datos=d)
    return count


def _fillet_chamfer(ctx, op):
    r = float(ctx.var('FILLETRAD', 0.0))
    da = float(ctx.var('CHAMFERA', 0.0))
    db = float(ctx.var('CHAMFERB', 0.0))
    angle_mode = bool(ctx.engine.settings.get('CHAMMODE', 0))
    cang = float(ctx.engine.settings.get('CHAMANG', 45.0))
    trim = True
    multiple = False
    if op == 'F':
        ctx.msg('Parámetros actuales: Modo = RECORTAR, Radio = %s' % ctx.fmt(r))
    else:
        ctx.msg('(Modo RECORTAR) Dist1 de chaflán actual = %s, Dist2 = %s' % (ctx.fmt(da), ctx.fmt(db)))
    while True:
        opts = ['Deshacer', 'Polilínea'] + (['Radio'] if op == 'F' else ['Distancia', 'Ángulo', 'mÉtodo']) + \
               ['Recortar', 'Múltiple']
        res = yield from ctx.entity('Designe primer objeto', keys=('lin',), options=opts, allow_none=True, axis=True)
        if res is None:
            return
        if isinstance(res, Kw):
            k = str(res)
            if k == 'RADIO':
                r = yield GetDist('Precise radio de empalme', default=r)
                ctx.set_var('FILLETRAD', r)
            elif k == 'DISTANCIA':
                da = yield GetDist('Precise primera distancia de chaflán', default=da)
                db = yield GetDist('Precise segunda distancia de chaflán', default=da)
                ctx.set_var('CHAMFERA', da)
                ctx.set_var('CHAMFERB', db)
                angle_mode = False
            elif k == 'ÁNGULO':
                da = yield GetDist('Precise longitud de chaflán en la primera línea', default=da)
                cang = math.degrees((yield GetAngle('Precise ángulo de chaflán desde la primera línea', default=cang)))
                angle_mode = True
                ctx.engine.settings.set('CHAMANG', cang)
            elif k == 'MÉTODO':
                m = yield GetKeyword('Indique método de recorte', options=['Distancia', 'Ángulo'], default='Distancia')
                angle_mode = str(m).upper().startswith('Á') or str(m).upper().startswith('A')
            ctx.engine.settings.set('CHAMMODE', int(angle_mode))
            if k == 'RECORTAR':
                m = yield GetKeyword('Indique modo de recorte', options=['Recortar', 'No recortar'], default='Recortar')
                trim = not str(m).upper().startswith('N')
            elif k == 'MÚLTIPLE':
                multiple = True
            elif k == 'DESHACER':
                if not ctx.doc.undo_in_command(ctx.name):
                    ctx.msg('Nada que deshacer en este comando.')
            elif k == 'POLILÍNEA':
                pr = yield from ctx.entity('Designe polilínea 2D', keys=('lin',), filt=lambda e: e.kind in ('PLINE', 'MLINE'),
                                           axis=True)
                if pr:
                    if op == 'F':
                        n = _pline_corners(ctx, pr[0], 'F', r)
                    else:
                        d2 = da * math.tan(math.radians(cang)) if angle_mode else db
                        n = _pline_corners(ctx, pr[0], 'C', da, d2)
                    ctx.msg('%d líneas %s' % (n, 'empalmadas' if op == 'F' else 'achaflanadas'))
                if not multiple:
                    return
            continue
        e1, p1 = res
        res2 = yield from ctx.entity('Designe segundo objeto o mantenga pulsada Mayús para aplicar esquina', keys=('lin',),
                                     axis=True)
        if not res2:
            return
        e2, p2 = res2
        segs1, i1 = _line_of(e1, p1)
        segs2, i2 = _line_of(e2, p2)
        s1, s2 = segs1[i1], segs2[i2]
        if s1[0] != 'L' or s2[0] != 'L':
            ctx.msg('Por ahora QPlans-CAD empalma y achaflana tramos rectos (líneas y polilíneas).')
            if not multiple:
                return
            continue
        X_res = _corner(s1, p1, s2, p2)
        if X_res is None:
            if op == 'F' and e1.kind == 'LINE' and e2.kind == 'LINE':
                _fillet_parallel(ctx, e1, s1, e2, s2, p1)
            else:
                ctx.msg('Las líneas son paralelas.')
            if not multiple:
                return
            continue
        X, u1, u2 = X_res
        if op == 'F':
            fr = fillet_corner(X, u1, u2, r)
            if not fr:
                ctx.msg('No se puede empalmar.')
                continue
            t1, t2, arc = fr
        else:
            t1 = G.add(X, G.mul(u1, da))
            L2 = da * math.tan(math.radians(cang)) if angle_mode else db
            if angle_mode:
                ang = math.acos(max(-1, min(1, G.dot(u1, u2))))
                L2 = da * math.sin(math.radians(cang)) / max(math.sin(math.pi - math.radians(cang) - ang), 1e-9)
            t2 = G.add(X, G.mul(u2, L2))
            arc = ('L', t1, t2) if (da or L2) else None
        same_pl = e1.uid == e2.uid and e1.kind == 'PLINE'
        if same_pl and abs(i1 - i2) == 1 or (same_pl and e1.d.get('closed') and abs(i1 - i2) == len(segs1) - 1):
            # vértice interior de la misma polilínea
            segs = list(segs1)
            a_, b_ = sorted((i1, i2))
            if b_ - a_ != 1:
                a_, b_ = b_, a_
            sa, sb = segs[a_], segs[b_]
            pa = sa[1]
            pb = sb[2]
            new_a = ('L', pa, t1 if G.dist(t1, pa) < G.dist(t2, pa) or i1 == a_ else t2)
            new_b = ('L', t2 if i2 == b_ else t1, pb)
            mid = [] if arc is None else [arc if G.same(G.seg_start(arc), new_a[2]) else G.seg_reverse(arc)]
            segs = segs[:a_] + [new_a] + mid + [new_b] + segs[b_ + 1:]
            _set_segs(ctx, e1, segs)
        elif trim and _join_axes(ctx, e1, segs1, i1, e2, segs2, i2, X, u1, u2, t1, t2, arc):
            ctx.msg('Los dos elementos quedaron unidos en uno solo (%s).' % ('empalme' if op == 'F' else 'chaflán'))
        else:
            if trim:
                _trim_line_to(ctx, e1, segs1, i1, X, u1, t1)
                _trim_line_to(ctx, e2, segs2, i2, X, u2, t2)
            if arc is not None and (op == 'C' or r > 0):
                if getattr(e1, 'is_axis', False):     # el tramo de unión también es muro, calle...
                    from . import urban as U
                    v, _ = G.segs_to_verts([arc])
                    U.create(ctx, e1.with_verts(v, False))
                else:
                    keep = {k: v for k, v in e1.a.items() if k in ('capa', 'color', 'tipo_linea', 'grosor', 'transparencia')}
                    ctx.add_segs([arc], **keep)
        if not multiple:
            return


def _cut_to(segs, i, X, u, t):
    """Cadena abierta recortada en t por su tramo extremo i, orientada para TERMINAR en t (o None)."""
    s = segs[i]
    if s[0] != 'L':
        return None
    far = _far_end(s, X, u)
    if i == len(segs) - 1 and G.same(far, s[1]):
        return segs[:-1] + [('L', s[1], t)]
    if i == 0 and G.same(far, s[2]):
        return G.segs_reverse([('L', t, s[2])] + segs[1:])
    return None


def _join_axes(ctx, e1, segs1, i1, e2, segs2, i2, X, u1, u2, t1, t2, arc):
    """Empalme/chaflán entre dos elementos urbanos del mismo tipo: quedan unidos en uno solo."""
    if not (getattr(e1, 'is_axis', False) and getattr(e2, 'is_axis', False)) or e1.inst == e2.inst:
        return False
    if e1.tipo != e2.tipo or e1.d['closed'] or e2.d['closed']:
        return False
    a = _cut_to(segs1, i1, X, u1, t1)
    b = _cut_to(segs2, i2, X, u2, t2)
    if not a or not b:
        return False
    mid = [] if arc is None else [arc if G.same(G.seg_start(arc), t1) else G.seg_reverse(arc)]
    e1.set_segs(ctx, a + mid + G.segs_reverse(b))
    e2.erase(ctx)
    return True


def _trim_line_to(ctx, ent, segs, i, X, u, t):
    s = segs[i]
    far = _far_end(s, X, u)
    if ent.kind in ('LINE',):
        _set_segs(ctx, ent, [('L', far, t)])
    elif ent.kind == 'PLINE' and not ent.d.get('closed'):
        if i == 0 and G.same(far, s[2]):
            segs = [('L', t, s[2])] + segs[1:]
        elif i == len(segs) - 1 and G.same(far, s[1]):
            segs = segs[:-1] + [('L', s[1], t)]
        else:
            return
        _set_segs(ctx, ent, segs)


def _fillet_parallel(ctx, e1, s1, e2, s2, p1):
    n = G.perp(G.norm(G.sub(s1[2], s1[1])))
    dd = G.dot(G.sub(s2[1], s1[1]), n)
    r = abs(dd) / 2
    end1 = s1[2] if G.dist(s1[2], p1) < G.dist(s1[1], p1) else s1[1]
    proj = G.add(end1, G.mul(n, dd))
    c = G.mid(end1, proj)
    a0 = G.angle_of(c, end1)
    d = G.norm(G.sub(s1[2], s1[1]))
    sgn = 1 if G.cross(G.sub(end1, c), d if end1 == s1[2] else G.mul(d, -1)) > 0 else -1
    ctx.add_segs([('A', c, r, a0, sgn * math.pi)], capa=e1.a['capa'])


@command('FILLET', ['F', 'EMPALME'], es='EMPALME',
         note='Líneas y tramos rectos de polilínea (radio 0 = esquina), opción Polilínea para todos los vértices, '
              'Recortar/No recortar y Múltiple. Arco-línea aún no está disponible.')
def FILLET(ctx):
    yield from _fillet_chamfer(ctx, 'F')


@command('CHAMFER', ['CHA', 'CHAFLAN', 'CHAFLÁN'], es='CHAFLÁN', note='Por distancias o por distancia y ángulo; Polilínea.')
def CHAMFER(ctx):
    yield from _fillet_chamfer(ctx, 'C')


@command('BLEND', ['FUSIONAR', 'FUSIONCURVAS'], es='FUSIONCURVAS',
         note='Crea una spline cúbica tangente a los dos extremos designados (continuidad Tangente).')
def BLEND(ctx):
    r1 = yield from ctx.entity('Designe primer objeto', keys=('lin',), options=['CONtinuidad'])
    if isinstance(r1, Kw):
        ctx.msg('Continuidad: QPlans-CAD usa Tangente.')
        r1 = yield from ctx.entity('Designe primer objeto', keys=('lin',))
    r2 = yield from ctx.entity('Designe segundo objeto', keys=('lin',))
    if not r1 or not r2:
        return
    ends = []
    for ent, pick in (r1, r2):
        segs = E.entity_segs(ent)
        total = G.segs_length(segs)
        if G.segs_param(segs, pick) < total / 2:
            s = segs[0]
            ends.append((G.seg_start(s), G.seg_dir_at(s, 0) + math.pi))
        else:
            s = segs[-1]
            ends.append((G.seg_end(s), G.seg_dir_at(s, G.seg_length(s))))
    (pa, aa), (pb, ab) = ends
    k = G.dist(pa, pb) / 3.0
    ctrl = [pa, G.polar(pa, aa, k), G.polar(pb, ab, k), pb]
    ctx.add_curve('SPLINE', {'ctrl': [list(p) for p in ctrl], 'deg': 3})


# ------------------------------------------------------------------ OFFSET
def offset_entity(ent, dist, side):
    """Devuelve lista de (entidad, datos, geometría) desfasadas hacia el lado de `side`."""
    segs = E.entity_segs(ent)
    if ent.kind in ('CIRCLE', 'ARC'):
        c = tuple(ent.d['c'])
        r = ent.d['r']
        nr = r + dist if G.dist(side, c) > r else r - dist
        if nr <= 1e-12:
            return []
        d = dict(ent.d)
        d['r'] = nr
        return [(ent.kind, d, E.curve_geom(ent.kind, d))]
    if ent.kind == 'ELLIPSE' and ent.d.get('a1') is None:
        pass
    if ent.kind in ('LINE', 'XLINE', 'RAY'):
        s = segs[0]
        n = G.perp(G.norm(G.sub(s[2], s[1])))
        if G.dot(G.sub(side, s[1]), n) < 0:
            n = G.mul(n, -1)
        a, b = G.add(s[1], G.mul(n, dist)), G.add(s[2], G.mul(n, dist))
        return [(ent.kind, {}, E.geom_from_points([a, b]))]
    pts = G.segs_points(segs)
    closed = _is_closed(ent) or (len(pts) > 2 and G.same(pts[0], pts[-1], 1e-9))
    has_arcs = any(s[0] == 'A' for s in segs)
    join = Qgis.JoinStyle.Miter if not has_arcs else Qgis.JoinStyle.Round
    if closed:
        poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in (pts if G.same(pts[0], pts[-1]) else pts + [pts[0]])]])
        inside = poly.contains(QgsGeometry.fromPointXY(QgsPointXY(*side)))
        g = poly.buffer(-dist if inside else dist, 8, Qgis.EndCapStyle.Flat, join, 4.0)
        out = []
        for polyrings in geom_to_rings(g):
            ring = polyrings[0][:-1]
            if not has_arcs:
                out.append(('PLINE', {'v': [[x, y, 0.0] for x, y in ring], 'closed': True}, None))
            else:
                out.append(('PLINE', {'v': [[x, y, 0.0] for x, y in ring], 'closed': True}, None))
        return [(k, d, E.curve_geom('PLINE', d)) for k, d, _ in out]
    line = QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in pts])
    i = min(range(len(segs)), key=lambda k: G.seg_nearest(segs[k], side)[1])
    q, _, t = G.seg_nearest(segs[i], side)
    ang = G.seg_dir_at(segs[i], t)
    left = G.cross((math.cos(ang), math.sin(ang)), G.sub(side, q)) > 0
    g = line.offsetCurve(dist if left else -dist, 16, join, 4.0)
    out = []
    for part in E.geom_lines(g):
        if len(part) < 2:
            continue
        d = {'v': [[x, y, 0.0] for x, y in part], 'closed': False}
        out.append(('PLINE', d, E.curve_geom('PLINE', d)))
    return out


@command('OFFSET', ['O', 'DESFASE', 'EQDIST'], es='DESFASE',
         note='Líneas, arcos y círculos exactos; polilíneas rectas con esquinas vivas; curvas con arcos se aproximan.')
def OFFSET(ctx):
    dist = float(ctx.var('OFFSETDIST', 1.0))
    through = dist < 0
    erase = False
    to_current = False
    ctx.msg('Parámetros actuales: Borrar origen=%s  Capa=%s  OFFSETGAPTYPE=0' % ('Sí' if erase else 'No',
                                                                             'Actual' if to_current else 'Origen'))
    while True:
        d = yield GetDist('Precise distancia de desfase', options=['Punto a atravesar', 'Borrar', 'Capa'],
                          default='Punto a atravesar' if through else dist)
        if is_kw(d, 'PUNTO A ATRAVESAR') or d == 'Punto a atravesar':
            through = True
            break
        if is_kw(d, 'BORRAR'):
            k = yield GetKeyword('¿Borrar el objeto de origen tras desfasarlo?', options=['Sí', 'No'], default='No')
            erase = str(k).upper().startswith('S')
            continue
        if is_kw(d, 'CAPA'):
            k = yield GetKeyword('Indique opción de capa para objetos de desfase', options=['Actual', 'Origen'],
                                 default='Origen')
            to_current = str(k).upper().startswith('A')
            continue
        dist = d
        through = False
        ctx.set_var('OFFSETDIST', dist)
        break
    while True:
        r = yield from ctx.entity('Designe objeto a desplazar', keys=('lin',), options=['Salir', 'Deshacer'],
                                  allow_none=True, axis=True)
        if r is None or is_kw(r, 'SALIR'):
            return
        if is_kw(r, 'DESHACER'):
            if not ctx.doc.undo_in_command(ctx.name):
                ctx.msg('Nada que deshacer en este comando.')
            continue
        ent = r[0]
        if through:
            def prev(p, ent=ent):
                q = QgsGeometry.fromPointXY(QgsPointXY(*p))
                dd = ent.geom.distance(q)
                res = offset_entity(ent, dd, p)
                return [pt for _, _, g in res for pt in E.geom_lines(g)]
            side = yield GetPoint('Precise punto a atravesar', options=['Salir', 'Múltiple'], preview=prev)
            if side is None or isinstance(side, Kw):
                return
            dd = ent.geom.distance(QgsGeometry.fromPointXY(QgsPointXY(*side)))
        else:
            def prev(p, ent=ent):
                return [pt for _, _, g in offset_entity(ent, dist, p) for pt in E.geom_lines(g)]
            side = yield GetPoint('Precise punto en lado de desplazamiento', options=['Salir', 'Múltiple'], preview=prev)
            if side is None or isinstance(side, Kw):
                return
            dd = dist
        res = offset_entity(ent, dd, side)
        if not res:
            ctx.msg('No se puede desfasar este objeto a esa distancia.')
            continue
        keep = {k: v for k, v in ent.a.items() if k in ('capa', 'color', 'tipo_linea', 'grosor', 'transparencia',
                                                         'escala_tl', 'altura')}
        if to_current:
            keep['capa'] = ctx.doc.current_layer
        for kind, d, g in res:
            if getattr(ent, 'is_axis', False):          # la copia desfasada también es muro, calle...
                from . import urban as U
                U.create(ctx, ent.with_verts(d['v'], d.get('closed', False)))
                continue
            ctx.add(kind, g, datos=d, **keep)
        if erase:
            ctx.delete([ent])


# ------------------------------------------------------------------ MATRICES
def _array_copies(ctx, ents, transforms, inst, meta):
    mirr = bool(int(ctx.var('MIRRTEXT', 0)))
    try:
        assoc = bool(int(ctx.var('ARRAYASSOCIATIVITY', 1)))
    except (TypeError, ValueError):
        assoc = True
    items = []
    for M in transforms:
        for e in ents:
            g, ch = E.transform_entity(e, M, mirr)
            a = {k: v for k, v in e.a.items() if k not in ('uid', 'orden')}
            a.update(ch)
            if assoc:
                a['inst'] = inst
            a['_key'] = e.key
            items.append((e.kind, g, a))
    ctx.add_many(items)
    if not assoc:
        return                       # ARRAYASSOCIATIVITY = 0: copias independientes, como en AutoCAD
    for e in ents:
        ctx.update(e, None, inst=inst)
    mats = dict(ctx.doc.meta.get('matrices') or {})
    mats[inst] = meta
    ctx.doc.set_meta('matrices', mats)


def _snap_ents(ents):
    return [{'key': e.key, 'wkt': e.geom.asWkt(), 'a': {k: v for k, v in e.a.items()}} for e in ents]


def _rect_transforms(cols, rows, dx, dy, rot=0.0):
    out = []
    c, s = math.cos(rot), math.sin(rot)
    for i in range(rows):
        for j in range(cols):
            if i == 0 and j == 0:
                continue
            x, y = j * dx, i * dy
            out.append(G.Affine.translate(x * c - y * s, x * s + y * c))
    return out


def _path_transforms(path_segs, base, n, spacing, align):
    out = []
    total = G.segs_length(path_segs)
    for i in range(1, n):
        t = i * spacing
        if t > total + 1e-9:
            break
        k, tl = G.segs_locate(path_segs, t)
        p = G.seg_point_at(path_segs[k], tl)
        M = G.Affine.translate(p[0] - base[0], p[1] - base[1])
        if align:
            a0 = G.seg_dir_at(path_segs[0], 0)
            a = G.seg_dir_at(path_segs[k], tl)
            M = G.Affine.rotate(a - a0, p) * M
        out.append(M)
    return out


def _bbox(ents):
    xs, ys = [], []
    for e in ents:
        bb = E.outline_geom(e).boundingBox()
        xs += [bb.xMinimum(), bb.xMaximum()]
        ys += [bb.yMinimum(), bb.yMaximum()]
    return min(xs), min(ys), max(xs), max(ys)


def _do_rect(ctx, ents, cols, rows, dx, dy, inst=None, rot=0.0):
    inst = inst or new_id()
    _array_copies(ctx, ents, _rect_transforms(cols, rows, dx, dy, rot), inst,
                  {'tipo': 'rect', 'cols': cols, 'rows': rows, 'dx': dx, 'dy': dy, 'rot': rot,
                   'src': [e.uid for e in ents]})
    return inst


def _do_path(ctx, ents, path_ent, n, spacing, align, inst=None, meta=None):
    """Matriz de trayectoria: el origen ya está en el inicio de la curva (meta['base'])."""
    inst = inst or new_id()
    path = E.entity_segs(path_ent)
    base = tuple((meta or {}).get('base') or G.seg_start(path[0]))
    m = {'tipo': 'path', 'n': n, 'spacing': spacing, 'align': align, 'path': path_ent.uid,
         'src': [e.uid for e in ents], 'base': list(base), 'a0': G.seg_dir_at(path[0], 0),
         'metodo': (meta or {}).get('metodo', 'Medir')}
    _array_copies(ctx, ents, _path_transforms(path, base, n, spacing, align), inst, m)
    return inst


@command('ARRAYRECT', ['AR', 'MATRIZRECT', 'ARRAY', 'MATRIZ'], es='MATRIZRECT',
         note='Matriz asociativa: las copias se seleccionan juntas, se editan con ARRAYEDIT y siguen al objeto de '
              'origen al modificarlo. ARRAYASSOCIATIVITY = 0 crea copias independientes.')
def ARRAYRECT(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    if ctx.name in ('ARRAY',):
        k = yield GetKeyword('Indique tipo de matriz', options=['Rectangular', 'Trayectoria', 'Polar'], default='Rectangular')
        if str(k).startswith('T'):
            return (yield from _arraypath(ctx, ents))
        if str(k).startswith('P'):
            return (yield from _arraypolar(ctx, ents))
    x0, y0, x1, y1 = _bbox(ents)
    cols, rows = 4, 3
    dx, dy = (x1 - x0) * 1.5 or 1.0, (y1 - y0) * 1.5 or 1.0

    def prev(*_):
        return [pt for M in _rect_transforms(cols, rows, dx, dy) for pt in transformed_outline(ents, M)]
    while True:
        k = yield GetKeyword('Seleccione una opción para modificar la matriz o',
                             options=['COLumnas', 'Filas', 'Intervalo', 'RECuento', 'SALir'], default='SALir')
        if k is None or str(k) == 'SALIR':
            break
        if str(k) == 'COLUMNAS':
            cols = yield GetNumber('Indique el número de columnas', default=cols, integer=True, minimum=1)
            dx = yield GetDist('Especifique la distancia entre columnas', default=dx)
        elif str(k) == 'FILAS':
            rows = yield GetNumber('Indique el número de filas', default=rows, integer=True, minimum=1)
            dy = yield GetDist('Especifique la distancia entre filas', default=dy)
        elif str(k) == 'RECUENTO':
            cols = yield GetNumber('Indique el número de columnas', default=cols, integer=True, minimum=1)
            rows = yield GetNumber('Indique el número de filas', default=rows, integer=True, minimum=1)
        elif str(k) == 'INTERVALO':
            dx = yield GetDist('Especifique la distancia entre columnas', default=dx)
            dy = yield GetDist('Especifique la distancia entre filas', default=dy)
        ctx.msg('Matriz: %d columnas × %d filas, intervalo %s × %s' % (cols, rows, ctx.fmt(dx), ctx.fmt(dy)))
    _do_rect(ctx, ents, cols, rows, dx, dy)


def _arraypolar(ctx, ents):
    c = yield GetPoint('Precise punto central de la matriz')
    n = yield GetNumber('Indique número de elementos de la matriz', default=6, integer=True, minimum=2)
    fill = yield GetNumber('Precise el ángulo de relleno (+=antihorario, -=horario)', default=360.0)
    k = yield GetKeyword('¿Girar los elementos de la matriz?', options=['Sí', 'No'], default='Sí')
    rot = str(k).upper().startswith('S')
    _do_polar(ctx, ents, c, n, math.radians(fill), rot)


def _do_polar(ctx, ents, c, n, fill, rot, inst=None):
    inst = inst or new_id()
    step = fill / (n if abs(abs(fill) - G.TAU) < 1e-9 else max(n - 1, 1))
    Ms = []
    x0, y0, x1, y1 = _bbox(ents)
    ref = ((x0 + x1) / 2, (y0 + y1) / 2)
    for i in range(1, n):
        a = step * i
        if rot:
            Ms.append(G.Affine.rotate(a, c))
        else:
            q = G.Affine.rotate(a, c).apply(ref)
            Ms.append(G.Affine.translate(q[0] - ref[0], q[1] - ref[1]))
    _array_copies(ctx, ents, Ms, inst, {'tipo': 'polar', 'c': list(c), 'n': n, 'fill': fill, 'rot': rot,
                                        'src': [e.uid for e in ents]})


@command('ARRAYPOLAR', ['MATRIZPOLAR'], es='MATRIZPOLAR')
def ARRAYPOLAR(ctx):
    ents = yield from ctx.select()
    if ents:
        yield from _arraypolar(ctx, ents)


def _arraypath(ctx, ents):
    r = yield from ctx.entity('Designe la curva de trayectoria', keys=('lin',))
    if not r:
        return
    path = E.entity_segs(r[0])
    x0, y0, x1, y1 = _bbox(ents)
    base = G.seg_start(path[0])
    k = yield GetKeyword('Método', options=['Dividir', 'Medir'], default='Medir')
    total = G.segs_length(path)
    if str(k).startswith('D'):
        n = yield GetNumber('Indique número de elementos a lo largo de la trayectoria', default=5, integer=True, minimum=2)
        spacing = total / (n - 1)
    else:
        spacing = yield GetDist('Especifique la distancia entre elementos', default=max(x1 - x0, 1.0) * 1.5)
        n = int(total / spacing) + 1
    al = yield GetKeyword('¿Alinear elementos con la trayectoria?', options=['Sí', 'No'], default='Sí')
    align = str(al).upper().startswith('S')
    ref = ((x0 + x1) / 2, (y0 + y1) / 2)
    first = G.Affine.translate(base[0] - ref[0], base[1] - ref[1])
    apply_transform(ctx, ents, first)
    moved = [ctx.doc.get(e.key, e.uid) for e in ents]
    _do_path(ctx, moved, r[0], n, spacing, align, meta={'base': list(base), 'metodo': 'Dividir' if str(k).startswith('D')
                                                         else 'Medir'})


@command('ARRAYPATH', ['MATRIZTRAYECTORIA'], es='MATRIZTRAYECTORIA')
def ARRAYPATH(ctx):
    ents = yield from ctx.select()
    if ents:
        yield from _arraypath(ctx, ents)


@command('ARRAYEDIT', ['EDITARMATRIZ'], es='EDITARMATRIZ',
         note='Cambia filas, columnas, intervalos, número de elementos o método y regenera la matriz (también '
              'las de trayectoria). Editar el objeto de origen o la curva actualiza la matriz sola.')
def ARRAYEDIT(ctx):
    r = yield from ctx.entity('Designe matriz', filt=lambda e: bool(e.a.get('inst')) and e.a['inst'] in (ctx.doc.meta.get('matrices') or {}))
    if not r:
        return
    inst = r[0].a['inst']
    meta = (ctx.doc.meta.get('matrices') or {})[inst]
    members = [e for e in ctx.doc.by_attr('inst', inst)]
    src = [e for e in members if e.uid in meta['src']]
    copies = [e for e in members if e.uid not in meta['src']]
    if meta['tipo'] == 'rect':
        cols = yield GetNumber('Columnas', default=meta['cols'], integer=True, minimum=1)
        rows = yield GetNumber('Filas', default=meta['rows'], integer=True, minimum=1)
        dx = yield GetDist('Distancia entre columnas', default=meta['dx'])
        dy = yield GetDist('Distancia entre filas', default=meta['dy'])
        ctx.delete(copies)
        _do_rect(ctx, src, cols, rows, dx, dy, inst, meta.get('rot', 0.0))
    elif meta['tipo'] == 'polar':
        n = yield GetNumber('Número de elementos', default=meta['n'], integer=True, minimum=2)
        fill = yield GetNumber('Ángulo de relleno', default=math.degrees(meta['fill']))
        ctx.delete(copies)
        _do_polar(ctx, src, tuple(meta['c']), n, math.radians(fill), meta['rot'], inst)
    else:
        from .arrayassoc import regenerate
        path = next((p for p in (ctx.doc.get(k, meta.get('path')) for k in ('lin',)) if p is not None), None) \
            if meta.get('path') else None
        if path is None:
            ctx.msg('La curva de esta matriz ya no existe (o la matriz se separó de ella): solo se puede descomponer.')
            return
        total = G.segs_length(E.entity_segs(path))
        k = yield GetKeyword('Método', options=['Dividir', 'Medir'], default=meta.get('metodo', 'Medir'))
        m = dict(meta)
        m['metodo'] = 'Dividir' if str(k).startswith('D') else 'Medir'
        if m['metodo'] == 'Dividir':
            m['n'] = yield GetNumber('Número de elementos', default=meta['n'], integer=True, minimum=2)
            m['spacing'] = total / (m['n'] - 1)
        else:
            m['spacing'] = yield GetDist('Distancia entre elementos', default=meta['spacing'])
            m['n'] = int(total / max(m['spacing'], 1e-9)) + 1
        al = yield GetKeyword('¿Alinear elementos con la trayectoria?', options=['Sí', 'No'],
                              default='Sí' if meta.get('align') else 'No')
        m['align'] = str(al).upper().startswith('S')
        regenerate(ctx, inst, m)


@command('ARRAYCLASSIC', ['MATRIZCLASICA'], status=PARTIAL, es='MATRIZCLASICA',
         note='Cuadro de diálogo simplificado; crea copias independientes (no asociativas).')
def ARRAYCLASSIC(ctx):
    from ..ui.dialogs import ArrayDialog
    ents = yield from ctx.select()
    if not ents:
        return
    dlg = ArrayDialog(ctx.dialog_parent())
    if not dlg.run():
        return
    v = dlg.values()
    if v['tipo'] == 'rect':
        for M in _rect_transforms(v['cols'], v['rows'], v['dx'], v['dy'], math.radians(v['ang'])):
            apply_transform(ctx, ents, M, copy=True)
    else:
        c = (v['cx'], v['cy'])
        n = v['n']
        fill = math.radians(v['fill'])
        step = fill / (n if abs(abs(fill) - G.TAU) < 1e-9 else max(n - 1, 1))
        for i in range(1, n):
            apply_transform(ctx, ents, G.Affine.rotate(step * i, c), copy=True)


alias('3DARRAY', 'ARRAYRECT', PARTIAL, 'Matriz en planta; los niveles (Z) no se crean.')


# ------------------------------------------------------------------ ERASE / OOPS
@command('ERASE', ['E', 'BORRA', 'BORRAR'], es='BORRA')
def ERASE(ctx):
    ents = yield from ctx.select()
    if ents:
        ctx.engine.last_erased = [(e.key, QgsGeometry(e.geom), dict(e.a)) for e in ents]
        ctx.delete(ents)
        ctx.msg('%d objeto(s) borrado(s).' % len(ents))


@command('OOPS', ['UPS'], es='UPS', note='Recupera lo último que se borró con BORRA.')
def OOPS(ctx):
    items = getattr(ctx.engine, 'last_erased', None)
    if not items:
        ctx.msg('No hay nada que recuperar.')
        return
    for key, g, a in items:
        a = dict(a)
        a['_key'] = key
        ctx.add_many([(a['entidad'], g, a)])
    ctx.engine.last_erased = None


# ------------------------------------------------------------------ EXPLODE
@command('EXPLODE', ['X', 'DESCOMP'], es='DESCOMP',
         note='Bloques, matrices, cotas, tablas y grupos de líneas múltiples; polilíneas en líneas y arcos; '
              'sombreados y regiones en polilíneas; textos múltiples en textos.')
def EXPLODE(ctx):
    ents = yield from ctx.select()
    n = 0
    insts = set()
    for e in ents:
        e = ctx.doc.get(e.key, e.uid)
        if e is None:
            continue
        if e.a.get('inst'):
            insts.add(e.a['inst'])
            ch = {'inst': '', 'bloque': ''}
            if e.kind == 'ATTRIB':
                ch['entidad'] = 'ATTDEF'
                ch['texto'] = e.d.get('tag', e.a['texto'])
            ctx.update(e, None, **ch)
            n += 1
            continue
        keep = {k: v for k, v in e.a.items() if k in ('capa', 'color', 'tipo_linea', 'grosor', 'transparencia', 'escala_tl')}
        if e.kind in ('PLINE', 'MLINE', 'REVCLOUD'):
            for s in E.entity_segs(e):
                ctx.add_segs([s], **keep)
            ctx.delete([e])
            n += 1
        elif e.key == 'pol':
            for poly in geom_to_rings(e.geom):
                for ring in poly:
                    ctx.add_pline([[x, y, 0.0] for x, y in ring[:-1]], True, **keep)
            ctx.delete([e])
            n += 1
        elif e.kind == 'MTEXT':
            lines = (e.a['texto'] or '').split('\n')
            p = E.point_of(e.geom)
            h = e.a['altura'] or 2.5
            rot = math.radians(e.a['rotacion'] or 0)
            for i, line in enumerate(lines):
                q = G.polar(p, rot - math.pi / 2, h * 1.6667 * i)
                ctx.add_text(q, line, h, e.a['rotacion'], e.a.get('justif') or 'TL', capa=e.a['capa'], color=e.a['color'])
            ctx.delete([e])
            n += 1
        elif e.kind in ('ELLIPSE', 'SPLINE'):
            pts = E.geom_lines(e.geom)[0]
            ctx.add_pline([[x, y, 0.0] for x, y in pts], False, **keep)
            ctx.delete([e])
            n += 1
    if insts:
        mats = dict(ctx.doc.meta.get('matrices') or {})
        for i in insts:
            mats.pop(i, None)
        ctx.doc.set_meta('matrices', mats)
    ctx.msg('%d objeto(s) descompuesto(s).' % n if n else 'No se ha designado ningún objeto que se pueda descomponer.')


# ------------------------------------------------------------------ JOIN
def join_chains(items, tol):
    """items: lista de (ent, segs). Devuelve cadenas [(ents, segs)]."""
    pool = list(items)
    chains = []
    while pool:
        ent, segs = pool.pop(0)
        chain_ents = [ent]
        chain = list(segs)
        grown = True
        while grown:
            grown = False
            for i, (e2, s2) in enumerate(pool):
                a0, a1 = G.seg_start(chain[0]), G.seg_end(chain[-1])
                b0, b1 = G.seg_start(s2[0]), G.seg_end(s2[-1])
                if G.dist(a1, b0) <= tol:
                    chain = chain + s2
                elif G.dist(a1, b1) <= tol:
                    chain = chain + G.segs_reverse(s2)
                elif G.dist(a0, b1) <= tol:
                    chain = s2 + chain
                elif G.dist(a0, b0) <= tol:
                    chain = G.segs_reverse(s2) + chain
                else:
                    continue
                chain_ents.append(e2)
                pool.pop(i)
                grown = True
                break
        chains.append((chain_ents, chain))
    return chains


@command('JOIN', ['J', 'UNIR', 'JUNTA'], es='UNIR',
         note='Une por extremos coincidentes líneas, arcos y polilíneas; un arco solo puede cerrarse en círculo.')
def JOIN(ctx):
    ents = yield from ctx.select('Designe objeto de origen u objetos para unir de una vez', keys=('lin',))
    from . import urban as U
    axes, ents = U.axes_in(ctx.doc, ents)
    tol0 = max(ctx.tol() * 0.01, 1e-6)
    n_ax = 0
    for tipo in sorted({ax.tipo for ax in axes}):     # muros con muros, calles con calles...
        same = [ax for ax in axes if ax.tipo == tipo and not ax.d['closed']]
        for chain_axes, segs in join_chains([(ax, E.entity_segs(ax)) for ax in same], tol0):
            if len(chain_axes) < 2:
                continue
            segs = G.merge_segs(segs)
            chain_axes[0].set_segs(ctx, segs)
            for ax in chain_axes[1:]:
                ax.erase(ctx)
            n_ax += len(chain_axes)
    if n_ax:
        ctx.msg('%d elementos urbanos se han unido.' % n_ax)
    ents = [e for e in ents if e.kind in ('LINE', 'ARC', 'PLINE', 'SPLINE', 'ELLIPSE')]
    if not ents:
        if not n_ax:
            ctx.msg('No se ha unido ningún objeto (los extremos no coinciden).')
        return
    if len(ents) == 1 and ents[0].kind == 'ARC':
        k = yield GetKeyword('Designe arcos para unir al origen o', options=['cErrar'], default='cErrar')
        d = {'c': ents[0].d['c'], 'r': ents[0].d['r']}
        ctx.update(ents[0], E.curve_geom('CIRCLE', d), datos=d, entidad='CIRCLE')
        ctx.msg('El arco se ha convertido en un círculo.')
        return
    tol = max(ctx.tol() * 0.01, 1e-6)
    chains = join_chains([(e, E.entity_segs(e)) for e in ents], tol)
    joined = 0
    for chain_ents, segs in chains:
        if len(chain_ents) < 2:
            continue
        keep = {k: v for k, v in chain_ents[0].a.items() if k in ('capa', 'color', 'tipo_linea', 'grosor', 'transparencia')}
        ctx.delete(chain_ents)
        segs = G.merge_segs(segs)
        if G.same(G.seg_start(segs[0]), G.seg_end(segs[-1]), tol) and len(segs) > 1:
            # cerrar exacto
            last = segs[-1]
            if last[0] == 'L':
                segs[-1] = ('L', last[1], G.seg_start(segs[0]))
        ctx.add_segs(segs, **keep)
        joined += len(chain_ents)
    ctx.msg('%d objetos se han unido.' % joined if joined else 'No se ha unido ningún objeto (los extremos no coinciden).')


# ------------------------------------------------------------------ BREAK / BREAKATPOINT / LENGTHEN
@command('BREAK', ['BR', 'PARTE'], es='PARTE')
def BREAK(ctx):
    r = yield from ctx.entity('Designe objeto', keys=('lin',), axis=True)
    if not r:
        return
    ent, p1 = r
    p2 = yield GetPoint('Precise segundo punto de ruptura', options=['Primer punto'], base=p1)
    if is_kw(p2, 'PRIMER PUNTO'):
        p1 = yield GetPoint('Precise primer punto de ruptura')
        p2 = yield GetPoint('Precise segundo punto de ruptura', base=p1)
    _break(ctx, ent, p1, p2)


def _break(ctx, ent, p1, p2):
    segs = E.entity_segs(ent)
    t1, t2 = G.segs_param(segs, p1), G.segs_param(segs, p2)
    total = G.segs_length(segs)
    if _is_closed(ent):
        if ent.kind == 'CIRCLE':
            # se elimina en sentido antihorario de p1 a p2
            if t2 < t1:
                piece = G.segs_sub(segs, t2, t1)
            else:
                piece = G.segs_sub(segs, t2, total) + G.segs_sub(segs, 0, t1)
        else:
            a, b = sorted((t1, t2))
            piece = G.segs_sub(segs, b, total) + G.segs_sub(segs, 0, a)
        return replace_with_segs(ctx, ent, [piece])
    a, b = sorted((t1, t2))
    pieces = [G.segs_sub(segs, 0, a), G.segs_sub(segs, b, total)]
    replace_with_segs(ctx, ent, [p for p in pieces if p])


@command('BREAKATPOINT', ['PARTEENPUNTO'], es='PARTEENPUNTO')
def BREAKATPOINT(ctx):
    r = yield from ctx.entity('Designe objeto', keys=('lin',), axis=True)
    if not r:
        return
    p = yield GetPoint('Precise punto de ruptura', base=r[1])
    ent = r[0]
    segs = E.entity_segs(ent)
    t = G.segs_param(segs, p)
    total = G.segs_length(segs)
    if _is_closed(ent):
        ctx.msg('Un objeto cerrado no se puede partir en un solo punto.')
        return
    replace_with_segs(ctx, ent, [G.segs_sub(segs, 0, t), G.segs_sub(segs, t, total)])


@command('LENGTHEN', ['LEN', 'LONGITUD'], es='LONGITUD', note='Incremento, Porcentaje, Total y Dinámico en líneas, arcos y polilíneas abiertas.')
def LENGTHEN(ctx):
    mode = ctx.engine.settings.get('LENMODE', 'INCREMENTO')
    val = float(ctx.engine.settings.get('LENVAL', 1.0))
    while True:
        r = yield from ctx.entity('Designe un objeto para medirlo', keys=('lin',),
                                  options=['Incremento', 'Porcentaje', 'Total', 'Dinámica'], axis=True)
        if r is None:
            return
        if isinstance(r, Kw):
            mode = str(r)
            if mode == 'INCREMENTO':
                val = yield GetDist('Indique incremento de longitud', default=val, options=['Ángulo'])
            elif mode == 'PORCENTAJE':
                val = yield GetNumber('Indique porcentaje de longitud', default=100.0)
            elif mode == 'TOTAL':
                val = yield GetDist('Precise longitud total', default=val)
            ctx.engine.settings.set('LENMODE', mode)
            ctx.engine.settings.set('LENVAL', val)
            break
        segs = E.entity_segs(r[0])
        ctx.msg('Longitud actual: %s' % ctx.fmt(G.segs_length(segs)) +
                ('' if r[0].kind != 'ARC' else ', ángulo incluido: %s' % ctx.fmt(math.degrees(abs(segs[0][4])))))
    while True:
        r = yield from ctx.entity('Designe un objeto para cambiarlo', keys=('lin',), allow_none=True, axis=True)
        if not r:
            return
        ent, pick = r
        if ent.kind not in ('LINE', 'ARC', 'PLINE') or _is_closed(ent):
            ctx.msg('Este objeto no se puede alargar.')
            continue
        segs = E.entity_segs(ent)
        total = G.segs_length(segs)
        if mode == 'DINÁMICA':
            p = yield GetPoint('Precise nuevo punto final', base=pick)
            new_total = total + (G.segs_param(segs, p) - total if G.segs_param(segs, pick) > total / 2 else -G.segs_param(segs, p))
            delta = new_total - total
        elif mode == 'INCREMENTO':
            delta = val
        elif mode == 'PORCENTAJE':
            delta = total * (val / 100.0 - 1)
        else:
            delta = val - total
        _lengthen(ctx, ent, segs, G.segs_param(segs, pick) < total / 2, delta)


def _lengthen(ctx, ent, segs, at_start, delta):
    if at_start:
        segs = G.segs_reverse(segs)
    s = segs[-1]
    L = G.seg_length(s)
    if L + delta <= 1e-9:
        ctx.msg('El cambio haría la longitud negativa o cero.')
        return
    if s[0] == 'L':
        d = G.norm(G.sub(s[2], s[1]))
        s = ('L', s[1], G.add(s[2], G.mul(d, delta)))
    else:
        s = ('A', s[1], s[2], s[3], math.copysign(abs(s[4]) + delta / s[2], s[4]))
    segs = segs[:-1] + [s]
    if at_start:
        segs = G.segs_reverse(segs)
    _set_segs(ctx, ent, segs)


# ------------------------------------------------------------------ ALIGN
@command('ALIGN', ['AL', 'ALINEAR'], es='ALINEAR', note='Uno o dos pares de puntos, con escala opcional.')
def ALIGN(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    s1 = yield GetPoint('Precise primer punto de origen')
    d1 = yield GetPoint('Precise primer punto de destino', base=s1)
    s2 = yield GetPoint('Precise segundo punto de origen', allow_none=True)
    if s2 is None:
        return apply_transform(ctx, ents, G.Affine.translate(d1[0] - s1[0], d1[1] - s1[1]))
    d2 = yield GetPoint('Precise segundo punto de destino', base=s2)
    s3 = yield GetPoint('Precise tercer punto de origen o <continuar>', allow_none=True)
    k = yield GetKeyword('¿Ajustar la escala de los objetos a los puntos de alineación?', options=['Sí', 'No'], default='No')
    M = G.Affine.translate(d1[0] - s1[0], d1[1] - s1[1])
    rot = G.angle_of(d1, d2) - G.angle_of(s1, s2)
    M = G.Affine.rotate(rot, d1) * M
    if str(k).upper().startswith('S') and G.dist(s1, s2) > 1e-12:
        M = G.Affine.scale_about(G.dist(d1, d2) / G.dist(s1, s2), d1) * M
    apply_transform(ctx, ents, M)


alias('3DALIGN', 'ALIGN', PARTIAL, 'Alineación en planta con dos pares de puntos.')


# ------------------------------------------------------------------ PEDIT
def _to_pline(ctx, ent):
    segs = E.entity_segs(ent)
    verts, closed = G.segs_to_verts(segs)
    d = {'v': verts, 'closed': closed}
    return ctx.update(ent, E.curve_geom('PLINE', d), datos=d, entidad='PLINE')


@command('PEDIT', ['PE', 'EDITPOL'], es='EDITPOL',
         note='Cerrar, Abrir, Juntar, Grosor, Ajustar, Spline, Curvar (deshace el ajuste), Invertir y Múltiple. '
              'Editar vértice se hace con los pinzamientos.')
def PEDIT(ctx):
    r = yield from ctx.entity('Designe polilínea', keys=('lin',), options=['Múltiple'])
    if r is None:
        return
    if isinstance(r, Kw):
        ents = yield from ctx.select(keys=('lin',))
    else:
        ents = [r[0]]
    out = []
    for e in ents:
        if e.kind not in ('PLINE', 'MLINE'):
            if e.kind in ('LINE', 'ARC'):
                if not int(ctx.var('PEDITACCEPT', 0)):
                    k = yield GetKeyword('El objeto designado no es una polilínea. ¿Desea convertirlo en una?',
                                         options=['Sí', 'No'], default='S')
                    if not str(k).upper().startswith('S'):
                        continue
                e = _to_pline(ctx, e)
            else:
                continue
        out.append(e)
    if not out:
        return
    while True:
        e0 = ctx.doc.get(out[0].key, out[0].uid)
        closed = e0.d.get('closed')
        k = yield GetKeyword('Indique una opción', options=['Abrir' if closed else 'Cerrar', 'Juntar', 'Grosor',
                                                            'Editar vértice', 'Ajustar', 'Spline', 'Curvar',
                                                            'Generar tipo de línea', 'Invertir', 'Deshacer'],
                             allow_none=True)
        if k is None:
            return
        k = str(k)
        for e in out:
            e = ctx.doc.get(e.key, e.uid)
            d = dict(e.d)
            if k in ('CERRAR', 'ABRIR'):
                d['closed'] = k == 'CERRAR'
                ctx.update(e, E.curve_geom('PLINE', d), datos=d)
            elif k == 'GROSOR':
                w = yield GetDist('Precise nuevo grosor para todos los segmentos', default=float(e.a.get('altura') or 0.0))
                ctx.update(e, None, altura=w)
            elif k == 'INVERTIR':
                _set_segs(ctx, e, G.segs_reverse(E.entity_segs(e)))
            elif k in ('AJUSTAR', 'SPLINE'):
                orig = d.get('orig') or d['v']
                pts = [(v[0], v[1]) for v in orig]
                if d.get('closed'):
                    pts2 = G.spline_points(pts, True) if k == 'AJUSTAR' else G.bspline_points(pts + pts[:3], 3, 30 * len(pts))
                else:
                    pts2 = G.spline_points(pts) if k == 'AJUSTAR' else G.bspline_points(pts, 3, 30 * len(pts))
                d2 = {'v': [[x, y, 0.0] for x, y in pts2], 'closed': False if not d.get('closed') else True,
                      'orig': orig}
                ctx.update(e, E.curve_geom('PLINE', d2), datos=d2)
            elif k == 'CURVAR':
                if d.get('orig'):
                    d2 = {'v': d['orig'], 'closed': d.get('closed', False)}
                    ctx.update(e, E.curve_geom('PLINE', d2), datos=d2)
            elif k == 'JUNTAR':
                others = yield from ctx.select('Designe objetos para unir', keys=('lin',), pickfirst=False)
                tol = max(ctx.tol() * 0.01, 1e-6)
                chains = join_chains([(e, E.entity_segs(e))] + [(o, E.entity_segs(o)) for o in others if o.uid != e.uid], tol)
                for ch_ents, segs in chains:
                    if any(x.uid == e.uid for x in ch_ents):
                        ctx.delete([x for x in ch_ents if x.uid != e.uid])
                        _set_segs(ctx, e, segs)
                        ctx.msg('%d segmentos añadidos a la polilínea' % (len(ch_ents) - 1))
                break
            elif k == 'EDITAR VÉRTICE':
                ctx.msg('Seleccione la polilínea sin comando y arrastre sus pinzamientos (cuadros azules) para mover vértices.')
                break
            elif k == 'GENERAR TIPO DE LÍNEA':
                ctx.msg('El patrón de tipo de línea se dibuja siempre de forma continua a lo largo de la polilínea.')
                break
            elif k == 'DESHACER':
                if not ctx.doc.undo_in_command(ctx.name):
                    ctx.msg('Nada que deshacer en este comando.')
                break


@command('SPLINEDIT', ['SPE', 'EDITSPLINE'], status=PARTIAL, es='EDITSPLINE',
         note='Cerrar, Abrir, Invertir y convertir a Polilínea. Los puntos se mueven con pinzamientos.')
def SPLINEDIT(ctx):
    r = yield from ctx.entity('Designe spline', keys=('lin',), filt=lambda e: e.kind == 'SPLINE')
    if not r:
        return
    e = r[0]
    while True:
        e = ctx.doc.get('lin', e.uid)
        d = dict(e.d)
        k = yield GetKeyword('Indique una opción', options=['Abrir' if d.get('closed') else 'Cerrar', 'Invertir',
                                                            'convertir a Polilínea', 'Salir'], default='Salir')
        k = str(k)
        if k in ('SALIR', 'None'):
            return
        if k in ('CERRAR', 'ABRIR'):
            d['closed'] = k == 'CERRAR'
            ctx.update(e, E.curve_geom('SPLINE', d), datos=d)
        elif k == 'INVERTIR':
            for key in ('fit', 'ctrl'):
                if key in d:
                    d[key] = list(reversed(d[key]))
            ctx.update(e, E.curve_geom('SPLINE', d), datos=d)
        elif k == 'CONVERTIR A POLILÍNEA':
            pts = E.geom_lines(e.geom)[0]
            d2 = {'v': [[x, y, 0.0] for x, y in pts], 'closed': d.get('closed', False)}
            ctx.update(e, E.curve_geom('PLINE', d2), datos=d2, entidad='PLINE')
            return


@command('HATCHEDIT', ['HE', 'EDITSOMB'], es='EDITSOMB')
def HATCHEDIT(ctx):
    r = yield from ctx.entity('Designe objeto de sombreado', keys=('pol',), filt=lambda e: e.kind in ('HATCH', 'GRADIENT'))
    if not r:
        return
    e = r[0]
    from ..ui.dialogs import HatchDialog
    dlg = HatchDialog(ctx.dialog_parent(), {'patron': e.a['patron'] or 'ANSI31', 'escala': e.a['escala_pat'] or 1.0,
                                            'angulo': e.a['angulo_pat'] or 0.0}, e.kind == 'GRADIENT')
    if dlg.run():
        v = dlg.values()
        ctx.update(e, None, patron=v['patron'], escala_pat=v['escala'], angulo_pat=v['angulo'])


# ------------------------------------------------------------------ MATCHPROP / DRAWORDER / REVERSE / OVERKILL
MATCH_FIELDS = {'Color': ['color'], 'Capa': ['capa'], 'Tipo de línea': ['tipo_linea'], 'Escala tipo línea': ['escala_tl'],
                'Grosor de línea': ['grosor'], 'Transparencia': ['transparencia'], 'Texto': ['estilo', 'altura'],
                'Sombreado': ['patron', 'escala_pat', 'angulo_pat'], 'Altura 3D': ['altura_3d', 'elev']}


@command('MATCHPROP', ['MA', 'IGUALARPROP', 'PAINTER'], es='IGUALARPROP')
def MATCHPROP(ctx):
    r = yield from ctx.entity('Designe objeto de origen')
    if not r:
        return
    src = r[0]
    active = ctx.engine.settings.get('MATCHPROPS', list(MATCH_FIELDS))
    ctx.msg('Parámetros actuales: ' + ', '.join(active))
    while True:
        ents = yield from ctx.select('Designe objetos de destino', pickfirst=False)
        if not ents:
            return
        for e in ents:
            ch = {}
            for name in active:
                for f in MATCH_FIELDS.get(name, []):
                    if f in ('estilo', 'altura') and e.kind not in E.TEXT_KINDS:
                        continue
                    if f.startswith('patron') or f.endswith('_pat'):
                        if e.kind not in ('HATCH', 'GRADIENT'):
                            continue
                    ch[f] = src.a.get(f)
            ctx.update(e, None, **ch)


@command('DRAWORDER', ['DR', 'ORDENAOBJETOS'], es='ORDENAOBJETOS')
def DRAWORDER(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    k = yield GetKeyword('Indique una opción de orden de objetos',
                         options=['Por encima de objetos', 'Por debajo de objetos', 'Delante', 'Detrás'], default='Detrás')
    k = str(k)
    orders = [e.a.get('orden', 0) for e in ctx.doc.entities(visible_only=False)]
    lo, hi = (min(orders), max(orders)) if orders else (0, 0)
    if k in ('POR ENCIMA DE OBJETOS', 'POR DEBAJO DE OBJETOS'):
        refs = yield from ctx.select('Designe objetos de referencia', pickfirst=False)
        if not refs:
            return
        rlo = min(e.a.get('orden', 0) for e in refs)
        rhi = max(e.a.get('orden', 0) for e in refs)
        base = rhi + 1 if k.startswith('POR ENCIMA') else rlo - len(ents) - 1
    elif k == 'DELANTE':
        base = hi + 1
    else:
        base = lo - len(ents) - 1
    for i, e in enumerate(ents):
        ctx.update(e, None, orden=base + i)
    ctx.doc.max_order = max(ctx.doc.max_order, base + len(ents))


@command('TEXTTOFRONT', ['TEXTODELANTE'], es='TEXTODELANTE')
def TEXTTOFRONT(ctx):
    k = yield GetKeyword('Traer al frente', options=['Texto', 'Cotas', 'Directrices', 'Todo'], default='Todo')
    k = str(k)
    kinds = {'TEXTO': E.TEXT_KINDS, 'COTAS': ('DIM', 'DIMTEXT', 'DIMARROW'), 'DIRECTRICES': ('LEADER',),
             'TODO': E.TEXT_KINDS + ('DIM', 'DIMARROW', 'LEADER')}[k]
    hi = ctx.doc.max_order
    n = 0
    for e in list(ctx.doc.entities()):
        if e.kind in kinds:
            hi += 1
            ctx.update(e, None, orden=hi)
            n += 1
    ctx.doc.max_order = hi
    ctx.msg('%d objeto(s) traídos al frente.' % n)


@command('HATCHTOBACK', ['SOMBREADOATRAS'], es='SOMBREADOATRAS')
def HATCHTOBACK(ctx):
    orders = [e.a.get('orden', 0) for e in ctx.doc.entities(visible_only=False)]
    lo = min(orders) if orders else 0
    n = 0
    for e in list(ctx.doc.entities(keys=('pol',))):
        if e.kind in ('HATCH', 'GRADIENT'):
            lo -= 1
            ctx.update(e, None, orden=lo)
            n += 1
    ctx.msg('%d sombreado(s) enviados al fondo.' % n)


@command('REVERSE', ['INVERTIR'], es='INVERTIR')
def REVERSE(ctx):
    ents = yield from ctx.select(keys=('lin',))
    for e in ents:
        if e.kind in ('LINE', 'ARC', 'PLINE'):
            _set_segs(ctx, e, G.segs_reverse(E.entity_segs(e)))
        elif e.kind == 'SPLINE':
            d = dict(e.d)
            for key in ('fit', 'ctrl'):
                if key in d:
                    d[key] = list(reversed(d[key]))
            ctx.update(e, E.curve_geom('SPLINE', d), datos=d)
    ctx.msg('%d objeto(s) invertido(s).' % len(ents))


@command('OVERKILL', ['ELIMDUPLICADOS'], status=PARTIAL, es='ELIMDUPLICADOS',
         note='Borra duplicados exactos (misma geometría y tipo) y líneas colineales contenidas en otra.')
def OVERKILL(ctx):
    ents = yield from ctx.select()
    tol = float((yield GetDist('Tolerancia', default=1e-6)) or 1e-6)
    seen = {}
    dup = []
    lines = []
    for e in ents:
        key = (e.key, e.kind, e.a.get('texto'), e.geom.asWkt(6))
        if key in seen:
            dup.append(e)
            continue
        seen[key] = e
        if e.kind == 'LINE':
            lines.append(e)
    for i, a in enumerate(lines):
        if a in dup:
            continue
        for b in lines[i + 1:]:
            if b in dup:
                continue
            if a.geom.buffer(tol, 2).contains(b.geom):
                dup.append(b)
    ctx.delete(dup)
    ctx.msg('%d duplicado(s) eliminado(s).' % len(dup))


@command('CHSPACE', ['CAMBIAESPACIO'], status=INFO, es='CAMBIAESPACIO',
         note='QPlans-CAD solo tiene espacio modelo: las presentaciones son composiciones de impresión de QGIS.')
def CHSPACE(ctx):
    ctx.msg('QPlans-CAD dibuja siempre en espacio modelo. Las presentaciones son composiciones de impresión de QGIS '
            '(comando PLOT o LAYOUT); lo que se dibuja sobre la hoja se añade con las herramientas del diseñador.')
