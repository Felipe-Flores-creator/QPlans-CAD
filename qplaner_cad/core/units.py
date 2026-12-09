"""Unidad de longitud para mostrar y escribir medidas.

La geometría se guarda siempre en las unidades del mapa (metros en un SRC
proyectado). La variable del dibujo LENUNIT elige en qué unidad se MUESTRAN
las longitudes y áreas, y en qué unidad se INTERPRETAN los números que se
escriben como distancias (largo de una línea, radio, ancho de un muro...).

Al escribir una distancia se puede indicar la unidad junto al número, sin
importar la unidad activa: 500m, 2km, 15cm, 120mm, 10ft, 6in.
Las coordenadas absolutas (x,y) no se convierten: son coordenadas del mapa.
"""
import re

# código -> (metros por unidad, abreviatura, nombre)
UNITS = {
    'mm': (0.001, 'mm', 'Milímetros'),
    'cm': (0.01, 'cm', 'Centímetros'),
    'm': (1.0, 'm', 'Metros'),
    'km': (1000.0, 'km', 'Kilómetros'),
    'in': (0.0254, 'in', 'Pulgadas'),
    'ft': (0.3048, 'ft', 'Pies'),
}
ORDER = ['mm', 'cm', 'm', 'km', 'in', 'ft']
ALIASES = {'mm': 'mm', 'milimetro': 'mm', 'milimetros': 'mm', 'cm': 'cm', 'centimetro': 'cm', 'centimetros': 'cm',
           'm': 'm', 'mt': 'm', 'mts': 'm', 'metro': 'm', 'metros': 'm', 'km': 'km', 'kilometro': 'km',
           'kilometros': 'km', 'in': 'in', 'pulg': 'in', '"': 'in', 'ft': 'ft', 'pie': 'ft', 'pies': 'ft', "'": 'ft'}

_active_doc = None      # función que devuelve el dibujo actual (la fija el motor)


def set_active(getter):
    global _active_doc
    _active_doc = getter


def _doc(doc=None):
    if doc is not None:
        return doc
    try:
        return _active_doc() if _active_doc else None
    except Exception:
        return None


def code(doc=None):
    d = _doc(doc)
    c = str(d.var('LENUNIT', 'm') if d is not None else 'm')
    return c if c in UNITS else 'm'


def factor(doc=None):
    """Metros (unidades del mapa) por unidad mostrada."""
    return UNITS[code(doc)][0]


def abbr(doc=None):
    return UNITS[code(doc)][1]


def _prec(doc):
    try:
        return int(doc.var('LUPREC', 4)) if doc is not None else 4
    except (TypeError, ValueError):
        return 4


def to_display(v, doc=None):
    return v / factor(doc)


def fmt_num(v, doc=None):
    """Solo el número, en la unidad activa (para valores por defecto)."""
    from . import geom as G
    d = _doc(doc)
    return G.fmt(to_display(v, d), _prec(d))


def fmt_len(v, doc=None):
    """Longitud en metros del mapa -> texto en la unidad activa, con su abreviatura."""
    d = _doc(doc)
    return '%s %s' % (fmt_num(v, d), abbr(d))


def fmt_area(a, doc=None):
    from . import geom as G
    d = _doc(doc)
    f = factor(d)
    return '%s %s²' % (G.fmt(a / (f * f), _prec(d)), abbr(d))


_RX = re.compile(r'^\s*(.+?)\s*(mm|cm|km|m|mts|mt|in|pulg|ft|pies|pie|"|\')\s*$', re.I)


def split_unit(text):
    """'2.5km' -> ('2.5', 'km'); '25' -> ('25', None)."""
    t = (text or '').strip()
    m = _RX.match(t)
    if m:
        return m.group(1), ALIASES.get(m.group(2).lower())
    return t, None


def parse_length(text, parse_number, names=None, doc=None):
    """Distancia escrita -> metros del mapa. Sin unidad, se usa la unidad activa."""
    num, unit = split_unit(text)
    v = parse_number(num, names) if unit else None
    if v is None:
        unit = None
        v = parse_number(text, names)
    if v is None:
        return None
    return v * (UNITS[unit][0] if unit else factor(doc))
