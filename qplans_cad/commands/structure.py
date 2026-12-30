"""Estructura: muros de hormigón, pilares, vigas, losas, vacíos, fundaciones, ejes, enfierradura y secciones.

Usa el mismo motor que Urbano: los muros, vigas, cimientos y barras se trazan por su eje; el resto se coloca con
puntos. Todo se edita con doble clic, pinzamientos o EDITARURBANO, y sigue al mover, copiar, girar o reflejar.
Los pilares y muros de hormigón mandan en los encuentros: los demás muros llegan hasta su cara (walls.py).
Las secciones se rotulan en centímetros y las barras en milímetros, como es habitual en planos de estructura.
"""
import math
import re

from . import command
from . import urban as U
from . import walls as W
from . import networks as N
from . import _plan as X
from ..core import geom as G
from ..engine.requests import GetPoint, GetKeyword, GetString

U.LAYERS.update({
    'EST-MUROS-HA': '#ef9a9a', 'EST-PILARES': '#ff8a80', 'EST-VIGAS': '#ffcc80', 'EST-LOSAS': '#b0bec5',
    'EST-VACIOS': '#90a4ae', 'EST-FUNDACIONES': '#bcaaa4', 'EST-EJES': '#f06292', 'EST-ENFIERRADURA': '#ff5252',
    'EST-DETALLES': '#e0e0e0',
})
U.CHOICES.update({
    'trama': ['Sólido', 'Hormigón', 'Achurado', 'Ninguna'], 'forma': ['Rectangular', 'Circular', 'Ele'],
    'clase': ['Viga', 'Invertida', 'Cadena', 'Dintel'], 'sentido': ['Una dirección', 'Dos direcciones', 'Ninguno'],
    'extremo': ['Inicio', 'Final', 'Ambos']})
U.LENGTH_KEYS.extend(k for k in ('largo', 'alto', 'ala', 'sobrecim', 'burbuja', 'gancho', 'recub', 'paso')
                     if k not in U.LENGTH_KEYS)
U.ZERO_IS_NO.update({'sobrecim', 'gancho', 'paso'})
U.HINTS.update({
    'ala': 'Espesor de las alas (solo en pilares en L)', 'recub': 'Recubrimiento',
    'sobrecim': 'Ancho del sobrecimiento (0 = sin sobrecimiento)', 'burbuja': 'Diámetro del círculo',
    'gancho': 'Largo del gancho en cada extremo (0 = sin gancho)',
    'paso': 'Separación entre barras (0 = rotular por cantidad)',
})

_MARK = ('marca', 'Marca', 'text')
_LAB = ('rotulo', 'RÓtulo', 'dist0')
_RAD = ('radio', 'Radio', 'dist0')
_TRAMA = ('trama', 'Trama', 'choice')


def concrete_fill(P):
    return {'S': {'patron': 'SOLID', 'transparencia': 25}, 'H': {'patron': 'AR-CONC', 'escala_pat': 0.008},
            'A': {'patron': 'ANSI31', 'escala_pat': 0.02}}.get(str(P.get('trama', 'Sólido')).upper()[0])


def _c(P, key, default):
    """Inicial de la opción elegida en una lista."""
    return str(P.get(key) or default).upper()[0]


def cm(v):
    return G.fmt(float(v) * 100, 1)


def _join(*parts):
    return ' '.join(str(p) for p in parts if p)


def _label(layer, pts, txt, P, closed, offset):
    """Rótulo a lo largo del borde izquierdo del elemento."""
    edge = U._main(U._offset(pts, offset, closed)) or pts
    return N._labels(edge, txt, float(P.get('rotulo') or 0.0), layer, closed)


def _band(P, pts, closed, key='ancho'):
    l, r = U._split(float(P[key]), P.get('just', 'C'))
    return l, r, U._band(pts, l, r, closed)


# ------------------------------------------------------------------ elementos por su eje
U.TYPES.update({
    'RCWALL': ('Muro de hormigón', {'esp': 0.20, 'just': 'C', 'trama': 'Sólido', 'radio': 0.0},
               [('esp', 'Espesor', 'dist'), ('just', 'Justificación', 'just'), _RAD, _TRAMA]),
    'BEAM': ('Viga', {'ancho': 0.20, 'alto': 0.50, 'clase': 'Viga', 'marca': 'V1', 'rotulo': 0.15, 'just': 'C',
                      'radio': 0.0},
             [('ancho', 'Ancho', 'dist'), ('alto', 'ALto', 'dist'), ('clase', 'Tipo', 'choice'), _MARK, _LAB,
              ('just', 'Justificación', 'just'), _RAD]),
    'STRIPFOOTING': ('Cimiento corrido', {'ancho': 0.50, 'alto': 0.60, 'sobrecim': 0.20, 'marca': '', 'rotulo': 0.15,
                                          'just': 'C', 'radio': 0.0},
                     [('ancho', 'Ancho', 'dist'), ('alto', 'ALto', 'dist'), ('sobrecim', 'SObrecimiento', 'dist0'),
                      _MARK, _LAB, ('just', 'Justificación', 'just'), _RAD]),
    'REBAR': ('Barra', {'cant': 4, 'diam': 12, 'paso': 0.0, 'gancho': 0.0, 'marca': '', 'rotulo': 0.10, 'radio': 0.0,
                        'lado': 1},
              [('cant', 'CAntidad', 'int'), ('diam', 'DIámetro', 'mm'), ('paso', 'Paso', 'dist0'),
               ('gancho', 'Gancho', 'dist0'), _MARK, _LAB, _RAD]),
})
_LINES = ['RCWALL', 'BEAM', 'STRIPFOOTING', 'REBAR']
U.LINEAR.extend(t for t in _LINES if t not in U.LINEAR)
U.SQUARE_TYPES.update(_LINES)
U.SMOOTH_DEFAULT.update({'RCWALL': 0.5, 'BEAM': 0.5, 'STRIPFOOTING': 0.5, 'REBAR': 0.05})
U.WIDTH_KEYS.update({'RCWALL': 'esp', 'BEAM': 'ancho', 'STRIPFOOTING': 'ancho'})
U.ADJOIN_TYPES.add('RCWALL')
U.NOT_CLOSABLE.add('REBAR')
U.RELABEL.update({'BEAM', 'STRIPFOOTING', 'REBAR'})
W.RANK['RCWALL'] = 3
W.WALL_LAYER['RCWALL'] = 'EST-MUROS-HA'
W.WALL_FILL['RCWALL'] = concrete_fill


def _build_rcwall(rec, pts, closed):
    _l, _r, res = _band(rec['P'], pts, closed, 'esp')
    if not res:
        return []
    fill = concrete_fill(rec['P'])
    out = [('EST-MUROS-HA', 'fill', res[1], fill)] if fill else []
    return out + [('EST-MUROS-HA', 'ring', rg, {}) for rg in res[0]]


def _build_beam(rec, pts, closed):
    P = rec['P']
    lay = 'EST-VIGAS'
    l, _r, res = _band(P, pts, closed)
    if not res:
        return []
    kind = _c(P, 'clase', 'Viga')
    # la viga va sobre el plano de corte: en trazos. La invertida se ve desde arriba: línea continua
    style = {'I': {}, 'C': {'tipo_linea': 'DASHDOT', 'escala_tl': 0.02}}.get(kind, X.HID)
    pre = {'I': 'V.I.', 'C': 'CAD.', 'D': 'DINTEL'}.get(kind)
    txt = _join(pre, P.get('marca'), '%s/%s' % (cm(P['ancho']), cm(P['alto'])))
    return [(lay, 'ring', rg, dict(style)) for rg in res[0]] + _label(lay, pts, txt, P, closed, l)


def _build_strip(rec, pts, closed):
    P = rec['P']
    lay = 'EST-FUNDACIONES'
    l, r, res = _band(P, pts, closed)
    if not res:
        return []
    out = [(lay, 'ring', rg, dict(X.HID)) for rg in res[0]]
    s = min(float(P.get('sobrecim') or 0.0), l + r)
    if s > 0:
        m = (l - r) / 2                     # centrado en el cimiento, también si está justificado a un lado
        inner = U._band(pts, m + s / 2, s / 2 - m, closed)
        if inner:
            out += [(lay, 'ring', rg, {}) for rg in inner[0]]
    txt = _join(P.get('marca') or 'C.C.', '%s×%s' % (cm(P['ancho']), cm(P['alto'])))
    return out + _label(lay, pts, txt, P, closed, l)


def _build_rebar(rec, pts, closed):
    P = rec['P']
    lay = 'EST-ENFIERRADURA'
    k = float(P.get('gancho') or 0.0)
    line = list(pts)
    if k > 0:
        k *= 1 if P.get('lado', 1) >= 0 else -1
        a, b = G.perp(G.norm(G.sub(pts[1], pts[0]))), G.perp(G.norm(G.sub(pts[-1], pts[-2])))
        line = [G.add(pts[0], G.mul(a, k))] + line + [G.add(pts[-1], G.mul(b, k))]
    d, step = int(P.get('diam', 12)), float(P.get('paso') or 0.0)
    q = 'Ø%d@%s' % (d, cm(step)) if step > 0 else '%dØ%d' % (int(P.get('cant', 1)), d)
    txt = _join(P.get('marca'), q, 'L=%s' % cm(U._length(line)))
    return [(lay, 'line', line, {'grosor': 0.5})] + N._labels(pts, txt, float(P.get('rotulo') or 0.0), lay, False)


U.BUILDERS.update(RCWALL=_build_rcwall, BEAM=_build_beam, STRIPFOOTING=_build_strip, REBAR=_build_rebar)


# ------------------------------------------------------------------ pilares, zapatas y secciones
def column_ring(rec):
    P, f = rec['P'], X.Frame(rec)
    a, b = float(P['ancho']), float(P['largo'])
    kind = _c(P, 'forma', 'R')
    if kind == 'C':
        return [f(a / 2 * math.cos(math.pi * i / 18), a / 2 * math.sin(math.pi * i / 18)) for i in range(36)]
    x, y = a / 2, b / 2
    if kind == 'E':
        t = float(P.get('ala') or 0.0)
        if 0 < t < min(a, b) - 1e-9:
            # en el orden en que la reflexión conserva la L: el ala corta siempre a lo largo de la dirección
            s = 1 if P.get('lado', 1) >= 0 else -1
            return f.pts([(-x, -y * s), (x, -y * s), (x, (-y + t) * s), (-x + t, (-y + t) * s), (-x + t, y * s), (-x, y * s)])
    return f.rect(-x, -y, x, y)


def _build_column(rec, _pts, _closed):
    P, f = rec['P'], X.Frame(rec)
    lay = 'EST-PILARES'
    ring = column_ring(rec)
    fill = concrete_fill(P)
    out = [(lay, 'fill', W.polygon(ring), fill)] if fill else []
    out.append((lay, 'ring', ring, {'grosor': 0.35}))
    h = float(P.get('rotulo') or 0.0)
    if h > 0:
        circ = _c(P, 'forma', 'R') == 'C'
        size = 'Ø%s' % cm(P['ancho']) if circ else '%s/%s' % (cm(P['ancho']), cm(P['largo']))
        y = float(P['ancho' if circ else 'largo']) / 2
        out.append(X.text(lay, f(float(P['ancho']) / 2 + h * 0.5, y + h * 0.5), _join(P.get('marca'), size), h, f.deg, 'BL'))
    return out


def _build_footing(rec, _pts, _closed):
    P, f = rec['P'], X.Frame(rec)
    lay = 'EST-FUNDACIONES'
    x, y = float(P['ancho']) / 2, float(P['largo']) / 2
    out = [(lay, 'ring', f.rect(-x, -y, x, y), dict(X.HID))]
    h = float(P.get('rotulo') or 0.0)
    if h > 0:
        txt = _join(P.get('marca'), '%s×%s×%s' % (cm(P['ancho']), cm(P['largo']), cm(P['alto'])))
        out.append(X.text(lay, f(0, -y - h * 0.6), txt, h, f.deg, 'TC'))
    return out


def _build_section(rec, _pts, _closed):
    """Sección transversal de viga o pilar, a tamaño real: hormigón, estribo, barras y rótulos."""
    P, f = rec['P'], X.Frame(rec)
    b, a = float(P['ancho']), float(P['alto'])
    c = min(float(P['recub']), b / 3, a / 3)
    lay, bars = 'EST-DETALLES', 'EST-ENFIERRADURA'
    out = [(lay, 'ring', f.rect(0, 0, b, a), {'grosor': 0.35}),
           (bars, 'ring', f.rect(c, c, b - c, a - c), {'grosor': 0.35})]
    d = int(P['diam']) / 1000.0
    off = min(c + int(P['destribo']) / 1000.0 + d / 2, b / 2, a / 2)

    def row(n, y):
        for x in [b / 2] if n == 1 else [off + (b - 2 * off) * i / (n - 1) for i in range(n)]:
            ring = [f(x + d / 2 * math.cos(math.pi * k / 8), y + d / 2 * math.sin(math.pi * k / 8)) for k in range(16)]
            out.append((bars, 'fill', W.polygon(ring), {'patron': 'SOLID'}))
            out.append((bars, 'ring', ring, {}))
    sup, inf = int(P['sup']), int(P['inf'])
    row(sup, a - off)
    row(inf, off)
    h = float(P.get('rotulo') or 0.0)
    if h > 0:
        g = h * 0.6
        out += [X.text(bars, f(b + g, a - off), '%dØ%d' % (sup, int(P['diam'])), h, f.deg, 'ML'),
                X.text(bars, f(b + g, a / 2), 'EØ%d@%s' % (int(P['destribo']), cm(P['paso'])), h, f.deg, 'ML'),
                X.text(bars, f(b + g, off), '%dØ%d' % (inf, int(P['diam'])), h, f.deg, 'ML'),
                X.text(lay, f(b / 2, -g), _join(P.get('marca'), '%s/%s' % (cm(b), cm(a))), h, f.deg, 'TC')]
    return out


X.register_free('COLUMN', 'Pilar', {'forma': 'Rectangular', 'ancho': 0.30, 'largo': 0.30, 'ala': 0.15, 'trama': 'Sólido',
                                    'marca': 'P1', 'rotulo': 0.15, 'lado': 1},
                [('forma', 'Forma', 'choice'), ('ancho', 'Ancho', 'dist'), ('largo', 'Largo', 'dist'),
                 ('ala', 'ALas', 'dist'), _TRAMA, _MARK, _LAB], _build_column,
                X.grips_dir(reach=lambda r: max(float(r['P']['ancho']), 0.2)))
W.SOLIDS['COLUMN'] = column_ring
X.register_free('FOOTING', 'Zapata', {'ancho': 1.20, 'largo': 1.20, 'alto': 0.40, 'marca': 'Z1', 'rotulo': 0.15},
                [('ancho', 'Ancho', 'dist'), ('largo', 'Largo', 'dist'), ('alto', 'ALto', 'dist'), _MARK, _LAB],
                _build_footing, X.grips_dir(reach=lambda r: float(r['P']['ancho']) / 2))
X.register_free('RCSECTION', 'Sección', {'ancho': 0.20, 'alto': 0.50, 'recub': 0.025, 'sup': 2, 'inf': 3, 'diam': 16,
                                         'destribo': 8, 'paso': 0.20, 'marca': 'V1', 'rotulo': 0.05},
                [('ancho', 'Ancho', 'dist'), ('alto', 'ALto', 'dist'), ('recub', 'REcubrimiento', 'dist'),
                 ('sup', 'SUperiores', 'int'), ('inf', 'Inferiores', 'int'), ('diam', 'DIámetro', 'mm'),
                 ('destribo', 'Estribo', 'mm'), ('paso', 'Paso', 'dist'), _MARK, _LAB], _build_section,
                X.grips_dir(reach=lambda r: float(r['P']['ancho'])))


# ------------------------------------------------------------------ losas y vacíos
def _ring_of(rec):
    return [tuple(v[:2]) for v in rec['v']]


def _centre(ring):
    g = W.polygon(ring)
    c = g.centroid()
    c = (c if g.contains(c) else g.pointOnSurface()).asPoint()
    return c.x(), c.y()


def _arrow2(p, u, length, size):
    """Flecha doble centrada en p (sentido de trabajo de la losa)."""
    n = G.perp(u)
    a, b = G.sub(p, G.mul(u, length / 2)), G.add(p, G.mul(u, length / 2))
    out = [[a, b]]
    for tip, s in ((a, 1), (b, -1)):
        base = G.add(tip, G.mul(u, s * size))
        out.append([G.add(base, G.mul(n, size * 0.4)), tip, G.sub(base, G.mul(n, size * 0.4))])
    return out


def _build_slab(rec, _pts, _closed):
    P, ring = rec['P'], _ring_of(rec)
    lay = 'EST-LOSAS'
    if len(ring) < 3:
        return []
    out = [(lay, 'ring', ring, {})]
    c = _centre(ring)
    # ejes de la losa: el del lado más largo y su perpendicular. La luz menor es la que trabaja
    i = max(range(len(ring)), key=lambda k: G.dist(ring[k], ring[(k + 1) % len(ring)]))
    u = G.norm(G.sub(ring[(i + 1) % len(ring)], ring[i]))
    n = G.perp(u)
    ext = [max(G.dot(q, d) for q in ring) - min(G.dot(q, d) for q in ring) for d in (u, n)]
    if ext[0] < ext[1]:
        u, n, ext = n, u, ext[::-1]
    kind = _c(P, 'sentido', 'Una')
    h = float(P.get('rotulo') or 0.0)
    size = max(h, 0.1)
    for on, d, k in ((kind in 'UD', n, ext[1]), (kind == 'D', u, ext[0])):
        if on:
            out += [(lay, 'line', ln, {}) for ln in _arrow2(c, d, k * 0.6, size * 1.5)]
    if h > 0:
        deg = X.E.readable(math.degrees(math.atan2(u[1], u[0])))
        u = (math.cos(math.radians(deg)), math.sin(math.radians(deg)))
        q = G.add(c, G.add(G.mul(u, h * 0.8), G.mul(G.perp(u), h * 0.8)))
        out.append(X.text(lay, q, _join(P.get('marca'), 'e=%s' % cm(P['esp'])), h, deg, 'BL'))
    return out


def _build_shaft(rec, _pts, _closed):
    ring = _ring_of(rec)
    lay = 'EST-VACIOS'
    if len(ring) < 3:
        return []
    out = [(lay, 'ring', ring, {})]
    if len(ring) == 4:
        out += [(lay, 'line', [ring[0], ring[2]], dict(X.HID)), (lay, 'line', [ring[1], ring[3]], dict(X.HID))]
    h = float(rec['P'].get('rotulo') or 0.0)
    if h > 0 and rec['P'].get('nombre'):
        out.append(X.text(lay, _centre(ring), rec['P']['nombre'], h))
    return out


X.register_free('SLAB', 'Losa', {'esp': 0.15, 'sentido': 'Una dirección', 'marca': 'L1', 'rotulo': 0.20},
                [('esp', 'Espesor', 'dist'), ('sentido', 'SEntido', 'choice'), _MARK, _LAB], _build_slab, X.grips_ring())
X.register_free('SHAFT', 'Vacío', {'nombre': 'VACÍO', 'rotulo': 0.15}, [('nombre', 'Nombre', 'text'), _LAB],
                _build_shaft, X.grips_ring())
U.VERTEX_TYPES.update({'SLAB', 'SHAFT'})


# ------------------------------------------------------------------ ejes
def _build_gridline(rec, _pts, _closed):
    P = rec['P']
    lay = 'EST-EJES'
    a, b = tuple(rec['v'][0][:2]), tuple(rec['v'][1][:2])
    out = [(lay, 'line', [a, b], {'tipo_linea': 'CENTER', 'escala_tl': 0.05})]
    r = float(P['burbuja']) / 2
    u = G.norm(G.sub(b, a))
    where = _c(P, 'extremo', 'Inicio')
    for on, p, s in ((where in 'IA', a, -1), (where in 'FA', b, 1)):
        if on:
            c = G.add(p, G.mul(u, s * r))
            out.append((lay, 'ring', U._circle(c, r, 36)[:-1], {}))
            if P.get('marca'):
                out.append(X.text(lay, c, P['marca'], r * (0.9 if len(P['marca']) < 3 else 0.6)))
    return out


X.register_free('GRIDLINE', 'Eje', {'marca': '1', 'burbuja': 0.60, 'extremo': 'Inicio'},
                [_MARK, ('burbuja', 'Diámetro', 'dist'), ('extremo', 'Círculo en', 'choice')], _build_gridline,
                X.grips_two())


# ------------------------------------------------------------------ comandos
@command('RCWALL', ['MUROHORMIGON', 'MUROHA', 'MUROESTRUCTURAL'], es='MUROHORMIGÓN',
         note='Muro de hormigón armado por su eje. En los encuentros manda sobre MURO y TABIQUE, que llegan a su cara. '
              'Acepta PUERTA, VENTANA y VANO.')
def RCWALL(ctx):
    yield from U.draw_linear(ctx, 'RCWALL')


@command('COLUMN', ['PILAR', 'PILARES', 'COLUMNA'], es='PILAR',
         note='Pilar rectangular, circular o en L; un clic por pilar, con marca que avanza sola. Corta los muros que lo tocan.')
def COLUMN(ctx):
    yield from X.draw_point(ctx, 'COLUMN', 'Precise centro del pilar', mark=True)


@command('BEAM', ['VIGA', 'VIGAS'], es='VIGA',
         note='Viga por su eje con rótulo «V1 20/50» (ancho/alto en cm). Tipo: Viga (en trazos), Invertida (continua), '
              'Cadena y Dintel. La marca avanza sola.')
def BEAM(ctx):
    yield from U.draw_linear(ctx, 'BEAM')


U.EDIT_EXTRA['REBAR'] = {'LAdo de los ganchos': X.flip('lado')}
U.AFTER_DRAW['BEAM'] = lambda ctx, P: X.advance(ctx, 'BEAM', dict(P))


@command('SLAB', ['LOSA', 'LOSAS'], es='LOSA',
         note='Losa por vértices, rectángulo o clic dentro de un recinto: marca, espesor y sentido de trabajo '
              '(la flecha va en la luz menor).')
def SLAB(ctx):
    inst = yield from X.draw_region(ctx, 'SLAB')
    if inst:
        X.advance(ctx, 'SLAB')


@command('SHAFT', ['VACIO', 'PASADALOSA'], es='VACÍO',
         note='Vacío, shaft o pasada de losa: contorno con diagonales y nombre.')
def SHAFT(ctx):
    yield from X.draw_region(ctx, 'SHAFT')


@command('STRIPFOOTING', ['CIMIENTO', 'CIMIENTOS', 'ZAPATACORRIDA'], es='CIMIENTO',
         note='Cimiento corrido por su eje, con el sobrecimiento encima y rótulo ancho×alto en cm.')
def STRIPFOOTING(ctx):
    yield from U.draw_linear(ctx, 'STRIPFOOTING')


@command('FOOTING', ['ZAPATA', 'ZAPATAS'], es='ZAPATA',
         note='Zapata aislada: un clic en el centro del pilar. Rótulo «Z1 120×120×40» en cm; la marca avanza sola.')
def FOOTING(ctx):
    yield from X.draw_point(ctx, 'FOOTING', 'Precise centro de la zapata', mark=True)


@command('GRIDLINE', ['EJEESTRUCTURAL', 'EJECONSTRUCTIVO'], es='EJEESTRUCTURAL',
         note='Eje del plano con su círculo y marca (1, 2, 3... o A, B, C...): dos puntos por eje; la marca avanza sola.')
def GRIDLINE(ctx):
    yield from X.draw_two(ctx, 'GRIDLINE', 'Precise inicio del eje (lado del círculo)', 'Precise final del eje',
                          repeat=True, mark=True)


@command('REBAR', ['ENFIERRADURA', 'FIERRO', 'ARMADURA'], es='ENFIERRADURA',
         note='Barra de acero por su recorrido, con rótulo «4Ø12 L=320» o, con Paso, «Ø10@20 L=320» (largo en cm, '
              'con ganchos incluidos).')
def REBAR(ctx):
    yield from U.draw_linear(ctx, 'REBAR')


@command('RCSECTION', ['SECCIONHA', 'DETALLEVIGA', 'DETALLEPILAR'], es='SECCIÓNHA',
         note='Sección de viga o pilar a tamaño real: estribo, barras superiores e inferiores y rótulos.')
def RCSECTION(ctx):
    yield from X.draw_point(ctx, 'RCSECTION', 'Precise esquina inferior izquierda de la sección', mark=True)


def parse_spacings(s):
    """'3x4 2.5 4' -> [4, 4, 4, 2.5, 4] en unidades del mapa. Lanza ValueError si algo no se entiende."""
    from ..core import units
    out = []
    for tok in re.split(r'[\s;]+', (s or '').strip()):
        if not tok:
            continue
        m = re.match(r'^(\d+)[xX*](.+)$', tok)
        n, val = (int(m.group(1)), m.group(2)) if m else (1, tok)
        v = float(val.replace(',', '.')) * units.factor()
        if not (0 < v < 1e6) or not 0 < n <= 200:
            raise ValueError(tok)
        out += [v] * n
    return out


def _ask_spacings(ctx, prompt, var, default):
    while True:
        s = yield GetString(prompt, default=ctx.var(var, default), spaces=True)
        try:
            r = parse_spacings(s)
        except ValueError:
            r = None
        if r:
            ctx.set_var(var, s)
            return r
        ctx.msg('Escriba las separaciones separadas por espacios; 3x4 son tres de 4. Ejemplo: 4 3.5 2x3')


@command('AXISGRID', ['MALLAEJES', 'GRILLAEJES'], es='MALLAEJES',
         note='Malla de ejes 1, 2, 3... y A, B, C... a partir de las separaciones («4 3.5 2x3»), con pilares en las '
              'intersecciones si se quiere.')
def AXISGRID(ctx):
    dx = yield from _ask_spacings(ctx, 'Separaciones entre ejes verticales', 'EJES_X', '4 4 3')
    dy = yield from _ask_spacings(ctx, 'Separaciones entre ejes horizontales', 'EJES_Y', '3 4')
    marks = yield GetKeyword('Ejes verticales con', options=['Números', 'Letras'], default='Números')
    cols = yield GetKeyword('¿Colocar pilares en las intersecciones?', options=['Sí', 'No'], default='No')
    P = U.current_params(ctx, 'GRIDLINE')
    xs, ys = [0.0], [0.0]
    for d in dx:
        xs.append(xs[-1] + d)
    for d in dy:
        ys.append(ys[-1] + d)
    out = max(1.0, float(P['burbuja']) * 2)
    mx0, my0 = ('1', 'A') if str(marks).upper().startswith('N') else ('A', '1')

    def lines(o):
        mx, my, r = mx0, my0, []
        for x in xs:
            r.append((mx, (o[0] + x, o[1] + ys[-1] + out), (o[0] + x, o[1] - out)))
            mx = X.next_mark(mx)
        for y in ys:
            r.append((my, (o[0] - out, o[1] + y), (o[0] + xs[-1] + out, o[1] + y)))
            my = X.next_mark(my)
        return r
    o = yield GetPoint('Precise la intersección de los primeros ejes (abajo a la izquierda)', rubber=False,
                       preview=lambda q: [[a, b] for _m, a, b in lines(q)])
    for m, a, b in lines(o):
        X.put(ctx, 'GRIDLINE', [a, b], dict(P, marca=m, extremo='Inicio'))
    insts = set()
    if str(cols).upper().startswith('S'):
        Q = U.current_params(ctx, 'COLUMN')
        for y in ys:
            for x in xs:
                c = (o[0] + x, o[1] + y)
                insts.add(U.create(ctx, {'tipo': 'COLUMN', 'v': [X.vert(c), X.vert((c[0] + 1, c[1]))], 'closed': False,
                                         'P': dict(Q)})[0])
                Q['marca'] = X.next_mark(Q.get('marca'))
        U.save_params(ctx, 'COLUMN', Q)
    ctx.msg('Malla de %d × %d ejes%s.' % (len(xs), len(ys), ' con %d pilares' % len(insts) if insts else ''))
