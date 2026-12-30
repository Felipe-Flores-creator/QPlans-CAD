"""Acotado automático de plantas: tres líneas de cota por fachada, como en un plano de arquitectura.

    1ª (junto al edificio)  puertas, ventanas y quiebres de la fachada
    2ª                      ejes de los muros que llegan a la fachada
    3ª                      ancho total

Cada fachada se trata igual: la planta se gira hasta dejarla abajo. Las cotas llevan data['auto'] para que repetir el
comando reemplace las anteriores del mismo edificio en vez de encimarlas.
"""
import math

from qgis.core import QgsGeometry, QgsPointXY

from . import command
from . import _plan as X
from . import urban as U
from . import walls as W
from . import dims as D
from ..core import anno as A
from ..core import entities as E
from ..core import geom as G
from ..engine.requests import GetKeyword, GetString

SAME = 0.02             # posiciones a menos de 2 cm son la misma
LAYER = 'VIV-COTAS'
U.LAYERS.setdefault(LAYER, '#78909c')


def buildings(walls):
    """[(contorno exterior, cuerpo de los muros, [muros])] de cada edificio."""
    bodies = [W._grow(w.body, W.EPS) for w in walls if not w.body.isEmpty()]
    if not bodies:
        return []
    out = []
    for part in sorted(W.polygons(QgsGeometry.unaryUnion(bodies)), key=lambda g: -W.polygon(E.geom_lines(g)[0][:-1]).area()):
        ring = W.polygon(E.geom_lines(part)[0][:-1])
        host = next((b for b in out if b[0].contains(part)), None)
        if host:
            host[1].append(part)        # muro suelto o pilar dentro de otro edificio
        else:
            out.append((ring, [part]))
    res = []
    for ring, parts in out:
        mine = [w for w in walls if not w.body.isEmpty() and w.body.intersects(ring)]
        if any(not w.solid for w in mine):
            res.append((ring, QgsGeometry.unaryUnion(parts), mine))
    return res


def main_angle(walls):
    """Dirección dominante de los muros, entre -45° y 45°."""
    votes = {}
    for w in walls:
        for s in w.segs:
            if s[0] == 'L' and G.dist(s[1], s[2]) > 1e-6:
                a = G.angle_of(s[1], s[2]) % (math.pi / 2)
                key = round(math.degrees(a) * 2) % 180
                n, best = votes.get(key, (0.0, (0.0, 0.0)))
                L = G.dist(s[1], s[2])
                votes[key] = (n + L, max(best, (L, a)))
    if not votes:
        return 0.0
    a = max(votes.values())[1][1]
    return a - math.pi / 2 if a > math.pi / 4 + 1e-9 else a


class Side:
    """Una fachada, con la planta girada para que quede abajo (y crece hacia adentro)."""

    def __init__(self, ring, body, walls, ops, ang):
        self.ang = ang
        c = ring.boundingBox().center()
        self.o = (c.x(), c.y())
        self.u = (math.cos(ang), math.sin(ang))
        self.n = G.perp(self.u)
        self.body = self._local(body)
        self.ring = [self.to(p) for p in E.geom_lines(ring)[0][:-1]]
        xs, ys = [p[0] for p in self.ring], [p[1] for p in self.ring]
        self.x0, self.x1, self.y0, self.y1 = min(xs), max(xs), min(ys), max(ys)
        self.walls, self.ops = walls, ops

    def to(self, p):
        d = G.sub(p, self.o)
        return G.dot(d, self.u), G.dot(d, self.n)

    def world(self, x, y):
        return G.add(self.o, G.add(G.mul(self.u, x), G.mul(self.n, y)))

    def _local(self, g):
        g = QgsGeometry(g)
        g.translate(-self.o[0], -self.o[1])
        g.rotate(math.degrees(self.ang), QgsPointXY(0, 0))      # QGIS gira en el sentido del reloj
        return g

    def _hits(self, x, ya, yb):
        """Tramos [(y inferior, y superior)] donde la vertical en x atraviesa muros, entre ya e yb."""
        line = QgsGeometry.fromPolylineXY([QgsPointXY(x, ya), QgsPointXY(x, yb)])
        hit = line.intersection(self.body)
        if hit is None or hit.isEmpty():
            return []
        out = []
        for l in E.geom_lines(hit):
            ys = [p[1] for p in l]
            if max(ys) - min(ys) > 1e-6:
                out.append((min(ys), max(ys)))
        return sorted(out)

    def face(self, x):
        """Altura a la que se encuentra la fachada mirando desde abajo en x."""
        x = min(max(x, self.x0 + 1e-3), self.x1 - 1e-3)
        h = self._hits(x, self.y0 - 1, self.y1 + 1)
        return h[0][0] if h else self.y0

    def _seen(self, x, y, limit):
        """¿Desde (x, y) hacia abajo solo está el propio muro? (es decir, da a la fachada)"""
        h = self._hits(min(max(x, self.x0 + 1e-3), self.x1 - 1e-3), self.y0 - 1, y)
        return len(h) <= 1 and sum(b - a for a, b in h) <= limit

    def openings(self):
        xs = [self.x0, self.x1]
        for r in self.ops:
            a, b = (self.to(p) for p in W.jambs(r))
            if abs(a[1] - b[1]) > 0.05 * abs(a[0] - b[0]):
                continue                # está en un muro de otra dirección
            m = G.mid(a, b)
            if self._seen(m[0], m[1], float(r['P'].get('esp', 0.15)) + 0.01):
                xs += [a[0], b[0]]
        for x, _y in self.ring:         # quiebres: donde la fachada avanza o retrocede
            if self.x0 + SAME < x < self.x1 - SAME and abs(self.face(x - 2e-3) - self.face(x + 2e-3)) > 0.05:
                xs.append(x)
        return unique(xs)

    def axes(self):
        thick = max([w.left + w.right for w in self.walls if not w.solid] or [0.2])
        xs = []
        for w in self.walls:
            for s in w.segs:
                if s[0] != 'L':
                    continue
                a, b = self.to(s[1]), self.to(s[2])
                L = G.dist(a, b)
                if L < 0.3 or abs(a[0] - b[0]) > 0.02 * L:
                    continue
                low = a if a[1] < b[1] else b
                # eje al centro del espesor, aunque el muro se haya trazado por una de sus caras
                shift = G.mul(G.perp(G.norm(G.sub(b, a))), (w.left - w.right) / 2)
                x = low[0] + shift[0]
                if self._seen(x, low[1], 1.5 * thick + 0.01):
                    xs.append(x)
        return unique(xs)


def unique(xs):
    out = []
    for x in sorted(xs):
        if not out or x - out[-1] > SAME:
            out.append(x)
    return out


def side_dims(side, txt):
    """Datos de las cotas de una fachada."""
    vanos, ejes = side.openings(), side.axes()
    rows = [r for r in (vanos if len(vanos) > 2 else None, ejes if len(ejes) > 1 else None) if r]
    rows.append([side.x0, side.x1])
    out = []
    for i, xs in enumerate(rows):
        y = side.y0 - txt * (5 + 3.8 * i)
        for a, b in zip(xs, xs[1:]):
            out.append({'tipo': 'lin', 'ang': side.ang, 'p1': list(side.world(a, side.face(a))),
                        'p2': list(side.world(b, side.face(b))), 'pd': list(side.world((a + b) / 2, y)),
                        'assoc': {}, 'auto': 1, 'ajuste': 1})
    return out


def _old_dims(doc, ring):
    """Cotas automáticas ya puestas a este edificio."""
    near = ring.buffer(0.05, 2)
    out = []
    for e in doc.entities(expr='"entidad" = \'DIM\' AND "datos" LIKE \'%"auto"%\'', keys=('lin',), visible_only=False):
        if e.d.get('auto') and e.d.get('p1') and near.contains(QgsGeometry.fromPointXY(QgsPointXY(*e.d['p1']))):
            out.append(e.a['inst'])
    return out


def suggested_scale(size):
    return next((f for lim, f in ((15, 50), (40, 100), (100, 200)) if size <= lim), 500)


@command('AUTODIM', ['ACOTARPLANTA', 'COTASPLANTA'], es='ACOTARPLANTA',
         note='Acota una planta hecha con MURO, TABIQUE o MUROHORMIGÓN: por cada fachada, una línea con puertas, '
              'ventanas y quiebres, otra con los ejes de los muros y otra con el total. Al repetirlo reemplaza las '
              'cotas automáticas anteriores.')
def AUTODIM(ctx):
    doc = ctx.doc
    every = {w.inst: w for w in W.live_walls(doc, solids=True)}
    if not any(not w.solid for w in every.values()):
        ctx.msg('No hay muros que acotar. Dibújelos con MURO, TABIQUE o MUROHORMIGÓN.')
        return
    chosen = yield from X.scope(ctx, every, 'muros')
    if not chosen:
        return
    blocks = buildings(list(chosen.values()))
    if not blocks:
        ctx.msg('No se designaron muros que acotar.')
        return
    k = yield GetKeyword('Fachadas que desea acotar', options=['Todas', 'Inferior e izquierda'], default='Todas')
    sides = (0, 3) if str(k).startswith('I') else (0, 1, 2, 3)
    size = max(max(r.boundingBox().width(), r.boundingBox().height()) for r, _b, _w in blocks)
    txt = D.dvars(ctx, A.k_of(doc) if A.is_on(doc) else None)['txt']
    now = (A.k_of(doc) if A.is_on(doc) else float(ctx.var('DIMSCALE', 1.0))) / A.PAPER_MM_TO_M
    good = now if 0.003 <= txt / size <= 0.03 else suggested_scale(size)
    f = None
    while f is None:
        s = yield GetString('Escala del plano (fija el tamaño de los números)', default=A.scale_text(good))
        f = A.scale_factor(s)
        if f is None:
            ctx.msg('Escriba una escala, por ejemplo 1:50.')
    if abs(f - now) > 1e-9:
        text, _k, _n = A.set_scale(doc, A.scale_text(f))
        ctx.msg('Escala de anotación: %s. También vale para las cotas que haga desde ahora.' % text)
    txt = D.dvars(ctx, A.k_of(doc) if A.is_on(doc) else None)['txt']
    ops = list(W.live_openings(doc).values())
    gone = set()
    for ring, _b, _w in blocks:
        gone.update(_old_dims(doc, ring))
    for inst in gone:
        ctx.delete(D.dim_parts(ctx, inst))
    new = []
    for ring, body, walls in blocks:
        ang = main_angle(walls)
        mine = [r for r in ops if any(W.hosts(w, r) for w in walls)]
        for s in sides:
            new += side_dims(Side(ring, body, walls, mine, ang + s * math.pi / 2), txt)
    D.tidy(ctx, new, D.number_boxes(doc))
    lay = ctx.var('DIMLAYER', '') or U._ensure_layer(doc, LAYER)
    for data in new:
        inst = D.build_dim(ctx, data)
        for e in D.dim_parts(ctx, inst):
            if e.a.get('capa') != lay:
                ctx.update(e, None, capa=lay)
    ctx.msg('%d cotas en %d edificio(s), capa %s%s.' % (len(new), len(blocks), lay,
                                                        '; se reemplazaron %d anteriores' % len(gone) if gone else ''))
