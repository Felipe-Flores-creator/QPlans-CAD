"""Búsqueda de entidades por clic, ventana, captura, borde y polígono."""
from qgis.core import QgsGeometry, QgsPointXY, QgsRectangle

from ..core import entities as E
from ..core.log import ignorado


def _rect(pt, tol):
    return QgsRectangle(pt[0] - tol, pt[1] - tol, pt[0] + tol, pt[1] + tol)


def hit_distance(ent, pt, tol, family=''):
    """Distancia del punto a la entidad (None si queda fuera de la tolerancia)."""
    p = QgsGeometry.fromPointXY(QgsPointXY(*pt))
    if ent.key == 'pto':
        if ent.kind in E.TEXT_KINDS:
            og = E.outline_geom(ent, family)
            if og.contains(p):
                return 0.0
            d = og.distance(p)
        else:
            d = ent.geom.distance(p)
        return d if d <= tol else None
    if ent.key == 'pol':
        if ent.kind in ('HATCH', 'GRADIENT', 'SOLID', 'WIPEOUT', 'DONUT', 'SOLID3D', 'DIMARROW'):
            if ent.geom.contains(p):
                return tol * 0.99  # prioridad menor que una línea encima
        d = ent.geom.distance(p)
        # distancia al contorno
        try:
            boundary = QgsGeometry(ent.geom.constGet().boundary())
            d = boundary.distance(p)
        except Exception:
            ignorado('engine.selection.hit_distance')
        return d if d <= tol else None
    d = ent.geom.distance(p)
    return d if d <= tol else None


def pick_at(doc, pt, tol, filt=None, keys=E.LAYER_KEYS, all_hits=False):
    best = []
    for ent in doc.entities(rect=_rect(pt, tol * 1.5), keys=keys):
        if filt and not filt(ent):
            continue
        d = hit_distance(ent, pt, tol, _family(doc, ent))
        if d is not None:
            best.append((d, -ent.a.get('orden', 0), ent))
    best.sort(key=lambda t: (t[0], t[1]))
    if all_hits:
        return [b[2] for b in best]
    return best[0][2] if best else None


def _family(doc, ent):
    st = doc.meta.get('estilos_texto', {}).get(ent.a.get('estilo') or 'Standard') or {}
    return st.get('fuente') or 'Arial'


def window_select(doc, p1, p2, crossing):
    rect = QgsRectangle(QgsPointXY(*p1), QgsPointXY(*p2))
    rg = QgsGeometry.fromRect(rect)
    out = []
    for ent in doc.entities(rect=rect):
        og = E.outline_geom(ent, _family(doc, ent))
        if crossing:
            if og.intersects(rg):
                out.append(ent)
        else:
            bb = og.boundingBox()
            if rect.contains(bb):
                out.append(ent)
    return out


def polygon_select(doc, pts, crossing):
    if len(pts) < 3:
        return []
    poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in pts + [pts[0]]]])
    out = []
    for ent in doc.entities(rect=poly.boundingBox()):
        og = E.outline_geom(ent, _family(doc, ent))
        if crossing:
            if og.intersects(poly):
                out.append(ent)
        elif og.within(poly):
            out.append(ent)
    return out


def fence_select(doc, pts):
    if len(pts) < 2:
        return []
    line = QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in pts])
    return [e for e in doc.entities(rect=line.boundingBox()) if E.outline_geom(e, _family(doc, e)).intersects(line)]


def expand(doc, ents):
    """Añade las partes de bloques, cotas y grupos de cada entidad."""
    out = {}
    for e in ents:
        if e.a.get('inst') or e.a.get('grupo'):
            for r in doc.related(e):
                out[r.uid] = r
        else:
            out[e.uid] = e
    return list(out.values())
