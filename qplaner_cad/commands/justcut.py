"""RECORTE JUSTO: se traza una línea de corte y cada objeto que atraviesa queda partido en dos objetos
independientes, cada uno con su medida exacta y sus propiedades.

- Casa o edificio: quedan dos casas (o dos edificios) paramétricas, cada una con su fachada y su fondo, y su
  propio techo. Si el corte es oblicuo, las dos partes quedan como polilíneas cerradas.
- Muro, vereda, solera, calle, puente: el eje se parte y quedan dos elementos con las mismas medidas.
- Polilínea cerrada, círculo, rectángulo, polígono: quedan dos figuras cerradas (el corte las cierra).
- Sombreado, sólido, región: quedan dos rellenos.
- Línea, arco, polilínea abierta: quedan dos trozos (como PARTEENPUNTO, en el cruce con el corte).
"""
import math

from qgis.core import Qgis, QgsGeometry, QgsPointXY

from . import command
from . import urban
from ._util import replace_with_segs
from ..core import entities as E
from ..core import geom as G
from ..engine import selection as SEL
from ..engine.requests import GetPoint

# un corte casi paralelo a un lado de la casa (hasta 2°) se toma como paralelo: el resultado son dos casas
PARALLEL_TOL = math.radians(2.0)


@command('JUSTCUT', ['RECORTEJUSTO', 'CORTEJUSTO', 'RJ'], es='RECORTEJUSTO',
         note='Trace una línea de corte: cada objeto que atraviesa queda partido en dos objetos independientes con '
              'su medida exacta (una casa cortada por la mitad queda como dos casas).')
def JUSTCUT(ctx):
    done = 0
    while True:
        a = yield GetPoint('Precise primer punto de la línea de corte%s' % (' (Intro para terminar)' if done else ''),
                           allow_none=True)
        if not isinstance(a, tuple):
            break
        b = yield GetPoint('Precise segundo punto de la línea de corte', base=a, allow_none=True)
        if not isinstance(b, tuple):
            break
        if G.dist(a, b) < 1e-9:
            ctx.msg('La línea de corte no tiene largo.')
            continue
        n, skipped = cut_along(ctx, a, b)
        done += n
        if n:
            ctx.msg('%d objeto(s) cortado(s) en dos.' % n)
        else:
            ctx.msg('La línea de corte no atraviesa ningún objeto de lado a lado.')
        for why in skipped:
            ctx.msg(why)
        ctx.doc.refresh()


def cut_along(ctx, a, b):
    """Corta todo lo que atraviesa el segmento a-b. Devuelve (objetos cortados, avisos)."""
    doc = ctx.doc
    u = G.norm(G.sub(b, a))
    # se alarga apenas (en unidades del dibujo, no según el zoom): un corte que empieza justo sobre el borde
    # (referencia a Medio o Final) debe cruzarlo, pero nada que quede más allá del final de la línea se corta
    ext = max(G.dist(a, b) * 1e-6, 1e-7)
    a2, b2 = G.sub(a, G.mul(u, ext)), G.add(b, G.mul(u, ext))
    cut = ('L', a2, b2)
    locked = doc.locked_layers()
    urb = doc.meta.get('urbanos') or {}
    seen_inst = set()
    n, skipped = 0, []
    for ent in SEL.fence_select(doc, [a2, b2]):
        if ent.a['capa'] in locked or ent.key == 'pto':
            continue
        inst = ent.a.get('inst')
        if inst:
            if inst in seen_inst:
                continue
            seen_inst.add(inst)
            if ent.a.get('bloque') or inst not in urb:
                continue        # bloques, símbolos, cotas y tablas no se parten
            if _cut_urban(ctx, ent, inst, urb[inst], cut, skipped):
                n += 1
            continue
        if ent.key == 'pol':
            ok = _cut_fill(ctx, ent, cut)
        else:
            ok = _cut_curve(ctx, ent, cut)
        n += 1 if ok else 0
    return n, skipped


# ------------------------------------------------------------------ objetos sueltos
def _crossings(segs, cut, closed=False):
    """Distancias a lo largo de la cadena donde la cruza el corte (sin repetir). En una cadena cerrada el
    inicio y el final son el mismo punto: un toque en ese vértice se contaba como dos cruces (t=0 y t=total)
    y la figura se "cortaba" en una copia más una línea de largo cero."""
    total = sum(G.seg_length(s) for s in segs)
    ts, acc = [], 0.0
    for s in segs:
        for q in G.seg_intersections(s, cut):
            t = acc + min(max(G.seg_param(s, q), 0.0), G.seg_length(s))
            if closed and t >= total - 1e-7:
                t = 0.0
            if all(abs(t - x) > 1e-7 for x in ts):
                ts.append(t)
        acc += G.seg_length(s)
    return sorted(ts)


def _is_closed(ent):
    if ent.kind == 'CIRCLE':
        return True
    if ent.kind == 'ELLIPSE':
        return abs(ent.d.get('a1', G.TAU) - ent.d.get('a0', 0.0)) >= G.TAU - 1e-9
    return bool(ent.d.get('closed'))


def _cut_curve(ctx, ent, cut):
    segs = E.entity_segs(ent)
    if not segs:
        return False
    total = G.segs_length(segs)
    ts = _crossings(segs, cut, _is_closed(ent))
    if not _is_closed(ent):
        ts = [t for t in ts if 1e-7 < t < total - 1e-7]
        if not ts:
            return False
        bounds = [0.0] + ts + [total]
        pieces = [G.segs_sub(segs, bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]
        replace_with_segs(ctx, ent, [p for p in pieces if p])
        return True
    if len(ts) < 2:
        return False
    if len(ts) == 2:
        # exacto, conserva los arcos: cada mitad se cierra con el tramo del corte
        t1, t2 = ts
        p1, p2 = G.segs_point_at(segs, t1), G.segs_point_at(segs, t2)
        one = G.segs_sub(segs, t1, t2) + [('L', p2, p1)]
        two = G.segs_sub(segs, t2, total) + G.segs_sub(segs, 0.0, t1) + [('L', p1, p2)]
        replace_with_segs(ctx, ent, [one, two])
        return True
    # figura cóncava cruzada más de dos veces: se parte como polígono
    poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in G.segs_points(segs)]])
    parts = split_polygon(poly, cut)
    if len(parts) < 2:
        return False
    keep = {k: v for k, v in ent.a.items() if k not in ('uid', 'entidad', 'datos', 'orden')}
    ctx.delete([ent])
    for g in parts:
        for ring in _outer_rings(g):
            ctx.add_pline([[x, y, 0.0] for x, y in ring[:-1]], True, **keep)
    return True


def _cut_fill(ctx, ent, cut):
    parts = split_polygon(ent.geom, cut)
    if len(parts) < 2:
        return False
    keep = {k: v for k, v in ent.a.items() if k not in ('uid', 'orden')}
    keep['_key'] = 'pol'
    ctx.delete([ent])
    ctx.add_many([(ent.kind, g, dict(keep)) for g in parts])
    return True


def split_polygon(geom, cut):
    """Partes de un polígono (o multipolígono) partido por el segmento cut; [] si no lo atraviesa."""
    line = [QgsPointXY(*cut[1]), QgsPointXY(*cut[2])]
    out = []
    for part in (geom.asGeometryCollection() if geom.isMultipart() else [geom]):
        g = QgsGeometry(part)
        try:
            res = g.splitGeometry(line, False)
        except TypeError:
            res = g.splitGeometry(line, False, True)
        code, new = res[0], res[1]
        if code == Qgis.GeometryOperationResult.Success and new:
            out.append(g)
            out.extend(QgsGeometry(x) for x in new)
        else:
            out.append(g)
    pieces = [g for g in out if g is not None and not g.isEmpty() and g.area() > 1e-12]
    return pieces if len(pieces) > (len(geom.asGeometryCollection()) if geom.isMultipart() else 1) else []


def _outer_rings(g):
    polys = g.asMultiPolygon() if g.isMultipart() else [g.asPolygon()]
    return [[(p.x(), p.y()) for p in poly[0]] for poly in polys if poly and len(poly[0]) >= 4]


# ------------------------------------------------------------------ elementos urbanos
def _cut_urban(ctx, ent, inst, rec, cut, skipped):
    tipo = rec.get('tipo')
    if tipo in ('HOUSE', 'BUILDING'):
        return _cut_house(ctx, inst, rec, cut, skipped)
    axis = urban.axis_of(ctx.doc, ent)
    if axis is None:
        skipped.append('%s: este elemento no se puede cortar.' % urban.TYPES.get(tipo, (tipo,))[0])
        return False
    segs = E.entity_segs(axis)
    total = G.segs_length(segs)
    ts = _crossings(segs, cut, bool(rec.get('closed')))
    if not rec.get('closed'):
        ts = [t for t in ts if 1e-7 < t < total - 1e-7]
        if not ts:
            return False        # el corte toca el elemento pero no cruza su eje
        bounds = [0.0] + ts + [total]
    else:
        if len(ts) < 2:
            return False
        # eje cerrado: los trozos van de un cruce al siguiente (el último da la vuelta)
        rot = [G.segs_sub(segs, ts[-1], total) + G.segs_sub(segs, 0.0, ts[0])]
        bounds = ts
    pieces = [G.segs_sub(segs, bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]
    if rec.get('closed'):
        pieces = rot + pieces
    axis.replace(ctx, [p for p in pieces if p])
    return True


def _cut_house(ctx, inst, rec, cut, skipped):
    cs = urban.house_corners(rec)
    poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in cs + [cs[0]]]])
    line = QgsGeometry.fromPolylineXY([QgsPointXY(*cut[1]), QgsPointXY(*cut[2])])
    inside = poly.intersection(line)
    if inside is None or inside.isEmpty() or inside.length() < 1e-9:
        return False
    if poly.contains(QgsGeometry.fromPointXY(QgsPointXY(*cut[1]))) or \
            poly.contains(QgsGeometry.fromPointXY(QgsPointXY(*cut[2]))):
        skipped.append('La línea de corte debe atravesar la %s de lado a lado.' % urban.TYPES[rec['tipo']][0].lower())
        return False
    c = inside.centroid().asPoint()
    m = (c.x(), c.y())
    p1, p2 = tuple(rec['v'][0][:2]), tuple(rec['v'][1][:2])
    L = G.dist(p1, p2)
    uu = G.norm(G.sub(p2, p1))
    nn = (-uu[1], uu[0])
    d = float(rec['P']['fondo'])
    w = G.norm(G.sub(cut[2], cut[1]))
    sin_u = abs(G.cross(w, uu))          # 0 si el corte es paralelo a la fachada
    sin_n = abs(G.dot(w, uu))            # 0 si el corte es paralelo al fondo
    one = two = None
    if sin_u <= math.sin(PARALLEL_TOL):
        t = G.dot(G.sub(m, p1), nn)      # a qué fondo cae el corte (con el signo del fondo)
        if 1e-6 < t / d < 1 - 1e-6:
            one = _house(rec, p1, p2, t)
            q1, q2 = G.add(p1, G.mul(nn, t)), G.add(p2, G.mul(nn, t))
            two = _house(rec, q1, q2, d - t)
    elif sin_n <= math.sin(PARALLEL_TOL):
        s = G.dot(G.sub(m, p1), uu)      # a qué distancia de la primera esquina cae el corte
        if 1e-6 < s < L - 1e-6:
            q = G.add(p1, G.mul(uu, s))
            one = _house(rec, p1, q, d)
            two = _house(rec, q, p2, d)
    if one is not None:
        urban.rebuild(ctx, inst, one)
        urban.create(ctx, two)
        return True
    # corte oblicuo: la casa deja de ser un rectángulo; quedan dos contornos cerrados en su capa
    parts = split_polygon(poly, cut)
    if len(parts) < 2:
        return False
    ctx.doc.delete(urban.entities_of(ctx.doc, inst))
    urb = dict(ctx.doc.meta.get('urbanos') or {})
    urb.pop(inst, None)
    ctx.doc.set_meta('urbanos', urb)
    for g in parts:
        for ring in _outer_rings(g):
            ctx.add_pline([[x, y, 0.0] for x, y in ring[:-1]], True, capa='URB-EDIFICACION')
    skipped.append('Corte oblicuo: las dos partes quedan como contornos cerrados (sin techo ni medidas '
                   'paramétricas). Para dos %ss paramétricas, corte paralelo a un lado.' %
                   urban.TYPES[rec['tipo']][0].lower())
    return True


def _house(rec, p1, p2, fondo):
    out = {'tipo': rec['tipo'], 'v': [[p1[0], p1[1], 0.0], [p2[0], p2[1], 0.0]], 'closed': True,
           'P': dict(rec['P'])}
    out['P']['fondo'] = fondo
    for k, v in rec.items():
        if k not in out:
            out[k] = v
    return out
