"""Entidades de dibujo de QPlans-CAD.

Cada entidad es una fila de una de tres capas del GeoPackage:
    'lin'  -> MultiLineString  (líneas, arcos, círculos, polilíneas, cotas...)
    'pol'  -> MultiPolygon     (sombreados, regiones, sólidos, coberturas)
    'pto'  -> Point            (puntos, textos, atributos)
La geometría exacta de las curvas (centro, radio, bulges) vive en el campo
JSON "datos", así los arcos siguen siendo arcos al editarlos.
"""
import json
import math

from qgis.core import Qgis, QgsGeometry, QgsPointXY
from qgis.PyQt.QtGui import QFont, QFontMetricsF

from . import geom as G

LAYER_KEYS = ('pol', 'lin', 'pto')

FIELDS = [
    # nombre, tipo ('s','d','i'), valor por defecto
    ('uid', 's', ''), ('entidad', 's', ''), ('capa', 's', '0'),
    ('color', 's', 'PorCapa'), ('tipo_linea', 's', 'PorCapa'), ('escala_tl', 'd', 1.0),
    ('grosor', 'd', -1.0), ('transparencia', 'i', -1),
    ('texto', 's', ''), ('altura', 'd', 0.0), ('rotacion', 'd', 0.0),
    ('estilo', 's', ''), ('justif', 's', 'BL'),
    ('bloque', 's', ''), ('inst', 's', ''), ('grupo', 's', ''), ('orden', 'i', 0),
    ('patron', 's', ''), ('escala_pat', 'd', 1.0), ('angulo_pat', 'd', 0.0),
    ('altura_3d', 'd', 0.0), ('elev', 'd', 0.0), ('url', 's', ''), ('datos', 's', ''),
]
FIELD_NAMES = [f[0] for f in FIELDS]
DEFAULTS = {f[0]: f[2] for f in FIELDS}

KIND_LAYER = {
    'HATCH': 'pol', 'GRADIENT': 'pol', 'REGION': 'pol', 'WIPEOUT': 'pol', 'SOLID': 'pol',
    'DONUT': 'pol', 'DIMARROW': 'pol', 'SOLID3D': 'pol', 'TRACEAREA': 'pol',
    'POINT': 'pto', 'TEXT': 'pto', 'MTEXT': 'pto', 'ATTDEF': 'pto', 'ATTRIB': 'pto',
    'DIMTEXT': 'pto', 'FIELD': 'pto',
}

TEXT_KINDS = ('TEXT', 'MTEXT', 'ATTDEF', 'ATTRIB', 'DIMTEXT', 'FIELD')
CURVE_KINDS = ('CIRCLE', 'ARC')

KIND_NAMES = {
    'LINE': 'Línea', 'PLINE': 'Polilínea', 'CIRCLE': 'Círculo', 'ARC': 'Arco', 'ELLIPSE': 'Elipse',
    'SPLINE': 'Spline', 'XLINE': 'Línea de construcción', 'RAY': 'Rayo', 'POINT': 'Punto',
    'TEXT': 'Texto', 'MTEXT': 'Texto múltiple', 'HATCH': 'Sombreado', 'GRADIENT': 'Degradado',
    'REGION': 'Región', 'WIPEOUT': 'Cobertura', 'SOLID': 'Sólido 2D', 'DONUT': 'Arandela',
    'DIM': 'Cota', 'DIMTEXT': 'Texto de cota', 'DIMARROW': 'Flecha de cota', 'LEADER': 'Directriz',
    'ATTDEF': 'Definición de atributo', 'ATTRIB': 'Atributo', 'MLINE': 'Línea múltiple',
    'SOLID3D': 'Sólido 3D (extrusión)', 'HELIX': 'Hélice', 'REVCLOUD': 'Nube de revisión',
    'TABLE': 'Tabla', 'FIELD': 'Campo', 'TRACEAREA': 'Trazo', 'SKETCH': 'Boceto',
}


class Entity:
    """Copia en memoria de una fila de dibujo."""
    __slots__ = ('key', 'fid', 'geom', 'a', '_d')

    def __init__(self, key, fid, geom, attrs):
        self.key = key
        self.fid = fid
        self.geom = geom
        self.a = attrs
        self._d = None

    @property
    def uid(self):
        return self.a.get('uid')

    @property
    def kind(self):
        return self.a.get('entidad') or ''

    @property
    def d(self):
        if self._d is None:
            try:
                self._d = json.loads(self.a.get('datos') or '{}')
            except ValueError:
                self._d = {}
        return self._d

    def __repr__(self):
        return '<%s %s %s>' % (self.kind, self.key, self.fid)


# ---------------------------------------------------------------- geometría
def geom_from_points(pts):
    return QgsGeometry.fromMultiPolylineXY([[QgsPointXY(x, y) for x, y in pts]])


def geom_from_parts(parts):
    return QgsGeometry.fromMultiPolylineXY([[QgsPointXY(x, y) for x, y in p] for p in parts if len(p) >= 2])


def polygon_geom(rings):
    return QgsGeometry.fromMultiPolygonXY([[[QgsPointXY(x, y) for x, y in r] for r in rings]])


def geom_lines(g):
    """Lista de partes (listas de tuplas) de una geometría lineal o poligonal."""
    if g is None or g.isEmpty():
        return []
    out = []
    if g.type() == Qgis.GeometryType.Polygon:
        if g.isMultipart():
            for poly in g.asMultiPolygon():
                for ring in poly:
                    out.append([(p.x(), p.y()) for p in ring])
        else:
            for ring in g.asPolygon():
                out.append([(p.x(), p.y()) for p in ring])
        return out
    if g.isMultipart():
        for part in g.asMultiPolyline():
            out.append([(p.x(), p.y()) for p in part])
    else:
        out.append([(p.x(), p.y()) for p in g.asPolyline()])
    return out


def point_of(g):
    p = g.asPoint() if not g.isMultipart() else g.asMultiPoint()[0]
    return (p.x(), p.y())


def curve_geom(kind, d):
    """Geometría densificada a partir de los datos exactos de la curva."""
    segs = curve_segs(kind, d)
    if segs is not None:
        return geom_from_points(G.segs_points(segs))
    if kind == 'ELLIPSE':
        return geom_from_points(G.ellipse_points(tuple(d['c']), d['rx'], d['ry'], d.get('rot', 0.0),
                                                 d.get('a0', 0.0), d.get('a1', G.TAU)))
    if kind == 'SPLINE':
        if d.get('ctrl'):
            return geom_from_points(G.bspline_points([tuple(p) for p in d['ctrl']], d.get('deg', 3)))
        return geom_from_points(G.spline_points([tuple(p) for p in d['fit']], d.get('closed', False)))
    return None


def has_verts(d):
    """True si d['v'] es una lista de vértices de polilínea. En las cotas angulares y de longitud de arco
    'v' es un solo punto [x, y]: el vértice del ángulo."""
    v = d.get('v')
    return bool(v) and isinstance(v[0], (list, tuple))


def curve_segs(kind, d):
    if kind == 'CIRCLE':
        return [('A', tuple(d['c']), d['r'], 0.0, G.TAU)]
    if kind == 'ARC':
        return [('A', tuple(d['c']), d['r'], d['a0'], d['sw'])]
    if has_verts(d):
        return G.pline_segs([tuple(v) for v in d['v']], d.get('closed', False))
    return None


def entity_segs(ent):
    """Segmentos exactos de una entidad (para referencias, recorte, etc.)."""
    if ent.key == 'pto':
        return []
    segs = curve_segs(ent.kind, ent.d)
    if segs is not None:
        return segs
    out = []
    for part in geom_lines(ent.geom):
        for i in range(len(part) - 1):
            if not G.same(part[i], part[i + 1], 1e-12):
                out.append(('L', part[i], part[i + 1]))
    return out


def segs_to_entity_data(segs):
    """Convierte una cadena de segmentos en (entidad, datos, geometría)."""
    segs = G.merge_segs(list(segs))
    if len(segs) == 1 and segs[0][0] == 'L':
        s = segs[0]
        return 'LINE', {}, geom_from_points([s[1], s[2]])
    if len(segs) == 1 and segs[0][0] == 'A':
        s = segs[0]
        if abs(abs(s[4]) - G.TAU) < 1e-9:
            d = {'c': list(s[1]), 'r': s[2]}
            return 'CIRCLE', d, curve_geom('CIRCLE', d)
        a0, sw = (s[3], s[4]) if s[4] > 0 else (s[3] + s[4], -s[4])
        d = {'c': list(s[1]), 'r': s[2], 'a0': G.norm_ang(a0), 'sw': sw}
        return 'ARC', d, curve_geom('ARC', d)
    verts, closed = G.segs_to_verts(segs)
    d = {'v': verts, 'closed': closed}
    return 'PLINE', d, curve_geom('PLINE', d)


# ---------------------------------------------------------------- textos
_FM = {}


def text_metrics(family):
    fam = family or 'Arial'
    if fam not in _FM:
        f = QFont(fam)
        f.setPointSizeF(100)
        _FM[fam] = QFontMetricsF(f)
    return _FM[fam]


def text_size(text, height, family=''):
    """Ancho y alto aproximados de un texto (altura = altura de mayúsculas)."""
    fm = text_metrics(family)
    lines = (text or ' ').split('\n')
    k = height / max(fm.capHeight(), 1e-6)
    w = max(fm.horizontalAdvance(l) for l in lines) * k
    h = height + (len(lines) - 1) * fm.lineSpacing() * k
    return w, h


def text_box(ent, family=''):
    """Rectángulo girado (4 puntos) que ocupa un texto."""
    p = point_of(ent.geom)
    h = ent.a.get('altura') or 2.5
    w, hh = text_size(ent.a.get('texto') or '', h, family)
    j = (ent.a.get('justif') or 'BL').upper()
    vx = {'L': 0.0, 'C': -0.5, 'R': -1.0}.get(j[1:2] or 'L', 0.0)
    x0 = vx * w
    # y0..y1: franja vertical respecto al punto de inserción
    if j[0:1] == 'T':
        y0, y1 = h - hh - h, 0.0
    elif j[0:1] == 'M':
        y0, y1 = -hh / 2.0, hh / 2.0
    else:
        y0, y1 = 0.0, hh
    if j[0:1] == 'B' and len((ent.a.get('texto') or '').split(chr(10))) > 1:
        y0, y1 = 0.0, hh
    corners = [(x0, y0), (x0 + w, y0), (x0 + w, y1), (x0, y1)]
    a = math.radians(ent.a.get('rotacion') or 0.0)
    ca, sa = math.cos(a), math.sin(a)
    return [(p[0] + x * ca - y * sa, p[1] + x * sa + y * ca) for x, y in corners]


def outline_geom(ent, family=''):
    """Geometría para resaltar la entidad seleccionada."""
    if ent.key == 'pto':
        if ent.kind in TEXT_KINDS:
            box = text_box(ent, family)
            return QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in box + [box[0]]]])
        x, y = point_of(ent.geom)
        return QgsGeometry.fromPointXY(QgsPointXY(x, y))
    return ent.geom


# ---------------------------------------------------------------- transformación
def _tp(M, p):
    return list(M.apply((p[0], p[1])))


def readable(rot_deg):
    r = math.fmod(rot_deg, 360.0)
    if r <= -90:
        r += 180
    elif r > 90 and r <= 270:
        r -= 180
    elif r > 270:
        r -= 360
    return r


def _transform_angular(d, M):
    """Vértice, ángulos y extremos de una cota angular o de longitud de arco (pd y r van aparte)."""
    v = tuple(d['v'])
    nv = M.apply(v)
    a0, a1 = (G.angle_of(nv, M.apply(G.polar(v, d[k], 1.0))) for k in ('a0', 'a1'))
    for k in ('e0', 'e1'):
        if d.get(k):
            d[k] = _tp(M, d[k])
    if M.mirrored:                          # al reflejar se invierte el sentido de giro
        a0, a1 = a1, a0
        if 'e0' in d or 'e1' in d:
            d['e0'], d['e1'] = d.get('e1'), d.get('e0')
    d['v'], d['a0'], d['a1'] = list(nv), a0, a1


def transform_data(kind, d, M):
    d = json.loads(json.dumps(d))
    s = M.scale
    if kind in ('CIRCLE', 'ARC'):
        c = M.apply(tuple(d['c']))
        if kind == 'ARC':
            seg = G.transform_seg(('A', tuple(d['c']), d['r'], d['a0'], d['sw']), M)
            a0, sw = (seg[3], seg[4]) if seg[4] > 0 else (seg[3] + seg[4], -seg[4])
            d['a0'], d['sw'] = G.norm_ang(a0), sw
        d['c'] = list(c)
        d['r'] = d['r'] * s
        return d
    if kind == 'ELLIPSE':
        c = tuple(d['c'])
        ax = G.polar(c, d.get('rot', 0.0), d['rx'])
        nc = M.apply(c)
        nax = M.apply(ax)
        d['c'] = list(nc)
        d['rot'] = G.angle_of(nc, nax)
        d['rx'] *= s
        d['ry'] *= s
        if M.mirrored and ('a0' in d or 'a1' in d):
            a0, a1 = d.get('a0', 0.0), d.get('a1', G.TAU)
            d['a0'], d['a1'] = -a1, -a0
        return d
    for key in ('fit', 'ctrl', 'pts'):
        if key in d:
            d[key] = [_tp(M, p) for p in d[key]]
    if has_verts(d):
        nv = []
        for v in d['v']:
            p = M.apply((v[0], v[1]))
            b = v[2] if len(v) > 2 else 0.0
            nv.append([p[0], p[1], -b if M.mirrored else b])
        d['v'] = nv
    if kind == 'DIM' and d.get('tipo') in ('ang', 'arclen'):
        _transform_angular(d, M)
    if kind == 'DIM' and d.get('tipo') != 'ord':
        for key in ('pa', 'tp'):            # punto de la cota de radio y posición del texto
            if d.get(key):
                d[key] = _tp(M, d[key])
    for key in ('p1', 'p2', 'pd', 'c', 'pt', 'ins', 'base', 'v1', 'v2'):
        if key in d and isinstance(d[key], list) and len(d[key]) == 2:
            d[key] = _tp(M, d[key])
    if kind == 'DIM' and d.get('cortes'):
        d['cortes'] = [_tp(M, p) for p in d['cortes']]
    ha = d.get('hassoc')
    if isinstance(ha, dict) and isinstance(ha.get('pt'), list) and len(ha['pt']) == 2:
        ha['pt'] = _tp(M, ha['pt'])         # punto interno del sombreado asociativo: se mueve con él
    for key in ('r', 'w', 'h'):
        if key in d and isinstance(d[key], (int, float)):
            d[key] = d[key] * s
    if 'val' in d and isinstance(d['val'], (int, float)) and d.get('tipo') not in ('ang',):
        d['val'] = d['val'] * s
    return d


def transform_entity(ent, M, mirrtext=False):
    """Devuelve (geometría nueva, cambios de atributos) aplicando M."""
    from qgis.PyQt.QtGui import QTransform
    a, b, c, dd, e, f = M.m
    changes = {}
    new_d = None
    if ent.a.get('datos'):
        new_d = transform_data(ent.kind, ent.d, M)
        changes['datos'] = json.dumps(new_d)
    g = None
    if new_d is not None and ent.key == 'lin':
        g = curve_geom(ent.kind, new_d)
    if g is None:
        g = QgsGeometry(ent.geom)
        g.transform(QTransform(a, dd, b, e, c, f))
    if ent.key == 'pto' and ent.kind in TEXT_KINDS:
        rot = math.radians(ent.a.get('rotacion') or 0.0)
        p0 = point_of(ent.geom)
        p1 = G.polar(p0, rot, 1.0)
        q0, q1 = M.apply(p0), M.apply(p1)
        nr = math.degrees(G.angle_of(q0, q1))
        if M.mirrored and not mirrtext:
            nr = readable(nr)
        changes['rotacion'] = nr
        changes['altura'] = (ent.a.get('altura') or 0.0) * M.scale
    if ent.key == 'pol' and ent.a.get('patron'):
        changes['escala_pat'] = (ent.a.get('escala_pat') or 1.0) * M.scale
        changes['angulo_pat'] = (ent.a.get('angulo_pat') or 0.0) + math.degrees(M.rotation)
    return g, changes
