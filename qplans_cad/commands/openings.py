"""Puertas, ventanas y vanos paramétricos, y el cuadro de puertas y ventanas.

Se colocan con un clic sobre un muro (MURO, TABIQUE o MUROHORMIGON): toman su espesor y lo abren. El registro
guarda las dos jambas sobre el eje del muro (v) y las medidas (P); walls.py hace el corte del muro y las mantiene
en su sitio cuando el muro cambia.

Orientación, mirando de la primera jamba a la segunda:
    lado   1 = la hoja abre hacia la izquierda, -1 = hacia la derecha (cambia de signo al reflejar)
    mano   1 = bisagra en la primera jamba, -1 = en la segunda
"""
import copy
import math

from . import command
from . import _plan as X
from . import urban as U
from . import walls as W
from ._util import is_kw, new_id
from ..core import geom as G
from ..engine.requests import GetPoint, GetKeyword, Kw

U.LAYERS.update({'VIV-PUERTAS': '#ffcc80', 'VIV-VENTANAS': '#80d8ff', 'VIV-VANOS': '#9e9e9e', 'VIV-ROTULOS': '#e0e0e0'})

DOORS = ['Abatir', 'Doble hoja', 'VAivén', 'Corredera', 'Embutida', 'Plegable']
WINDOWS = ['Corredera', 'Fija', 'Abatir', 'Proyectante']
U.CHOICES.update({'hoja': DOORS, 'vidrio': WINDOWS})

_W = ('ancho', 'Ancho', 'dist')
_H = ('alto', 'ALto', 'dist')
_M = ('marca', 'Marca', 'text')
_R = ('rotulo', 'RÓtulo', 'dist0')
U.TYPES.update({
    'DOOR': ('Puerta', {'ancho': 0.8, 'alto': 2.0, 'hoja': 'Abatir', 'marca': '', 'rotulo': 0.12,
                        'lado': 1, 'mano': 1, 'esp': 0.15, 'just': 'C'},
             [_W, _H, ('hoja', 'Tipo', 'choice'), _M, _R]),
    'WINDOW': ('Ventana', {'ancho': 1.2, 'alto': 1.2, 'antepecho': 0.9, 'vidrio': 'Corredera', 'marca': '',
                           'rotulo': 0.12, 'lado': 1, 'mano': 1, 'esp': 0.15, 'just': 'C'},
               [_W, _H, ('antepecho', 'ANtepecho', 'dist0'), ('vidrio', 'Tipo', 'choice'), _M, _R]),
    'OPENING': ('Vano', {'ancho': 0.9, 'alto': 2.1, 'marca': '', 'rotulo': 0.0, 'lado': 1, 'mano': 1, 'esp': 0.15,
                         'just': 'C'}, [_W, _H, _M, _R]),
})
OPENING_TYPES = ('DOOR', 'WINDOW', 'OPENING')
W.OPENINGS.update(OPENING_TYPES)
U.FREE_TYPES.update(OPENING_TYPES)
U.LENGTH_KEYS.extend(k for k in ('alto', 'antepecho') if k not in U.LENGTH_KEYS)
U.HINTS.update({'marca': 'Marca del plano, por ejemplo P1 o V1', 'alto': 'Indique alto',
                'antepecho': 'Altura del antepecho desde el piso terminado'})

JAMB = 0.04          # marco
LEAF = 0.04          # espesor de la hoja
GLASS = 0.03


# ------------------------------------------------------------------ geometría
class _Frame:
    """Coordenadas locales de un vano: x a lo largo del muro (0 en la primera jamba), y hacia la izquierda."""

    def __init__(self, rec):
        self.p, p2 = W.jambs(rec)
        self.w = G.dist(self.p, p2)
        self.u = G.norm(G.sub(p2, self.p))
        self.n = G.perp(self.u)
        self.l, self.r = U._split(float(rec['P'].get('esp', 0.15)), rec['P'].get('just', 'C'))

    def __call__(self, x, y):
        return G.add(self.p, G.add(G.mul(self.u, x), G.mul(self.n, y)))

    def rect(self, x0, y0, x1, y1):
        return [self(x0, y0), self(x1, y0), self(x1, y1), self(x0, y1)]


def _swing(f, x, length, sx, side, deg=90.0):
    """Hoja abatida: (rectángulo de la hoja, arco exacto). Bisagra en x; cerrada apunta hacia sx (±1)."""
    y = f.l if side > 0 else -f.r
    a = math.radians(deg)
    d = (sx * math.cos(a), side * math.sin(a))              # dirección de la hoja abierta
    back = (sx * math.sin(a), -side * math.cos(a))          # grosor, hacia el lado del cierre
    t = min(LEAF, length * 0.2)

    def pt(s, k):
        return f(x + d[0] * s + back[0] * k, y + d[1] * s + back[1] * k)
    # curvatura = tan(ángulo / 4); el signo depende de hacia qué lado gira la hoja
    tip, shut = pt(length, 0), f(x + sx * length, y)
    b = math.tan(a / 4)
    bulge = b if _turns_left(tip, shut, f(x, y)) else -b
    return [pt(0, 0), pt(length, 0), pt(length, t), pt(0, t)], [(tip[0], tip[1], bulge), (shut[0], shut[1], 0.0)]


def _bulge_left():
    """Signo de curvatura que deja el centro del arco a la izquierda del tramo, según core.geom."""
    s = G.bulge_to_arc((0.0, 0.0), (1.0, 0.0), 0.5)
    return s[1][1] > 0


_LEFT_IS_POSITIVE = _bulge_left()


def _turns_left(a, b, c):
    """¿El arco de a a b con centro c lleva curvatura positiva?"""
    return (G.cross(G.sub(b, a), G.sub(c, a)) > 0) == _LEFT_IS_POSITIVE


def _label(f, rec, text, out):
    """Marca o medidas, paralela al muro, del lado contrario a donde abre."""
    h = float(rec['P'].get('rotulo') or 0.0)
    if h <= 0 or not text:
        return
    side = -rec['P'].get('lado', 1)
    y = (f.l + h * 0.6) if side > 0 else -(f.r + h * 0.6)
    ang = math.degrees(math.atan2(f.u[1], f.u[0]))
    from ..core import entities as E
    rot = E.readable(ang)
    flipped = math.cos(math.radians(rot - ang)) < 0         # el texto quedó al revés que el eje
    above = (side > 0) != flipped
    out.append(('VIV-ROTULOS', 'text', (f(f.w / 2, y), text, h, rot), {'justif': 'BC' if above else 'TC'}))


def size_text(rec):
    P = rec['P']
    s = '%s×%s' % (G.fmt(float(P['ancho']), 2), G.fmt(float(P['alto']), 2))
    return '%s %s' % (P['marca'], s) if P.get('marca') else s


def _frames(f, lay, out):
    k = min(JAMB, f.w * 0.1)
    out.append((lay, 'ring', f.rect(0, -f.r, k, f.l), {}))
    out.append((lay, 'ring', f.rect(f.w - k, -f.r, f.w, f.l), {}))
    return k


def build_door(rec, _pts, _closed):
    f, P = _Frame(rec), rec['P']
    lay = 'VIV-PUERTAS'
    out = []
    if f.w < 1e-6:
        return out
    k = _frames(f, lay, out)
    # proyección del dintel en ambas caras: también cierra el contorno del recinto
    for y in (f.l, -f.r):
        out.append(('VIV-VANOS', 'line', [f(k, y), f(f.w - k, y)], {'tipo_linea': 'HIDDEN', 'escala_tl': 0.02}))
    clear = f.w - 2 * k
    side = 1 if P.get('lado', 1) >= 0 else -1
    hand = 1 if P.get('mano', 1) >= 0 else -1
    mid = (f.l - f.r) / 2
    esp = f.l + f.r
    kind = str(P.get('hoja', 'Abatir')).upper()
    hinge = k if hand > 0 else f.w - k

    def leaf(x, length, sx, s):
        ring, arc = _swing(f, x, length, sx, s)
        out.append((lay, 'ring', ring, {}))
        out.append((lay, 'curve', arc, {}))
    if kind.startswith('DOB'):
        leaf(k, clear / 2, 1, side)
        leaf(f.w - k, clear / 2, -1, side)
    elif kind.startswith('VA'):
        # vaivén: la hoja se dibuja a un lado y el arco a los dos
        leaf(hinge, clear, hand, side)
        out.append((lay, 'curve', _swing(f, hinge, clear, hand, -side)[1], {}))
    elif kind.startswith('COR'):
        t = min(LEAF, esp / 3)
        over = min(0.05, clear * 0.1)
        out.append((lay, 'ring', f.rect(k, mid, k + clear / 2 + over, mid + t), {}))
        out.append((lay, 'ring', f.rect(f.w - k - clear / 2 - over, mid - t, f.w - k, mid), {}))
    elif kind.startswith('EMB'):
        # la hoja se guarda dentro del muro, del lado de la bisagra
        t = min(LEAF, esp / 3)
        a, b = (-clear, k) if hand > 0 else (f.w - k, f.w + clear)
        out.append((lay, 'ring', f.rect(a, mid - t / 2, b, mid + t / 2), {'tipo_linea': 'HIDDEN', 'escala_tl': 0.02}))
        a, b = (k, k + clear * 0.35) if hand > 0 else (f.w - k - clear * 0.35, f.w - k)
        out.append((lay, 'ring', f.rect(a, mid - t / 2, b, mid + t / 2), {}))
    elif kind.startswith('PLE'):
        y0 = f.l if side > 0 else -f.r
        step = clear * 0.6 / 4
        depth = side * math.sqrt(max((clear / 4) ** 2 - step ** 2, 0.0))
        pts = [f(hinge + hand * step * i, y0 + (depth if i % 2 else 0.0)) for i in range(5)]
        out.append((lay, 'line', pts, {'grosor': 0.35}))
    else:
        leaf(hinge, clear, hand, side)
    _label(f, rec, size_text(rec), out)
    return out


def build_window(rec, _pts, _closed):
    f, P = _Frame(rec), rec['P']
    lay = 'VIV-VENTANAS'
    out = []
    if f.w < 1e-6:
        return out
    k = _frames(f, lay, out)
    for y in (f.l, -f.r):                                    # alféizar por dentro y por fuera
        out.append((lay, 'line', [f(k, y), f(f.w - k, y)], {}))
    clear = f.w - 2 * k
    side = 1 if P.get('lado', 1) >= 0 else -1
    mid, esp = (f.l - f.r) / 2, f.l + f.r
    t = min(GLASS, esp / 4)
    kind = str(P.get('vidrio', 'Corredera')).upper()
    if kind.startswith('COR'):
        over = min(0.04, clear * 0.1)
        out.append((lay, 'ring', f.rect(k, mid, k + clear / 2 + over, mid + t), {}))
        out.append((lay, 'ring', f.rect(f.w - k - clear / 2 - over, mid - t, f.w - k, mid), {}))
    else:
        out.append((lay, 'ring', f.rect(k, mid - t / 2, f.w - k, mid + t / 2), {}))
        if kind.startswith('ABA'):
            for x, sx in ((k, 1), (f.w - k, -1)):
                ring, arc = _swing(f, x, clear / 2, sx, side)
                out.append((lay, 'line', ring[:2], {}))
                out.append((lay, 'curve', arc, {'tipo_linea': 'HIDDEN', 'escala_tl': 0.02}))
        elif kind.startswith('PRO'):
            y0 = f.l if side > 0 else -f.r
            d = side * min(0.35, clear * 0.5)
            out.append((lay, 'line', [f(k, y0), f(k, y0 + d), f(f.w - k, y0 + d), f(f.w - k, y0)],
                        {'tipo_linea': 'HIDDEN', 'escala_tl': 0.02}))
    text = size_text(rec)
    if float(P.get('antepecho') or 0) > 0:
        text += ' a=%s' % G.fmt(float(P['antepecho']), 2)
    _label(f, rec, text, out)
    return out


def build_opening(rec, _pts, _closed):
    f = _Frame(rec)
    if f.w < 1e-6:
        return []
    out = [('VIV-VANOS', 'line', [f(0, y), f(f.w, y)], {'tipo_linea': 'HIDDEN', 'escala_tl': 0.02}) for y in (f.l, -f.r)]
    _label(f, rec, size_text(rec), out)
    return out


U.BUILDERS.update(DOOR=build_door, WINDOW=build_window, OPENING=build_opening)


# ------------------------------------------------------------------ pinzamientos y edición
def _grips(rec):
    f = _Frame(rec)
    side = 1 if rec['P'].get('lado', 1) >= 0 else -1
    y = f.l if side > 0 else -f.r
    out = [(f(f.w / 2, 0), 'u', ('m', 0)), (f(0, 0), 'u', ('jamba', 0)), (f(f.w, 0), 'u', ('jamba', 1))]
    if rec['tipo'] != 'OPENING':
        out.append((f(f.w / 2, y + side * max(f.w * 0.35, 0.15)), 'u', ('abre', 0)))
    return out


def _grip_apply(rec, tag, idx, p, base):
    f = _Frame(rec)
    if tag == 'm':
        # se desliza a lo largo del muro; si se lleva lejos de él, queda suelta o pasa a otro muro
        d = G.sub(p, base)
        if abs(G.dot(d, f.n)) <= f.l + f.r + 0.1:
            d = G.mul(f.u, G.dot(d, f.u))
        for v in rec['v']:
            v[0] += d[0]
            v[1] += d[1]
        return True
    if tag == 'jamba':
        x = G.dot(G.sub(p, f.p), f.u)
        x = min(x, f.w - 0.1) if idx == 0 else max(x, 0.1)
        q = f(x, 0)
        rec['v'][idx][0], rec['v'][idx][1] = q
        rec['P']['ancho'] = G.dist(*W.jambs(rec))
        return True
    if tag == 'abre':
        _aim(rec, p)
        return True
    return False


def _aim(rec, p):
    """Orienta la hoja hacia p: el lado del muro donde está y la bisagra en la jamba más cercana."""
    f = _Frame(rec)
    d = G.sub(p, f.p)
    y = G.dot(d, f.n) - (f.l - f.r) / 2
    if abs(y) > 1e-9:
        rec['P']['lado'] = 1 if y > 0 else -1
    rec['P']['mano'] = 1 if G.dot(d, f.u) <= f.w / 2 else -1


def set_width(rec, w):
    """Cambia el ancho conservando el centro."""
    f = _Frame(rec)
    a, b = f(f.w / 2 - w / 2, 0), f(f.w / 2 + w / 2, 0)
    rec['v'] = [[a[0], a[1], 0.0], [b[0], b[1], 0.0]]
    rec['P']['ancho'] = w


def _flip_side(rec):
    rec['P']['lado'] = -rec['P'].get('lado', 1)


def _flip_hand(rec):
    rec['P']['mano'] = -rec['P'].get('mano', 1)


def _after_edit(rec):
    if abs(G.dist(*W.jambs(rec)) - float(rec['P']['ancho'])) > 1e-9:
        set_width(rec, float(rec['P']['ancho']))


for _t in OPENING_TYPES:
    U.GRIP_FNS[_t] = _grips
    U.GRIP_APPLY[_t] = _grip_apply
    U.NORMALIZE[_t] = _after_edit
for _t in ('DOOR', 'WINDOW'):
    U.EDIT_EXTRA[_t] = {'Lado': _flip_side, 'MAno': _flip_hand}


# ------------------------------------------------------------------ colocación
class Placer:
    """Dónde cabe un vano: conoce los muros, los pilares y los vanos ya puestos."""

    def __init__(self, doc):
        live = doc.used_insts()
        self.all = W.live_walls(doc, live, solids=True)
        self.walls = [w for w in self.all if not w.solid and w.segs]
        self.ops = list(W.live_openings(doc, live).values())

    def host(self, p, tol):
        best = None
        for w in self.walls:
            if not w.near((p[0], p[1], p[0], p[1]), tol):
                continue
            _q, d, i, t = w.nearest(p)
            d -= max(w.left, w.right)
            if d <= tol and (best is None or d < best[0]):
                best = (d, w, i, t)
        return best

    def _free(self, w, i):
        """Intervalos libres del tramo i: sin esquinas, otros muros que llegan, pilares ni otros vanos."""
        s = w.segs[i]
        L = G.seg_length(s)
        busy = []
        n = len(w.segs)
        half = max(w.left, w.right)
        for j, at_end in ((i - 1, False), (i + 1, True)):
            if not w.closed and not 0 <= j < n:
                continue
            o = w.segs[j % n]
            a = G.seg_dir_at(s, L if at_end else 0.0)
            b = G.seg_dir_at(o, 0.0 if at_end else G.seg_length(o))
            if abs(math.sin(a - b)) > 1e-3:
                busy.append((L - half, L) if at_end else (0.0, half))
        line = W.QgsGeometry.fromPolylineXY([W.QgsPointXY(*q) for q in G.seg_densify(s)])
        for o in self.all:
            if o is w or not o.near(w) or o.body.isEmpty():
                continue
            hit = line.intersection(o.body)
            if hit is None or hit.isEmpty():
                # un muro que llega a la cara sin tocar el eje también ocupa su ancho
                touch = w.body.intersection(W._grow(o.body, W.EPS)) if w.touches(o) else None
                if touch is None or touch.isEmpty():
                    continue
                hit = touch
            for part in hit.asGeometryCollection():         # un muro cerrado cruza el eje en varios sitios
                ts = [G.seg_nearest(s, (v.x(), v.y())) for v in part.vertices()]
                ts = [t for _q, d, t in ts if d <= w.left + w.right]
                if ts and max(ts) - min(ts) > 1e-6:
                    busy.append((min(ts), max(ts)))
        for r in self.ops:
            if W.hosts(w, r):
                a, b = (G.seg_nearest(s, q) for q in W.jambs(r))
                if a[1] <= W.ON_AXIS and b[1] <= W.ON_AXIS:
                    busy.append((min(a[2], b[2]), max(a[2], b[2])))
        free, x = [], 0.0
        for a, b in sorted(busy):
            if a > x:
                free.append((x, a))
            x = max(x, b)
        if x < L:
            free.append((x, L))
        return free

    def fit(self, p, width, tol):
        """(muro, jambas) del lugar libre más cercano a p, o (muro | None, None) si no hay muro o no cabe."""
        h = self.host(p, tol)
        if h is None:
            return None, None
        _d, w, i, t = h
        run = W.along(w.segs[i], width)
        best = None
        for a, b in self._free(w, i):
            if b - a < run - 1e-9:
                continue
            c = min(max(t, a + run / 2), b - run / 2)
            if best is None or abs(c - t) < abs(best - t):
                best = c
        if best is None:
            return w, None
        return w, W.place(w.segs, i, best, width)


def _draw(ctx, tipo, aim):
    P = U.current_params(ctx, tipo)
    P['marca'] = P.get('marca') or ''
    name = U.TYPES[tipo][0].lower()
    popts = [o for _k, o, _c in U.TYPES[tipo][2]]
    ctx.msg(U.describe(ctx, tipo, P))
    count = 0
    while True:
        spot = Placer(ctx.doc)
        if not spot.walls:
            ctx.msg('No hay muros en el dibujo. Dibuje primero un MURO, TABIQUE o MUROHORMIGON.')
            return
        tol = max(ctx.tol() * 2, 0.05)

        def rec_at(q):
            w, j = spot.fit(q, float(P['ancho']), tol)
            if j is None:
                return None
            rec = {'tipo': tipo, 'v': [[j[0][0], j[0][1], 0.0], [j[1][0], j[1][1], 0.0]], 'closed': False, 'P': dict(P)}
            return W.adopt(w, rec)

        def preview(q):
            rec = rec_at(q)
            return U.preview_lines(rec) if rec else []
        p = yield GetPoint('Haga clic en el muro donde va la %s' % name if tipo != 'OPENING'
                           else 'Haga clic en el muro donde va el vano', options=popts, allow_none=True, preview=preview,
                           rubber=False)
        if p is None:
            break
        if isinstance(p, Kw):
            if (yield from U.ask_param(ctx, tipo, P, p)):
                U.save_params(ctx, tipo, dict(P, marca=''))     # la marca es de esta tanda, no de las siguientes
                ctx.msg(U.describe(ctx, tipo, P))
            continue
        rec = rec_at(p)
        if rec is None:
            ctx.msg('No hay un muro en ese punto.' if spot.host(p, tol) is None else
                    'No cabe: no queda un tramo libre de %s en ese muro.' % ctx.fmt_len(float(P['ancho'])))
            continue
        if aim(P):
            def aimed(q, rec=rec):
                r = copy.deepcopy(rec)
                _aim(r, q)
                return r
            q = yield GetPoint('Haga clic hacia donde abre, cerca de la bisagra (Intro = como se ve)', allow_none=True,
                               rubber=False, osnap=False, preview=lambda q: U.preview_lines(aimed(q)))
            if isinstance(q, tuple):
                rec = aimed(q)
                P['lado'], P['mano'] = rec['P']['lado'], rec['P']['mano']
        inst, _e = U.create(ctx, rec)
        W.refresh(ctx.doc, {inst})              # el muro se abre al momento, con el comando todavía activo
        count += 1
    if count:
        ctx.msg('%s: %d colocadas.' % (U.TYPES[tipo][0], count) if tipo != 'OPENING' else 'Vanos: %d colocados.' % count)


@command('DOOR', ['PUERTA', 'PUERTAS'], es='PUERTA',
         note='Clic sobre un muro y luego hacia donde abre. Toma el espesor del muro y lo abre; si el muro se mueve o '
              'se estira, lo sigue. Tipos: Abatir, Doble hoja, Vaivén, Corredera, Embutida y Plegable.')
def DOOR(ctx):
    yield from _draw(ctx, 'DOOR', lambda P: not str(P['hoja']).upper().startswith('COR'))


@command('WINDOW', ['VENTANA'], es='VENTANA',
         note='Clic sobre un muro: ancho, alto y antepecho. Tipos: Corredera, Fija, Abatir y Proyectante. El muro se '
              'abre solo y se cierra si se borra.')
def WINDOW(ctx):
    yield from _draw(ctx, 'WINDOW', lambda P: str(P['vidrio']).upper()[:3] in ('ABA', 'PRO'))


@command('OPENING', ['VANO', 'VANOS', 'PASO'], es='VANO',
         note='Abertura sin puerta en un muro, con la proyección del dintel en trazos.')
def OPENING(ctx):
    yield from _draw(ctx, 'OPENING', lambda P: False)


# ------------------------------------------------------------------ cuadro de puertas y ventanas
def _kind_of(rec):
    return {'DOOR': rec['P'].get('hoja'), 'WINDOW': rec['P'].get('vidrio')}.get(rec['tipo']) or 'Vano'


def _schedule(recs):
    """Agrupa por clase y medidas; respeta las marcas puestas a mano y numera el resto. [(marca, rec, [inst])]"""
    order = {'DOOR': 0, 'WINDOW': 1, 'OPENING': 2}
    prefix = {'DOOR': 'P', 'WINDOW': 'V', 'OPENING': 'VA'}

    def size(r):
        P = r['P']
        return (order[r['tipo']], str(_kind_of(r)), round(float(P['ancho']), 3), round(float(P['alto']), 3),
                round(float(P.get('antepecho') or 0), 3))
    groups = {}
    for i in sorted(recs):
        r = recs[i]
        groups.setdefault(size(r) + (r['P'].get('marca') or '',), []).append(i)
    used = {k[-1] for k in groups if k[-1]}
    # los que no tienen marca toman la de uno igual que sí la tenga
    for k in sorted(groups):
        if not k[-1]:
            twin = next((m for m in sorted(groups) if m[-1] and m[:-1] == k[:-1]), None)
            if twin:
                groups[twin] += groups.pop(k)
    rows, n = [], {}
    for k in sorted(groups, key=lambda g: (g[0], g[-1] == '', g)):
        rec = recs[groups[k][0]]
        mark = k[-1]
        while not mark:
            n[rec['tipo']] = n.get(rec['tipo'], 0) + 1
            m = '%s%d' % (prefix[rec['tipo']], n[rec['tipo']])
            mark = '' if m in used else m
        used.add(mark)
        rows.append((mark, rec, groups[k]))
    return rows


@command('OPENINGTABLE', ['CUADROVANOS', 'CUADROPUERTAS', 'CUADROVENTANAS'], es='CUADROVANOS',
         note='Numera puertas, ventanas y vanos iguales con la misma marca (P1, V1...), la escribe en el plano y arma '
              'el cuadro con tipo, ancho, alto, antepecho y cantidad. De todo el dibujo o de lo que se designe. '
              'El cuadro se actualiza solo.')
def OPENINGTABLE(ctx):
    from .annotate import build_table
    recs = W.live_openings(ctx.doc)
    if not recs:
        ctx.msg('No hay puertas ni ventanas en el dibujo. Colóquelas con PUERTA, VENTANA o VANO.')
        return
    recs = yield from X.scope(ctx, recs, 'puertas y ventanas')
    if not recs:
        return
    k = yield GetKeyword('Marcas', options=['Conservar las puestas', 'Numerar todo de nuevo'],
                         default='Conservar las puestas')
    if str(k).startswith('N'):
        recs = {i: dict(r, P=dict(r['P'], marca='')) for i, r in recs.items()}
    rows = _schedule(recs)
    now = W.live_openings(ctx.doc)
    for mark, _r, insts in rows:
        for i in insts:
            if now[i]['P'].get('marca') != mark:
                rec = copy.deepcopy(now[i])
                rec['P']['marca'] = mark
                U.rebuild(ctx, i, rec)
        ctx.msg('%-5s %-10s %-12s %s  × %d' % (mark, U.TYPES[_r['tipo']][0], _kind_of(_r), size_text(_r).split(' ')[-1],
                                               len(insts)))
    p = yield GetPoint('Precise punto de inserción del cuadro (Intro = sin cuadro)', allow_none=True)
    if not isinstance(p, tuple):
        return
    hs = [float(r['P'].get('rotulo') or 0) for r in recs.values()]
    h = max([x for x in hs if x > 0] or [0.12]) * 1.25
    whole = set(recs) == set(now)
    build_table(ctx, new_id(), {'ins': list(p), 'cw': h * 9, 'rh': h * 2.2, 'h': h, 'cells': _cells(ctx.doc, rows),
                                'title': True, 'vanos': 'todos' if whole else sorted(recs)})
    ctx.msg('Cuadro creado. Se actualiza solo al agregar, cambiar o borrar %s.' % (
        'puertas y ventanas' if whole else 'las puertas y ventanas designadas'))


def _cells(doc, rows):
    from ..core import units
    f, ab = units.factor(doc), units.abbr(doc)
    cells = [['Cuadro de puertas y ventanas'] + [''] * 6,
             ['Marca', 'Elemento', 'Tipo', 'Ancho (%s)' % ab, 'Alto (%s)' % ab, 'Antepecho (%s)' % ab, 'Cantidad']]
    for mark, r, insts in rows:
        P = r['P']
        cells.append([mark, U.TYPES[r['tipo']][0], _kind_of(r) if r['tipo'] != 'OPENING' else '—',
                      G.fmt(float(P['ancho']) / f, 3), G.fmt(float(P['alto']) / f, 3),
                      G.fmt(float(P['antepecho']) / f, 3) if 'antepecho' in P else '—', str(len(insts))])
    cells.append(['', '', '', '', '', 'TOTAL', '=SUM(G3:G%d)' % len(cells) if rows else '0'])
    return cells


def on_commit(doc, ops):
    """Document.end: si cambió una puerta, ventana o vano, pone al día los cuadros y numera los nuevos."""
    urb = doc.meta.get('urbanos') or {}

    def concerns(op):
        if op[0] == 'meta':
            return op[1] == 'urbanos'
        if op[0] not in ('add', 'del'):
            return False
        return (urb.get(op[4].get('inst')) or {}).get('tipo') in OPENING_TYPES
    if not any(concerns(op) for op in ops):
        return
    heads = [e for e in doc.entities(expr='"entidad" = \'TABLE\' AND "datos" LIKE \'%"vanos"%\'', keys=('lin',),
                                     visible_only=False) if e.d.get('vanos')]
    if not heads:
        return
    from .annotate import build_table
    from .dimassoc import _DocCtx
    ctx = _DocCtx(doc)
    live = W.live_openings(doc)
    for head in heads:
        meta = dict(head.d)
        which = meta['vanos']
        rows = _schedule({i: r for i, r in live.items() if which == 'todos' or i in which})
        cells = _cells(doc, rows)
        old = {r[0]: r[7:] for r in meta['cells'] if r}
        width = max(len(r) for r in meta['cells'])
        for c in cells:                                      # columnas que agregó el usuario
            extra = list(old.get(c[0], []))
            c += extra + [''] * (width - len(c) - len(extra))
        for mark, _r, insts in rows:
            for i in insts:
                if live[i]['P'].get('marca') != mark:
                    rec = copy.deepcopy(live[i])
                    rec['P']['marca'] = mark
                    U.rebuild(ctx, i, rec)
                    live[i] = rec
        if cells != meta['cells']:
            inst, capa = head.a['inst'], head.a['capa']
            build_table(ctx, inst, dict(meta, cells=cells))
            for e in doc.by_attr('inst', inst):
                if e.a.get('capa') != capa:
                    doc.update(e, None, capa=capa)
