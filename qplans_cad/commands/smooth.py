"""SUAVIZAR (SMOOTHVERTEX): convierte la esquina de una polilínea en una curva tangente a sus dos lados.

La curva queda como un tramo de arco de la misma polilínea (bulge), tangente a los lados rectos vecinos.
No se guarda nada aparte: la esquina original se recupera prolongando esos dos lados, así que la curva se
puede editar siempre:
- con su pinzamiento central (tipo 'sr'): al arrastrarlo hacia la esquina la curva se cierra y hacia afuera
  se abre; llevarlo hasta la esquina la vuelve a dejar viva;
- volviendo a usar SUAVIZAR sobre la curva (nuevo radio; radio 0 = esquina viva).
Dos LÍNEAS que se tocan en el vértice se unen en una polilínea antes de suavizarlas.
"""
import math

from qgis.core import QgsGeometry, QgsPointXY

from . import command
from ..core import entities as E
from ..core import geom as G
from ._util import is_kw
from ..engine.requests import GetDist, GetPoint

TOL = 1e-7
KEEP = 0.999     # la curva deja siempre un trocito del lado recto: así sigue siendo editable


# ------------------------------------------------------------------ geometría sobre la lista de vértices
def _b(v):
    return v[2] if len(v) > 2 else 0.0


def _xy(v):
    return (v[0], v[1])


def _line_x(p1, p2, q1, q2):
    """Intersección de las rectas p1-p2 y q1-q2 (None si son paralelas)."""
    d1, d2 = G.sub(p2, p1), G.sub(q2, q1)
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-12:
        return None
    t = ((q1[0] - p1[0]) * d2[1] - (q1[1] - p1[1]) * d2[0]) / den
    return G.add(p1, G.mul(d1, t))


def _fillet(X, u1, u2, r):
    from .modify import fillet_corner
    return fillet_corner(X, u1, u2, r)


def corner_at(verts, closed, i):
    """Esquina viva en el vértice i entre dos lados rectos: (X, u1, u2, mitad del ángulo, radio máximo) o None."""
    n = len(verts)
    if n < 3 or (not closed and (i <= 0 or i >= n - 1)):
        return None
    prev, v, nxt = verts[(i - 1) % n], verts[i], verts[(i + 1) % n]
    if _b(prev) or _b(v):
        return None                                   # algún lado es curvo
    X = _xy(v)
    l1, l2 = G.dist(_xy(prev), X), G.dist(_xy(nxt), X)
    if l1 < TOL or l2 < TOL:
        return None
    u1, u2 = G.norm(G.sub(_xy(prev), X)), G.norm(G.sub(_xy(nxt), X))
    ang = math.acos(max(-1.0, min(1.0, G.dot(u1, u2))))
    if ang < 1e-6 or abs(ang - math.pi) < 1e-6:
        return None                                   # vértice alineado: no hay esquina
    h = ang / 2
    return X, u1, u2, h, min(l1, l2) * math.tan(h) * KEEP


def fillet_at(verts, closed, j):
    """Curva suavizada en el tramo j (de v[j] a v[j+1]) tangente a los lados rectos vecinos:
    (X, u1, u2, mitad del ángulo, radio actual, radio máximo) o None."""
    n = len(verts)
    if n < 4 if not closed else n < 3:
        return None
    if not closed and (j < 1 or j + 2 > n - 1):
        return None
    a, b = verts[(j - 1) % n], verts[j]
    c, d = verts[(j + 1) % n], verts[(j + 2) % n]
    if not _b(b) or _b(a) or _b(c):
        return None
    X = _line_x(_xy(a), _xy(b), _xy(d), _xy(c))
    if X is None:
        return None
    t = G.dist(X, _xy(b))
    if t < TOL or abs(t - G.dist(X, _xy(c))) > 1e-6 * max(1.0, t):
        return None
    u1, u2 = G.norm(G.sub(_xy(a), X)), G.norm(G.sub(_xy(d), X))
    # los vecinos deben quedar del lado correcto de la esquina (no en su prolongación)
    if G.dot(G.sub(_xy(b), X), u1) <= 0 or G.dot(G.sub(_xy(c), X), u2) <= 0:
        return None
    ang = math.acos(max(-1.0, min(1.0, G.dot(u1, u2))))
    if ang < 1e-6 or abs(ang - math.pi) < 1e-6:
        return None
    h = ang / 2
    r = t * math.tan(h)
    res = _fillet(X, u1, u2, r)
    if not res or res[2] is None or abs(G.arc_bulge(res[2]) - _b(b)) > 1e-6:
        return None                                   # es un arco cualquiera, no una curva tangente
    lmax = min(G.dist(X, _xy(a)), G.dist(X, _xy(d)))
    return X, u1, u2, h, r, lmax * math.tan(h) * KEEP


def radius_from_point(X, u1, u2, h, p):
    """Radio cuya curva pasa a la altura del punto p sobre la bisectriz (arrastrar la curva)."""
    bis = G.norm(G.add(u1, u2))
    m = max(0.0, G.dot(G.sub(p, X), bis))
    s = math.sin(h)
    return m * s / (1 - s) if s < 1 - 1e-9 else m


def smooth_vertex(verts, closed, i, r):
    """Vértices nuevos con la esquina i suavizada con radio r (recortado al máximo posible)."""
    info = corner_at(verts, closed, i)
    if info is None:
        return None
    X, u1, u2, _h, rmax = info
    r = min(r, rmax)
    if r <= TOL:
        return [list(v) for v in verts]
    t1, t2, arc = _fillet(X, u1, u2, r)
    out = [list(v) for v in verts]
    out[i] = [t1[0], t1[1], G.arc_bulge(arc)]
    out.insert(i + 1, [t2[0], t2[1], 0.0])
    return out


def refit(verts, closed, j, r):
    """Cambia el radio de la curva suavizada del tramo j; r ≈ 0 devuelve la esquina viva."""
    info = fillet_at(verts, closed, j)
    if info is None:
        return None
    X, u1, u2, _h, _r, rmax = info
    n = len(verts)
    out = [list(v) for v in verts]
    r = min(r, rmax)
    if r <= max(TOL, rmax * 1e-4):
        out[j] = [X[0], X[1], 0.0]
        del out[(j + 1) % n]
        return out
    t1, t2, arc = _fillet(X, u1, u2, r)
    out[j] = [t1[0], t1[1], G.arc_bulge(arc)]
    k = (j + 1) % n
    out[k] = [t2[0], t2[1], _b(out[k])]
    return out


def fillet_segments(d):
    """Índices de los tramos de la polilínea que son curvas suavizadas (para sus pinzamientos)."""
    v, closed = d.get('v') or [], bool(d.get('closed'))
    return [j for j in range(len(v) if closed else len(v) - 1) if _b(v[j]) and fillet_at(v, closed, j)]


def arc_points(X, u1, u2, r):
    res = _fillet(X, u1, u2, r)
    if not res or res[2] is None:
        return [X]
    t1, t2, arc = res
    pts = E.geom_lines(E.curve_geom('PLINE', {'v': [[t1[0], t1[1], G.arc_bulge(arc)], [t2[0], t2[1], 0.0]],
                                              'closed': False}))
    return pts[0] if pts else [t1, t2]


# ------------------------------------------------------------------ pinzamiento de la curva
def grip_apply(ctx, ent, j, p):
    d = dict(ent.d)
    info = fillet_at(d['v'], bool(d.get('closed')), j)
    if info is None:
        return
    X, u1, u2, h, _r, rmax = info
    r = min(radius_from_point(X, u1, u2, h, p), rmax)
    new = refit(d['v'], bool(d.get('closed')), j, r)
    if new is None:
        return
    d['v'] = new
    ctx.update(ent, E.curve_geom(ent.kind, d), datos=d)
    ctx.msg('Curva: radio %s.' % ctx.fmt_len(r) if r > TOL else 'Esquina viva.')


def grip_preview(ent, j, p):
    d = ent.d
    info = fillet_at(d['v'], bool(d.get('closed')), j)
    if info is None:
        return []
    X, u1, u2, h, _r, rmax = info
    r = min(radius_from_point(X, u1, u2, h, p), rmax)
    return [arc_points(X, u1, u2, r)] if r > TOL else [[G.add(X, G.mul(u1, 1.0)), X, G.add(X, G.mul(u2, 1.0))]]


# ------------------------------------------------------------------ designación
def _nearest_target(ent, p, tol):
    """('arc', j) si p está sobre una curva suavizada, ('v', i) si está cerca de una esquina viva, o None."""
    d = ent.d
    v, closed = d.get('v') or [], bool(d.get('closed'))
    best = None
    pg = QgsGeometry.fromPointXY(QgsPointXY(*p))
    for j in fillet_segments(d):
        arc = E.curve_geom('PLINE', {'v': [list(v[j]), list(v[(j + 1) % len(v)])], 'closed': False})
        dd = arc.distance(pg)
        if dd <= tol * 3 and (best is None or dd < best[0]):
            best = (dd, 'arc', j)
    if best:
        return best[1], best[2]
    cand = [(G.dist(_xy(x), p), i) for i, x in enumerate(v) if corner_at(v, closed, i)]
    if not cand:
        return None
    dd, i = min(cand)
    return ('v', i) if dd <= max(tol * 6, 0) else ('far', i)


def _join_lines(ctx, line, p, tol):
    """Dos LÍNEAS que se tocan en el extremo más cercano a p: se unen en una polilínea de 3 vértices."""
    s = E.entity_segs(line)[0]
    a, b = s[1], s[2]
    X = a if G.dist(a, p) <= G.dist(b, p) else b
    other_end = b if X is a else a
    from ..engine import selection as SEL
    for e in SEL.pick_at(ctx.doc, X, max(tol, 1e-6), all_hits=True, keys=('lin',)) or []:
        if e.uid == line.uid or e.kind != 'LINE':
            continue
        s2 = E.entity_segs(e)[0]
        if G.dist(s2[1], X) < 1e-6:
            far = s2[2]
        elif G.dist(s2[2], X) < 1e-6:
            far = s2[1]
        else:
            continue
        keep = {k: v for k, v in line.a.items() if k in ('capa', 'color', 'tipo_linea', 'grosor', 'transparencia',
                                                        'escala_tl')}
        pl = ctx.add_pline([[other_end[0], other_end[1], 0.0], [X[0], X[1], 0.0], [far[0], far[1], 0.0]], False,
                           **keep)
        ctx.delete([line, e])
        return pl
    return None


def _default_radius(ctx, rmax):
    try:
        r = float(ctx.var('SMOOTHRAD', 0.0) or 0.0)
    except (TypeError, ValueError):
        r = 0.0
    return min(r, rmax) if r > 0 else rmax * 0.4


@command('SMOOTHVERTEX', ['SUAVIZAR', 'SUAVIZARVERTICE', 'SUV'], es='SUAVIZAR',
         note='Convierte la esquina de una polilínea (o de dos líneas que se tocan) en una curva tangente. Se '
              'arrastra para dar la curvatura o se escribe el radio; la curva queda editable con su pinzamiento '
              'central o volviendo a usar SUAVIZAR sobre ella (radio 0 = esquina viva). Opción Todos: toda la '
              'polilínea.')
def SMOOTHVERTEX(ctx):
    from ..engine import selection as SEL
    tol = ctx.engine.pick_tolerance()
    while True:
        p = yield GetPoint('Designe el vértice a suavizar o una curva para cambiarla', options=['Todos'],
                           allow_none=True)
        if p is None or not (isinstance(p, tuple) or is_kw(p, 'TODOS')):
            return
        if is_kw(p, 'TODOS'):
            yield from _smooth_all(ctx)
            continue
        ent = SEL.pick_at(ctx.doc, p, tol, keys=('lin',),
                          filt=lambda e: (e.kind == 'LINE' or 'v' in e.d) and not e.a.get('inst'))
        if ent is None:
            ctx.msg('Designe una polilínea o una línea.')
            continue
        if ent.kind == 'LINE':
            ent = _join_lines(ctx, ent, p, tol)
            if ent is None:
                ctx.msg('Esa línea no comparte el extremo con otra línea: no hay esquina que suavizar.')
                continue
        if 'v' not in ent.d:
            ctx.msg('Ese objeto no tiene vértices que suavizar.')
            continue
        target = _nearest_target(ent, p, tol)
        if target is None:
            ctx.msg('Esa polilínea no tiene esquinas entre lados rectos.')
            continue
        kind, idx = target
        if kind == 'far':
            kind = 'v'                                 # se toma la esquina más cercana
        d = dict(ent.d)
        closed = bool(d.get('closed'))
        if kind == 'v':
            X, u1, u2, h, rmax = corner_at(d['v'], closed, idx)
            cur = _default_radius(ctx, rmax)
        else:
            X, u1, u2, h, cur, rmax = fillet_at(d['v'], closed, idx)

        def prev(c, X=X, u1=u1, u2=u2, h=h, rmax=rmax):
            r = min(radius_from_point(X, u1, u2, h, c), rmax)
            return [arc_points(X, u1, u2, r)] if r > TOL else [[c, X]]
        q = yield GetPoint('Arrastre para dar la curvatura o escriba R para el radio (Intro = %s, máx. %s)' % (
            ctx.fmt_len(cur), ctx.fmt_len(rmax)), options=['Radio'], allow_none=True, preview=prev)
        if is_kw(q, 'RADIO'):
            q = yield GetDist('Radio de la curva (0 = esquina viva, máx. %s)' % ctx.fmt_len(rmax), default=cur)
            if q is None:
                continue
            r = abs(float(q))
        elif isinstance(q, tuple):
            r = radius_from_point(X, u1, u2, h, q)
        elif q is None:
            r = cur
        else:
            return
        if r > rmax + 1e-9:
            ctx.msg('El radio se limitó a %s: los lados no alcanzan para una curva mayor.' % ctx.fmt_len(rmax))
        r = min(r, rmax)
        new = smooth_vertex(d['v'], closed, idx, r) if kind == 'v' else refit(d['v'], closed, idx, r)
        if new is None:
            continue
        d['v'] = new
        ctx.update(ent, E.curve_geom(ent.kind, d), datos=d)
        if r > TOL:
            ctx.set_var('SMOOTHRAD', r)
        ctx.msg('Curva de radio %s. Para cambiarla: su pinzamiento central o SUAVIZAR otra vez.' % ctx.fmt_len(r)
                if r > TOL else 'Esquina viva.')


def _smooth_all(ctx):
    r_ = yield from ctx.entity('Designe la polilínea', keys=('lin',),
                               filt=lambda e: 'v' in e.d and not e.a.get('inst'))
    if not r_:
        return
    ent = r_[0]
    d = dict(ent.d)
    closed = bool(d.get('closed'))
    corners = [i for i in range(len(d['v'])) if corner_at(d['v'], closed, i)]
    if not corners:
        ctx.msg('Esa polilínea no tiene esquinas entre lados rectos.')
        return
    r = yield GetDist('Radio de las curvas', default=float(ctx.var('SMOOTHRAD', 0.0) or 1.0))
    if not r:
        return
    r = abs(float(r))
    v = [list(x) for x in d['v']]
    # cada esquina se reparte los lados con sus vecinas: como mucho la mitad de cada lado
    plan = []
    for i in corners:
        X, u1, u2, h, _rmax = corner_at(v, closed, i)
        n = len(v)
        l1 = G.dist(_xy(v[(i - 1) % n]), X) / (2 if ((i - 1) % n) in corners else 1)
        l2 = G.dist(_xy(v[(i + 1) % n]), X) / (2 if ((i + 1) % n) in corners else 1)
        plan.append((i, X, u1, u2, min(r, min(l1, l2) * math.tan(h) * KEEP)))
    limited = sum(1 for p in plan if p[4] < r - 1e-9)
    out = []
    n = len(v)
    pi = {p[0]: p for p in plan}
    for i, x in enumerate(v):
        if i not in pi or pi[i][4] <= TOL:
            out.append(list(x))
            continue
        _i, X, u1, u2, rr = pi[i]
        t1, t2, arc = _fillet(X, u1, u2, rr)
        out.append([t1[0], t1[1], G.arc_bulge(arc)])
        out.append([t2[0], t2[1], 0.0])
    d['v'] = out
    ctx.update(ent, E.curve_geom(ent.kind, d), datos=d)
    ctx.set_var('SMOOTHRAD', r)
    ctx.msg('%d esquina(s) suavizada(s)%s.' % (len(plan), ' (%d con radio menor porque los lados no alcanzan)'
                                               % limited if limited else ''))
