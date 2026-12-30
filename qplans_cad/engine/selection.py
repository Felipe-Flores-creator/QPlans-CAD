"""Búsqueda de entidades por clic, ventana, captura, borde, polígono, lazo y círculo."""
import math

from qgis.core import QgsGeometry, QgsPointXY, QgsRectangle

from ..core import entities as E
from ..core.log import ignorado


# formas del área de selección con el ratón (variable SELSHAPE): código, nombre, cómo se usa
SHAPES = [
    ('RECT', 'Rectángulo', 'clic en una esquina y clic en la opuesta, o arrastre'),
    ('LAZO', 'Lazo', 'mantenga pulsado el botón y dibuje el contorno a mano alzada; al soltar se cierra'),
    ('POLIGONO', 'Polígono', 'un clic por vértice; Intro, clic derecho o clic en el primer punto lo cierra'),
    ('CIRCULO', 'Círculo', 'clic en el centro y clic en el borde, o arrastre'),
]
SHAPE_NAMES = {c: n for c, n, _h in SHAPES}
# lo que se puede escribir en «Designe objetos» para cambiar de forma
SHAPE_WORDS = {'RE': 'RECT', 'RECTANGULO': 'RECT', 'RECTÁNGULO': 'RECT', 'LA': 'LAZO', 'LAZO': 'LAZO', 'LASSO': 'LAZO',
               'PO': 'POLIGONO', 'POLIGONO': 'POLIGONO', 'POLÍGONO': 'POLIGONO',
               'CI': 'CIRCULO', 'CIRCULO': 'CIRCULO', 'CÍRCULO': 'CIRCULO'}


def shape_message(code):
    return 'Forma de selección: %s (%s). Hacia la derecha = solo lo de dentro; hacia la izquierda = todo lo que toca.' % next(
        (n, h) for c, n, h in SHAPES if c == code)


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
    urb = doc.meta.get('urbanos') or {}
    for ent in doc.touching(_rect(pt, tol * 1.5), keys=keys):
        if filt and not filt(ent):
            continue
        d = hit_distance(ent, pt, tol, _family(doc, ent))
        if d is not None:
            # el contorno de un RECINTO va justo sobre la cara de los muros: a igual distancia manda el muro
            under = ent.key == 'lin' and (urb.get(ent.a.get('inst')) or {}).get('tipo') == 'ROOM'
            best.append((round(d, 9), under, -ent.a.get('orden', 0), ent))
    best.sort(key=lambda t: t[:3])
    if all_hits:
        return [b[-1] for b in best]
    return best[0][-1] if best else None


def _family(doc, ent):
    st = doc.meta.get('estilos_texto', {}).get(ent.a.get('estilo') or 'Standard') or {}
    return st.get('fuente') or 'Arial'


def window_select(doc, p1, p2, crossing):
    rect = QgsRectangle(QgsPointXY(*p1), QgsPointXY(*p2))
    rg = QgsGeometry.fromRect(rect)
    out = []
    for ent in doc.touching(rect):
        og = E.outline_geom(ent, _family(doc, ent))
        if crossing:
            if og.intersects(rg):
                out.append(ent)
        else:
            bb = og.boundingBox()
            if rect.contains(bb):
                out.append(ent)
    return out


def circle_points(c, r, n=90):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def area_geom(pts):
    """Área encerrada por el contorno. Si se cruza a sí mismo (habitual en un lazo) vale todo lo que encierra."""
    ring = [QgsPointXY(*p) for p in list(pts) + [pts[0]]]
    poly = QgsGeometry.fromPolygonXY([ring])
    if not poly.isGeosValid():
        faces = QgsGeometry.polygonize([QgsGeometry.unaryUnion([QgsGeometry.fromPolylineXY(ring)])])
        poly = QgsGeometry.unaryUnion(faces.asGeometryCollection())
    return None if poly.isEmpty() else poly


def polygon_select(doc, pts, crossing):
    if len(pts) < 3:
        return []
    poly = area_geom(pts)
    if poly is None:
        return []
    out = []
    for ent in doc.touching(poly.boundingBox()):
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
    return [e for e in doc.touching(line.boundingBox()) if E.outline_geom(e, _family(doc, e)).intersects(line)]


DIM_KINDS = ('DIM', 'DIMTEXT', 'DIMARROW')


def own_dim(doc, ent):
    """True si ent es el número de una cota suelta (no de un cuadro de tolerancia ni de un bloque con cotas)."""
    a = ent.a
    if ent.kind != 'DIMTEXT' or not a.get('inst') or a.get('bloque'):
        return False
    parts = doc.by_attr('inst', a['inst'])
    return all(e.kind in DIM_KINDS for e in parts) and sum(e.kind == 'DIM' and bool(e.d.get('tipo')) for e in parts) == 1


def is_dim_number(doc, ent):
    """True si el número se puede designar por separado de sus líneas y flechas (en un grupo, no)."""
    return not ent.a.get('grupo') and own_dim(doc, ent)


def pick_group(doc, ent):
    """Lo que designa un clic sin comando: el número de una cota va solo; lo demás, con todo su conjunto."""
    return [ent] if is_dim_number(doc, ent) else expand(doc, [ent])


def lone_numbers(doc, ents):
    """Números de cota designados sin el resto de su cota."""
    whole = {e.a.get('inst') for e in ents if e.kind == 'DIM'}
    return [e for e in ents if e.kind == 'DIMTEXT' and e.a.get('inst') not in whole and is_dim_number(doc, e)]


def whole_dims(doc, ents):
    """Completa las cotas de las que solo se designó el número."""
    return expand(doc, ents) if lone_numbers(doc, ents) else ents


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
