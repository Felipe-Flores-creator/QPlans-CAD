"""Consultas: LIST, DIST, AREA, ID, MASSPROP, MEASUREGEOM, selección rápida, CAL..."""
import datetime
import math

from qgis.core import QgsGeometry, QgsPointXY

from . import command, alias, FULL, PARTIAL, INFO, QGIS, COMMANDS, STATUS_LABEL
from ._util import is_kw, poly_from_closed, find_area, ensure
from ..core import entities as E
from ..core import geom as G
from ..engine.requests import GetPoint, GetDist, GetNumber, GetKeyword, GetString, Kw


def describe(ctx, e):
    a = e.a
    lines = ['%-10s Capa: "%s"  Espacio: Modelo' % (E.KIND_NAMES.get(e.kind, e.kind), a['capa']),
             '           Color: %s  Tipo de línea: %s  Grosor: %s' % (a['color'], a['tipo_linea'],
                                                                     'PorCapa' if (a['grosor'] or -1) < 0 else a['grosor']),
             '           Identificador = %s' % e.uid]
    d = e.d
    f = ctx.fmt
    k = e.kind
    if k == 'LINE':
        s = E.entity_segs(e)[0]
        p, q = s[1], s[2]
        lines += ['           desde el punto, X=%s  Y=%s' % (f(p[0]), f(p[1])),
                  '           hasta el punto, X=%s  Y=%s' % (f(q[0]), f(q[1])),
                  '           Longitud = %s,  Ángulo en plano XY = %s' % (f(G.dist(p, q)), ctx.fmt_ang(G.angle_of(p, q))),
                  '           Incremento X = %s, Incremento Y = %s' % (f(q[0] - p[0]), f(q[1] - p[1]))]
    elif k == 'CIRCLE':
        r = d['r']
        lines += ['           punto central, X=%s  Y=%s' % (f(d['c'][0]), f(d['c'][1])),
                  '           radio %s' % f(r), '           circunferencia %s' % f(2 * math.pi * r),
                  '           área %s' % f(math.pi * r * r)]
    elif k == 'ARC':
        lines += ['           punto central, X=%s  Y=%s' % (f(d['c'][0]), f(d['c'][1])),
                  '           radio %s' % f(d['r']),
                  '           ángulo inicial %s' % ctx.fmt_ang(d['a0'] if d['sw'] > 0 else d['a0'] + d['sw']),
                  '           ángulo final %s' % ctx.fmt_ang(d['a0'] + d['sw'] if d['sw'] > 0 else d['a0']),
                  '           longitud %s' % f(abs(d['sw']) * d['r'])]
    elif k in E.TEXT_KINDS:
        p = E.point_of(e.geom)
        lines += ['           texto "%s"' % (a['texto'] or '').replace('\n', '\\P'),
                  '           punto de inserción X=%s Y=%s' % (f(p[0]), f(p[1])),
                  '           altura %s  rotación %s  justificación %s  estilo %s' % (f(a['altura'] or 0), f(a['rotacion'] or 0),
                                                                              a['justif'], a['estilo'])]
    elif e.key == 'pto':
        p = E.point_of(e.geom)
        lines.append('           en el punto, X=%s  Y=%s' % (f(p[0]), f(p[1])))
    else:
        g = poly_from_closed(e) if e.key == 'lin' else e.geom
        if g is not None and not g.isEmpty():
            lines.append('           área %s' % f(g.area()))
        lines.append('           %s %s' % ('perímetro' if e.key == 'pol' or d.get('closed') else 'longitud', f(e.geom.length())))
        if k == 'PLINE':
            lines.append('           %s' % ('Cerrada' if d.get('closed') else 'Abierta'))
            for i, v in enumerate(d.get('v', [])):
                lines.append('           vértice %d: X=%s Y=%s%s' % (i + 1, f(v[0]), f(v[1]),
                                                                    '  curvatura %s' % f(v[2]) if abs(v[2]) > 1e-12 else ''))
        if k in ('HATCH', 'GRADIENT'):
            lines.append('           patrón %s  escala %s  ángulo %s' % (a['patron'], f(a['escala_pat'] or 1), f(a['angulo_pat'] or 0)))
    if a.get('bloque'):
        lines.append('           parte de la referencia a bloque "%s"' % a['bloque'])
    if a.get('altura_3d'):
        lines.append('           altura de extrusión %s' % f(a['altura_3d']))
    if a.get('url'):
        lines.append('           hipervínculo %s' % a['url'])
    return lines


@command('LIST', ['LI', 'LS', 'LISTA'], undo=False, es='LIST')
def LIST(ctx):
    ents = yield from ctx.select()
    for e in ents:
        for ln in describe(ctx, e):
            ctx.msg(ln)
    ctx.engine.plugin.show_history()


@command('DBLIST', ['LISTBD'], undo=False, es='LISTBD')
def DBLIST(ctx):
    for e in ctx.doc.entities(visible_only=False):
        for ln in describe(ctx, e):
            ctx.msg(ln)
    ctx.engine.plugin.show_history()


@command('ID', ['IDENTIFICAR'], undo=False, es='ID')
def ID(ctx):
    p = yield GetPoint('Precise punto')
    if p is not None:
        q = ctx.ucs.to_ucs(p)
        ctx.msg('X = %s     Y = %s     Z = %s' % (ctx.fmt(q[0]), ctx.fmt(q[1]), ctx.fmt(float(ctx.var('ELEVATION', 0)))))
        ctx.engine.last_point = p


@command('DIST', ['DI', 'DISTANCIA'], undo=False, es='DIST')
def DIST(ctx):
    p1 = yield GetPoint('Precise primer punto')
    if p1 is None:
        return
    pts = [p1]
    while True:
        p = yield GetPoint('Precise segundo punto' if len(pts) == 1 else 'Precise punto siguiente',
                           base=pts[-1], options=['Múltiples puntos'] if len(pts) == 1 else [],
                           allow_none=len(pts) > 1)
        if is_kw(p, 'MÚLTIPLES PUNTOS'):
            ctx.msg('Precise más puntos; Intro para terminar.')
            pts.append(None)
            continue
        if p is None:
            break
        if pts[-1] is None:
            pts.pop()
            multi = True
        else:
            multi = len(pts) > 1
        pts.append(p)
        if not multi and len(pts) == 2:
            break
        ctx.msg('Distancia acumulada = %s' % ctx.fmt_len(sum(G.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))))
    pts = [q for q in pts if q is not None]
    if len(pts) == 2:
        a, b = pts
        ctx.msg('Distancia = %s,  Ángulo en plano XY = %s,  Ángulo desde plano XY = 0' % (ctx.fmt_len(G.dist(a, b)),
                                                                                         ctx.fmt_ang(G.angle_of(a, b))))
        ctx.msg('Incremento X = %s,  Incremento Y = %s,   Incremento Z = 0' % (ctx.fmt_len(b[0] - a[0]), ctx.fmt_len(b[1] - a[1])))
    elif len(pts) > 2:
        ctx.msg('Distancia = %s' % ctx.fmt_len(sum(G.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))))


def _closed_measure(e):
    """(área, perímetro) de un objeto cerrado, o None si no lo es."""
    g = poly_from_closed(e) if e.key == 'lin' else (e.geom if e.key == 'pol' else None)
    if g is None or g.isEmpty():
        return None
    return g.area(), (g.length() if e.key == 'pol' else e.geom.length())


def _area_loop(ctx, report):
    total = 0.0
    mode = None
    while True:
        p = yield GetPoint('Precise primer punto de esquina' if mode is None else
                           ('(modo AÑADIR) Precise primer punto de esquina' if mode == 'add' else '(modo RESTAR) Precise primer punto de esquina'),
                           options=['Objeto', 'Añadir área', 'Restar área', 'Salir'], default='Objeto' if mode is None else None,
                           allow_none=True)
        if p is None or is_kw(p, 'SALIR'):
            break
        if is_kw(p, 'AÑADIR ÁREA'):
            mode = 'add'
            continue
        if is_kw(p, 'RESTAR ÁREA'):
            mode = 'sub'
            continue
        if is_kw(p, 'OBJETO'):
            if mode is None:
                r = yield from ctx.entity('Designe objetos', allow_none=True)
                if not r:
                    break
                m = _closed_measure(r[0])
                if m is None:
                    ctx.msg('El objeto no es cerrado: se informa su longitud %s.' % ctx.fmt_len(r[0].geom.length()))
                    continue
                ctx.msg('Área = %s, Perímetro = %s' % (ctx.fmt_area(m[0]), ctx.fmt_len(m[1])))
                total = m[0]
                break
            # modo Añadir / Restar: se designan objetos uno tras otro, como en AutoCAD, hasta Intro
            while True:
                r = yield from ctx.entity('(modo %s) Designe objetos (Intro = terminar)' %
                                          ('AÑADIR' if mode == 'add' else 'RESTAR'), allow_none=True)
                if not r:
                    break
                m = _closed_measure(r[0])
                if m is None:
                    ctx.msg('El objeto no es cerrado: no se suma (longitud %s).' % ctx.fmt_len(r[0].geom.length()))
                    continue
                total += m[0] if mode == 'add' else -m[0]
                ctx.msg('Área = %s, Perímetro = %s' % (ctx.fmt_area(m[0]), ctx.fmt_len(m[1])))
                ctx.msg('Área total = %s' % ctx.fmt_area(total))
            continue
        pts = [p]
        while True:
            q = yield GetPoint('Precise punto siguiente', base=pts[-1], allow_none=True,
                               preview=lambda c, pts=pts: [pts + [c, pts[0]]])
            if q is None:
                break
            pts.append(q)
        if len(pts) < 3:
            continue
        a = abs(G.polygon_area(pts))
        per = sum(G.dist(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))
        ctx.msg('Área = %s, Perímetro = %s' % (ctx.fmt_area(a), ctx.fmt_len(per)))
        if mode is None:
            total = a
            break
        total += a if mode == 'add' else -a
        ctx.msg('Área total = %s' % ctx.fmt_area(total))
    report(total)


@command('AREA', ['AA'], undo=False, es='AREA')
def AREA(ctx):
    yield from _area_loop(ctx, lambda t: ctx.set_var('AREA', t))


@command('MASSPROP', ['PROPFIS'], undo=False, es='PROPFIS', note='Propiedades de superficie (área, perímetro, centroide, momentos) de regiones y contornos cerrados.')
def MASSPROP(ctx):
    ents = yield from ctx.select()
    for e in ents:
        g = poly_from_closed(e) if e.key == 'lin' else (e.geom if e.key == 'pol' else None)
        if g is None or g.isEmpty():
            continue
        c = g.centroid().asPoint()
        bb = g.boundingBox()
        ix = iy = 0.0
        for poly in (g.asMultiPolygon() if g.isMultipart() else [g.asPolygon()]):
            for ri, ring in enumerate(poly):
                rx = ry = 0.0
                for i in range(len(ring) - 1):
                    x0, y0 = ring[i].x() - c.x(), ring[i].y() - c.y()
                    x1, y1 = ring[i + 1].x() - c.x(), ring[i + 1].y() - c.y()
                    cr = x0 * y1 - x1 * y0
                    rx += cr * (y0 * y0 + y0 * y1 + y1 * y1) / 12.0
                    ry += cr * (x0 * x0 + x0 * x1 + x1 * x1) / 12.0
                s = -1 if ri else 1  # los huecos restan
                ix += s * abs(rx)
                iy += s * abs(ry)
        f = ctx.fmt
        ctx.msg('----------------   REGIONES   ----------------')
        ctx.msg('Área:                   %s' % f(g.area()))
        ctx.msg('Perímetro:              %s' % f(g.length()))
        ctx.msg('Cuadro delimitador:  X: %s -- %s' % (f(bb.xMinimum()), f(bb.xMaximum())))
        ctx.msg('                     Y: %s -- %s' % (f(bb.yMinimum()), f(bb.yMaximum())))
        ctx.msg('Centroide:           X: %s   Y: %s' % (f(c.x()), f(c.y())))
        ctx.msg('Momentos de inercia (centroidales): Ix: %s  Iy: %s' % (f(abs(ix)), f(abs(iy))))
        if e.a.get('altura_3d'):
            ctx.msg('Volumen (extrusión):    %s' % f(g.area() * e.a['altura_3d']))
    ctx.engine.plugin.show_history()


@command('MEASUREGEOM', ['MEA', 'MEDIRGEOM'], undo=False, es='MEDIRGEOM', note='Distancia, Radio, Ángulo, Área, Volumen y Rápido.')
def MEASUREGEOM(ctx):
    k = yield GetKeyword('Indique una opción', options=['Rápido', 'Distancia', 'Radio', 'Ángulo', 'Área', 'Volumen'],
                         default='Distancia')
    k = str(k)
    if k == 'DISTANCIA':
        yield from DIST(ctx)
    elif k == 'RADIO':
        r = yield from ctx.entity('Designe arco o círculo', filt=lambda e: e.kind in ('ARC', 'CIRCLE'))
        if r:
            ctx.msg('Radio = %s\nDiámetro = %s' % (ctx.fmt_len(r[0].d['r']), ctx.fmt_len(2 * r[0].d['r'])))
    elif k == 'ÁNGULO':
        r1 = yield from ctx.entity('Designe arco, círculo o línea', keys=('lin',))
        if not r1:
            return
        if r1[0].kind == 'ARC':
            ctx.msg('Ángulo = %s°' % G.fmt(math.degrees(abs(r1[0].d['sw'])), 4))
            return
        r2 = yield from ctx.entity('Designe segunda línea', keys=('lin',))
        if r2:
            s1 = min(E.entity_segs(r1[0]), key=lambda s: G.seg_nearest(s, r1[1])[1])
            s2 = min(E.entity_segs(r2[0]), key=lambda s: G.seg_nearest(s, r2[1])[1])
            a = abs(G.norm_ang(G.angle_of(s1[1], s1[2]) - G.angle_of(s2[1], s2[2])))
            a = min(a, 2 * math.pi - a)
            ctx.msg('Ángulo = %s°' % G.fmt(math.degrees(a), 4))
    elif k == 'ÁREA':
        yield from AREA(ctx)
    elif k == 'VOLUMEN':
        r = yield from ctx.entity('Designe objeto con altura de extrusión', keys=('pol', 'lin'))
        if r:
            e = r[0]
            g = poly_from_closed(e) if e.key == 'lin' else e.geom
            if g is None or g.isEmpty():
                ctx.msg('El objeto no es cerrado: no tiene volumen.')
                return
            h = e.a.get('altura_3d') or 0
            if not h:
                h = yield GetDist('Precise altura', default=1.0)
            ctx.msg('Volumen = %s' % ctx.fmt(g.area() * h))
    else:
        ctx.msg('Rápido: mueva el cursor dentro de un área cerrada y haga clic para ver su área y perímetro. Intro para salir.')
        while True:
            p = yield GetPoint('Haga clic en un área', allow_none=True)
            if p is None:
                return
            g = find_area(ctx.doc, p)
            if g is None:
                ctx.msg('No se encuentra un área cerrada en ese punto.')
            else:
                ctx.engine.plugin.flash_geometry(g)
                ctx.msg('Área = %s, Perímetro = %s' % (ctx.fmt_area(g.area()), ctx.fmt_len(g.length())))


# ------------------------------------------------------------------ cuadro de superficies
def _room_name(texts, g, used):
    """Primer texto (no campo) cuyo punto de inserción cae dentro del recinto: es su nombre."""
    for t in texts:
        if t.uid in used:
            continue
        p = E.point_of(t.geom)
        if g.contains(QgsGeometry.fromPointXY(QgsPointXY(*p))):
            used.add(t.uid)
            return (t.a.get('texto') or '').split('\n')[0].strip(), t
    return None, None


@command('AREATABLE', ['CUADROSUPERFICIES', 'CUADROAREAS', 'CUADROÁREAS', 'TABLASUPERFICIES', 'SUPERFICIES', 'CSUP'],
         es='CUADROSUPERFICIES',
         note='Mide de una vez varios recintos (objetos cerrados, o clic dentro de zonas cerradas por líneas), '
              'pone en cada uno una etiqueta de superficie que se actualiza sola y arma la tabla con el total.')
def AREATABLE(ctx):
    from ..core import units as U
    from .annotate import build_table, field_text
    k = yield GetKeyword('Cómo designar los recintos', options=['Objetos', 'Interior'], default='Objetos')
    rooms = []                                              # entidades cerradas
    if str(k).startswith('I'):
        ctx.msg('Haga clic dentro de cada recinto; se crea su contorno (polilínea cerrada). Intro para terminar.')
        while True:
            p = yield GetPoint('Clic dentro de un recinto (Intro = terminar)', allow_none=True)
            if p is None:
                break
            g = find_area(ctx.doc, p)
            if g is None:
                ctx.msg('No se encuentra un área cerrada en ese punto.')
                continue
            ring = E.geom_lines(g)[0]
            rooms.append(ctx.add_pline([(q[0], q[1], 0.0) for q in ring[:-1]], True))
            ctx.engine.plugin.flash_geometry(g)
            ctx.msg('Recinto %d: %s' % (len(rooms), ctx.fmt_area(g.area())))
    else:
        ents = yield from ctx.select('Designe los recintos (polilíneas cerradas, círculos, regiones...)')
        closed = [e for e in ents if _closed_measure(e) is not None]
        plain = [e for e in closed if e.kind not in ('HATCH', 'GRADIENT')]
        rooms = plain or closed                             # los sombreados solo si no hay contornos
    ensure(rooms, 'No se designó ningún recinto cerrado.')
    geo = {e.uid: (poly_from_closed(e) if e.key == 'lin' else e.geom) for e in rooms}
    rooms.sort(key=lambda e: (-round(geo[e.uid].centroid().asPoint().y(), 3), geo[e.uid].centroid().asPoint().x()))
    texts = [t for t in ctx.doc.entities(keys=('pto',)) if t.kind in ('TEXT', 'MTEXT')]
    lab = yield GetKeyword('¿Poner en cada recinto una etiqueta con su superficie?', options=['Sí', 'No'], default='Sí')
    label = str(lab).upper().startswith('S')
    h = float(ctx.var('TEXTSIZE', 2.5))
    rows, used = [], set()
    # se asigna cada nombre al recinto más pequeño que lo contiene (recintos anidados)
    for e in sorted(rooms, key=lambda e: geo[e.uid].area()):
        name, t = _room_name(texts, geo[e.uid], used)
        rows.append((e, name, t))
    order = {e.uid: i for i, e in enumerate(rooms)}
    rows.sort(key=lambda r: order[r[0].uid])
    # tamaño de letra: el de los nombres de los recintos, si los hay (la tabla queda a escala del plano)
    hs = sorted(float(t.a.get('altura') or 0) for _, _, t in rows if t is not None and t.a.get('altura'))
    if hs:
        h = hs[len(hs) // 2]
    total_a = total_p = 0.0
    for i, (e, name, t) in enumerate(rows):
        a, per = _closed_measure(e)
        total_a += a
        total_p += per
        ctx.msg('%-24s %s   perímetro %s' % (name or 'Recinto %d' % (i + 1), ctx.fmt_area(a), ctx.fmt_len(per)))
        if label:
            if t is not None:
                tp = E.point_of(t.geom)
                th = float(t.a.get('altura') or h)
                p = (tp[0], tp[1] - th * 1.6)
            else:
                th = h
                c = geo[e.uid].pointOnSurface().asPoint()
                p = (c.x(), c.y())
            d = {'campo': 'Area', 'uid': e.uid, 'pre': '' if name else 'Recinto %d: ' % (i + 1), 'unidad': True}
            ctx.add_text(p, field_text(ctx.doc, d), height=th * 0.8, just='MC', kind='FIELD', datos=d)
    ctx.msg('TOTAL: %d recintos, %s   perímetro %s' % (len(rows), ctx.fmt_area(total_a), ctx.fmt_len(total_p)))
    ins = yield GetPoint('Precise punto de inserción de la tabla (Intro = sin tabla)', allow_none=True)
    if ins is None or isinstance(ins, Kw):
        return
    f = U.factor(ctx.doc)
    prec = int(ctx.var('LUPREC', 2))
    ab = U.abbr(ctx.doc)
    cells = [['Cuadro de superficies', '', '', ''],
             ['N°', 'Recinto', 'Superficie (%s²)' % ab, 'Perímetro (%s)' % ab]]
    for i, (e, name, t) in enumerate(rows):
        a, per = _closed_measure(e)
        cells.append([str(i + 1), name or 'Recinto %d' % (i + 1), G.fmt(a / (f * f), prec), G.fmt(per / f, prec)])
    last = len(cells)
    cells.append(['', 'TOTAL', '=SUM(C3:C%d)' % last, '=SUM(D3:D%d)' % last])
    from ._util import new_id
    build_table(ctx, new_id(), {'ins': list(ins), 'cw': h * 9, 'rh': h * 2.2, 'h': h, 'cells': cells, 'title': True})
    ctx.msg('Tabla creada. Las etiquetas se actualizan solas; si cambia un recinto, vuelva a crear la tabla '
            '(o edítela con TABLEDIT: el total es una fórmula).')


# ------------------------------------------------------------------ selección
@command('SELECTALL', ['AI_SELALL', 'SELTODO'], undo=False, es='SELTODO', note='Ctrl+A')
def SELECTALL(ctx):
    locked = ctx.doc.locked_layers()
    ctx.engine.set_selection([e for e in ctx.doc.entities() if e.a['capa'] not in locked])
    ctx.msg('%d objetos designados.' % len(ctx.engine.selection))


@command('SELECT', ['DESIGNA'], undo=False, es='DESIGNA')
def SELECT(ctx):
    ents = yield from ctx.select(pickfirst=False)
    ctx.engine.prev_selection = list(ents)
    ctx.engine.set_selection(ents)


@command('SELECTSHAPE', ['FORMASELECCION'], undo=False, es='FORMASELECCIÓN',
         note='Forma del área para seleccionar con el ratón: Rectángulo, Lazo (a mano alzada), Polígono o Círculo. '
              'Hacia la derecha = solo lo de dentro; hacia la izquierda = todo lo que toca.')
def SELECTSHAPE(ctx):
    from ..engine import selection as SEL
    st = ctx.engine.settings
    k = yield GetKeyword('Forma del área de selección', options=[n for _c, n, _h in SEL.SHAPES],
                         default=SEL.SHAPE_NAMES.get(st.get('SELSHAPE'), 'Rectángulo'))
    for code, name, _how in SEL.SHAPES:
        if is_kw(k, name.upper()):
            st.set('SELSHAPE', code)
            ctx.msg(SEL.shape_message(code))


@command('SELECTSIMILAR', ['SELSIMILAR'], undo=False, es='SELSIMILAR', note='Mismo tipo, capa y (para bloques) mismo nombre.')
def SELECTSIMILAR(ctx):
    ents = yield from ctx.select()
    keys = {(e.kind, e.a['capa'], e.a.get('bloque') or '', e.a.get('estilo') or '') for e in ents}
    sel = [e for e in ctx.doc.entities() if (e.kind, e.a['capa'], e.a.get('bloque') or '', e.a.get('estilo') or '') in keys]
    ctx.engine.set_selection(sel)
    ctx.msg('%d objetos similares designados.' % len(sel))


@command('QSELECT', ['SELECRAPIDA'], undo=False, es='SELECRÁPIDA', note='Por tipo de objeto, propiedad, operador y valor.')
def QSELECT(ctx):
    from ..ui.dialogs import QSelectDialog
    dlg = QSelectDialog(ctx.dialog_parent(), ctx)
    if dlg.run():
        ctx.engine.set_selection(dlg.result)
        ctx.msg('%d elementos designados.' % len(dlg.result))


@command('FILTER', ['FI', 'FILTRO'], undo=False, es='FILTRO', note='Filtro con expresión de QGIS sobre los campos (entidad, capa, color, texto...).')
def FILTER(ctx):
    expr = yield GetString('Expresión de filtro (p. ej. "entidad" = \'CIRCLE\' AND "capa" = \'Muros\')', spaces=True,
                           default=ctx.doc.meta.get('ultimo_filtro', ''))
    if not expr:
        return
    ctx.doc.set_meta('ultimo_filtro', expr, undo=False)
    ents = list(ctx.doc.entities(expr=expr))
    ctx.engine.set_selection(ents)
    ctx.msg('%d objetos cumplen el filtro.' % len(ents))


# ------------------------------------------------------------------ calculadora
@command('CAL', ['CALCULAR'], undo=False, needs_doc=False, es='CAL',
         note='Expresiones con + - * / ^, sqrt, sin (grados con d2r), pi... También dentro de otro comando: escriba \'CAL.')
def CAL(ctx):
    from ..engine.inputparse import safe_eval
    while True:
        t = yield GetString('>> Expresión', spaces=True, default='')
        if not t:
            return
        try:
            v = safe_eval(t.replace('^', '**'), ctx.engine._param_names())
            ctx.msg('= %s' % G.fmt(v, 8))
            ctx.engine.last_cal = v
        except Exception as ex:
            ctx.msg('Expresión no válida: %s' % ex)


@command('QUICKCALC', ['QC', 'CALCRAPIDA'], undo=False, needs_doc=False, es='CALCRÁPIDA')
def QUICKCALC(ctx):
    ctx.engine.plugin.show_quickcalc()


# ------------------------------------------------------------------ información del dibujo
@command('TIME', ['HORA', 'TIEMPO'], undo=False, es='TIME')
def TIME(ctx):
    props = ctx.doc.meta.get('props') or {}
    now = datetime.datetime.now()
    ctx.msg('Hora actual:            %s' % now.strftime('%d/%m/%Y %H:%M:%S'))
    ctx.msg('Creado:                 %s' % props.get('creado', '?'))
    ctx.msg('Última actualización:   %s' % props.get('guardado', '?'))
    hist = ctx.doc.meta.get('historial') or []
    ctx.msg('Comandos registrados:   %d' % len(hist))


@command('STATUS', ['ESTADO'], undo=False, es='ESTADO')
def STATUS(ctx):
    d = ctx.doc
    ext = d.extent()
    ctx.msg('%d objetos en %s' % (d.count(), d.path))
    ctx.msg('Límites:            X: %s  Y: %s  -  X: %s  Y: %s' % tuple(ctx.fmt(v) for v in (ctx.var('LIMMIN')[0], ctx.var('LIMMIN')[1],
                                                                                          ctx.var('LIMMAX')[0], ctx.var('LIMMAX')[1])))
    if ext:
        ctx.msg('Extensión:          X: %s  Y: %s  -  X: %s  Y: %s' % (ctx.fmt(ext.xMinimum()), ctx.fmt(ext.yMinimum()),
                                                                       ctx.fmt(ext.xMaximum()), ctx.fmt(ext.yMaximum())))
    ctx.msg('SRC (sistema de referencia): %s' % d.crs.authid())
    ctx.msg('Capa actual: %s   Color: %s   Tipo de línea: %s   Grosor: %s' % (d.current_layer, ctx.var('CECOLOR'), ctx.var('CELTYPE'),
                                                                            ctx.var('CELWEIGHT')))
    ctx.msg('Rejilla %s  Forzcursor %s  Orto %s  Polar %s  Refent %s' % tuple(
        'act' if ctx.settings.get(k, False) else 'des' for k in ('GRIDMODE', 'SNAPMODE', 'ORTHOMODE', 'POLARMODE', 'OSMODE_ON')))
    ctx.engine.plugin.show_history()


@command('SETVAR', ['MODIVAR', 'SET'], undo=False, needs_doc=False, es='MODIVAR',
         note='Variables de sistema del dibujo y del programa. ? lista todas. También escribiendo el nombre directamente.')
def SETVAR(ctx):
    name = ctx.args.strip().upper() if ctx.args else ''
    if not name:
        name = (yield GetString('Indique nombre de variable o [?]')) or ''
        name = name.upper()
    if not name:
        return
    if name == '?':
        pattern = (yield GetString('Indique variables que desea listar', default='*')) or '*'
        import fnmatch
        allv = dict(ctx.settings.all_vars())
        if ctx.doc:
            allv.update(ctx.doc.meta.get('vars', {}))
        for k in sorted(allv):
            if fnmatch.fnmatch(k, pattern.upper()):
                ctx.msg('%-16s %s' % (k, allv[k]))
        ctx.engine.plugin.show_history()
        return
    in_doc = ctx.doc is not None and name in (ctx.doc.meta.get('vars') or {})
    if in_doc:
        cur = ctx.doc.var(name)
    elif name in ctx.settings.var_names():
        cur = ctx.settings.get(name)
    else:
        ctx.msg('Nombre de variable desconocido "%s". Escriba SETVAR ? para ver la lista.' % name)
        return
    v = yield GetString('Indique nuevo valor para %s' % name, default=str(cur) if not isinstance(cur, list) else
                        ','.join(str(x) for x in cur))
    if v is None or v == str(cur):
        return
    nv = _coerce(cur, v)
    if nv is None:
        ctx.msg('Valor no válido.')
        return
    if in_doc:
        ctx.doc.set_var(name, nv)
        ctx.doc.dirty_style = True
        ctx.doc.refresh()
    else:
        ctx.settings.set(name, nv)
        ctx.engine.plugin.apply_settings()


def _coerce(cur, txt):
    try:
        if isinstance(cur, bool):
            return txt.strip().lower() in ('1', 'si', 'sí', 'true', 'act', 'on')
        if isinstance(cur, int):
            return int(float(txt))
        if isinstance(cur, float):
            from ..engine.inputparse import parse_number
            return parse_number(txt)
        if isinstance(cur, list):
            return [float(x) for x in txt.split(',')]
    except ValueError:
        return None
    return txt


@command('COMPARE', ['COMPARAR', 'DWGCOMPARE'], undo=False, es='COMPARAR',
         note='Compara el dibujo actual con otro archivo .gpkg y resalta objetos añadidos, borrados y modificados.')
def COMPARE(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getOpenFileName(ctx.dialog_parent(), 'Comparar con', ctx.engine.plugin.default_folder(),
                                          'Dibujo QPlans-CAD (*.gpkg)')
    if not path:
        return
    from ..core.document import CadDocument

    def sig(e):
        return (e.kind, e.geom.asWkt(6), e.a.get('texto'), e.a['capa'])
    mine = {sig(e): e for e in ctx.doc.entities(visible_only=False)}
    with CadDocument.reading(path) as other:
        theirs = {sig(e): e for e in other.entities(visible_only=False)}
    added = [e for k, e in mine.items() if k not in theirs]
    removed = [e for k, e in theirs.items() if k not in mine]
    ctx.msg('Comparación con %s:' % path)
    ctx.msg('  Solo en el dibujo actual (verde): %d' % len(added))
    ctx.msg('  Solo en el otro dibujo (rojo):    %d' % len(removed))
    ctx.engine.plugin.show_compare(added, removed)


@command('ACTIVITYINSIGHTS', ['ACTIVIDAD'], undo=False, es='ACTIVIDAD', note='Muestra el historial de comandos guardado en el dibujo.')
def ACTIVITYINSIGHTS(ctx):
    ctx.doc.flush_activity()
    hist = ctx.doc.meta.get('historial') or []
    for h in hist[-100:]:
        if isinstance(h, dict):
            ctx.msg('%s  %-12s %s' % (h.get('t', ''), h.get('u', ''), h.get('c', '')))
    ctx.engine.plugin.show_history()


@command('COMMANDLIST', ['COMANDOS', 'LISTACOMANDOS'], undo=False, needs_doc=False, es='COMANDOS',
         note='Lista los comandos de QPlans-CAD con su grado de equivalencia con AutoCAD.')
def COMMANDLIST(ctx):
    for st in (FULL, PARTIAL, QGIS, INFO):
        names = sorted(n for n, c in COMMANDS.items() if c.status == st)
        ctx.msg('%s (%d): %s' % (STATUS_LABEL[st], len(names), ', '.join(names)))
    ctx.engine.plugin.show_history()
