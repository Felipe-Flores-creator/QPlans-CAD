"""Perfiles (vista de elevación) de los objetos urbanos: postes, semáforos, árboles, palmeras y arbustos.

Cada objeto colocado como bloque (URB_POSTE, URB_ARBOL...) puede tener una ficha de perfil guardada en el
dibujo (meta 'perfiles', clave = id de la inserción):

    {'kind': 'TREE', 'P': {parámetros}, 'sec': {sección: {'accion': ..., 'nota': ..., valores}}, 'hist': [...]}

El perfil se dibuja en metros: x horizontal, y vertical, el suelo en y = 0. Se divide en SECCIONES (fuste,
brazo, luminaria, tronco, cada rama, copa...) que se pueden designar con un clic para ver y cambiar sus
medidas y anotar su estado o la poda que necesitan.

Este módulo no usa la interfaz: arma las piezas del dibujo y aplica las podas. ui/profile.py lo muestra.
"""
import copy
import datetime
import math

# ------------------------------------------------------------------ catálogo
# parámetro: (clave, etiqueta, clase, mínimo, máximo, paso)   clase: 'len' (m), 'ang' (°), 'int', 'pct', 'choice'
PARAMS = {
    'altura': ('Altura sobre el suelo', 'len', 0.5, 60.0, 0.1),
    'empotre': ('Empotramiento', 'len', 0.0, 6.0, 0.1),
    'diam_base': ('Diámetro en la base', 'len', 0.05, 1.5, 0.01),
    'diam_punta': ('Diámetro en la punta', 'len', 0.03, 1.0, 0.01),
    'brazo': ('Largo del brazo', 'len', 0.0, 12.0, 0.1),
    'incl': ('Inclinación del brazo', 'ang', -30.0, 60.0, 1.0),
    'potencia': ('Potencia de la luminaria (W)', 'int', 10, 2000, 10),
    'cruceta': ('Largo de la cruceta', 'len', 0.5, 6.0, 0.1),
    'baja_cruceta': ('Cruceta bajo la punta', 'len', 0.0, 3.0, 0.05),
    'aisladores': ('Aisladores', 'int', 1, 6, 1),
    'cabezal': ('Alto del cabezal', 'len', 0.3, 2.0, 0.05),
    'fuste': ('Altura libre bajo la copa', 'len', 0.0, 40.0, 0.1),
    'copa': ('Diámetro de la copa', 'len', 0.2, 40.0, 0.1),
    'dap': ('Diámetro del tronco (DAP)', 'len', 0.02, 3.0, 0.01),
    'ramas': ('Ramas principales', 'int', 0, 8, 1),
    'hojas': ('Hojas', 'int', 4, 16, 1),
    'asiento': ('Altura del asiento', 'len', 0.2, 1.0, 0.01),
    'fondo': ('Fondo del asiento', 'len', 0.2, 1.0, 0.01),
    'diam': ('Diámetro interior', 'len', 0.4, 3.0, 0.05),
    'material': ('Material', 'choice', 0, 0, 0),
    'tension': ('Tensión', 'choice', 0, 0, 0),
    # valores de la acción elegida en una sección (se guardan en la sección, no en P)
    'rebaje': ('Rebajar la altura en', 'len', 0.0, 30.0, 0.1),
    'despeje': ('Altura libre después de la poda', 'len', 0.0, 30.0, 0.1),
    'reduccion': ('Reducir el diámetro en', 'len', 0.0, 30.0, 0.1),
    'corte': ('Largo que se conserva', 'pct', 5, 95, 5),
}
CHOICES = {
    'material': ['Acero galvanizado', 'Hormigón armado', 'Aluminio', 'Madera'],
    'tension': ['BT', 'MT', 'AT'],
}

POLE_STATES = ['Bueno', 'Revisar', 'Reparar', 'Reemplazar']
LAMP_STATES = ['Funciona', 'Apagada', 'Intermitente', 'Cambiar luminaria']
TRUNK_STATES = ['Sano', 'Revisar', 'Daño o cavidad', 'Tala']
ROOT_STATES = ['Sana', 'Levanta pavimento', 'Revisar']
COVER_STATES = ['Buena', 'Desnivelada', 'Tapa rota', 'Falta tapa']
WALL_STATES = ['Bueno', 'Grietas', 'Filtraciones', 'Reparar']
FLOOR_STATES = ['Limpio', 'Sedimento', 'Obstruido']

# acciones de poda -> valor que piden (o None)
CROWN_ACTIONS = ['Sin intervención', 'Poda de formación', 'Poda de aclareo', 'Rebaje de copa', 'Levantamiento de copa',
                 'Despeje lateral']
BRANCH_ACTIONS = ['Sin intervención', 'Poda de limpieza (rama seca)', 'Acortamiento', 'Retiro de rama']
PALM_CROWN_ACTIONS = ['Sin intervención', 'Limpieza de hojas secas', 'Retiro de racimos']
SHRUB_ACTIONS = ['Sin intervención', 'Recorte de forma', 'Rebaje']
ACTION_VALUE = {'Rebaje de copa': 'rebaje', 'Levantamiento de copa': 'despeje', 'Despeje lateral': 'reduccion',
                'Acortamiento': 'corte', 'Rebaje': 'rebaje'}

# estado/acción -> nivel (0 normal, 1 revisar, 2 intervenir, 3 retirar): da el color en el perfil
LEVEL = {'Revisar': 1, 'Intermitente': 1, 'Levanta pavimento': 2, 'Reparar': 2, 'Apagada': 2, 'Daño o cavidad': 2,
         'Cambiar luminaria': 2, 'Reemplazar': 3, 'Tala': 3, 'Retiro de rama': 3, 'Desnivelada': 1, 'Tapa rota': 2,
         'Falta tapa': 3, 'Grietas': 1, 'Filtraciones': 2, 'Sedimento': 1, 'Obstruido': 3}

# tipo: (nombre, parámetros por defecto, es vegetación)
KINDS = {
    'STREETLIGHT': ('Poste de luminaria', {'altura': 9.0, 'empotre': 1.2, 'diam_base': 0.22, 'diam_punta': 0.12,
                                           'brazo': 1.8, 'incl': 10.0, 'potencia': 100, 'material': 'Acero galvanizado'}),
    'EPOLE': ('Poste eléctrico', {'altura': 10.0, 'empotre': 1.5, 'diam_base': 0.32, 'diam_punta': 0.18, 'cruceta': 2.4,
                                  'baja_cruceta': 0.3, 'aisladores': 3, 'material': 'Hormigón armado', 'tension': 'BT'}),
    'TRAFFICLIGHT': ('Semáforo', {'altura': 6.0, 'empotre': 1.0, 'diam_base': 0.2, 'diam_punta': 0.15, 'brazo': 3.0,
                                  'incl': 0.0, 'cabezal': 1.0, 'material': 'Acero galvanizado'}),
    'TREE': ('Árbol', {'altura': 8.0, 'fuste': 2.5, 'copa': 4.0, 'dap': 0.3, 'ramas': 4, 'rf': [1.0] * 4}),
    'PALM': ('Palmera', {'altura': 7.0, 'copa': 5.0, 'dap': 0.35, 'hojas': 9}),
    'SHRUB': ('Arbusto', {'altura': 1.2, 'copa': 1.5}),
    'BENCH': ('Banca', {'altura': 0.8, 'asiento': 0.45, 'fondo': 0.45, 'material': 'Madera'}),
    'MANHOLE': ('Cámara', {'altura': 1.5, 'diam': 1.0}),
}
UNDERGROUND = {'MANHOLE'}       # 'altura' es la profundidad bajo el suelo
VEGETATION = {'TREE', 'PALM', 'SHRUB'}

# bloque de la planta -> tipo de perfil
BLOCK_KIND = {'URB_POSTE': 'STREETLIGHT', 'NET_POSTE_ELEC': 'EPOLE', 'URB_SEMAFORO': 'TRAFFICLIGHT',
              'URB_ARBOL': 'TREE', 'URB_PALMERA': 'PALM', 'URB_ARBUSTO': 'SHRUB', 'URB_BANCA': 'BENCH',
              'NET_CAMARA': 'MANHOLE', 'NET_CAMARA_ELEC': 'MANHOLE'}

# sección: (nombre, parámetros propios, estados o acciones)
_POLE_SECTIONS = {
    'fundacion': ('Fundación', ['empotre'], POLE_STATES),
    'fuste': ('Fuste', ['altura', 'diam_base', 'diam_punta', 'material'], POLE_STATES),
}


def sections(kind, P=None):
    """Secciones designables del tipo, en orden: {id: (nombre, parámetros, acciones)}."""
    if kind == 'STREETLIGHT':
        return dict(_POLE_SECTIONS, brazo=('Brazo', ['brazo', 'incl'], POLE_STATES),
                    luminaria=('Luminaria', ['potencia'], LAMP_STATES))
    if kind == 'EPOLE':
        return dict(_POLE_SECTIONS, fuste=('Fuste', ['altura', 'diam_base', 'diam_punta', 'material', 'tension'], POLE_STATES),
                    cruceta=('Cruceta', ['cruceta', 'baja_cruceta'], POLE_STATES),
                    aisladores=('Aisladores', ['aisladores'], POLE_STATES))
    if kind == 'TRAFFICLIGHT':
        return dict(_POLE_SECTIONS, brazo=('Brazo', ['brazo', 'incl'], POLE_STATES),
                    cabezal=('Cabezal de luces', ['cabezal'], LAMP_STATES))
    if kind == 'TREE':
        out = {'raiz': ('Raíz y cuello', [], ROOT_STATES), 'tronco': ('Tronco', ['dap', 'fuste', 'ramas'], TRUNK_STATES)}
        for i in range(int((P or KINDS['TREE'][1]).get('ramas', 4))):
            out['rama%d' % (i + 1)] = ('Rama %d' % (i + 1), [], BRANCH_ACTIONS)
        out['copa'] = ('Copa', ['altura', 'copa'], CROWN_ACTIONS)
        return out
    if kind == 'PALM':
        return {'raiz': ('Raíz y cuello', [], ROOT_STATES), 'tronco': ('Estípite', ['altura', 'dap'], TRUNK_STATES),
                'copa': ('Corona de hojas', ['copa', 'hojas'], PALM_CROWN_ACTIONS)}
    if kind == 'SHRUB':
        return {'copa': ('Follaje', ['altura', 'copa'], SHRUB_ACTIONS)}
    if kind == 'BENCH':
        return {'patas': ('Patas y anclaje', [], POLE_STATES), 'asiento': ('Asiento', ['asiento', 'fondo', 'material'], POLE_STATES),
                'respaldo': ('Respaldo', ['altura'], POLE_STATES)}
    if kind == 'MANHOLE':
        return {'tapa': ('Tapa', [], COVER_STATES), 'cono': ('Cono de reducción', [], WALL_STATES),
                'cuerpo': ('Cuerpo', ['altura', 'diam'], WALL_STATES), 'radier': ('Radier', [], FLOOR_STATES)}
    return {}


def param_label(kind, key):
    if key == 'altura' and kind in UNDERGROUND:
        return 'Profundidad'
    if key == 'altura' and kind == 'BENCH':
        return 'Altura del respaldo'
    return PARAMS[key][0]


def kind_of_block(name):
    return BLOCK_KIND.get(name or '')


def is_vegetation(kind):
    return kind in VEGETATION


# ------------------------------------------------------------------ ficha
def default_record(kind):
    return {'kind': kind, 'P': copy.deepcopy(KINDS[kind][1]), 'sec': {}, 'hist': []}


def normalize(rec):
    """Completa una ficha guardada (parámetros nuevos, cantidad de ramas) sin perder lo que ya tenía."""
    kind = rec.get('kind')
    out = default_record(kind)
    out['P'].update({k: v for k, v in (rec.get('P') or {}).items() if k in out['P']})
    out['sec'] = copy.deepcopy(rec.get('sec') or {})
    out['hist'] = list(rec.get('hist') or [])
    P = out['P']
    if kind == 'TREE':
        n = max(0, int(P.get('ramas', 4)))
        rf = [float(x) for x in (P.get('rf') or [])][:n]
        P['rf'] = rf + [1.0] * (n - len(rf))
        P['fuste'] = min(P['fuste'], P['altura'] * 0.9)
    valid = sections(kind, P)
    out['sec'] = {k: v for k, v in out['sec'].items() if k in valid}
    return out


def section_action(rec, sid):
    """Estado o acción anotada en la sección (la primera de la lista si no hay)."""
    acts = sections(rec['kind'], rec['P']).get(sid, (None, None, ['']))[2]
    a = (rec['sec'].get(sid) or {}).get('accion')
    return a if a in acts else acts[0]


def section_value(rec, sid, key):
    s = rec['sec'].get(sid) or {}
    if key in s:
        return s[key]
    P = rec['P']
    return {'rebaje': round(P.get('altura', 0) * 0.2, 1), 'despeje': round(P.get('fuste', 0) + 1.0, 1),
            'reduccion': round(P.get('copa', 0) * 0.2, 1), 'corte': 50}.get(key, 0.0)


def level(rec, sid):
    a = section_action(rec, sid)
    if a in LEVEL:
        return LEVEL[a]
    acts = sections(rec['kind'], rec['P']).get(sid, (None, None, ['']))[2]
    return 0 if a == acts[0] else 2       # cualquier poda anotada = intervenir


def pending(rec):
    """Acciones anotadas distintas de la primera opción: [(sección, nombre, acción, valor)]."""
    out = []
    for sid, (name, _p, acts) in sections(rec['kind'], rec['P']).items():
        a = section_action(rec, sid)
        if a != acts[0]:
            key = ACTION_VALUE.get(a)
            out.append((sid, name, a, section_value(rec, sid, key) if key else None))
    return out


def apply_pruning(rec, today=None):
    """Ejecuta las podas anotadas: cambia las medidas del árbol, deja constancia en el historial y limpia las
    acciones. Los estados de revisión (Revisar, Daño, Levanta pavimento...) no son podas y se conservan.
    Devuelve (ficha nueva, lista de textos con lo hecho)."""
    rec = normalize(rec)
    P = rec['P']
    kind = rec['kind']
    done = []
    prune_acts = set(CROWN_ACTIONS[1:] + BRANCH_ACTIONS[1:] + PALM_CROWN_ACTIONS[1:] + SHRUB_ACTIONS[1:])
    for sid, name, act, val in pending(rec):
        if act not in prune_acts:
            continue
        if act in ('Rebaje de copa', 'Rebaje'):
            new = max(P['altura'] - float(val), (P.get('fuste', 0.0) + 0.5) if kind == 'TREE' else 0.2)
            done.append('%s: %s de %.2f m a %.2f m' % (name, act.lower(), P['altura'], new))
            P['altura'] = new
        elif act == 'Levantamiento de copa':
            new = min(float(val), P['altura'] - 0.5)
            if kind == 'TREE':
                for i, (h0, _h1) in enumerate(branch_heights(P)):
                    if h0 < new and P['rf'][i] > 0:
                        P['rf'][i] = 0.0
                        done.append('Rama %d retirada (bajo el despeje)' % (i + 1))
            done.append('%s: altura libre de %.2f m a %.2f m' % (name, P['fuste'], new))
            P['fuste'] = max(P['fuste'], new)
        elif act == 'Despeje lateral':
            new = max(P['copa'] - float(val), 0.3)
            done.append('%s: diámetro de %.2f m a %.2f m' % (name, P['copa'], new))
            P['copa'] = new
        elif act == 'Retiro de rama':
            i = int(sid[4:]) - 1
            P['rf'][i] = 0.0
            done.append('%s retirada' % name)
        elif act == 'Acortamiento':
            i = int(sid[4:]) - 1
            P['rf'][i] = round(P['rf'][i] * float(val) / 100.0, 3)
            done.append('%s acortada al %d %%' % (name, int(val)))
        else:
            done.append('%s: %s' % (name, act.lower()))
        rec['sec'].pop(sid, None)
    if done:
        rec['hist'].append({'fecha': (today or datetime.date.today()).isoformat(), 'hecho': done})
    return rec, done


# ------------------------------------------------------------------ geometría del perfil
def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def _taper(y0, y1, d0, d1, x=0.0):
    return [(x - d0 / 2, y0), (x + d0 / 2, y0), (x + d1 / 2, y1), (x - d1 / 2, y1), (x - d0 / 2, y0)]


def _thick(a, b, w):
    """Banda de ancho w alrededor del segmento ab (polígono cerrado)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1e-9
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny),
            (a[0] + nx, a[1] + ny)]


def _ellipse(cx, cy, rx, ry, n=48, lobes=0, amp=0.0):
    out = []
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        k = 1 - amp + amp * abs(math.cos(lobes * t / 2)) if lobes else 1.0
        out.append((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t)))
    return out


def branch_heights(P):
    """Altura de arranque y de remate de cada rama principal del árbol."""
    n = int(P.get('ramas', 0))
    h, f = P['altura'], P['fuste']
    out = []
    for i in range(n):
        h0 = f + (h - f) * (0.12 + 0.5 * i / max(n, 1))
        out.append((h0, min(h0 + (h - f) * 0.35, h - 0.2)))
    return out


def piece(sid, poly, lines=None, fill=True, aux=None):
    """Pieza del perfil: sección, contorno cerrado (también es el área de clic), líneas de detalle y líneas
    auxiliares (cono de luz: solo se ven en la paleta, no se dibujan en el plano)."""
    return {'sec': sid, 'poly': poly, 'lines': lines or [], 'fill': fill, 'aux': aux or []}


def build(rec):
    """Piezas del perfil, de atrás hacia adelante (la última tapa a las anteriores al designar)."""
    rec = normalize(rec)
    k, P = rec['kind'], rec['P']
    fn = {'STREETLIGHT': _build_streetlight, 'EPOLE': _build_epole, 'TRAFFICLIGHT': _build_traffic,
          'TREE': _build_tree, 'PALM': _build_palm, 'SHRUB': _build_shrub, 'BENCH': _build_bench,
          'MANHOLE': _build_manhole}[k]
    return fn(P, rec)


def _foundation(P, w):
    e = P['empotre']
    return piece('fundacion', _rect(-w / 2, -e - 0.2, w / 2, 0.0), [_rect(-P['diam_base'] / 2, -e, P['diam_base'] / 2, 0)])


def _build_streetlight(P, rec):
    h = P['altura']
    a = math.radians(P['incl'])
    top = (0.0, h)
    end = (P['brazo'] * math.cos(a), h + P['brazo'] * math.sin(a))
    lw, lh = 0.6, 0.16
    lum = [(end[0] - 0.1, end[1] + 0.05), (end[0] + lw, end[1] + 0.02), (end[0] + lw, end[1] - lh),
           (end[0] - 0.1, end[1] - lh * 0.6), (end[0] - 0.1, end[1] + 0.05)]
    cx = end[0] + lw / 2
    cone = [[(cx - 0.2, end[1] - lh), (cx - h * 0.35, 0.0)], [(cx + 0.2, end[1] - lh), (cx + h * 0.35, 0.0)]]
    if section_action(rec, 'luminaria') in ('Apagada', 'Cambiar luminaria'):
        cone = []
    return [_foundation(P, P['diam_base'] * 3.5),
            piece('fuste', _taper(0.0, h, P['diam_base'], P['diam_punta'])),
            piece('brazo', _thick(top, end, max(P['diam_punta'] * 0.5, 0.05))),
            piece('luminaria', lum, aux=cone)]


def _build_epole(P, rec):
    h = P['altura']
    yc = h - P['baja_cruceta']
    c = P['cruceta']
    cr = _rect(-c / 2, yc - 0.06, c / 2, yc + 0.06)
    n = int(P['aisladores'])
    ais = []
    lines = []
    for i in range(n):
        x = -c / 2 + 0.15 + (c - 0.3) * (i / (n - 1) if n > 1 else 0.5)
        ais.append(_rect(x - 0.06, yc + 0.06, x + 0.06, yc + 0.32))
        lines.append([(x - 0.5, yc + 0.34), (x + 0.5, yc + 0.34)])      # conductor
    xs = [p[0] for r in ais for p in r]
    box = _rect(min(xs), yc + 0.06, max(xs), yc + 0.32) if ais else _rect(-0.1, yc, 0.1, yc + 0.3)
    return [_foundation(P, P['diam_base'] * 3),
            piece('fuste', _taper(0.0, h, P['diam_base'], P['diam_punta'])),
            piece('cruceta', cr),
            piece('aisladores', box, ais + lines, fill=False)]


def _build_traffic(P, rec):
    h = P['altura']
    a = math.radians(P['incl'])
    top = (0.0, h - 0.15)
    end = (P['brazo'] * math.cos(a), top[1] + P['brazo'] * math.sin(a))
    ch = P['cabezal']
    head = _rect(end[0] - 0.18, end[1] - 0.05 - ch, end[0] + 0.18, end[1] - 0.05)
    lights = []
    for j in range(3):
        cy = end[1] - 0.05 - ch * (j + 0.5) / 3
        lights.append(_ellipse(end[0], cy, 0.11, min(0.11, ch / 7), 16))
    return [_foundation(P, P['diam_base'] * 3.5),
            piece('fuste', _taper(0.0, h, P['diam_base'], P['diam_punta'])),
            piece('brazo', _thick(top, end, 0.1)),
            piece('cabezal', head, lights)]


def _build_tree(P, rec):
    h, f, c, d = P['altura'], P['fuste'], P['copa'], P['dap']
    cy = (h + f) / 2
    crown = piece('copa', _ellipse(0.0, cy, c / 2, (h - f) / 2, 72, 11, 0.08))
    roots = []
    for x in (-0.9, -0.45, 0.45, 0.9):
        roots.append([(0.0, -0.05), (x * c / 4, -0.35 - abs(x) * 0.25)])
    raiz = piece('raiz', _rect(-c / 4 - 0.1, -0.7, c / 4 + 0.1, 0.0), roots, fill=False)
    t_top = f + (h - f) * 0.55
    tronco = piece('tronco', _taper(0.0, t_top, d * 1.25, d * 0.45))
    out = [raiz, crown, tronco]
    for i in range(len(branch_heights(P))):
        ax = branch_axis(P, i)
        if ax is not None:
            out.append(piece('rama%d' % (i + 1), _thick(ax[0], ax[1], max(d * 0.35, 0.05))))
    return out


def branch_axis(P, i):
    """Arranque y punta de la rama i (ya acortada), o None si fue retirada."""
    hs = branch_heights(P)
    if i >= len(hs):
        return None
    h0, h1 = hs[i]
    rf = P['rf'][i] if i < len(P.get('rf') or []) else 1.0
    if rf <= 0:
        return None
    side = 1 if i % 2 == 0 else -1
    x0 = side * P['dap'] * 0.2
    full = (side * P['copa'] * 0.38, h1)
    return (x0, h0), (x0 + (full[0] - x0) * rf, h0 + (full[1] - h0) * rf)


def _cut_mark(a, b, t, size):
    """Trazo corto perpendicular a ab en la fracción t: dónde va el corte."""
    p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1e-9
    nx, ny = -dy / L * size, dx / L * size
    return [(p[0] - nx, p[1] - ny), (p[0] + nx, p[1] + ny)]


def marks(rec):
    """Líneas de las podas y cortes anotados todavía sin aplicar: [(sección, línea)]."""
    rec = normalize(rec)
    P, kind = rec['P'], rec['kind']
    out = []
    w = P.get('copa', 1.0) / 2 + 0.4
    for sid, _name, act, val in pending(rec):
        if act in ('Rebaje de copa', 'Rebaje'):
            y = max(P['altura'] - float(val), 0.1)
            out.append((sid, [(-w, y), (w, y)]))
        elif act == 'Levantamiento de copa':
            y = float(val)
            out.append((sid, [(-w, y), (w, y)]))
        elif act == 'Despeje lateral':
            x = max(P['copa'] - float(val), 0.3) / 2
            y0, y1 = P.get('fuste', 0.0), P['altura']
            out += [(sid, [(x, y0), (x, y1)]), (sid, [(-x, y0), (-x, y1)])]
        elif act in ('Retiro de rama', 'Acortamiento') and kind == 'TREE':
            ax = branch_axis(P, int(sid[4:]) - 1)
            if ax is not None:
                t = 0.08 if act == 'Retiro de rama' else float(val) / 100.0
                out.append((sid, _cut_mark(ax[0], ax[1], t, max(P['dap'] * 0.6, 0.15))))
        elif act == 'Tala':
            d = P.get('dap', 0.3)
            out.append((sid, [(-d * 1.5, 0.35), (d * 1.5, 0.25)]))
    return out


def _build_palm(P, rec):
    h, c, d = P['altura'], P['copa'], P['dap']
    tronco = piece('tronco', _taper(0.0, h, d * 1.15, d * 0.85),
                   [[(-d * 0.45, y), (d * 0.45, y)] for y in [h * k / 12 for k in range(1, 12)]])
    fr = []
    n = int(P['hojas'])
    for i in range(n):
        a = math.pi * (0.05 + 0.9 * i / max(n - 1, 1))
        L = c / 2
        pts = []
        for s in range(9):
            t = s / 8
            pts.append((math.cos(a) * L * t, h + math.sin(a) * L * t * 0.6 - (L * t) ** 2 * 0.12))
        fr.append(pts)
    xs = [p[0] for l in fr for p in l]
    ys = [p[1] for l in fr for p in l]
    crown = piece('copa', _rect(min(xs), min(ys), max(xs), max(ys) + 0.1), fr, fill=False)
    raiz = piece('raiz', _rect(-d * 2, -0.5, d * 2, 0.0), [[(0, -0.05), (x, -0.45)] for x in (-d * 1.6, 0, d * 1.6)],
                 fill=False)
    return [raiz, tronco, crown]


def _build_shrub(P, rec):
    h, c = P['altura'], P['copa']
    return [piece('copa', _ellipse(0.0, h / 2, c / 2, h / 2, 60, 7, 0.12))]


def _build_bench(P, rec):
    h, s, f = P['altura'], P['asiento'], P['fondo']
    t = 0.05
    patas = piece('patas', _rect(-f / 2, 0.0, f / 2, s - t),
                  [_rect(-f / 2, 0.0, -f / 2 + 0.06, s - t), _rect(f / 2 - 0.06, 0.0, f / 2, s - t)], fill=False)
    asiento = piece('asiento', _rect(-f / 2 - 0.03, s - t, f / 2 + 0.03, s))
    respaldo = piece('respaldo', _thick((f / 2 - 0.03, s), (f / 2 + 0.08, max(h, s + 0.1)), 0.05))
    return [patas, asiento, respaldo]


def _build_manhole(P, rec):
    h, d = P['altura'], P['diam']
    w = 0.12                    # espesor del muro
    top = 0.6                   # tapa
    cone_h = min(0.6, h * 0.35)
    tapa = piece('tapa', _rect(-top / 2 - 0.08, -0.08, top / 2 + 0.08, 0.02))
    cono = piece('cono', [(-top / 2 - w, -0.08), (top / 2 + w, -0.08), (d / 2 + w, -0.08 - cone_h),
                          (-d / 2 - w, -0.08 - cone_h), (-top / 2 - w, -0.08)],
                 [[(-top / 2, -0.08), (-d / 2, -0.08 - cone_h)], [(top / 2, -0.08), (d / 2, -0.08 - cone_h)]], fill=False)
    y0 = -0.08 - cone_h
    cuerpo = piece('cuerpo', _rect(-d / 2 - w, -h + 0.15, d / 2 + w, y0),
                   [_rect(-d / 2 - w, -h + 0.15, -d / 2, y0), _rect(d / 2, -h + 0.15, d / 2 + w, y0)], fill=False)
    radier = piece('radier', _rect(-d / 2 - w - 0.1, -h - 0.05, d / 2 + w + 0.1, -h + 0.15),
                   aux=[[(-d / 2 - 0.8, -h + 0.3), (-d / 2 - w, -h + 0.3)], [(d / 2 + w, -h + 0.25), (d / 2 + 0.8, -h + 0.25)]])
    return [cuerpo, cono, radier, tapa]


def extent(pieces):
    pts = [p for pc in pieces for p in pc['poly']] + [p for pc in pieces for l in pc['lines'] for p in l]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def point_in(poly, p):
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n - 1):
        (x1, y1), (x2, y2) = poly[i], poly[i + 1]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def hit(pieces, p, tol=0.0):
    """Sección bajo el punto p (metros del perfil). Gana la pieza de adelante; con tol se aceptan
    clics cerca del borde de las piezas delgadas (brazo, cruceta)."""
    for pc in reversed(pieces):
        if point_in(pc['poly'], p):
            return pc['sec']
    if tol > 0:
        best, bd = None, tol
        for pc in reversed(pieces):
            poly = pc['poly']
            for a, b in zip(poly, poly[1:]):
                dd = _seg_dist(p, a, b)
                if dd < bd:
                    best, bd = pc['sec'], dd
        return best
    return None


def summary(rec):
    """Texto corto de la ficha (para la barra de mensajes y la ayuda)."""
    rec = normalize(rec)
    P = rec['P']
    name = KINDS[rec['kind']][0]
    parts = [('profundidad %.2f m' if rec['kind'] in UNDERGROUND else 'altura %.1f m') % P['altura']]
    if 'copa' in P:
        parts.append('copa Ø %.1f m' % P['copa'])
    n = len(pending(rec))
    if n:
        parts.append('%d acción(es) anotada(s)' % n)
    return '%s: %s' % (name, ', '.join(parts))
