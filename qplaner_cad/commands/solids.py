"""Modelado 3D simplificado: sólidos por extrusión (planta + altura + elevación).

QGIS representa en su vista 3D polígonos extruidos. Por eso un sólido de
QPlaner-CAD es una planta cerrada con altura de extrusión ("altura_3d") y
elevación de la base ("elev"). Caja, cilindro, polisólido, extrusión y
presionar/tirar son exactos; cono, esfera, cuña, pirámide y toroide se
aproximan con su planta extruida (se avisa al crearlos). Las operaciones
booleanas trabajan en planta.
"""
import math

from qgis.core import QgsGeometry, QgsPointXY

from . import command, alias, FULL, PARTIAL, INFO, QGIS
from ._util import is_kw, ensure, poly_from_closed, find_area, geom_to_rings
from ..core import entities as E
from ..core import geom as G
from ..engine.requests import GetPoint, GetCorner, GetDist, GetNumber, GetKeyword, GetString, GetAngle


def _solid(ctx, g, h, elev=None, **a):
    ensure(g is not None and not g.isEmpty(), 'El contorno no es válido.')
    if h < 0:
        elev = (elev if elev is not None else float(ctx.var('ELEVATION', 0.0))) + h
        h = -h
    return ctx.add('SOLID3D', g, altura_3d=h, elev=elev if elev is not None else float(ctx.var('ELEVATION', 0.0)), **a)


def _circle_poly(c, r, n=72):
    return QgsGeometry.fromPolygonXY([[QgsPointXY(*G.polar(c, G.TAU * i / n, r)) for i in range(n + 1)]])


def _ask_height(ctx, base, default=None):
    h = yield GetDist('Precise altura', base=base, options=['2Puntos'], default=default)
    if is_kw(h, '2PUNTOS'):
        a = yield GetPoint('Precise primer punto')
        b = yield GetPoint('Precise segundo punto', base=a)
        h = G.dist(a, b)
    return h


def _hint3d(ctx):
    ctx.msg('Vea el resultado en 3D con 3DORBIT (vista 3D de QGIS).')


@command('BOX', ['CAJA', 'PRISMARECT'], es='PRISMARECT', note='Esquinas, Cubo, Longitud; centro con la opción Centro.')
def BOX(ctx):
    p = yield GetPoint('Precise primera esquina o', options=['Centro'])
    center = is_kw(p, 'CENTRO')
    if center:
        p = yield GetPoint('Precise centro')
    q = yield GetCorner('Precise otra esquina o', base=p, options=['Cubo', 'Longitud'])
    cube = False
    if is_kw(q, 'CUBO'):
        L = yield GetDist('Precise longitud', base=p)
        q = (p[0] + L, p[1] + L)
        cube = L
    elif is_kw(q, 'LONGITUD'):
        L = yield GetDist('Precise longitud', base=p)
        W = yield GetDist('Precise anchura', base=p)
        q = (p[0] + L, p[1] + W)
    if center:
        q0 = (2 * p[0] - q[0], 2 * p[1] - q[1])
        p = q0
    pts = [p, (q[0], p[1]), q, (p[0], q[1]), p]
    h = cube if cube else (yield from _ask_height(ctx, q))
    _solid(ctx, QgsGeometry.fromPolygonXY([[QgsPointXY(*x) for x in pts]]), h)
    _hint3d(ctx)


@command('CYLINDER', ['CIL', 'CILINDRO'], es='CILINDRO')
def CYLINDER(ctx):
    c = yield GetPoint('Precise centro de la base', options=['3P', '2P', 'Elíptico'])
    if is_kw(c, '2P'):
        a = yield GetPoint('Precise primer punto del diámetro')
        b = yield GetPoint('Precise segundo punto del diámetro', base=a)
        c, r = G.mid(a, b), G.dist(a, b) / 2
    elif is_kw(c, '3P'):
        a = yield GetPoint('Precise primer punto')
        b = yield GetPoint('Precise segundo punto')
        d = yield GetPoint('Precise tercer punto')
        cc = G.circle_3p(a, b, d)
        ensure(cc, 'Los puntos están alineados.')
        c, r = cc
    elif is_kw(c, 'ELÍPTICO'):
        c = yield GetPoint('Precise centro')
        rx = yield GetDist('Precise radio X', base=c)
        ry = yield GetDist('Precise radio Y', base=c)
        h = yield from _ask_height(ctx, c)
        g = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in G.ellipse_points(c, rx, ry, 0.0)]])
        _solid(ctx, g, h)
        return
    else:
        r = yield GetDist('Precise radio de la base o', base=c, options=['Diámetro'])
        if is_kw(r, 'DIÁMETRO'):
            r = (yield GetDist('Precise diámetro', base=c)) / 2
    h = yield from _ask_height(ctx, c)
    _solid(ctx, _circle_poly(c, r), h)
    _hint3d(ctx)


def _approx(ctx, name):
    ctx.msg('%s: QGIS solo extruye plantas, así que se crea la planta extruida a la altura total (volumen aproximado).' % name)


@command('CONE', ['CONO'], status=PARTIAL, es='CONO')
def CONE(ctx):
    c = yield GetPoint('Precise centro de la base')
    r = yield GetDist('Precise radio de la base', base=c)
    h = yield from _ask_height(ctx, c)
    _approx(ctx, 'Cono')
    _solid(ctx, _circle_poly(c, r), h, datos={'primitiva': 'CONO', 'r': r, 'h': h})


@command('SPHERE', ['ESFERA'], status=PARTIAL, es='ESFERA')
def SPHERE(ctx):
    c = yield GetPoint('Precise centro')
    r = yield GetDist('Precise radio', base=c)
    _approx(ctx, 'Esfera')
    _solid(ctx, _circle_poly(c, r), 2 * r, float(ctx.var('ELEVATION', 0.0)) - r, datos={'primitiva': 'ESFERA', 'r': r})


@command('PYRAMID', ['PIRAMIDE', 'PIRÁMIDE', 'PYR'], status=PARTIAL, es='PIRÁMIDE')
def PYRAMID(ctx):
    n = yield GetNumber('Número de lados', integer=True, minimum=3, default=4)
    c = yield GetPoint('Precise centro de la base')
    r = yield GetDist('Precise radio de la base (inscrito)', base=c)
    h = yield from _ask_height(ctx, c)
    pts = [G.polar(c, G.TAU * i / n - math.pi / 2 + math.pi / n, r / math.cos(math.pi / n)) for i in range(n + 1)]
    _approx(ctx, 'Pirámide')
    _solid(ctx, QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in pts]]), h)


@command('WEDGE', ['CUÑA', 'CUNA', 'WE'], status=PARTIAL, es='CUÑA')
def WEDGE(ctx):
    p = yield GetPoint('Precise primera esquina')
    q = yield GetCorner('Precise otra esquina', base=p)
    h = yield from _ask_height(ctx, q)
    _approx(ctx, 'Cuña')
    _solid(ctx, QgsGeometry.fromPolygonXY([[QgsPointXY(*x) for x in (p, (q[0], p[1]), q, (p[0], q[1]), p)]]), h)


@command('TORUS', ['TOROIDE', 'TOR'], status=PARTIAL, es='TOROIDE')
def TORUS(ctx):
    c = yield GetPoint('Precise centro')
    R = yield GetDist('Precise radio del toroide', base=c)
    r = yield GetDist('Precise radio del tubo')
    ensure(r < R, 'El radio del tubo debe ser menor que el del toroide.')
    g = _circle_poly(c, R + r).difference(_circle_poly(c, R - r))
    _approx(ctx, 'Toroide')
    _solid(ctx, g, 2 * r, float(ctx.var('ELEVATION', 0.0)) - r)


@command('POLYSOLID', ['POLISOLIDO', 'POLISÓLIDO', 'PSOLID'], es='POLISÓLIDO', note='Muros: altura, anchura y justificación; o desde un objeto.')
def POLYSOLID(ctx):
    h = float(ctx.doc.meta.get('psolid_h', 80.0))
    w = float(ctx.doc.meta.get('psolid_w', 5.0))
    just = 'Centro'
    pts = []
    while True:
        p = yield GetPoint('Precise punto inicial o', options=['Objeto', 'Altura', 'Anchura', 'Justificar'])
        if is_kw(p, 'ALTURA'):
            h = yield GetDist('Precise altura', default=h)
            continue
        if is_kw(p, 'ANCHURA'):
            w = yield GetDist('Precise anchura', default=w)
            continue
        if is_kw(p, 'JUSTIFICAR'):
            just = str((yield GetKeyword('Indique justificación', options=['Izquierda', 'Centro', 'Derecha'], default='Centro'))).title()
            continue
        if is_kw(p, 'OBJETO'):
            r = yield from ctx.entity('Designe objeto', keys=('lin',))
            if r:
                pts = G.segs_points(E.entity_segs(r[0]))
            break
        pts = [p]
        while True:
            q = yield GetPoint('Precise punto siguiente o', base=pts[-1], options=['Deshacer', 'Cerrar'], allow_none=True)
            if q is None:
                break
            if is_kw(q, 'DESHACER'):
                if len(pts) > 1:
                    pts.pop()
                continue
            if is_kw(q, 'CERRAR'):
                pts.append(pts[0])
                break
            pts.append(q)
        break
    if len(pts) < 2:
        return
    ctx.doc.set_meta('psolid_h', h)
    ctx.doc.set_meta('psolid_w', w)
    line = QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in pts])
    if just == 'Centro':
        g = line.buffer(w / 2, 8, Qgis_cap_flat(), Qgis_join_mitre(), 5.0)
    else:
        side = 1 if just == 'Izquierda' else -1
        g = line.singleSidedBuffer(w, 8, Qgis_side(side), Qgis_join_mitre(), 5.0)
    _solid(ctx, g, h)
    _hint3d(ctx)


def Qgis_cap_flat():
    from qgis.core import Qgis
    return Qgis.EndCapStyle.Flat


def Qgis_join_mitre():
    from qgis.core import Qgis
    return Qgis.JoinStyle.Miter


def Qgis_side(s):
    from qgis.core import Qgis
    return Qgis.BufferSide.Left if s > 0 else Qgis.BufferSide.Right


@command('EXTRUDE', ['EXT', 'EXTRUSION', 'EXTRUSIÓN'], es='EXTRUSIÓN',
         note='Contornos cerrados (polilíneas, círculos, regiones, sombreados) con altura. Ángulo de inclinación y Trayectoria no se admiten.')
def EXTRUDE(ctx):
    ents = yield from ctx.select('Designe objetos que desea extruir', keys=('lin', 'pol'))
    if not ents:
        return
    h = yield GetDist('Precise altura de extrusión o', options=['Dirección', 'Trayectoria', 'ángulo de Inclinación'],
                      default=float(ctx.doc.meta.get('ultima_extrusion', 10.0)))
    if isinstance(h, str):
        ctx.msg('Solo se admite la extrusión vertical por altura.')
        h = yield GetDist('Precise altura de extrusión', default=10.0)
    ctx.doc.set_meta('ultima_extrusion', h)
    n = 0
    keep = int(ctx.var('DELOBJ', 1)) == 0
    for e in ents:
        if e.kind == 'SOLID3D':
            ctx.update(e, None, altura_3d=h)
            n += 1
            continue
        g = poly_from_closed(e)
        if g is None:
            ctx.msg('Objeto %s abierto: se omite (las superficies no están disponibles).' % E.KIND_NAMES.get(e.kind, e.kind))
            continue
        _solid(ctx, g, h, capa=e.a['capa'], color=e.a['color'])
        if not keep:
            ctx.delete([e])
        n += 1
    ctx.msg('%d sólido(s) creados.' % n)
    _hint3d(ctx)


@command('PRESSPULL', ['PRESIONARTIRAR'], es='PRESIONARTIRAR', note='Ctrl+Mayús+E. Haga clic dentro de un área cerrada o sobre un sólido.')
def PRESSPULL(ctx):
    while True:
        p = yield GetPoint('Haga clic en un área delimitada o en un sólido', allow_none=True)
        if p is None:
            return
        from ..engine import selection as SEL
        hit = SEL.pick_at(ctx.doc, p, ctx.tol(), filt=lambda e: e.kind == 'SOLID3D')
        if hit is None:
            from qgis.core import QgsRectangle
            t = ctx.tol()
            for e in ctx.doc.entities(keys=('pol',), rect=QgsRectangle(p[0] - t, p[1] - t, p[0] + t, p[1] + t)):
                if e.kind == 'SOLID3D' and e.geom.contains(QgsGeometry.fromPointXY(QgsPointXY(*p))):
                    hit = e
                    break
        if hit is not None:
            h = yield GetDist('Precise altura de extrusión (actual %s)' % ctx.fmt(hit.a['altura_3d'] or 0),
                              default=hit.a['altura_3d'] or 0)
            ctx.update(hit, None, altura_3d=h)
            continue
        g = find_area(ctx.doc, p)
        if g is None:
            ctx.msg('No se encuentra un área cerrada.')
            continue
        h = yield GetDist('Precise altura de extrusión', default=float(ctx.doc.meta.get('ultima_extrusion', 10.0)))
        _solid(ctx, g, h)


def _bool(ctx, op):
    ents = yield from ctx.select('Designe sólidos, superficies y regiones' + (' de los que desea sustraer' if op == 'sub' else ''),
                                 keys=('pol', 'lin'))
    if not ents:
        return
    others = []
    if op == 'sub':
        others = yield from ctx.select('Designe sólidos, superficies y regiones que desea sustraer', keys=('pol', 'lin'), pickfirst=False)
        if not others:
            return
    geoms = [(e, poly_from_closed(e)) for e in ents]
    geoms = [(e, g) for e, g in geoms if g is not None]
    ensure(geoms, 'No hay objetos cerrados.')
    res = geoms[0][1]
    for _, g in geoms[1:]:
        res = res.combine(g) if op == 'union' else (res.intersection(g) if op == 'inter' else res.combine(g))
    used_others = []
    if op == 'sub':
        mine = {e.uid for e, _ in geoms}
        for e in others:
            g = poly_from_closed(e)
            if g is not None and e.uid not in mine:
                res = res.difference(g)
                used_others.append(e)
    first = geoms[0][0]
    if res.isEmpty() or res.area() <= 1e-12:
        # antes se borraban igual los objetos originales y se perdían
        ctx.msg('El resultado es vacío: no se cambia nada.')
        return
    solid = any(e.kind == 'SOLID3D' for e, _ in geoms)
    h = max([e.a.get('altura_3d') or 0 for e, _ in geoms] or [0])
    kind = 'SOLID3D' if solid else 'REGION'
    ctx.add(kind, res, capa=first.a['capa'], color=first.a['color'], altura_3d=h if solid else 0.0,
            elev=first.a.get('elev') or 0.0)
    # solo se borran los objetos que entraron en la operación (los abiertos se dejan)
    ctx.delete([e for e, _ in geoms] + used_others)


@command('UNION', ['UNI', 'UNIÓN'], es='UNIÓN', note='En planta; la altura del resultado es la mayor.')
def UNION(ctx):
    yield from _bool(ctx, 'union')


@command('SUBTRACT', ['SU', 'DIFERENCIA'], es='DIFERENCIA')
def SUBTRACT(ctx):
    yield from _bool(ctx, 'sub')


@command('INTERSECT', ['IN', 'INTERSEC'], es='INTERSEC')
def INTERSECT(ctx):
    yield from _bool(ctx, 'inter')


@command('INTERFERE', ['INF', 'INTERFERENCIA'], es='INTERFERENCIA', note='Detecta y opcionalmente crea los volúmenes de interferencia (en planta y altura).')
def INTERFERE(ctx):
    a = yield from ctx.select('Designe primer conjunto de objetos', keys=('pol',), filt=lambda e: e.kind == 'SOLID3D')
    b = yield from ctx.select('Designe segundo conjunto de objetos (Intro = comprobar el primero)', keys=('pol',),
                              filt=lambda e: e.kind == 'SOLID3D', pickfirst=False)
    pairs = []
    pool = b or a
    for i, e1 in enumerate(a):
        for e2 in pool:
            if e1.uid == e2.uid or (not b and pool.index(e2) <= i):
                continue
            z0 = max(e1.a['elev'] or 0, e2.a['elev'] or 0)
            z1 = min((e1.a['elev'] or 0) + (e1.a['altura_3d'] or 0), (e2.a['elev'] or 0) + (e2.a['altura_3d'] or 0))
            g = e1.geom.intersection(e2.geom)
            if z1 > z0 and not g.isEmpty() and g.area() > 1e-12:
                pairs.append((g, z0, z1))
    ctx.msg('Pares interferentes: %d' % len(pairs))
    if not pairs:
        return
    k = yield GetKeyword('¿Crear sólidos de interferencia?', options=['Sí', 'No'], default='No')
    if str(k).startswith('S'):
        ctx.doc.ensure_layer('Interferencias', '#ff0000')
        for g, z0, z1 in pairs:
            _solid(ctx, g, z1 - z0, z0, capa='Interferencias')


@command('SLICE', ['CORTE', 'SL'], status=PARTIAL, es='CORTE', note='Corta sólidos y regiones con una línea vertical (plano perpendicular a la planta).')
def SLICE(ctx):
    ents = yield from ctx.select('Designe objetos que desea cortar', keys=('pol',))
    if not ents:
        return
    p1 = yield GetPoint('Precise primer punto del plano de corte')
    p2 = yield GetPoint('Precise segundo punto del plano de corte', base=p1)
    k = yield GetPoint('Precise un punto en el lado deseado o', options=['Conservar ambos lados'], default='Conservar ambos lados')
    ensure(not G.same(p1, p2), 'Los dos puntos del plano de corte deben ser distintos.')
    big = 1e7
    u = G.norm(G.sub(p2, p1))
    n = G.perp(u)
    a, b = G.add(p1, G.mul(u, -big)), G.add(p1, G.mul(u, big))
    left = QgsGeometry.fromPolygonXY([[QgsPointXY(*x) for x in (a, b, G.add(b, G.mul(n, big)), G.add(a, G.mul(n, big)), a)]])
    right = QgsGeometry.fromPolygonXY([[QgsPointXY(*x) for x in (a, b, G.add(b, G.mul(n, -big)), G.add(a, G.mul(n, -big)), a)]])
    keep_side = None
    if isinstance(k, tuple):
        keep_side = 1 if G.dot(G.sub(k, p1), n) > 0 else -1
    skipped = 0
    for e in ents:
        if e.a.get('inst'):
            skipped += 1        # piezas de muros, casas o bloques: se cortan con RECORTEJUSTO
            continue
        attrs = {kk: v for kk, v in e.a.items() if kk not in ('uid', 'orden', 'entidad')}
        attrs['_key'] = 'pol'
        parts = []
        for side, half in ((1, left), (-1, right)):
            if keep_side not in (None, side):
                continue
            g = e.geom.intersection(half)
            if not g.isEmpty() and g.area() > 1e-12:
                parts.append((e.kind, g, dict(attrs)))
        ctx.delete([e])
        ctx.add_many(parts)
    if skipped:
        ctx.msg('%d objeto(s) de elementos urbanos o bloques omitidos: use RECORTEJUSTO.' % skipped)


@command('SOLIDEDIT', ['EDITSOLIDO', 'EDITSÓLIDO'], status=PARTIAL, es='EDITSÓLIDO', note='Cara > Extruir/Desfasar (cambia altura o contorno), Cuerpo > Separar.')
def SOLIDEDIT(ctx):
    k = yield GetKeyword('Indique una opción de edición de sólidos', options=['Cara', 'Arista', 'Cuerpo'], default='Cara')
    r = yield from ctx.entity('Designe sólido', keys=('pol',), filt=lambda e: e.kind == 'SOLID3D')
    if not r:
        return
    e = r[0]
    if str(k) == 'CARA':
        k2 = yield GetKeyword('Indique opción de edición de caras', options=['Extruir', 'Desfasar', 'Color'], default='Extruir')
        if str(k2) == 'EXTRUIR':
            h = yield GetDist('Precise altura de extrusión', default=e.a['altura_3d'])
            ctx.update(e, None, altura_3d=h)
        elif str(k2) == 'DESFASAR':
            d = yield GetDist('Precise distancia de desfase')
            g = e.geom.buffer(d, 8)
            ensure(not g.isEmpty() and g.area() > 1e-12, 'Con ese desfase el sólido desaparece.')
            ctx.update(e, g)
        else:
            from ..ui.colors import pick_color
            c = pick_color(ctx.dialog_parent(), e.a['color'])
            if c:
                ctx.update(e, None, color=c)
    elif str(k) == 'CUERPO':
        parts = e.geom.asGeometryCollection() if e.geom.isMultipart() else [e.geom]
        if len(parts) > 1:
            attrs = {kk: v for kk, v in e.a.items() if kk not in ('uid', 'orden', 'entidad')}
            attrs['_key'] = 'pol'
            ctx.delete([e])
            ctx.add_many([('SOLID3D', g, dict(attrs)) for g in parts])
            ctx.msg('Separado en %d sólidos.' % len(parts))
    else:
        ctx.msg('Las aristas se obtienen con XEDGES.')


@command('XEDGES', ['EXTRAERARISTAS'], es='EXTRAERARISTAS', note='Crea polilíneas con los contornos de sólidos, regiones y sombreados.')
def XEDGES(ctx):
    ents = yield from ctx.select(keys=('pol',))
    n = 0
    for e in ents:
        for poly in geom_to_rings(e.geom):
            for ring in poly:
                ctx.add_pline([(p[0], p[1], 0.0) for p in ring[:-1]], True, capa=e.a['capa'], color=e.a['color'])
                n += 1
    ctx.msg('%d aristas extraídas.' % n)


alias('FLATSHOT', 'XEDGES', PARTIAL, 'En planta, la vista plana coincide con los contornos de los sólidos.')


@command('RENDER', ['RR', 'MODIZAR', 'RENDERPRESETS', 'RENDERWINDOW'], status=QGIS, undo=False, es='MODIZAR',
         note='Abre la vista 3D de QGIS (luces, sombras y exportación de imagen o animación).')
def RENDER(ctx):
    ctx.engine.plugin.open_3d_view()


@command('MATERIALS', ['MATERIALES', 'MAT', 'MATBROWSEROPEN', 'MATERIALATTACH'], status=QGIS, undo=False, es='MATERIALES',
         note='El material 3D se define en Propiedades de la capa "Sombreados y regiones" > Vista 3D.')
def MATERIALS(ctx):
    ctx.msg('En QGIS: propiedades de la capa "Sombreados y regiones" > Vista 3D > material (Phong, Gooch, textura).')
    ctx.iface.showLayerProperties(ctx.doc.layers['pol'])


for _n, _t in (('REVOLVE', 'Revolución'), ('SWEEP', 'Barrido'), ('LOFT', 'Solevación'), ('THICKEN', 'Engrosar'),
               ('SECTIONPLANE', 'Plano de sección'), ('MESH', 'Malla'), ('MESHSMOOTH', 'Suavizar malla'),
               ('SURFBLEND', 'Fusión de superficies'), ('SURFNETWORK', 'Red de superficies'), ('PLANESURF', 'Superficie plana'),
               ('3DPRINT', 'Impresión 3D'), ('LIGHT', 'Luces'), ('SUNPROPERTIES', 'Sol'), ('CAMERA', 'Cámara'),
               ('ANIPATH', 'Animación'), ('3DFACE', 'Cara 3D'), ('EDGESURF', 'Superficie de aristas'),
               ('RULESURF', 'Superficie reglada'), ('TABSURF', 'Superficie tabulada'), ('REVSURF', 'Superficie de revolución'),
               ('FILLETEDGE', 'Empalme de aristas'), ('CHAMFEREDGE', 'Chaflán de aristas'), ('SHELL', 'Vaciado')):
    def _mk(n, t):
        @command(n, [], status=INFO, undo=False, needs_doc=False,
                 note='%s: modelado 3D completo no disponible. QPlaner-CAD trabaja con plantas extruidas; luces, '
                      'cámara, sol y animación están en la vista 3D de QGIS.' % t)
        def _f(ctx):
            ctx.msg('%s (%s): no disponible. Alternativas: EXTRUDE o PRESSPULL para volúmenes, y 3DORBIT para la vista 3D '
                    'de QGIS (luces, sombras, cámara, animación).' % (n, t))
        return _f
    _mk(_n, _t)
