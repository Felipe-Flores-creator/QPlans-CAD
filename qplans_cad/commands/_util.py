"""Utilidades compartidas por los comandos."""
import math

from qgis.core import Qgis, QgsGeometry, QgsPointXY, QgsRectangle

from ..core import entities as E
from ..core import geom as G
from ..engine.engine import CommandError
from ..engine.requests import Kw


def is_kw(v, *names):
    return isinstance(v, Kw) and (not names or str(v) in names)


def rect_pts(p1, p2):
    return [p1, (p2[0], p1[1]), p2, (p1[0], p2[1]), p1]


def outline_pts(ents, family=''):
    """Contornos (listas de puntos) para la vista previa de un arrastre."""
    out = []
    for e in ents[:400]:
        if e.key == 'pto' and e.kind not in E.TEXT_KINDS:
            x, y = E.point_of(e.geom)
            out.append([(x, y), (x, y)])
            continue
        out.extend(E.geom_lines(E.outline_geom(e, family)))
    return out


def transformed_outline(ents, M, family=''):
    lines = outline_pts(ents, family)
    return [[M.apply(p) for p in part] for part in lines]


def _reshapes(M):
    return M.mirrored or abs(M.scale - 1.0) > 1e-9


def apply_transform(ctx, ents, M, copy=False):
    """Aplica una transformación afín a las entidades (o a copias)."""
    mirr = bool(int(ctx.var('MIRRTEXT', 0)))
    from . import urban, walls
    urb = ctx.doc.meta.get('urbanos') or {}
    ents = walls.with_openings(ctx.doc, ents)       # las puertas y ventanas van con su muro
    from ..engine import selection as SEL
    if copy:
        ents = SEL.whole_dims(ctx.doc, ents)        # no hay número de cota sin su cota
    else:
        numbers = SEL.lone_numbers(ctx.doc, ents)
        if numbers:
            _transform_numbers(ctx, numbers, M, mirr)
            uids = {e.uid for e in numbers}
            ents = [e for e in ents if e.uid not in uids]
    if copy:
        items = []
        inst_map = {}
        for e in ents:
            g, ch = E.transform_entity(e, M, mirr)
            a = {k: v for k, v in e.a.items() if k not in ('uid', 'orden')}
            a.update(ch)
            if a.get('inst'):
                a['inst'] = inst_map.setdefault(a['inst'], new_id())
            a['_key'] = e.key
            items.append((e.kind, g, a))
        out = ctx.add_many(items)
        pairs = [(o, n) for o, n in inst_map.items() if o in urb]
        if pairs:
            urban.transform_records(ctx, pairs, M)   # la copia también es paramétrica
            if _reshapes(M):
                walls.regenerate(ctx.doc, [n for _o, n in pairs])
        transform_insertions(ctx, list(inst_map.items()), M)
        from .arrayassoc import transform_arrays
        transform_arrays(ctx, ents, M, out)
        return out
    for e in ents:
        g, ch = E.transform_entity(e, M, mirr)
        ctx.update(e, g, **ch)
    insts = {e.a.get('inst') for e in ents if e.a.get('inst') in urb}
    if insts:
        urban.transform_records(ctx, [(i, i) for i in insts], M)   # el eje y las medidas siguen al objeto
        if _reshapes(M):
            walls.regenerate(ctx.doc, insts)
    moved = {e.a.get('inst') for e in ents if e.a.get('inst')}
    transform_insertions(ctx, [(i, i) for i in moved], M)
    from .arrayassoc import transform_arrays
    transform_arrays(ctx, ents, M)
    return ents


def _transform_numbers(ctx, numbers, M, mirr):
    """Mueve, gira o escala solo el número de unas cotas: sus líneas y flechas quedan como están."""
    from .dims import edit_number
    for e in numbers:
        g, ch = E.transform_entity(e, M, mirr)
        p = E.point_of(g)
        turned = M.mirrored or abs(M.rotation) > 1e-12
        edit_number(ctx, e, altura=ch['altura'] if abs(M.scale - 1.0) > 1e-12 else None,
                    rotacion=ch['rotacion'] if turned else None,
                    tp=p if G.dist(p, E.point_of(e.geom)) > 1e-9 else None)


def transform_insertions(ctx, pairs, M):
    """El registro de una inserción de bloque (punto, giro, escala) sigue al bloque al desplazarlo, girarlo,
    escalarlo, reflejarlo o copiarlo. Sin esto, al redefinir el bloque (BEDIT, ATTSYNC, escala de un símbolo)
    la inserción volvía a su posición original, y las copias quedaban sin registro (ni BEDIT ni CONTAR las veían)."""
    allins = ctx.doc.meta.get('inserciones') or {}
    pairs = [(o, n) for o, n in pairs if o in allins]
    if not pairs:
        return
    allins = dict(allins)
    k = M.scale
    for old, new in pairs:
        ins = dict(allins[old])
        ins['p'] = list(M.apply(tuple(ins['p'][:2])))
        rot = float(ins.get('rot', 0.0) or 0.0)
        sx, sy = float(ins.get('sx', 1.0) or 1.0), float(ins.get('sy', 1.0) or 1.0)
        if M.mirrored:
            # M = R(θ)·F  =>  M·R(rot)·S(sx, sy) = R(θ - rot)·S(sx, -sy)
            ins['rot'] = M.rotation - rot
            ins['sx'], ins['sy'] = sx * k, -sy * k
        else:
            ins['rot'] = rot + M.rotation
            ins['sx'], ins['sy'] = sx * k, sy * k
        allins[new] = ins
    ctx.doc.set_meta('inserciones', allins)


def new_id():
    from ..core.document import new_uid
    return new_uid()


def seg_pick_index(segs, p):
    best = None
    for i, s in enumerate(segs):
        q, d, t = G.seg_nearest(s, p)
        if best is None or d < best[1]:
            best = (i, d, t)
    return best


def all_segs(doc, exclude_uids=(), rect=None):
    """Segmentos de todas las entidades visibles (para recortar, alargar...)."""
    out = []
    for e in doc.entities(rect=rect, keys=('lin', 'pol')):
        if e.uid in exclude_uids or e.kind in ('HATCH', 'GRADIENT', 'WIPEOUT'):
            continue
        out.extend(E.entity_segs(e))
    return out


def replace_with_segs(ctx, ent, pieces):
    """Sustituye una entidad por una o varias cadenas de segmentos (conserva propiedades)."""
    if getattr(ent, 'is_axis', False):
        return ent.replace(ctx, pieces)
    keep = {k: v for k, v in ent.a.items() if k not in ('uid', 'entidad', 'datos', 'orden')}
    ctx.delete([ent])
    out = []
    for segs in pieces:
        if not segs:
            continue
        kind, data, g = E.segs_to_entity_data(segs)
        if ent.kind not in ('LINE', 'ARC', 'CIRCLE', 'PLINE') and kind == 'PLINE':
            kind = 'PLINE'
        a = dict(keep)
        a['datos'] = data
        if kind != 'PLINE':
            a['altura'] = 0.0
        out.append(ctx.add(kind, g, **a))
    return out


def poly_from_closed(ent):
    """Polígono (lista de anillos) de una entidad cerrada, o None."""
    if ent.key == 'pol':
        return ent.geom
    segs = E.entity_segs(ent)
    if not segs:
        return None
    pts = G.segs_points(segs)
    if len(pts) < 3:
        return None
    closed = G.same(pts[0], pts[-1], 1e-6) or ent.d.get('closed') or ent.kind == 'CIRCLE'
    if ent.kind == 'ELLIPSE' and abs(ent.d.get('a1', G.TAU) - ent.d.get('a0', 0)) >= G.TAU - 1e-6:
        closed = True
    if ent.kind == 'SPLINE' and ent.d.get('closed'):
        closed = True
    if not closed:
        return None
    if not G.same(pts[0], pts[-1], 1e-9):
        pts = pts + [pts[0]]
    return QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in pts]])


def geom_to_rings(g):
    out = []
    if g.isMultipart():
        for poly in g.asMultiPolygon():
            out.append([[(p.x(), p.y()) for p in ring] for ring in poly])
    else:
        poly = g.asPolygon()
        if poly:
            out.append([[(p.x(), p.y()) for p in ring] for ring in poly])
    return out


def find_area(doc, pt, tol=0.0):
    """Polígono cerrado más pequeño que contiene pt (detección de contorno).

    Busca primero cerca del punto y agranda la ventana solo si hace falta: un contorno que queda
    entero dentro de la ventana no depende de lo que hay fuera, así que el resultado es el mismo que
    analizando todo el dibujo, pero sin unir miles de líneas en cada clic."""
    full = doc.extent()
    if full.isNull():
        return None
    span = max(full.width(), full.height(), 1.0)
    r = min(25.0, span)
    p = QgsGeometry.fromPointXY(QgsPointXY(*pt))
    while True:
        last = r >= span * 2
        rect = None if last else QgsRectangle(pt[0] - r, pt[1] - r, pt[0] + r, pt[1] + r)
        lines = []
        for e in doc.entities(rect=rect, keys=('lin', 'pol')):
            if e.kind in ('HATCH', 'GRADIENT', 'WIPEOUT', 'DIMARROW'):
                continue
            for part in E.geom_lines(e.geom):
                if len(part) >= 2:
                    lines.append(QgsGeometry.fromPolylineXY([QgsPointXY(*q) for q in part]))
        best = None
        if lines:
            polys = QgsGeometry.polygonize([QgsGeometry.unaryUnion(lines)])
            for poly in _parts(polys):
                if poly.contains(p) and (best is None or poly.area() < best.area()):
                    best = poly
        if last:
            return best
        if best is not None:
            bb = best.boundingBox()
            if bb.xMinimum() > rect.xMinimum() and bb.xMaximum() < rect.xMaximum() and \
                    bb.yMinimum() > rect.yMinimum() and bb.yMaximum() < rect.yMaximum():
                return best
        r *= 4


def _parts(g):
    if g is None or g.isEmpty():
        return []
    if g.isMultipart():
        # polygonize devuelve una colección de geometrías: se toman sus polígonos
        out = []
        for part in g.asGeometryCollection():
            if part.type() == Qgis.GeometryType.Polygon:
                out.extend(_parts(part) if part.isMultipart() else [part])
        return out
    return [g] if g.type() == Qgis.GeometryType.Polygon else []


def ensure(cond, msg):
    if not cond:
        raise CommandError(msg)


def deg(rad):
    return math.degrees(rad)
