"""Redes: Hidráulica (agua potable, alcantarillado, aguas lluvia, drenaje) y Eléctrica (líneas, postes, equipos).

Usa el mismo motor que la pestaña Urbano: las líneas se trazan por su eje (Arco, Radio, ÁNgulos rectos,
pinzamientos para curvar o alargar, doble clic para editar) y los equipos son símbolos que se colocan
con un clic (Escala, Girar, Alinear y pinzamiento de tamaño).

Las cañerías con pendiente se dibujan en el sentido del escurrimiento: de aguas arriba hacia aguas abajo.
Las flechas lo muestran y EDITARURBANO > Invertir lo da vuelta.
"""
import math

from . import COMMANDS, command
from . import urban as U
from ..core import entities as E
from ..core import geom as G

# ------------------------------------------------------------------ capas
U.LAYERS.update({
    'HID-AGUA-POTABLE': '#3b8bff', 'HID-ALCANTARILLADO': '#b5651d', 'HID-AGUAS-LLUVIA': '#26c6da',
    'HID-DRENAJE': '#4db6ac', 'HID-CANALES': '#4fc3f7', 'HID-ARTEFACTOS': '#90caf9',
    'ELE-BAJA-TENSION': '#ffb300', 'ELE-MEDIA-TENSION': '#ff5252', 'ELE-ALTA-TENSION': '#d500f9',
    'ELE-SUBTERRANEA': '#ff8a65', 'ELE-ACOMETIDAS': '#ffd54f', 'ELE-POSTES': '#e0e0e0', 'ELE-EQUIPOS': '#ffee58',
})

U.CHOICES.update({
    'material': ['PVC', 'HDPE', 'Cobre', 'Acero', 'Hormigón', 'Fierro fundido'],
    'revest': ['Hormigón', 'Tierra', 'Pasto', 'Enrocado'],
    'tension': ['BT', 'MT', 'AT'],
})
TENSION_NAMES = {'BT': 'baja tensión', 'MT': 'media tensión', 'AT': 'alta tensión'}
TENSION_LAYERS = {'BT': 'ELE-BAJA-TENSION', 'MT': 'ELE-MEDIA-TENSION', 'AT': 'ELE-ALTA-TENSION'}

ROT = ('rotulo', 'RÓtulo', 'dist0')
RAD = ('radio', 'Radio', 'dist0')
DIAM = ('diam', 'DIámetro', 'mm')
MAT = ('material', 'Material', 'choice')
PEND = ('pend', 'Pendiente', 'pct')

U.TYPES.update({
    'WATERPIPE': ('Agua potable', {'diam': 110, 'material': 'PVC', 'rotulo': 0.4, 'radio': 0.0}, [DIAM, MAT, ROT, RAD]),
    'SEWER': ('Alcantarillado', {'diam': 200, 'material': 'PVC', 'pend': 1.0, 'rotulo': 0.4, 'radio': 0.0},
              [DIAM, MAT, PEND, ROT, RAD]),
    'STORMPIPE': ('Aguas lluvia', {'diam': 400, 'material': 'HDPE', 'pend': 0.5, 'rotulo': 0.4, 'radio': 0.0},
                  [DIAM, MAT, PEND, ROT, RAD]),
    'SUBDRAIN': ('Dren', {'diam': 100, 'material': 'PVC', 'pend': 0.5, 'rotulo': 0.4, 'radio': 0.0},
                 [DIAM, MAT, PEND, ROT, RAD]),
    'DITCH': ('Canal', {'ancho': 0.6, 'revest': 'Hormigón', 'pend': 0.5, 'rotulo': 0.4, 'radio': 0.0, 'just': 'C'},
              [('ancho', 'Ancho', 'dist'), ('revest', 'REvestimiento', 'choice'), PEND, ROT, RAD]),
    'POWERLINE': ('Línea aérea', {'tension': 'BT', 'cond': 3, 'vano': 0.0, 'rotulo': 0.4, 'radio': 0.0},
                  [('tension', 'Tensión', 'choice'), ('cond', 'COnductores', 'int'), ('vano', 'Vano', 'dist0'), ROT, RAD]),
    'UGCABLE': ('Línea subterránea', {'tension': 'BT', 'cond': 3, 'ducto': 110, 'rotulo': 0.4, 'radio': 0.0},
                [('tension', 'Tensión', 'choice'), ('cond', 'COnductores', 'int'), ('ducto', 'DUcto', 'mm'), ROT, RAD]),
    'SERVICEDROP': ('Acometida', {'cond': 2, 'rotulo': 0.3, 'radio': 0.0}, [('cond', 'COnductores', 'int'), ROT, RAD]),
})
NET_LINEAR = ['WATERPIPE', 'SEWER', 'STORMPIPE', 'SUBDRAIN', 'DITCH', 'POWERLINE', 'UGCABLE', 'SERVICEDROP']
U.LINEAR.extend(t for t in NET_LINEAR if t not in U.LINEAR)
U.LENGTH_KEYS.extend(k for k in ('rotulo', 'vano') if k not in U.LENGTH_KEYS)
U.WIDTH_KEYS['DITCH'] = 'ancho'
U.FLOW_TYPES.update({'SEWER', 'STORMPIPE', 'SUBDRAIN', 'DITCH'})
U.SQUARE_TYPES.update(t for t in NET_LINEAR if t != 'DITCH')   # el canal usa Ancho (AN sería ambiguo)
U.PROMPT_NOTES.update({t: ' · Dibuje en el sentido del escurrimiento (aguas abajo).'
                       for t in ('SEWER', 'STORMPIPE', 'SUBDRAIN', 'DITCH')})


# ------------------------------------------------------------------ ayudas de geometría
def _labels(pts, text, h, layer, closed=False, side=1.0):
    """Rótulo paralelo al eje, legible, en el centro (y cada 50 m en tramos largos)."""
    if h <= 0 or not text:
        return []
    seq = pts + ([pts[0]] if closed else [])
    total = U._length(seq)
    if total <= 0:
        return []
    n = min(max(1, int(total // 50.0)), 200)     # tope: una red de muchos km no genera miles de textos
    out = []
    for i in range(n):
        p, u = U._point_at(seq, total * (i + 0.5) / n)
        nrm = (-u[1], u[0])
        rot = E.readable(math.degrees(math.atan2(u[1], u[0])))
        q = G.add(p, G.mul(nrm, side * h * 0.6))
        out.append((layer, 'text', (q, text, h, rot), {'justif': 'BC' if side > 0 else 'TC'}))
    return out


def _arrows(pts, size, layer, closed=False, step=20.0):
    """Flechas de escurrimiento a lo largo del eje, en el sentido del dibujo."""
    seq = pts + ([pts[0]] if closed else [])
    total = U._length(seq)
    if total <= 0 or size <= 0:
        return []
    n = min(max(1, int(total // step)), 500)
    out = []
    for i in range(n):
        tip, u = U._point_at(seq, total * (i + 0.5) / n + size / 2)
        nrm = (-u[1], u[0])
        back = G.sub(tip, G.mul(u, size))
        out.append((layer, 'line', [G.add(back, G.mul(nrm, size * 0.5)), tip, G.sub(back, G.mul(nrm, size * 0.5))], {}))
    return out


def _axis(pts, layer, closed, **attrs):
    seq = pts + ([pts[0]] if closed else [])
    return [(layer, 'line', seq, attrs)]


def _pct(v):
    return G.fmt(float(v), 2)


# ------------------------------------------------------------------ constructores
PIPES = {
    # tipo: (capa, prefijo del rótulo, tipo de línea, grosor mm)
    'WATERPIPE': ('HID-AGUA-POTABLE', 'AP', 'Continuous', 0.5),
    'SEWER': ('HID-ALCANTARILLADO', 'AS', 'Continuous', 0.6),
    'STORMPIPE': ('HID-AGUAS-LLUVIA', 'ALL', 'DASHED', 0.6),
    'SUBDRAIN': ('HID-DRENAJE', 'DREN', 'DASHED2', 0.4),
}


def _build_pipe(rec, pts, closed):
    tipo, P = rec['tipo'], rec['P']
    lay, pre, lt, gr = PIPES[tipo]
    out = _axis(pts, lay, closed, tipo_linea=lt, escala_tl=0.15, grosor=gr)
    text = '%s %s Ø%d' % (pre, P.get('material', ''), int(P.get('diam', 0)))
    if 'pend' in P:
        text += ' i=%s%%' % _pct(P['pend'])
        out += _arrows(pts, max(float(P.get('rotulo') or 0.4), 0.3) * 1.2, lay, closed)
    out += _labels(pts, text, float(P.get('rotulo') or 0.0), lay, closed)
    return out


def _build_ditch(rec, pts, closed):
    P = rec['P']
    lay = 'HID-CANALES'
    l, r = U._split(float(P['ancho']), P.get('just', 'C'))
    out = []
    res = U._band(pts, l, r, closed)
    if res:
        rings, poly = res
        out.append((lay, 'fill', poly, {'patron': 'SOLID', 'transparencia': 55}))
        for rg in rings:
            out.append((lay, 'ring', rg, {}))
    out += _arrows(pts, max(min(float(P['ancho']) * 0.6, 1.5), 0.2), lay, closed, step=15.0)
    text = 'CANAL %s b=%s i=%s%%' % (P.get('revest', ''), G.fmt(float(P['ancho']), 2), _pct(P.get('pend', 0)))
    h = float(P.get('rotulo') or 0.0)
    out += _labels(U._main(U._offset(pts, l, closed)) or pts, text, h, lay, closed)
    return out


def _build_power(rec, pts, closed):
    tipo, P = rec['tipo'], rec['P']
    ten = P.get('tension', 'BT')
    cond = int(P.get('cond', 1))
    h = float(P.get('rotulo') or 0.0)
    if tipo == 'POWERLINE':
        lay = TENSION_LAYERS.get(ten, 'ELE-BAJA-TENSION')
        out = _axis(pts, lay, closed, grosor={'BT': 0.35, 'MT': 0.5, 'AT': 0.7}.get(ten, 0.35))
        text = '%s aérea %dx' % (ten, cond)
        vano = float(P.get('vano') or 0.0)
        if vano > 0:
            out += _poles(pts, vano, closed)
            text += ' vano %s' % G.fmt(vano, 1)
    elif tipo == 'UGCABLE':
        out = _axis(pts, 'ELE-SUBTERRANEA', closed, tipo_linea='DASHED', escala_tl=0.15, grosor=0.4)
        text = '%s subt. %dx ducto Ø%d' % (ten, cond, int(P.get('ducto', 0)))
        lay = 'ELE-SUBTERRANEA'
    else:
        lay = 'ELE-ACOMETIDAS'
        out = _axis(pts, lay, closed, tipo_linea='DASHED2', escala_tl=0.1, grosor=0.25)
        text = 'Acometida %dx' % cond
    # marcas de conductores (rayitas cruzadas) en el centro, como en los planos eléctricos
    seq = pts + ([pts[0]] if closed else [])
    total = U._length(seq)
    if total > 0 and cond > 0 and tipo != 'UGCABLE':
        p, u = U._point_at(seq, total / 2)
        nrm = (-u[1], u[0])
        sz = max(h, 0.3) * 0.6
        for i in range(min(cond, 6)):
            c = G.add(p, G.mul(u, (i - (min(cond, 6) - 1) / 2) * sz * 0.5))
            d = G.norm(G.add(nrm, G.mul(u, 0.5)))
            out.append((lay, 'line', [G.sub(c, G.mul(d, sz)), G.add(c, G.mul(d, sz))], {}))
    out += _labels(pts, text, h, lay, closed, side=-1.0)
    return out


def _poles(pts, vano, closed):
    """Postes cada `vano` metros y en los extremos, a lo largo de la línea aérea."""
    seq = pts + ([pts[0]] if closed else [])
    total = U._length(seq)
    if total <= 0 or total / vano > 2000:
        return []
    out = []
    s = 0.0
    marks = []
    while s < total + 1e-6:
        marks.append(min(s, total))
        s += vano
    if not closed and total - marks[-1] > 1e-6:
        marks.append(total)
    for t in marks:
        p, _u = U._point_at(seq, t)
        out.append(('ELE-POSTES', 'ring', U._circle(p, 0.2, 16)[:-1], {}))
    return out


for _t in PIPES:
    U.BUILDERS[_t] = _build_pipe
U.BUILDERS['DITCH'] = _build_ditch
for _t in ('POWERLINE', 'UGCABLE', 'SERVICEDROP'):
    U.BUILDERS[_t] = _build_power


# ------------------------------------------------------------------ comandos de líneas
@command('WATERPIPE', ['AGUAPOTABLE', 'CANERIA', 'CAÑERIA', 'MATRIZAGUA'], es='AGUAPOTABLE',
         note='Cañería de agua potable por su eje: diámetro (mm), material y rótulo "AP PVC Ø110". Paramétrica: '
              'pinzamientos para curvar o alargar, doble clic para editar. AN = ángulos rectos.')
def WATERPIPE(ctx):
    yield from U.draw_linear(ctx, 'WATERPIPE')


@command('SEWER', ['ALCANTARILLADO', 'COLECTOR', 'AGUASSERVIDAS'], es='ALCANTARILLADO',
         note='Colector de aguas servidas: diámetro, material y pendiente (%), con flechas de escurrimiento. '
              'Se dibuja aguas abajo; EDITARURBANO > Invertir cambia el sentido.')
def SEWER(ctx):
    yield from U.draw_linear(ctx, 'SEWER')


@command('STORMPIPE', ['AGUASLLUVIA', 'COLECTORALL'], es='AGUASLLUVIA',
         note='Colector de aguas lluvia (línea de trazos): diámetro, material y pendiente, con flechas.')
def STORMPIPE(ctx):
    yield from U.draw_linear(ctx, 'STORMPIPE')


@command('SUBDRAIN', ['DREN', 'DRENAJE'], es='DREN',
         note='Dren subterráneo (tubo perforado): diámetro, material y pendiente, con flechas.')
def SUBDRAIN(ctx):
    yield from U.draw_linear(ctx, 'SUBDRAIN')


@command('DITCH', ['CANAL', 'CUNETA', 'ZANJA'], es='CANAL',
         note='Canal o cuneta abierta: ancho, revestimiento y pendiente, con relleno de agua y flechas.')
def DITCH(ctx):
    yield from U.draw_linear(ctx, 'DITCH')


@command('POWERLINE', ['LINEAAEREA', 'TENDIDO', 'CABLEADO'], es='LINEAAEREA',
         note='Tendido eléctrico aéreo: tensión (BT, MT, AT, cada una en su capa), número de conductores y, '
              'con Vano, postes cada cierta distancia.')
def POWERLINE(ctx):
    yield from U.draw_linear(ctx, 'POWERLINE')


@command('UGCABLE', ['LINEASUBTERRANEA', 'CABLESUBTERRANEO'], es='LINEASUBTERRANEA',
         note='Línea eléctrica subterránea (trazos): tensión, conductores y diámetro del ducto.')
def UGCABLE(ctx):
    yield from U.draw_linear(ctx, 'UGCABLE')


@command('SERVICEDROP', ['ACOMETIDA'], es='ACOMETIDA',
         note='Acometida: cable desde el poste o la cámara hasta el medidor de la casa.')
def SERVICEDROP(ctx):
    yield from U.draw_linear(ctx, 'SERVICEDROP')


# ------------------------------------------------------------------ símbolos
C = U._circle
R = U._rect


def _sym_manhole():
    return [C((0, 0), 0.6, 40), C((0, 0), 0.45, 32), [(-0.45, 0), (0.45, 0)], [(0, -0.45), (0, 0.45)]]


def _sym_inlet():
    out = [R(-0.5, -0.25, 0.5, 0.25)]
    for x in (-0.3, -0.1, 0.1, 0.3):
        out.append([(x, -0.2), (x, 0.2)])
    return out


def _sym_hydrant():
    out = [C((0, 0), 0.25, 24)]
    for a in (0, 90, 180):
        u = (math.cos(math.radians(a)), math.sin(math.radians(a)))
        n = (-u[1], u[0])
        p1, p2 = G.mul(u, 0.25), G.mul(u, 0.45)
        out.append([p1, p2])
        out.append([G.add(p2, G.mul(n, 0.1)), G.sub(p2, G.mul(n, 0.1))])
    return out


def _sym_valve():
    return [[(-0.4, -0.2), (0.4, 0.2), (0.4, -0.2), (-0.4, 0.2), (-0.4, -0.2)], [(0, 0), (0, 0.4)],
            [(-0.15, 0.4), (0.15, 0.4)]]


def _sym_wmeter():
    return [R(-0.3, -0.2, 0.3, 0.2), C((0, 0), 0.13, 20), [(0, 0), (0.09, 0.09)]]


def _sym_tank():
    return [C((0, 0), 2.5, 64), C((0, 0), 2.3, 64), [(-1.2, 0.3), (-0.6, 0.5), (0, 0.3), (0.6, 0.5), (1.2, 0.3)],
            [(-1.2, -0.3), (-0.6, -0.1), (0, -0.3), (0.6, -0.1), (1.2, -0.3)]]


def _sym_pump():
    return [C((0, 0), 0.4, 32), [(-0.2, -0.25), (0.3, 0), (-0.2, 0.25), (-0.2, -0.25)]]


def _sym_well():
    return [C((0, 0), 0.6, 40), C((0, 0), 0.25, 24), [(-0.6, 0), (-0.25, 0)], [(0.25, 0), (0.6, 0)],
            [(0, -0.6), (0, -0.25)], [(0, 0.25), (0, 0.6)]]


def _sym_septic():
    return [R(-1.5, -0.75, 1.5, 0.75), [(0.5, -0.75), (0.5, 0.75)], C((-0.9, 0), 0.25, 20), C((1.0, 0), 0.25, 20)]


def _sym_epole():
    return [C((0, 0), 0.15, 20), C((0, 0), 0.05, 12), [(0, -0.7), (0, 0.7)], [(-0.12, -0.7), (0.12, -0.7)],
            [(-0.12, 0.7), (0.12, 0.7)]]


def _sym_transformer():
    return [C((-0.22, 0), 0.4, 32), C((0.22, 0), 0.4, 32)]


def _sym_generator():
    wave = [(-0.3 + 0.6 * i / 24, 0.15 * math.sin(2 * math.pi * i / 24)) for i in range(25)]
    return [C((0, 0), 0.5, 40), wave, R(-0.75, -0.65, 0.75, 0.65)]


def _sym_source():
    return [C((0, 0), 0.5, 40), [(-0.08, -0.3), (-0.08, 0.3)], [(0.08, -0.15), (0.08, 0.15)],
            [(-0.5, 0), (-0.08, 0)], [(0.08, 0), (0.5, 0)], [(0.2, 0.25), (0.34, 0.25)], [(0.27, 0.18), (0.27, 0.32)]]


def _sym_panel():
    return [R(-0.4, -0.2, 0.4, 0.2), [(-0.4, -0.2), (0.4, 0.2)], [(-0.4, -0.2), (0.4, -0.2), (0.4, 0.2)]]


def _sym_emeter():
    return [R(-0.2, -0.2, 0.2, 0.2), C((0, 0), 0.14, 20), [(-0.07, -0.06), (-0.07, 0.06), (0, 0), (0.07, 0.06), (0.07, -0.06)]]


def _sym_substation():
    out = [R(-3, -2, 3, 2), R(-2.8, -1.8, 2.8, 1.8), C((-0.45, 0), 0.8, 40), C((0.45, 0), 0.8, 40)]
    for x in (-2.0, 2.0):
        out.append([(x, -1.8), (x, 1.8)])
    return out


def _sym_solar():
    out = [R(-1.0, -0.5, 1.0, 0.5)]
    for x in (-0.5, 0.0, 0.5):
        out.append([(x, -0.5), (x, 0.5)])
    out.append([(-1.0, 0), (1.0, 0)])
    return out


def _sym_ground():
    return [[(0, 0.5), (0, 0)], [(-0.35, 0), (0.35, 0)], [(-0.22, -0.12), (0.22, -0.12)], [(-0.1, -0.24), (0.1, -0.24)]]


def _sym_ebox():
    return [R(-0.4, -0.4, 0.4, 0.4), [(-0.4, -0.4), (0.4, 0.4)], [(-0.4, 0.4), (0.4, -0.4)]]


def _sym_guy():
    return [C((0, 0), 0.1, 12), [(0.1, 0), (2.0, 0)], [(1.75, 0.15), (2.0, 0), (1.75, -0.15)], R(1.9, -0.2, 2.3, 0.2)]


U.SYMBOLS.update({
    'MANHOLE': ('NET_CAMARA', 'HID-ARTEFACTOS', _sym_manhole, 'Cámara de inspección (Ø 1.2 m)'),
    'STORMINLET': ('NET_SUMIDERO', 'HID-AGUAS-LLUVIA', _sym_inlet, 'Sumidero de aguas lluvia (1.0 × 0.5 m)'),
    'HYDRANT': ('NET_GRIFO', 'HID-AGUA-POTABLE', _sym_hydrant, 'Grifo contra incendios'),
    'VALVE': ('NET_VALVULA', 'HID-AGUA-POTABLE', _sym_valve, 'Válvula'),
    'WATERMETER': ('NET_MEDIDOR_AGUA', 'HID-AGUA-POTABLE', _sym_wmeter, 'Medidor de agua (MAP)'),
    'WATERTANK': ('NET_ESTANQUE', 'HID-ARTEFACTOS', _sym_tank, 'Estanque de agua (Ø 5 m)'),
    'PUMP': ('NET_BOMBA', 'HID-ARTEFACTOS', _sym_pump, 'Bomba / planta elevadora'),
    'WELL': ('NET_POZO', 'HID-ARTEFACTOS', _sym_well, 'Pozo o captación de agua (Ø 1.2 m)'),
    'SEPTICTANK': ('NET_FOSA', 'HID-ALCANTARILLADO', _sym_septic, 'Fosa séptica (3 × 1.5 m)'),
    'EPOLE': ('NET_POSTE_ELEC', 'ELE-POSTES', _sym_epole, 'Poste eléctrico con cruceta'),
    'TRANSFORMER': ('NET_TRANSFORMADOR', 'ELE-EQUIPOS', _sym_transformer, 'Transformador'),
    'GENERATOR': ('NET_GENERADOR', 'ELE-EQUIPOS', _sym_generator, 'Generador / grupo electrógeno (1.5 × 1.3 m)'),
    'POWERSOURCE': ('NET_FUENTE', 'ELE-EQUIPOS', _sym_source, 'Fuente de energía (empalme, batería)'),
    'ELPANEL': ('NET_TABLERO', 'ELE-EQUIPOS', _sym_panel, 'Tablero eléctrico'),
    'ELMETER': ('NET_MEDIDOR_LUZ', 'ELE-EQUIPOS', _sym_emeter, 'Medidor eléctrico'),
    'SUBSTATION': ('NET_SUBESTACION', 'ELE-EQUIPOS', _sym_substation, 'Subestación eléctrica (6 × 4 m)'),
    'SOLARPANEL': ('NET_PANEL_SOLAR', 'ELE-EQUIPOS', _sym_solar, 'Panel solar (2 × 1 m)'),
    'GROUNDING': ('NET_TIERRA', 'ELE-EQUIPOS', _sym_ground, 'Puesta a tierra'),
    'ELBOX': ('NET_CAMARA_ELEC', 'ELE-SUBTERRANEA', _sym_ebox, 'Cámara eléctrica (0.8 × 0.8 m)'),
    'GUYWIRE': ('NET_TENSOR', 'ELE-POSTES', _sym_guy, 'Tensor o rienda de poste (2 m)'),
})


def _symbol_command(key, aliases, es):
    desc = U.SYMBOLS[key][3]

    def run(ctx):
        yield from U._place_symbol(ctx, key)
    run.__name__ = key
    command(key, aliases, es=es, note=desc + '. Se colocan varios seguidos; Girar o Alinear los orienta.')(run)
    COMMANDS[key].symbol = 'muro' if key in U.WALL_BACKED else 'libre'     # la ayuda explica cómo se coloca


for _k, _al, _es in (
        ('MANHOLE', ['CAMARA', 'CAMARAINSPECCION'], 'CÁMARA'),
        ('STORMINLET', ['SUMIDERO'], 'SUMIDERO'),
        ('HYDRANT', ['GRIFO', 'HIDRANTE'], 'GRIFO'),
        ('VALVE', ['VALVULA', 'VÁLVULA', 'LLAVE'], 'VÁLVULA'),
        ('WATERMETER', ['MEDIDORAGUA'], 'MEDIDORAGUA'),
        ('WATERTANK', ['ESTANQUE', 'TANQUE'], 'ESTANQUE'),
        ('PUMP', ['BOMBA'], 'BOMBA'),
        ('WELL', ['POZO', 'NORIA'], 'POZO'),
        ('SEPTICTANK', ['FOSASEPTICA', 'FOSA'], 'FOSASÉPTICA'),
        ('EPOLE', ['POSTEELECTRICO', 'POSTEELEC'], 'POSTEELÉCTRICO'),
        ('TRANSFORMER', ['TRANSFORMADOR', 'TRAFO'], 'TRANSFORMADOR'),
        ('GENERATOR', ['GENERADOR', 'GRUPOELECTROGENO'], 'GENERADOR'),
        ('POWERSOURCE', ['FUENTE', 'FUENTEPODER', 'BATERIA'], 'FUENTE'),
        ('ELPANEL', ['TABLERO', 'TABLEROELECTRICO'], 'TABLERO'),
        ('ELMETER', ['MEDIDORLUZ', 'MEDIDORELECTRICO'], 'MEDIDORLUZ'),
        ('SUBSTATION', ['SUBESTACION', 'SSEE'], 'SUBESTACIÓN'),
        ('SOLARPANEL', ['PANELSOLAR', 'FOTOVOLTAICO'], 'PANELSOLAR'),
        ('GROUNDING', ['TIERRA', 'PUESTATIERRA', 'MALLATIERRA'], 'TIERRA'),
        ('ELBOX', ['CAMARAELEC', 'CAMARAELECTRICA'], 'CÁMARAELÉCTRICA'),
        ('GUYWIRE', ['TENSOR', 'RIENDA'], 'TENSOR')):
    _symbol_command(_k, _al, _es)
