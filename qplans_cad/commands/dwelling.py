"""Vivienda: todo lo interior de casas y departamentos.

Tabiques, mesones, clósets, barandas, escaleras, ascensores, recintos con su superficie, cotas de nivel y marcas de
corte, e instalaciones interiores (agua, desagüe, gas y electricidad). Los artefactos y muebles están en
dwelling_symbols.py; puertas y ventanas en openings.py; los muros son los de MURO y MUROHORMIGON.
"""
import math
import re

from . import command
from . import urban as U
from . import walls as W
from . import networks as N
from . import _plan as X
from ._util import is_kw, new_id
from ..core import geom as G
from ..core import units
from ..engine.requests import GetPoint, GetString, Kw

U.LAYERS.update({
    'VIV-TABIQUES': '#d7ccc8', 'VIV-COCINA': '#a5d6a7', 'VIV-CLOSETS': '#c5b39a', 'VIV-BARANDAS': '#b0bec5',
    'VIV-ESCALERAS': '#ffe082', 'VIV-ARTEFACTOS': '#90caf9', 'VIV-MUEBLES': '#bcaaa4', 'VIV-RECINTOS': '#80cbc4',
    'VIV-NIVELES': '#f48fb1', 'VIV-AGUA-FRIA': '#42a5f5', 'VIV-AGUA-CALIENTE': '#ef5350', 'VIV-DESAGUE': '#a1887f',
    'VIV-GAS': '#fdd835', 'VIV-ELECTRICIDAD': '#ffb74d', 'VIV-ILUMINACION': '#fff176', 'VIV-CORRIENTES-DEBILES': '#ba68c8',
})
LEVELS = ['Piso terminado (N.P.T.)', 'Obra gruesa (N.O.G.)', 'Terreno natural (N.T.N.)']
U.CHOICES.update({'forma_esc': ['Recta', 'Ele', 'U', 'Caracol'], 'vista': ['COrtada', 'Completa'], 'nivel_de': LEVELS,
                  'matint': ['PPR', 'PEX', 'Cobre', 'Acero'], 'matdes': ['PVC', 'HDPE', 'Fierro fundido']})
U.LENGTH_KEYS.extend(k for k in ('huella', 'contrah', 'altura', 'ojo', 'prof', 'aereo', 'burbuja') if k not in U.LENGTH_KEYS)
U.ZERO_IS_NO.add('aereo')
U.HINTS.update({
    'aereo': 'Fondo del mueble aéreo (0 = sin mueble aéreo)', 'altura': 'Altura de piso a piso',
    'contrah': 'Contrahuella máxima', 'ojo': 'Separación entre los dos tramos de la escalera en U',
    'prof': 'Profundidad del ascensor', 'nombre': 'Nombre del recinto, por ejemplo DORMITORIO 1',
    'piso': 'Terminación de piso, por ejemplo Cerámica', 'nivel': 'Nivel, por ejemplo +2.60',
})
_LAB = ('rotulo', 'RÓtulo', 'dist0')
_RAD = ('radio', 'Radio', 'dist0')
_JUST = ('just', 'Justificación', 'just')
_MARK = ('marca', 'Marca', 'text')
_DIAM = ('diam', 'DIámetro', 'mm')
_MAT = ('matint', 'Material', 'choice')

# ------------------------------------------------------------------ elementos por su eje
U.TYPES.update({
    'PARTITION': ('Tabique', {'esp': 0.10, 'just': 'C', 'relleno': 'Ninguno', 'radio': 0.0},
                  [('esp', 'Espesor', 'dist'), _JUST, _RAD, ('relleno', 'RElleno', 'fill')]),
    'COUNTER': ('Mesón', {'ancho': 0.60, 'aereo': 0.35, 'just': 'I', 'radio': 0.0},
                [('ancho', 'Ancho', 'dist'), ('aereo', 'MUeble aéreo', 'dist0'), _JUST, _RAD]),
    'CLOSET': ('Clóset', {'ancho': 0.60, 'just': 'I', 'radio': 0.0}, [('ancho', 'Ancho', 'dist'), _JUST, _RAD]),
    'RAILING': ('Baranda', {'ancho': 0.05, 'vano': 1.0, 'just': 'C', 'radio': 0.0},
                [('ancho', 'Ancho', 'dist'), ('vano', 'Vano', 'dist0'), _JUST, _RAD]),
    'COLDWATER': ('Agua fría', {'diam': 20, 'matint': 'PPR', 'rotulo': 0.10, 'radio': 0.0}, [_DIAM, _MAT, _LAB, _RAD]),
    'HOTWATER': ('Agua caliente', {'diam': 20, 'matint': 'PPR', 'rotulo': 0.10, 'radio': 0.0}, [_DIAM, _MAT, _LAB, _RAD]),
    'WASTEPIPE': ('Desagüe', {'diam': 110, 'matdes': 'PVC', 'pend': 2.0, 'rotulo': 0.10, 'radio': 0.0},
                  [_DIAM, ('matdes', 'Material', 'choice'), ('pend', 'Pendiente', 'pct'), _LAB, _RAD]),
    'GASPIPE': ('Cañería de gas', {'diam': 20, 'matint': 'Cobre', 'rotulo': 0.10, 'radio': 0.0}, [_DIAM, _MAT, _LAB, _RAD]),
    'CONDUIT': ('Canalización', {'marca': 'C1', 'cond': 3, 'diam': 20, 'rotulo': 0.10, 'radio': 0.0},
                [_MARK, ('cond', 'COnductores', 'int'), _DIAM, _LAB, _RAD]),
})
_PIPES = {'COLDWATER': ('VIV-AGUA-FRIA', 'AF', 'Continuous', 'matint'),
          'HOTWATER': ('VIV-AGUA-CALIENTE', 'AC', 'DASHED', 'matint'),
          'WASTEPIPE': ('VIV-DESAGUE', '', 'Continuous', 'matdes'), 'GASPIPE': ('VIV-GAS', 'GAS', 'DASHDOT', 'matint')}
_LINES = ['PARTITION', 'COUNTER', 'CLOSET', 'RAILING', 'COLDWATER', 'HOTWATER', 'WASTEPIPE', 'GASPIPE', 'CONDUIT']
U.LINEAR.extend(t for t in _LINES if t not in U.LINEAR)
U.SQUARE_TYPES.update(_LINES)
U.SMOOTH_DEFAULT.update({t: 0.3 for t in _LINES})
U.WIDTH_KEYS.update({'PARTITION': 'esp', 'COUNTER': 'ancho', 'CLOSET': 'ancho', 'RAILING': 'ancho'})
U.ADJOIN_TYPES.add('PARTITION')
U.FLOW_TYPES.add('WASTEPIPE')
U.NOT_CLOSABLE.add('CLOSET')
U.PROMPT_NOTES.update({
    'COUNTER': ' · Dibuje por la cara del muro; Justificación dice a qué lado queda.',
    'CLOSET': ' · Dibuje por el fondo, sobre la cara del muro; Justificación dice a qué lado queda.',
    'WASTEPIPE': ' · Dibuje en el sentido del escurrimiento (hacia la cámara).'})
W.RANK['PARTITION'] = 1
W.WALL_LAYER['PARTITION'] = 'VIV-TABIQUES'
W.WALL_FILL['PARTITION'] = U.wall_fill


def _band(rec, pts, closed, key='ancho'):
    l, r = U._split(float(rec['P'][key]), rec['P'].get('just', 'C'))
    return l, r, U._band(pts, l, r, closed)


def _build_partition(rec, pts, closed):
    _l, _r, res = _band(rec, pts, closed, 'esp')
    if not res:
        return []
    fill = U.wall_fill(rec['P'])
    out = [('VIV-TABIQUES', 'fill', res[1], fill)] if fill else []
    return out + [('VIV-TABIQUES', 'ring', rg, {}) for rg in res[0]]


def _back(rec):
    """(posición del fondo del mueble, sentido hacia el frente), medidos hacia la izquierda del eje."""
    l, r = U._split(float(rec['P']['ancho']), rec['P'].get('just', 'C'))
    return (l, -1.0) if rec['P'].get('just') == 'D' else (-r, 1.0)


def _build_counter(rec, pts, closed):
    _l, _r, res = _band(rec, pts, closed)
    if not res:
        return []
    out = [('VIV-COCINA', 'ring', rg, {}) for rg in res[0]]
    d = min(float(rec['P'].get('aereo') or 0.0), float(rec['P']['ancho']))
    if d > 0:
        b, s = _back(rec)
        line = U._main(U._offset(pts, b + s * d, closed))
        if line:
            out.append(('VIV-COCINA', 'ring' if closed else 'line', line, dict(X.HID)))
    return out


def _build_closet(rec, pts, closed):
    _l, _r, res = _band(rec, pts, closed)
    if not res:
        return []
    lay = 'VIV-CLOSETS'
    w = float(rec['P']['ancho'])
    b, s = _back(rec)
    out = [(lay, 'ring', rg, {}) for rg in res[0]]
    front = U._main(U._offset(pts, b + s * (w - min(0.04, w / 5)), closed))
    if front:
        out.append((lay, 'line', front, {}))                # puertas correderas
    rail = U._main(U._offset(pts, b + s * w / 2, closed))
    if rail:
        out.append((lay, 'line', rail, {'tipo_linea': 'CENTER', 'escala_tl': 0.02}))
        L = U._length(rail)
        n = min(int(L / 0.18), 200)
        for i in range(n):                                  # colgadores
            p, u = U._point_at(rail, L * (i + 0.5) / n)
            d = G.add(G.perp(u), G.mul(u, 0.15 * (-1) ** i))
            out.append((lay, 'line', [G.sub(p, G.mul(d, w * 0.32)), G.add(p, G.mul(d, w * 0.32))], {}))
    return out


def _build_railing(rec, pts, closed):
    l, r, res = _band(rec, pts, closed)
    if not res:
        return []
    lay = 'VIV-BARANDAS'
    out = [(lay, 'ring', rg, {}) for rg in res[0]]
    step = float(rec['P'].get('vano') or 0.0)
    axis = U._main(U._offset(pts, (l - r) / 2, closed)) or pts
    seq = axis + ([axis[0]] if closed else [])
    L = U._length(seq)
    if step > 0 and L > 0:
        n = min(max(1, int(math.ceil(L / step - 1e-6))), 500)
        k = (l + r) * 0.5
        for i in range(n + (0 if closed else 1)):
            p, u = U._point_at(seq, L * i / n)
            v = G.perp(u)
            out.append((lay, 'ring', [G.add(p, G.add(G.mul(u, a * k), G.mul(v, b * k)))
                                      for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], {}))
    return out


def _build_inner_pipe(rec, pts, closed):
    tipo, P = rec['tipo'], rec['P']
    lay, pre, lt, mat = _PIPES[tipo]
    h = float(P.get('rotulo') or 0.0)
    out = N._axis(pts, lay, closed, tipo_linea=lt, escala_tl=0.04, grosor=0.4)
    txt = '%s Ø%d' % (P.get(mat, ''), int(P.get('diam', 0)))
    txt = '%s %s' % (pre, txt) if pre else txt
    if 'pend' in P:
        txt += ' i=%s%%' % N._pct(P['pend'])
        out += N._arrows(pts, max(h, 0.08) * 1.2, lay, closed, step=3.0)
    return out + N._labels(pts, txt, h, lay, closed)


def _build_conduit(rec, pts, closed):
    P = rec['P']
    lay = 'VIV-ELECTRICIDAD'
    h = float(P.get('rotulo') or 0.0)
    out = N._axis(pts, lay, closed, grosor=0.25)
    seq = pts + ([pts[0]] if closed else [])
    L, n, sz = U._length(seq), min(int(P.get('cond', 0)), 6), max(h, 0.08) * 0.5
    if L > 0 and n:
        p, u = U._point_at(seq, L / 2)
        d = G.norm(G.add(G.perp(u), G.mul(u, 0.5)))
        for i in range(n):                                  # una rayita cruzada por conductor
            c = G.add(p, G.mul(u, (i - (n - 1) / 2) * sz * 0.6))
            out.append((lay, 'line', [G.sub(c, G.mul(d, sz)), G.add(c, G.mul(d, sz))], {}))
    txt = ' '.join(x for x in (P.get('marca'), '%d cond. Ø%d' % (int(P.get('cond', 0)), int(P.get('diam', 0)))) if x)
    return out + N._labels(pts, txt, h, lay, closed, side=-1.0)


U.BUILDERS.update(PARTITION=_build_partition, COUNTER=_build_counter, CLOSET=_build_closet, RAILING=_build_railing,
                  CONDUIT=_build_conduit, **{t: _build_inner_pipe for t in _PIPES})


# ------------------------------------------------------------------ escaleras
CUT = 1.2            # altura del plano de corte: lo que queda por encima se dibuja en trazos


def stair_numbers(P):
    """(contrahuellas, contrahuella real, huellas). La última contrahuella llega al piso superior."""
    n = max(2, int(math.ceil(float(P['altura']) / float(P['contrah']) - 1e-9)))
    return n, float(P['altura']) / n, n - 1


def _zigzag(a, b):
    """Línea de corte entre los dos costados de la escalera."""
    u, d, m = G.norm(G.sub(b, a)), G.dist(a, b), G.mid(a, b)
    v, z = G.perp(u), d * 0.08

    def at(x, y):
        return G.add(m, G.add(G.mul(u, x * z), G.mul(v, y * z)))
    return [a, at(-1, 0), at(-0.4, 1.2), at(0.4, -1.2), at(1, 0), b]


def _build_stair(rec, _pts, _closed):
    P = rec['P']
    f = X.Frame(rec, 1 if P.get('lado', 1) >= 0 else -1)
    lay = 'VIV-ESCALERAS'
    n, ch, t = stair_numbers(P)
    w, c = float(P['ancho']), float(P['huella'])
    kind = str(P.get('forma_esc', 'Recta')).upper()[0]
    # el canto i está a la altura i·ch; los que pasan el plano de corte van en trazos
    cut = int(CUT / ch) if str(P.get('vista', 'Cortada')).upper().startswith('COR') else n + 1
    out = []

    def riser(i, a, b):
        out.append((lay, 'line', [a, b], {} if i <= cut else dict(X.HID)))
    if kind == 'C':
        r0, rw = min(0.08, w * 0.15), w * 2 / 3
        da = c / rw                                 # la huella se mide a dos tercios del radio
        total = da * t
        m = max(int(total / 0.1), 2)

        def pol(r, a):
            return f(r * math.cos(a), r * math.sin(a))
        if total < 2 * math.pi - 1e-6:
            out.append((lay, 'line', [pol(w, total * i / m) for i in range(m + 1)], {}))
        else:
            out.append((lay, 'ring', U._circle(f.p, w, 72)[:-1], {}))
        out.append((lay, 'ring', U._circle(f.p, r0, 20)[:-1], {}))
        for i in range(t + 1):
            riser(i + 1, pol(r0, i * da), pol(w, i * da))
        walk = [pol(rw, total * i / m) for i in range(m + 1)]
    else:
        # tramos: (huellas, origen en el centro del arranque, dirección); el descanso cuenta como una huella
        a = int(math.ceil((t - 1) / 2.0))
        b = t - 1 - a
        turn = []
        if kind == 'R':
            runs = [(t, (0.0, 0.0), (1.0, 0.0))]
        elif kind == 'E':
            runs = [(a, (0.0, 0.0), (1.0, 0.0)), (b, (a * c + w / 2, w / 2), (0.0, 1.0))]
            out.append((lay, 'ring', f.rect(a * c, -w / 2, a * c + w, w / 2), {}))
            turn = [f(a * c + w / 2, 0.0)]
        else:
            s = w + float(P.get('ojo') or 0.0)
            runs = [(a, (0.0, 0.0), (1.0, 0.0)), (b, (a * c, s), (-1.0, 0.0))]
            out.append((lay, 'ring', f.rect(a * c, -w / 2, a * c + w, s + w / 2), {}))
            turn = [f(a * c + w / 2, 0.0), f(a * c + w / 2, s)]
        step, walk = 0, []
        for k, (m, o, d) in enumerate(runs):
            v = G.perp(d)

            def at(x, y, o=o, d=d, v=v):
                return f(*G.add(o, G.add(G.mul(d, x), G.mul(v, y))))
            if m:
                out.append((lay, 'ring', [at(0, -w / 2), at(m * c, -w / 2), at(m * c, w / 2), at(0, w / 2)], {}))
            for i in range(1, m):
                riser(step + i + 1, at(i * c, -w / 2), at(i * c, w / 2))
                if step + i + 1 == cut and i + 1 < m:
                    out.append((lay, 'line', _zigzag(at((i + 0.2) * c, -w / 2), at((i + 0.8) * c, w / 2)), {}))
            walk += (turn if k else []) + [at(0, 0), at(m * c, 0)]
            step += m + 1
        walk = [p for i, p in enumerate(walk) if i == 0 or G.dist(p, walk[i - 1]) > 1e-9]
    out.append((lay, 'line', walk, {}))
    h = float(P.get('rotulo') or 0.0)
    size = max(h, 0.10)
    u, tip = G.norm(G.sub(walk[-1], walk[-2])), walk[-1]
    v, back = G.perp(u), G.sub(tip, G.mul(u, size * 1.5))
    out.append((lay, 'line', [G.add(back, G.mul(v, size * 0.5)), tip, G.sub(back, G.mul(v, size * 0.5))], {}))
    out.append((lay, 'ring', U._circle(walk[0], size * 0.35, 16)[:-1], {}))
    if h > 0:
        txt = 'SUBE %d × %s / %s' % (n, G.fmt(ch * 100, 1), G.fmt(c * 100, 1))
        if kind == 'C':
            out.append(X.text(lay, f(0, -w - h), txt, h, f.deg))
        else:
            out.append(X.text(lay, f(-h * 1.2, 0), txt, h, f.deg + 90))
    return out


def stair_info(ctx, P):
    n, ch, t = stair_numbers(P)
    c = float(P['huella'])
    b = 2 * ch + c
    ctx.msg('%d contrahuellas de %s y %d huellas de %s.' % (n, ctx.fmt_len(ch), t, ctx.fmt_len(c)))
    ctx.msg('Comodidad: 2 contrahuellas + 1 huella = %s%s' % (
        ctx.fmt_len(b), ' (entre 60 y 65 cm: cómoda).' if 0.60 - 1e-9 <= b <= 0.65 + 1e-9 else
        '. Lo recomendable es entre 60 y 65 cm: cambie la Huella o la COntrahuella.'))
    if str(P.get('forma_esc')).upper()[0] == 'C' and t * c / (float(P['ancho']) * 2 / 3) > 2 * math.pi:
        ctx.msg('Da más de una vuelta: los peldaños se superponen en planta.')


X.register_free('STAIR', 'Escalera', {'forma_esc': 'Recta', 'ancho': 1.00, 'huella': 0.28, 'contrah': 0.18, 'altura': 2.60,
                                      'ojo': 0.10, 'vista': 'COrtada', 'rotulo': 0.10, 'lado': 1},
                [('forma_esc', 'Forma', 'choice'), ('ancho', 'Ancho', 'dist'), ('huella', 'Huella', 'dist'),
                 ('contrah', 'COntrahuella', 'dist'), ('altura', 'ALtura', 'dist'), ('ojo', 'Ojo', 'dist0'),
                 ('vista', 'Vista', 'choice'), _LAB], _build_stair, X.grips_dir())
U.EDIT_EXTRA['STAIR'] = {'Lado del giro': X.flip('lado')}


# ------------------------------------------------------------------ ascensor, niveles y cortes
def _build_elevator(rec, _pts, _closed):
    P = rec['P']
    f = X.Frame(rec, 1 if P.get('lado', 1) >= 0 else -1)
    lay = 'VIV-ESCALERAS'
    w, d = float(P['ancho']), float(P['prof'])
    k = min(0.15, w / 6, d / 6)
    cab = f.rect(k, k, w - k, d - k)
    door = min(0.9, w - 2 * k)
    out = [(lay, 'ring', f.rect(0, 0, w, d), {}), (lay, 'ring', cab, {}),
           (lay, 'line', [cab[0], cab[2]], {}), (lay, 'line', [cab[1], cab[3]], {}),
           (lay, 'ring', f.rect(w / 2 - door / 2, 0, w / 2, k / 2), {}),
           (lay, 'ring', f.rect(w / 2, 0, w / 2 + door / 2, k / 2), {})]
    h = float(P.get('rotulo') or 0.0)
    if h > 0:
        out.append(X.text(lay, f(w / 2, d + h), 'ASCENSOR', h, f.deg))
    return out


X.register_free('ELEVATOR', 'Ascensor', {'ancho': 1.60, 'prof': 1.70, 'rotulo': 0.12, 'lado': 1},
                [('ancho', 'Ancho', 'dist'), ('prof', 'Profundidad', 'dist'), _LAB], _build_elevator,
                X.grips_dir(reach=lambda r: float(r['P']['ancho'])))


def _build_level(rec, _pts, _closed):
    P, f = rec['P'], X.Frame(rec)
    lay = 'VIV-NIVELES'
    h = float(P['rotulo'])
    tag = str(P.get('nivel_de') or LEVELS[0])
    tag = tag[tag.index('(') + 1:-1] if '(' in tag else 'N.P.T.'
    r = h * 0.8

    def arc(a0, a1, n):
        return [f(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
                for i in range(n + 1)]
    out = [(lay, 'fill', W.polygon([f.p] + arc(a, a + 90, 6)), {'patron': 'SOLID'}) for a in (0, 180)]
    out.append((lay, 'ring', arc(0, 360, 24)[:-1], {}))
    out.append((lay, 'line', [f(-r * 1.5, 0), f(r * 1.5, 0)], {}))
    out.append((lay, 'line', [f(0, -r * 1.5), f(0, r * 1.5)], {}))
    out.append(X.text(lay, f(r * 2, 0), '%s %s' % (tag, P.get('nivel') or '±0.00'), h, f.deg, 'ML'))
    return out


X.register_free('LEVELMARK', 'Cota de nivel', {'nivel': '±0.00', 'nivel_de': LEVELS[0], 'rotulo': 0.15},
                [('nivel', 'Nivel', 'text'), ('nivel_de', 'Tipo', 'choice'), ('rotulo', 'RÓtulo', 'dist')], _build_level,
                X.grips_dir())


def _build_cut(rec, _pts, _closed):
    P = rec['P']
    lay = 'VIV-NIVELES'
    f = X.Frame(rec, 1 if P.get('lado', 1) >= 0 else -1)
    L = G.dist(tuple(rec['v'][0][:2]), tuple(rec['v'][1][:2]))
    r = float(P['burbuja']) / 2
    out = [(lay, 'line', [f(0, 0), f(L, 0)], {'tipo_linea': 'DASHDOT', 'escala_tl': 0.05})]
    for x in (-r, L + r):
        out.append((lay, 'ring', U._circle(f(x, 0), r, 32)[:-1], {}))
        # triángulo: hacia dónde se mira
        out.append((lay, 'fill', W.polygon(f.pts([(x - r * 0.7, r * 1.15), (x + r * 0.7, r * 1.15), (x, r * 1.9)])),
                    {'patron': 'SOLID'}))
        out.append(X.text(lay, f(x, 0), P.get('marca') or 'A', r * 0.9))
    return out


X.register_free('SECTIONMARK', 'Marca de corte', {'marca': 'A', 'burbuja': 0.50, 'lado': 1},
                [_MARK, ('burbuja', 'Diámetro', 'dist')], _build_cut, X.grips_two())
U.EDIT_EXTRA['SECTIONMARK'] = {'Lado de la vista': X.flip('lado')}


# ------------------------------------------------------------------ recintos
def _room_ring(rec):
    return [tuple(v[:2]) for v in rec['v'][1:]]


def area_text(a):
    """Superficie con dos decimales, como se rotula en los planos."""
    return '%.2f %s²' % (a / units.factor() ** 2, units.abbr())


def _build_room(rec, _pts, _closed):
    P, ring = rec['P'], _room_ring(rec)
    lay = 'VIV-RECINTOS'
    if len(ring) < 3:
        return []
    # tenue: es una ayuda para la superficie y no debe tapar la cara de los muros
    out = [(lay, 'ring', ring, dict(X.HID, transparencia=70))]
    h = float(P.get('rotulo') or 0.0)
    if h > 0:
        p = tuple(rec['v'][0][:2])
        rows = [(P.get('nombre'), h), (area_text(W.polygon(ring).area()), h * 0.8), (P.get('piso'), h * 0.7)]
        rows = [(s, k) for s, k in rows if s]
        y = p[1] + sum(k * 1.6 for _s, k in rows) / 2
        for s, k in rows:
            out.append(X.text(lay, (p[0], y - k * 0.8), s, k))
            y -= k * 1.6
    return out


X.register_free(W.ROOM, 'Recinto', {'nombre': '', 'piso': '', 'rotulo': 0.18},
                [('nombre', 'Nombre', 'text'), ('piso', 'Piso', 'text'), _LAB], _build_room, X.grips_ring(1))
U.VERTEX_TYPES.add(W.ROOM)


def _with_label(ring):
    g = W.polygon(ring)
    c = g.centroid()
    c = (c if g.contains(c) else g.pointOnSurface())
    c = c.asPoint() if not c.isEmpty() else W.QgsPointXY(*ring[0])
    return [(c.x(), c.y())] + list(ring)


@command('ROOM', ['RECINTO', 'RECINTOS', 'HABITACION'], es='RECINTO',
         note='Clic dentro de un espacio cerrado por muros: nombre y superficie útil entre caras interiores. Se recalcula '
              'solo al mover los muros; las puertas no lo interrumpen.')
def ROOM(ctx):
    P = U.current_params(ctx, 'ROOM')
    P['nombre'] = ''
    ctx.msg(U.describe(ctx, 'ROOM', P))
    n, total = 0, 0.0
    while True:
        p = yield GetPoint('Haga clic dentro del recinto', options=X.options_of('ROOM') + ['Dibujar contorno'],
                           allow_none=True, rubber=False, osnap=False)
        if p is None:
            break
        if is_kw(p, 'DIBUJAR CONTORNO'):
            U.save_params(ctx, 'ROOM', P)
            inst = yield from X.draw_region(ctx, 'ROOM', make=_with_label, inside=False)
            if not inst:
                continue
            rec = U.copy.deepcopy(U.records(ctx.doc)[inst])
            ring = _room_ring(rec)
        elif isinstance(p, Kw):
            yield from X.ask(ctx, 'ROOM', P, p)
            continue
        else:
            ring = W.room_at(W.live_walls(ctx.doc, solids=True), p)
            inst = None
            if ring is None:
                ctx.msg('Ese punto no está dentro de un espacio cerrado por muros. Revise que los muros se toquen, o use '
                        'Dibujar contorno.')
                continue
        name = yield GetString('Nombre del recinto', default=P.get('nombre') or 'RECINTO %d' % (n + 1), spaces=True)
        P['nombre'] = (name or '').strip()
        if inst:
            rec['P'] = dict(P, manual=1)
            U.rebuild(ctx, inst, rec)
        else:
            X.put(ctx, 'ROOM', [p] + ring, P, closed=True)
        a = W.polygon(ring).area()
        n, total = n + 1, total + a
        ctx.msg('%s: %s' % (P['nombre'] or 'Recinto', ctx.fmt_area(a)))
        P['nombre'] = X.next_mark(P['nombre']) if P['nombre'][-1:].isdigit() else ''
    if n:
        ctx.msg('%d recinto(s), %s en total.' % (n, ctx.fmt_area(total)))


@command('ROOMTABLE', ['CUADRORECINTOS'], es='CUADRORECINTOS',
         note='Cuadro con el nombre, la terminación de piso, la superficie y el perímetro de cada RECINTO, y el total. '
              'De todo el dibujo o de lo que se designe.')
def ROOMTABLE(ctx):
    from .annotate import build_table
    live = ctx.doc.used_insts()
    rooms = {i: r for i, r in U.records(ctx.doc).items() if r['tipo'] == 'ROOM' and i in live}
    if not rooms:
        ctx.msg('No hay recintos. Créelos con RECINTO.')
        return
    rooms = yield from X.scope(ctx, rooms, 'recintos')
    if not rooms:
        return
    rooms = list(rooms.values())
    rooms.sort(key=lambda r: re.sub(r'\d+', lambda m: m.group().zfill(6), r['P'].get('nombre') or ''))
    p = yield GetPoint('Precise punto de inserción del cuadro')
    f, ab = units.factor(ctx.doc), units.abbr(ctx.doc)
    cells = [['Cuadro de superficies', '', '', ''], ['Recinto', 'Piso', 'Superficie (%s²)' % ab, 'Perímetro (%s)' % ab]]
    total = 0.0
    for r in rooms:
        g = W.polygon(_room_ring(r))
        total += g.area()
        cells.append([r['P'].get('nombre') or '—', r['P'].get('piso') or '—', '%.2f' % (g.area() / f ** 2),
                      '%.2f' % (g.length() / f)])
    cells.append(['TOTAL', '', '%.2f' % (total / f ** 2), ''])
    h = max([float(r['P'].get('rotulo') or 0) for r in rooms] + [0.12])
    build_table(ctx, new_id(), {'ins': list(p), 'cw': h * 14, 'rh': h * 2.2, 'h': h, 'cells': cells, 'title': True})
    ctx.msg('%d recintos, %s. Si cambia los muros, borre el cuadro y repita CUADRORECINTOS.' % (
        len(rooms), ctx.fmt_area(total)))


# ------------------------------------------------------------------ comandos
def _linear(key, aliases, es, note):
    def run(ctx):
        yield from U.draw_linear(ctx, key)
    run.__name__ = key
    command(key, aliases, es=es, note=note)(run)


for _a in (
        ('PARTITION', ['TABIQUE', 'TABIQUES', 'TABIQUERIA'], 'TABIQUE',
         'Tabique interior por su eje (10 cm). Llega a la cara de los muros y pilares y se une a los demás tabiques. '
         'Acepta PUERTA, VENTANA y VANO.'),
        ('COUNTER', ['MESON', 'MUEBLECOCINA', 'ENCIMERA'], 'MESÓN',
         'Mesón de cocina o baño por la cara del muro, con el mueble aéreo en trazos.'),
        ('CLOSET', ['CLOSETS', 'ARMARIO', 'ROPERO'], 'CLÓSET',
         'Clóset por su fondo, con barra, colgadores y puertas correderas.'),
        ('RAILING', ['BARANDA', 'BARANDAS', 'PASAMANOS'], 'BARANDA',
         'Baranda o pasamanos de terraza, balcón o escalera, con postes cada cierta distancia (Vano).'),
        ('COLDWATER', ['AGUAFRIA'], 'AGUAFRÍA', 'Cañería interior de agua fría con rótulo «AF PPR Ø20».'),
        ('HOTWATER', ['AGUACALIENTE'], 'AGUACALIENTE', 'Cañería interior de agua caliente (trazos) con rótulo «AC PPR Ø20».'),
        ('WASTEPIPE', ['DESAGUE', 'DESAGUES', 'DESCARGA'], 'DESAGÜE',
         'Desagüe interior con diámetro, material, pendiente y flechas de escurrimiento.'),
        ('GASPIPE', ['CANERIAGAS', 'REDGAS'], 'CAÑERÍAGAS', 'Cañería interior de gas con rótulo «GAS Cobre Ø20».'),
        ('CONDUIT', ['CANALIZACION', 'CIRCUITO'], 'CANALIZACIÓN',
         'Canalización eléctrica entre cajas, con circuito (C1), conductores y diámetro del ducto. Arco la curva.')):
    _linear(*_a)


@command('STAIR', ['ESCALERA', 'ESCALERAS'], es='ESCALERA',
         note='Escalera recta, en L, en U o caracol: calcula las contrahuellas según la altura de piso a piso, avisa si es '
              'cómoda (2 contrahuellas + huella entre 60 y 65 cm) y dibuja corte y flecha de subida.')
def STAIR(ctx):
    yield from X.draw_two(
        ctx, 'STAIR', 'Precise el arranque de la escalera (centro del primer peldaño; en caracol, el centro)',
        'Precise la dirección de subida', direction=True, info=stair_info,
        side=lambda P: None if str(P['forma_esc']).upper()[0] == 'R' else 'Haga clic hacia el lado donde gira')


@command('ELEVATOR', ['ASCENSOR', 'ELEVADOR'], es='ASCENSOR',
         note='Caja de ascensor con cabina y puerta: esquina del frente, dirección del frente y hacia dónde queda.')
def ELEVATOR(ctx):
    yield from X.draw_two(ctx, 'ELEVATOR', 'Precise una esquina del frente (lado de la puerta)',
                          'Precise la dirección del frente', direction=True, side='Haga clic hacia el fondo de la caja')


@command('LEVELMARK', ['COTANIVEL', 'NPT'], es='COTANIVEL',
         note='Cota de nivel en planta: N.P.T. (piso terminado), N.O.G. (obra gruesa) o N.T.N. (terreno natural).')
def LEVELMARK(ctx):
    yield from X.draw_point(ctx, 'LEVELMARK', 'Precise el punto de la cota de nivel', turn=False)


@command('SECTIONMARK', ['MARCACORTE', 'LINEACORTE'], es='MARCACORTE',
         note='Línea de corte A-A en planta, con círculos, marca y triángulos hacia donde se mira.')
def SECTIONMARK(ctx):
    yield from X.draw_two(ctx, 'SECTIONMARK', 'Precise inicio de la línea de corte', 'Precise final', repeat=True, mark=True,
                          side='Haga clic hacia donde mira el corte')
