"""Ayudas comunes de Vivienda y Estructura: elementos que se colocan con un punto y una dirección, con dos puntos
o con un contorno, sus pinzamientos y la numeración automática de marcas."""
import copy
import math
import re

from . import urban as U
from . import walls as W
from ._util import is_kw
from ..core import entities as E
from ..core import geom as G
from ..engine.requests import GetPoint, GetCorner, GetAngle, GetKeyword, Kw

HID = {'tipo_linea': 'HIDDEN', 'escala_tl': 0.02}


class Frame:
    """Coordenadas locales: origen en v[0], x hacia v[1], y a la izquierda (o a la derecha si side = -1)."""

    def __init__(self, rec, side=1):
        self.p = tuple(rec['v'][0][:2])
        d = G.sub(tuple(rec['v'][1][:2]), self.p)
        self.u = G.norm(d) if math.hypot(*d) > 1e-12 else (1.0, 0.0)
        self.n = G.mul(G.perp(self.u), side)

    def __call__(self, x, y):
        return G.add(self.p, G.add(G.mul(self.u, x), G.mul(self.n, y)))

    def pts(self, seq):
        return [self(x, y) for x, y in seq]

    def rect(self, x0, y0, x1, y1):
        return self.pts([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])

    @property
    def deg(self):
        return math.degrees(math.atan2(self.u[1], self.u[0]))


def vert(p):
    return [float(p[0]), float(p[1]), 0.0]


_OPPOSITE = {'L': 'R', 'R': 'L', 'C': 'C', 'T': 'B', 'B': 'T', 'M': 'M'}


def text(layer, p, txt, h, deg=0.0, justif='MC'):
    """Texto girado que siempre se lee derecho: si hay que darlo vuelta, la justificación también se invierte y el
    texto queda en el mismo sitio."""
    rot = E.readable(deg)
    if math.cos(math.radians(rot - deg)) < 0:
        justif = ''.join(_OPPOSITE[c] for c in justif)
    return (layer, 'text', (p, txt, h, rot), {'justif': justif})


def next_mark(s):
    """Marca siguiente: 1 → 2, A → B, Z → AA, V1 → V2, V09 → V10."""
    s = (s or '').strip()
    m = re.match(r'^(.*?)(\d+)$', s)
    if m:
        return m.group(1) + str(int(m.group(2)) + 1).zfill(len(m.group(2)))
    if not re.match(r'^[A-Za-z]{1,2}$', s):
        return s
    n = 0
    for c in s.upper():
        n = n * 26 + ord(c) - 64
    n += 1
    out = ''
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out.lower() if s.islower() else out


# ------------------------------------------------------------------ pinzamientos
def move(rec, d):
    for v in rec['v']:
        v[0] += d[0]
        v[1] += d[1]


def grips_dir(reach=None):
    """Punto y dirección: mover y girar. reach(rec): a qué distancia se muestra el de girar."""
    def grips(rec):
        f = Frame(rec)
        return [(f.p, 'u', ('m', 0)), (f(reach(rec) if reach else 1.0, 0), 'u', ('gira', 0))]

    def apply(rec, tag, idx, p, base):
        if tag == 'm':
            move(rec, G.sub(p, base))
        elif tag == 'gira':
            o = tuple(rec['v'][0][:2])
            if G.dist(o, p) > 1e-6:
                rec['v'][1] = vert(G.add(o, G.norm(G.sub(p, o))))
        else:
            return False
        return True
    return grips, apply


def grips_two():
    def grips(rec):
        a, b = tuple(rec['v'][0][:2]), tuple(rec['v'][1][:2])
        return [(a, 'u', ('punta', 0)), (b, 'u', ('punta', 1)), (G.mid(a, b), 'u', ('m', 0))]

    def apply(rec, tag, idx, p, base):
        if tag == 'm':
            move(rec, G.sub(p, base))
        elif tag == 'punta':
            if G.dist(p, tuple(rec['v'][1 - idx][:2])) > 1e-6:
                rec['v'][idx] = vert(p)
        else:
            return False
        return True
    return grips, apply


def grips_ring(first=0):
    """Contorno: cada vértice y el centro. first = 1 si v[0] es el punto del rótulo."""
    def grips(rec):
        out = [(tuple(v[:2]), 'u', ('punta', i + first)) for i, v in enumerate(rec['v'][first:])]
        if first:
            return [(tuple(rec['v'][0][:2]), 'u', ('punta', 0))] + out
        c = W.polygon([tuple(v[:2]) for v in rec['v']]).pointOnSurface().asPoint()
        return out + [((c.x(), c.y()), 'u', ('m', 0))]

    def apply(rec, tag, idx, p, base):
        if tag == 'm':
            move(rec, G.sub(p, base))
        elif tag == 'punta':
            rec['v'][idx] = vert(p)
            if first and idx >= first:
                rec['P']['manual'] = 1          # contorno corregido a mano: ya no lo rehacen los muros
        else:
            return False
        return True
    return grips, apply


def register_free(tipo, name, defaults, params, builder, grips):
    U.TYPES[tipo] = (name, defaults, params)
    U.FREE_TYPES.add(tipo)
    U.BUILDERS[tipo] = builder
    U.GRIP_FNS[tipo], U.GRIP_APPLY[tipo] = grips


def flip(key):
    def fn(rec):
        rec['P'][key] = -rec['P'].get(key, 1)
    return fn


def scope(ctx, recs, what):
    """De los registros {inst: rec}, los que entran en un cuadro: lo que ya está designado, todo el dibujo o lo que se
    designe ahora (un piso, un departamento)."""
    sel = {e.a.get('inst') for e in ctx.engine.selection} & set(recs)
    if not sel:
        k = yield GetKeyword('Qué %s incluir' % what, options=['Todo el dibujo', 'Designar'], default='Todo el dibujo')
        if not str(k).upper().startswith('D'):
            return recs
        ents = yield from ctx.select('Designe con una ventana la planta')
        sel = {e.a.get('inst') for e in ents} & set(recs)
        if not sel:
            ctx.msg('No se designaron %s.' % what)
    return {i: recs[i] for i in recs if i in sel}


# ------------------------------------------------------------------ colocación
def options_of(tipo):
    return [o for _k, o, _c in U.TYPES[tipo][2]]


def ask(ctx, tipo, P, k):
    """Trata una opción de medidas. Devuelve True si lo era."""
    if not isinstance(k, Kw):
        return False
    if (yield from U.ask_param(ctx, tipo, P, k)):
        U.save_params(ctx, tipo, P)
        ctx.msg(U.describe(ctx, tipo, P))
        return True
    return False


def put(ctx, tipo, v, P, closed=False):
    """Crea el elemento; si es un pilar, limpia los muros al momento, con el comando todavía activo."""
    inst, _e = U.create(ctx, {'tipo': tipo, 'v': [vert(p) for p in v], 'closed': closed, 'P': dict(P)})
    if tipo in W.SOLIDS:
        W.refresh(ctx.doc, {inst})
    return inst


def advance(ctx, tipo, P=None):
    """Deja lista la marca siguiente (V1 → V2) para el próximo elemento de ese tipo."""
    P = P if P is not None else U.current_params(ctx, tipo)
    if P.get('marca'):
        P['marca'] = next_mark(P['marca'])
        U.save_params(ctx, tipo, P)


def draw_point(ctx, tipo, prompt, mark=False, turn=True):
    """Coloca varios con un clic cada uno (pilares, zapatas, cotas de nivel...). Girar fija la dirección."""
    P = U.current_params(ctx, tipo)
    ang = float(ctx.var('URBGIRO_' + tipo, 0.0) or 0.0) if turn else 0.0
    ctx.msg(U.describe(ctx, tipo, P))

    def rec_at(q):
        return {'tipo': tipo, 'v': [vert(q), vert(G.polar(q, ang, 1.0))], 'closed': False, 'P': P}
    while True:
        p = yield GetPoint(prompt, options=options_of(tipo) + (['Girar'] if turn else []), allow_none=True, rubber=False,
                           preview=lambda q: U.preview_lines(rec_at(q)))
        if p is None:
            return
        if turn and is_kw(p, 'GIRAR'):
            a = yield GetAngle('Precise ángulo de rotación', default=math.degrees(ang))
            if a is not None:
                ang = float(a)
                ctx.set_var('URBGIRO_' + tipo, ang)
            continue
        if isinstance(p, Kw):
            yield from ask(ctx, tipo, P, p)
            continue
        put(ctx, tipo, [p, G.polar(p, ang, 1.0)], P)
        if mark:
            advance(ctx, tipo, P)


def draw_two(ctx, tipo, prompt1, prompt2, direction=False, side=None, repeat=False, mark=False, info=None):
    """Coloca con dos puntos. direction: el segundo solo da la dirección. side: pregunta de un tercer clic que
    fija P['lado']; puede ser función(P) que devuelva la pregunta o None."""
    P = U.current_params(ctx, tipo)
    ctx.msg(U.describe(ctx, tipo, P))
    while True:
        p = yield GetPoint(prompt1, options=options_of(tipo), allow_none=True)
        if p is None:
            return
        if isinstance(p, Kw):
            yield from ask(ctx, tipo, P, p)
            continue

        def rec_to(q, p=p):
            e = G.add(p, G.norm(G.sub(q, p))) if direction else q
            return {'tipo': tipo, 'v': [vert(p), vert(e)], 'closed': False, 'P': dict(P)}
        while True:
            q = yield GetPoint(prompt2, base=p, options=options_of(tipo), allow_none=True,
                               preview=lambda c, p=p: U.preview_lines(rec_to(c)) if G.dist(p, c) > 1e-6 else [])
            if isinstance(q, Kw):
                yield from ask(ctx, tipo, P, q)
            elif q is None or G.dist(p, q) > 1e-6:
                break
        if q is None:
            return
        rec = rec_to(q)
        ask_side = side(P) if callable(side) else side
        if ask_side:
            def sided(c, p=p, q=q, rec=rec):
                r = copy.deepcopy(rec)
                r['P']['lado'] = 1 if G.cross(G.sub(q, p), G.sub(c, p)) >= 0 else -1
                return r
            c = yield GetPoint(ask_side, allow_none=True, rubber=False, osnap=False,
                               preview=lambda c: U.preview_lines(sided(c)))
            if isinstance(c, tuple):
                rec = sided(c)
                P['lado'] = rec['P']['lado']
                U.save_params(ctx, tipo, P)
        put(ctx, tipo, rec['v'], rec['P'])
        if info:
            info(ctx, P)
        if mark:
            advance(ctx, tipo, P)
        if not repeat:
            return


def draw_region(ctx, tipo, make=None, inside=True):
    """Contorno por vértices, rectángulo o clic dentro de un recinto. make(contorno) -> puntos v del registro."""
    P = U.current_params(ctx, tipo)
    ctx.msg(U.describe(ctx, tipo, P))
    make = make or (lambda ring: ring)
    extra = ['Rectángulo'] + (['Interior de un recinto'] if inside else [])
    pts = []

    def lines(ring):
        return U.preview_lines({'tipo': tipo, 'v': [vert(p) for p in make(ring)], 'closed': True, 'P': P})
    while True:
        if not pts:
            p = yield GetPoint('Precise primer vértice del contorno', options=extra + options_of(tipo), allow_none=True)
        else:
            p = yield GetPoint('Precise vértice siguiente', base=pts[-1], allow_none=True,
                               options=['Deshacer'] + (['Cerrar'] if len(pts) > 2 else []),
                               preview=lambda c: lines(pts + [c]) if len(pts) > 1 else [])
        if p is None or is_kw(p, 'CERRAR'):
            if len(pts) < 3:
                if pts:
                    ctx.msg('Hacen falta al menos 3 vértices.')
                return None
            break
        if is_kw(p, 'DESHACER'):
            pts.pop()
        elif is_kw(p, 'RECTÁNGULO'):
            a = yield GetPoint('Precise primera esquina')
            b = yield GetCorner('Precise esquina opuesta', base=a)
            if abs(a[0] - b[0]) < 1e-6 or abs(a[1] - b[1]) < 1e-6:
                ctx.msg('El rectángulo no tiene superficie.')
                continue
            pts = [a, (b[0], a[1]), b, (a[0], b[1])]
            break
        elif is_kw(p, 'INTERIOR DE UN RECINTO'):
            q = yield GetPoint('Haga clic dentro del recinto', osnap=False)
            ring = W.room_at(W.live_walls(ctx.doc, solids=True), q)
            if ring is None:
                ctx.msg('Ese punto no está dentro de un recinto cerrado por muros.')
                continue
            pts = ring
            break
        elif isinstance(p, Kw):
            yield from ask(ctx, tipo, P, p)
        elif not pts or G.dist(pts[-1], p) > 1e-6:
            pts.append(p)
    if len(pts) > 3 and G.dist(pts[0], pts[-1]) < 1e-6:
        pts.pop()
    g = W.polygon(pts)
    if g.area() < 1e-6 or not g.isGeosValid():
        ctx.msg('El contorno se cruza a sí mismo o no tiene superficie: no se creó.')
        return None
    return put(ctx, tipo, make(pts), P, closed=True)
