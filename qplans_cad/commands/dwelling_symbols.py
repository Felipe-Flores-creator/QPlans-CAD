"""Símbolos de Vivienda: artefactos de baño y cocina, muebles e instalaciones interiores, a tamaño real.

Cada dibujo es una lista de polilíneas en metros con la espalda en y = 0, creciendo hacia +y: cerca de un muro se
apoya solo contra él (urban._place_symbol). Se colocan, escalan y giran igual que los de Urbano e Hidráulica.
"""
import math

from . import urban as U
from . import networks as N
from . import dwelling  # noqa: F401  (registra las capas VIV-*)

C, R = U._circle, U._rect


def _ell(cx, cy, rx, ry, n=40, a0=0.0, a1=360.0):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def _round(x0, y0, x1, y1, r, n=6):
    """Rectángulo de esquinas redondeadas."""
    out = []
    for cx, cy, a in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        out += _ell(cx, cy, r, r, n, a, a + 90)
    return out + [out[0]]


# ------------------------------------------------------------------ baño
def _wc():
    return [_round(-0.19, 0, 0.19, 0.18, 0.03), _ell(0, 0.42, 0.18, 0.25), _ell(0, 0.43, 0.12, 0.17), C((0, 0.09), 0.025, 12)]


def _bidet():
    return [_ell(0, 0.28, 0.18, 0.28), _ell(0, 0.30, 0.12, 0.19), C((0, 0.07), 0.025, 12), C((0, 0.30), 0.02, 12)]


def _basin():
    return [_round(-0.275, 0, 0.275, 0.45, 0.08), _ell(0, 0.24, 0.20, 0.15), C((0, 0.22), 0.02, 12), [(0, 0.04), (0, 0.14)]]


def _vanity():
    return [R(-0.45, 0, 0.45, 0.5), _ell(0, 0.27, 0.22, 0.16), C((0, 0.25), 0.02, 12), [(0, 0.05), (0, 0.16)]]


def _bathtub():
    return [R(-0.75, 0, 0.75, 0.7), _round(-0.69, 0.06, 0.69, 0.64, 0.2), C((-0.55, 0.35), 0.03, 12)]


def _shower():
    return [R(-0.4, 0, 0.4, 0.8), R(-0.36, 0.04, 0.36, 0.76), [(-0.36, 0.04), (0.36, 0.76)], [(-0.36, 0.76), (0.36, 0.04)],
            C((0, 0.4), 0.04, 16)]


# ------------------------------------------------------------------ cocina y lavandería
def _ksink():
    return [R(-0.5, 0, 0.5, 0.5), _round(-0.46, 0.08, -0.02, 0.44, 0.05), C((-0.24, 0.26), 0.03, 12),
            C((-0.24, 0.04), 0.02, 12)] + [[(x, 0.1), (x, 0.42)] for x in (0.08, 0.16, 0.24, 0.32, 0.40)]


def _cooktop():
    out = [R(-0.3, 0, 0.3, 0.6)]
    for x, y, r in ((-0.14, 0.2, 0.09), (0.14, 0.2, 0.07), (-0.14, 0.43, 0.07), (0.14, 0.43, 0.09)):
        out += [C((x, y), r, 24), C((x, y), r * 0.45, 16)]
    return out + [C((x, 0.565), 0.015, 8) for x in (-0.15, -0.05, 0.05, 0.15)]


def _fridge():
    return [R(-0.35, 0, 0.35, 0.7), [(-0.35, 0.64), (0.35, 0.64)], [(-0.28, 0.7), (-0.28, 0.74), (-0.08, 0.74), (-0.08, 0.7)],
            [(-0.35, 0), (0.35, 0.64)]]


def _washer():
    return [R(-0.3, 0, 0.3, 0.6), C((0, 0.28), 0.21, 32), C((0, 0.28), 0.05, 12), [(-0.3, 0.53), (0.3, 0.53)],
            C((0.2, 0.565), 0.02, 10)]


def _dishwasher():
    return [R(-0.3, 0, 0.3, 0.6), [(-0.3, 0.55), (0.3, 0.55)], [(-0.3, 0), (0.3, 0.55)], [(-0.3, 0.55), (0.3, 0)]]


def _laundry():
    return [R(-0.3, 0, 0.3, 0.5), _round(-0.25, 0.05, 0.25, 0.3, 0.04), C((0, 0.17), 0.025, 12)] + \
        [[(-0.22, y), (0.22, y)] for y in (0.35, 0.39, 0.43)]


def _heater():
    return [R(-0.2, 0, 0.2, 0.25), C((0, 0.125), 0.08, 20), [(-0.08, 0.125), (0.08, 0.125)], [(0, 0.045), (0, 0.205)]]


# ------------------------------------------------------------------ muebles
def _bed(w, pillows):
    x = w / 2
    out = [_round(-x, 0, x, 2.0, 0.05), [(-x, 0.55), (x, 0.55)], [(-x, 0.75), (x, 0.75)]]
    k = w / pillows
    for i in range(pillows):
        out.append(_round(-x + k * i + 0.08, 0.08, -x + k * (i + 1) - 0.08, 0.45, 0.06))
    return out


def _nightstand():
    return [R(-0.22, 0, 0.22, 0.4), C((0, 0.2), 0.11, 20), [(-0.11, 0.2), (0.11, 0.2)], [(0, 0.09), (0, 0.31)]]


def _sofa(seats, w):
    x = w / 2
    k = (w - 0.36) / seats
    out = [_round(-x, 0, x, 0.9, 0.08), [(-x + 0.18, 0.9), (-x + 0.18, 0.22), (x - 0.18, 0.22), (x - 0.18, 0.9)]]
    return out + [[(-x + 0.18 + k * i, 0.22), (-x + 0.18 + k * i, 0.9)] for i in range(1, seats)]


def _chair_at(x, y, deg):
    """Silla mirando a +y (con giro deg), respaldo atrás."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))

    def t(seq):
        return [(x + px * c - py * s, y + px * s + py * c) for px, py in seq]
    return [t(_round(-0.21, -0.2, 0.21, 0.2, 0.05)), t([(-0.21, -0.14), (0.21, -0.14)])]


def _table(w, d, per_side, heads=True):
    """Mesa con sillas metidas 5 cm bajo el borde."""
    k = 0.15
    out = [R(-w / 2, -d / 2, w / 2, d / 2)]
    for i in range(per_side):
        x = -w / 2 + w * (i + 0.5) / per_side
        out += _chair_at(x, -d / 2 - k, 0) + _chair_at(x, d / 2 + k, 180)
    if heads:
        out += _chair_at(-w / 2 - k, 0, -90) + _chair_at(w / 2 + k, 0, 90)
    return out


def _desk():
    return [R(-0.6, 0, 0.6, 0.6), R(0.2, 0.05, 0.55, 0.55), [(0.2, 0.3), (0.55, 0.3)]] + _chair_at(-0.2, 0.75, 180)


def _tvunit():
    return [R(-0.8, 0, 0.8, 0.4), R(-0.55, 0.12, 0.55, 0.18), [(0, 0.18), (0, 0.26)], [(-0.15, 0.26), (0.15, 0.26)]]


def _bookcase():
    return [R(-0.4, 0, 0.4, 0.3), [(-0.4, 0.05), (0.4, 0.05)]] + [[(x, 0.05), (x, 0.3)] for x in (-0.13, 0.13)]


def _coffee():
    return [_round(-0.5, -0.3, 0.5, 0.3, 0.06), _round(-0.44, -0.24, 0.44, 0.24, 0.04)]


# ------------------------------------------------------------------ instalaciones
def _half(r, n=16):
    return _ell(0, 0, r, r, n, 0, 180) + [(r, 0)]


def _outlet(n):
    top = 0.16 + 0.04 * (n - 1)
    return [_half(0.08), [(0, 0.08), (0, top)]] + [[(-0.06, 0.16 + 0.04 * i), (0.06, 0.16 + 0.04 * i)] for i in range(n)]


def _switch(n, two_way=False):
    """Círculo en el muro con una palanca por efecto; el de combinación lleva otra al lado opuesto."""
    out = [C((0, 0.05), 0.05, 20)]
    for i in range(n):
        for s in (1, -1) if two_way else (1,):
            a = math.radians(55 + 30 * i)
            u = (s * math.cos(a), math.sin(a))
            q = (u[0] * 0.24, 0.05 + u[1] * 0.24)
            out.append([(u[0] * 0.05, 0.05 + u[1] * 0.05), q, (q[0] + s * u[1] * 0.06, q[1] - s * u[0] * 0.06)])
    return out


def _lamp():
    k = 0.12 * math.sqrt(0.5)
    return [C((0, 0), 0.12, 28), [(-k, -k), (k, k)], [(-k, k), (k, -k)]]


def _walllamp():
    return [_half(0.12, 20), [(0, 0), (-0.085, 0.085)], [(0, 0), (0.085, 0.085)]]


def _tube():
    return [R(-0.6, -0.08, 0.6, 0.08), [(-0.55, 0), (0.55, 0)], [(-0.55, -0.05), (-0.55, 0.05)], [(0.55, -0.05), (0.55, 0.05)]]


def _data():
    return [[(-0.09, 0), (0.09, 0), (0, 0.16), (-0.09, 0)], [(0, 0.16), (0, 0.22)]]


def _intercom():
    return [R(-0.08, 0, 0.08, 0.2), C((0, 0.14), 0.035, 16), R(-0.04, 0.03, 0.04, 0.08)]


def _smoke():
    return [C((0, 0), 0.12, 28), C((0, 0), 0.04, 16), [(-0.12, 0), (-0.04, 0)], [(0.04, 0), (0.12, 0)]]


def _drain():
    return [R(-0.08, -0.08, 0.08, 0.08), C((0, 0), 0.06, 20), [(-0.06, 0), (0.06, 0)], [(0, -0.06), (0, 0.06)]]


def _tap():
    return [[(0, 0), (0, 0.12)], [(-0.05, 0.06), (0.05, 0.06)], C((0, 0.15), 0.03, 16)]


def _gastap():
    return [[(0, 0), (0, 0.05)], [(-0.06, 0.05), (0.06, 0.17), (0.06, 0.05), (-0.06, 0.17), (-0.06, 0.05)], [(0, 0.11), (0, 0.2)]]


def _radiator():
    return [R(-0.5, 0.03, 0.5, 0.13)] + [[(-0.5 + 0.1 * i, 0.03), (-0.5 + 0.1 * i, 0.13)] for i in range(1, 10)]


ART, MUE, ELE, ILU, DEB = 'VIV-ARTEFACTOS', 'VIV-MUEBLES', 'VIV-ELECTRICIDAD', 'VIV-ILUMINACION', 'VIV-CORRIENTES-DEBILES'
COC = 'VIV-COCINA'
# clave, bloque, capa, dibujo, descripción, alias, nombre en español, ¿se apoya en el muro?
SYMS = [
    ('TOILET', 'VIV_WC', ART, _wc, 'Inodoro (0.38 × 0.67 m)', ['INODORO', 'WC', 'EXCUSADO'], 'INODORO', True),
    ('BIDET', 'VIV_BIDE', ART, _bidet, 'Bidé (0.36 × 0.56 m)', ['BIDE'], 'BIDÉ', True),
    ('BASIN', 'VIV_LAVAMANOS', ART, _basin, 'Lavamanos (0.55 × 0.45 m)', ['LAVAMANOS', 'LAVATORIO'], 'LAVAMANOS', True),
    ('VANITY', 'VIV_VANITORIO', ART, _vanity, 'Vanitorio (0.90 × 0.50 m)', ['VANITORIO'], 'VANITORIO', True),
    ('BATHTUB', 'VIV_TINA', ART, _bathtub, 'Tina (1.50 × 0.70 m)', ['TINA', 'BANERA', 'BAÑERA'], 'TINA', True),
    ('SHOWER', 'VIV_DUCHA', ART, _shower, 'Receptáculo de ducha (0.80 × 0.80 m)', ['DUCHA', 'RECEPTACULO'], 'DUCHA', True),
    ('RADIATOR', 'VIV_RADIADOR', ART, _radiator, 'Radiador de calefacción (1.00 m)', ['RADIADOR'], 'RADIADOR', True),
    ('KITCHENSINK', 'VIV_LAVAPLATOS', COC, _ksink, 'Lavaplatos con secador (1.00 × 0.50 m)', ['LAVAPLATOS', 'FREGADERO'],
     'LAVAPLATOS', True),
    ('COOKTOP', 'VIV_COCINA', COC, _cooktop, 'Cocina de cuatro platos (0.60 × 0.60 m)', ['COCINA'], 'COCINA', True),
    ('FRIDGE', 'VIV_REFRIGERADOR', COC, _fridge, 'Refrigerador (0.70 × 0.70 m)', ['REFRIGERADOR', 'NEVERA'], 'REFRIGERADOR', True),
    ('DISHWASHER', 'VIV_LAVAVAJILLAS', COC, _dishwasher, 'Lavavajillas (0.60 × 0.60 m)', ['LAVAVAJILLAS'], 'LAVAVAJILLAS', True),
    ('WASHER', 'VIV_LAVADORA', COC, _washer, 'Lavadora o secadora (0.60 × 0.60 m)', ['LAVADORA', 'SECADORA'], 'LAVADORA', True),
    ('LAUNDRYTUB', 'VIV_LAVADERO', COC, _laundry, 'Lavadero (0.60 × 0.50 m)', ['LAVADERO'], 'LAVADERO', True),
    ('WATERHEATER', 'VIV_CALEFONT', COC, _heater, 'Calefont o termo (0.40 × 0.25 m)', ['CALEFONT', 'CALEFON', 'TERMO'],
     'CALEFONT', True),
    ('DOUBLEBED', 'VIV_CAMA_2P', MUE, lambda: _bed(1.5, 2), 'Cama de dos plazas (1.50 × 2.00 m)',
     ['CAMADOBLE', 'CAMA2PLAZAS', 'CAMA'], 'CAMADOBLE', True),
    ('SINGLEBED', 'VIV_CAMA_1P', MUE, lambda: _bed(1.0, 1), 'Cama de una plaza (1.00 × 2.00 m)',
     ['CAMASIMPLE', 'CAMA1PLAZA'], 'CAMASIMPLE', True),
    ('NIGHTSTAND', 'VIV_VELADOR', MUE, _nightstand, 'Velador (0.44 × 0.40 m)', ['VELADOR'], 'VELADOR', True),
    ('SOFA', 'VIV_SOFA', MUE, lambda: _sofa(3, 2.1), 'Sofá de tres cuerpos (2.10 × 0.90 m)', ['SOFA3'], 'SOFÁ', True),
    ('ARMCHAIR', 'VIV_SILLON', MUE, lambda: _sofa(1, 0.95), 'Sillón (0.95 × 0.90 m)', ['SILLON', 'POLTRONA'], 'SILLÓN', True),
    ('COFFEETABLE', 'VIV_MESA_CENTRO', MUE, _coffee, 'Mesa de centro (1.00 × 0.60 m)', ['MESACENTRO'], 'MESACENTRO', False),
    ('DININGTABLE', 'VIV_COMEDOR_6', MUE, lambda: _table(1.6, 0.9, 2), 'Comedor de seis sillas (mesa de 1.60 × 0.90 m)',
     ['COMEDOR', 'COMEDOR6'], 'COMEDOR', False),
    ('DININGTABLE4', 'VIV_COMEDOR_4', MUE, lambda: _table(1.2, 0.8, 2, False), 'Comedor de cuatro sillas (mesa de 1.20 × 0.80 m)',
     ['COMEDOR4'], 'COMEDOR4', False),
    ('CHAIR', 'VIV_SILLA', MUE, lambda: _chair_at(0, 0, 0), 'Silla (0.42 × 0.40 m)', ['SILLA'], 'SILLA', False),
    ('DESK', 'VIV_ESCRITORIO', MUE, _desk, 'Escritorio con silla (1.20 × 0.60 m)', ['ESCRITORIO'], 'ESCRITORIO', True),
    ('TVUNIT', 'VIV_RACK_TV', MUE, _tvunit, 'Mueble y televisor (1.60 × 0.40 m)', ['RACKTV', 'TELEVISOR'], 'RACKTV', True),
    ('BOOKCASE', 'VIV_ESTANTE', MUE, _bookcase, 'Estante o librero (0.80 × 0.30 m)', ['ESTANTE', 'LIBRERO'], 'ESTANTE', True),
    ('OUTLET', 'VIV_ENCHUFE', ELE, lambda: _outlet(1), 'Enchufe', ['ENCHUFE', 'TOMACORRIENTE'], 'ENCHUFE', True),
    ('OUTLET2', 'VIV_ENCHUFE_DOBLE', ELE, lambda: _outlet(2), 'Enchufe doble', ['ENCHUFEDOBLE'], 'ENCHUFEDOBLE', True),
    ('LIGHTSWITCH', 'VIV_INTERRUPTOR', ELE, lambda: _switch(1), 'Interruptor simple (9/12)', ['INTERRUPTOR'], 'INTERRUPTOR', True),
    ('LIGHTSWITCH2', 'VIV_INTERRUPTOR_DOBLE', ELE, lambda: _switch(2), 'Interruptor doble (9/15)', ['INTERRUPTORDOBLE'],
     'INTERRUPTORDOBLE', True),
    ('TWOWAYSWITCH', 'VIV_CONMUTADOR', ELE, lambda: _switch(1, True), 'Interruptor de combinación (9/24)', ['CONMUTADOR'],
     'CONMUTADOR', True),
    ('CEILINGLIGHT', 'VIV_LUZ_CENTRO', ILU, _lamp, 'Centro de luz', ['CENTROLUZ', 'LUZCENTRO'], 'CENTROLUZ', False),
    ('WALLLIGHT', 'VIV_APLIQUE', ILU, _walllamp, 'Aplique de muro', ['APLIQUE'], 'APLIQUE', True),
    ('FLUORESCENT', 'VIV_TUBO', ILU, _tube, 'Equipo lineal LED o fluorescente (1.20 m)', ['TUBOLED'], 'TUBOLED', False),
    ('DATAOUTLET', 'VIV_DATOS', DEB, _data, 'Punto de TV, teléfono o datos', ['PUNTODATOS', 'PUNTOTV'], 'PUNTODATOS', True),
    ('INTERCOM', 'VIV_CITOFONO', DEB, _intercom, 'Citófono', ['CITOFONO'], 'CITÓFONO', True),
    ('SMOKEDETECTOR', 'VIV_DETECTOR_HUMO', DEB, _smoke, 'Detector de humo', ['DETECTORHUMO'], 'DETECTORHUMO', False),
    ('FLOORDRAIN', 'VIV_PILETA', 'VIV-DESAGUE', _drain, 'Pileta o desagüe de piso (0.16 × 0.16 m)', ['PILETA', 'DESAGUEPISO'],
     'PILETA', False),
    ('WATERTAP', 'VIV_LLAVE_AGUA', 'VIV-AGUA-FRIA', _tap, 'Punto o llave de agua', ['PUNTOAGUA', 'LLAVEAGUA'], 'PUNTOAGUA', True),
    ('GASTAP', 'VIV_LLAVE_GAS', 'VIV-GAS', _gastap, 'Punto o llave de gas', ['PUNTOGAS', 'LLAVEGAS'], 'PUNTOGAS', True),
]
for _key, _block, _lay, _fn, _desc, _al, _es, _wall in SYMS:
    U.SYMBOLS[_key] = (_block, _lay, _fn, _desc)
    if _wall:
        U.WALL_BACKED.add(_key)
    N._symbol_command(_key, _al, _es)
