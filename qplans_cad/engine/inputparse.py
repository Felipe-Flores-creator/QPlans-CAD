"""Interpretación de lo que se escribe en la línea de comandos.

Coordenadas admitidas (como en AutoCAD):
    x,y        absolutas (respecto al SCP actual)   #x,y  absolutas forzadas
    @x,y       relativas al último punto            @d<a  polares relativas
    d<a        polares respecto al origen           @     último punto
    d          distancia directa en la dirección del cursor
Los números aceptan expresiones: 10*2, 25/3+1, sqrt(2), pi, y parámetros
definidos con PARAMETERS.
"""
import ast
import math
import operator
import re

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Mod: operator.mod,
        ast.FloorDiv: operator.floordiv}
_FUNCS = {k: getattr(math, k) for k in ('sqrt', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'log',
                                        'log10', 'exp', 'floor', 'ceil', 'hypot', 'radians', 'degrees')}
_FUNCS.update({'abs': abs, 'round': round, 'min': min, 'max': max, 'r2d': math.degrees, 'd2r': math.radians})
_CONSTS = {'pi': math.pi, 'e': math.e}


def safe_eval(expr, names=None):
    """Evalúa una expresión aritmética sin ejecutar código arbitrario."""
    names = dict(_CONSTS, **(names or {}))
    expr = expr.strip().replace('^', '**')
    node = ast.parse(expr, mode='eval').body

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Name) and n.id in names:
            return float(names[n.id])
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS:
            return _FUNCS[n.func.id](*[ev(a) for a in n.args])
        raise ValueError('expresión no válida')

    return float(ev(node))


def parse_number(text, names=None):
    t = (text or '').strip()
    if not t:
        return None
    try:
        return float(t)
    except ValueError:
        pass
    try:
        return safe_eval(t, names)
    except Exception:
        return None


def parse_angle(text, names=None):
    """Ángulo en grados. Acepta 45, 45d30'15\", 1.2r (radianes), 50g (grados centesimales)."""
    t = (text or '').strip().lower()
    m = re.match(r"^(-?\d+(?:\.\d+)?)d(?:(\d+(?:\.\d+)?)')?(?:(\d+(?:\.\d+)?)\")?$", t)
    if m:
        d = float(m.group(1))
        mi = float(m.group(2) or 0)
        s = float(m.group(3) or 0)
        return d + math.copysign(mi / 60 + s / 3600, d)
    if t.endswith('r'):
        v = parse_number(t[:-1], names)
        return math.degrees(v) if v is not None else None
    if t.endswith('g'):
        v = parse_number(t[:-1], names)
        return v * 0.9 if v is not None else None
    return parse_number(t, names)


class Ucs:
    """Sistema de coordenadas personal 2D (origen y giro)."""

    def __init__(self, origin=(0.0, 0.0), angle=0.0):
        self.origin = tuple(origin)
        self.angle = angle  # radianes

    def to_world(self, p):
        c, s = math.cos(self.angle), math.sin(self.angle)
        return (self.origin[0] + p[0] * c - p[1] * s, self.origin[1] + p[0] * s + p[1] * c)

    def to_ucs(self, p):
        x, y = p[0] - self.origin[0], p[1] - self.origin[1]
        c, s = math.cos(-self.angle), math.sin(-self.angle)
        return (x * c - y * s, x * s + y * c)

    def dir_world(self, ang):
        return ang + self.angle

    def is_world(self):
        return abs(self.angle) < 1e-12 and abs(self.origin[0]) < 1e-12 and abs(self.origin[1]) < 1e-12


def parse_point(text, last=None, ucs=None, cursor=None, names=None, dynmode=False, length=None):
    """Devuelve (x, y) en coordenadas universales, o None si no es un punto.

    `length(texto, names)` convierte las DISTANCIAS (polares, relativas y directas) de la unidad
    activa (o la escrita: 2km, 15cm) a unidades del mapa. Las coordenadas absolutas no se convierten."""
    ucs = ucs or Ucs()
    length = length or parse_number
    t = (text or '').strip().replace(' ', '')
    if not t:
        return None
    if t == '@':
        return last
    rel = False
    if t.startswith('@'):
        rel = True
        t = t[1:]
    elif t.startswith('#'):
        t = t[1:]
    elif dynmode and last is not None and not t.startswith('*'):
        # con entrada dinámica, el segundo punto es relativo por defecto (como en AutoCAD)
        rel = ',' in t or '<' in t
    if t.startswith('*'):
        t = t[1:]
    if '<' in t:
        a, b = t.split('<', 1)
        d = length(a, names)
        ang = parse_angle(b, names)
        if d is None or ang is None:
            return None
        ang = ucs.dir_world(math.radians(ang))
        base = last if (rel and last is not None) else ucs.origin
        if not rel:
            base = ucs.origin
        return (base[0] + d * math.cos(ang), base[1] + d * math.sin(ang))
    if ',' in t:
        parts = t.split(',')
        if len(parts) < 2:
            return None
        num = length if (rel and last is not None) else parse_number
        x = num(parts[0], names)
        y = num(parts[1], names)
        if x is None or y is None:
            return None
        if rel and last is not None:
            c, s = math.cos(ucs.angle), math.sin(ucs.angle)
            return (last[0] + x * c - y * s, last[1] + x * s + y * c)
        return ucs.to_world((x, y))
    d = length(t, names)
    if d is not None and last is not None and cursor is not None:
        ang = math.atan2(cursor[1] - last[1], cursor[0] - last[0])
        return (last[0] + d * math.cos(ang), last[1] + d * math.sin(ang))
    return None


OSNAP_WORDS = {
    'FIN': 'END', 'END': 'END', 'ENDP': 'END', 'PFIN': 'END',
    'MED': 'MID', 'MID': 'MID', 'PMED': 'MID',
    'CEN': 'CEN', 'CENTRO': 'CEN',
    'CGE': 'GCE', 'GCE': 'GCE',
    'NOD': 'NOD', 'NODO': 'NOD',
    'CUA': 'QUA', 'QUA': 'QUA', 'CUADRANTE': 'QUA',
    'INT': 'INT', 'INTERSECCION': 'INT', 'INTERSECCIÓN': 'INT',
    'EXT': 'EXT', 'EXTENSION': 'EXT', 'EXTENSIÓN': 'EXT',
    'INS': 'INS', 'INSERCION': 'INS', 'INSERCIÓN': 'INS',
    'PER': 'PER', 'PERPENDICULAR': 'PER',
    'TAN': 'TAN', 'TANGENTE': 'TAN',
    'CER': 'NEA', 'NEA': 'NEA', 'CERCANO': 'NEA',
    'APP': 'INT', 'FIC': 'INT',
    'PAR': 'PAR', 'PARALELO': 'PAR',
    'NIN': 'NON', 'NON': 'NON', 'NINGUNO': 'NON', 'NONE': 'NON',
}
SPECIAL_POINT_WORDS = {'DESDE': 'FROM', 'FROM': 'FROM', 'FRO': 'FROM', 'M2P': 'M2P', 'MTP': 'M2P', 'TT': 'TT',
                       'RT': 'TT', 'RASTREO': 'TT'}
