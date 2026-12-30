"""Red de muros: encuentros limpios, vanos de puertas y ventanas, pilares embebidos y recintos.

Los muros (MURO, TABIQUE, MUROHORMIGON) siguen siendo elementos independientes con su eje y sus medidas. Lo que
hace este módulo es rehacer su CONTORNO al cerrar cada operación del dibujo (Document.end), según lo que los rodea:

- Encuentros en L, T o cruz entre muros de la misma clase: se funden, sin líneas que los atraviesen ni esquinas
  mordidas. Entre clases distintas manda la más resistente (pilar > hormigón > muro > tabique): la otra llega a
  su cara y se detiene.
- Puertas, ventanas y vanos (openings.py): abren el muro donde están. No se guarda a qué muro pertenecen: es el
  muro por cuyo eje pasan. Así no hay enlaces que se rompan al recortar, partir, unir o copiar.
- Si el muro se estira, se gira un tramo o cambia de espesor, sus puertas y ventanas lo siguen; si se borra, se
  van con él. Si se borra la puerta, el muro se cierra.
- Los contornos de RECINTO se recalculan, y con ellos su superficie.

Todo queda en la misma operación: un solo deshacer. La variable WALLJOIN (comando UNIRMUROS) en 0 deja cada muro
con su contorno completo, como si estuviera solo.
"""
import copy
import math

from qgis.core import Qgis, QgsExpression, QgsGeometry, QgsPointXY

from . import command
from . import urban as U
from ..core import entities as E
from ..core import geom as G

RANK = {'WALL': 2}                      # clase de cada tipo de muro: las de igual clase se funden
WALL_LAYER = {'WALL': 'URB-MUROS'}
WALL_FILL = {'WALL': U.wall_fill}       # tipo -> función(P) con los atributos del relleno, o None
SOLIDS = {}                             # pilares: tipo -> función(rec) con su contorno [(x, y)...]
SOLID_RANK = 9
ROOM = 'ROOM'                           # recintos (dwelling.py)
OPENINGS = set()                        # puertas, ventanas y vanos
EPS = 1e-4                              # 0.1 mm: huecos o traslapos menores se consideran contacto
ON_AXIS = 1e-4


def enabled(doc):
    try:
        return bool(int(doc.var('WALLJOIN', 1)))
    except (TypeError, ValueError):
        return True


# ------------------------------------------------------------------ geometría de un muro
def axis_segs(rec):
    closed = bool(rec.get('closed'))
    v = U.fillet_verts(rec['v'], float(rec['P'].get('radio', 0.0) or 0.0), closed)
    return G.pline_segs([tuple(x) for x in v], closed)


def polygon(pts):
    return QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in list(pts) + [pts[0]]]])


def polygons(g):
    """Partes de un polígono, cada una como geometría simple; descarta las astillas."""
    if g is None or g.isEmpty():
        return []
    if not g.isMultipart():
        parts = [g] if g.type() == Qgis.GeometryType.Polygon else []
    else:
        parts = [p for p in g.asGeometryCollection() if p.type() == Qgis.GeometryType.Polygon]
    return [p for p in parts if p.area() > 1e-6]


def _union(geoms):
    geoms = [g for g in geoms if g is not None and not g.isEmpty()]
    if not geoms:
        return None
    return geoms[0] if len(geoms) == 1 else QgsGeometry.unaryUnion(geoms)


def _grow(g, d):
    return g.buffer(d, 1, Qgis.EndCapStyle.Flat, Qgis.JoinStyle.Miter, 5.0)


class Wall:
    """Un muro (o pilar) del dibujo con su cuerpo ya calculado."""
    __slots__ = ('inst', 'rec', 'rank', 'solid', 'segs', 'left', 'right', 'box', '_body')

    def __init__(self, inst, rec):
        self.inst = inst
        self.rec = rec
        self.solid = rec['tipo'] in SOLIDS
        self._body = None
        if self.solid:
            self.rank = SOLID_RANK
            self.segs = []
            self.left = self.right = 0.0
            pts = SOLIDS[rec['tipo']](rec)
            self._body = polygon(pts)
            m = 0.0
        else:
            self.rank = RANK[rec['tipo']]
            self.segs = axis_segs(rec)
            self.left, self.right = U._split(float(rec['P']['esp']), rec['P'].get('just', 'C'))
            pts = G.segs_points(self.segs) or [tuple(x[:2]) for x in rec['v']]
            m = self.left + self.right
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        # margen de una vez y media el espesor: cabe la punta de una esquina aguda
        self.box = (min(xs) - m * 1.5, min(ys) - m * 1.5, max(xs) + m * 1.5, max(ys) + m * 1.5)

    @property
    def closed(self):
        return bool(self.rec.get('closed'))

    @property
    def body(self):
        if self._body is None:
            res = U._band(U.axis_points(self.rec), self.left, self.right, self.closed) if self.segs else None
            self._body = res[1] if res else QgsGeometry()
        return self._body

    def near(self, o, m=1e-3):
        a, b = self.box, o.box if isinstance(o, Wall) else o
        return a[0] <= b[2] + m and b[0] <= a[2] + m and a[1] <= b[3] + m and b[1] <= a[3] + m

    def touches(self, o):
        if not self.near(o) or self.body.isEmpty() or o.body.isEmpty():
            return False
        return self.body.distance(o.body) <= EPS

    def nearest(self, p):
        """(punto del eje, distancia, índice de tramo, parámetro en el tramo)."""
        best = None
        for i, s in enumerate(self.segs):
            q, d, t = G.seg_nearest(s, p)
            if best is None or d < best[1]:
                best = (q, d, i, t)
        return best

    def frame(self, i, t):
        """Dirección del eje y normal a su izquierda, en el parámetro t del tramo i."""
        a = G.seg_dir_at(self.segs[i], t)
        u = (math.cos(a), math.sin(a))
        return u, G.perp(u)


def is_wall(rec):
    return bool(rec) and (rec.get('tipo') in RANK or rec.get('tipo') in SOLIDS)


def live_walls(doc, live=None, solids=False):
    """Muros dibujados (los registros de lo borrado quedan hasta reabrir el dibujo: no cuentan)."""
    urb = doc.meta.get('urbanos') or {}
    recs = [(i, r) for i, r in urb.items() if r.get('tipo') in RANK or (solids and r.get('tipo') in SOLIDS)]
    if not recs:
        return []
    live = doc.used_insts() if live is None else live
    return [Wall(i, r) for i, r in recs if i in live]


def live_openings(doc, live=None):
    urb = doc.meta.get('urbanos') or {}
    recs = {i: r for i, r in urb.items() if r.get('tipo') in OPENINGS}
    if not recs:
        return {}
    live = doc.used_insts() if live is None else live
    return {i: r for i, r in recs.items() if i in live}


# ------------------------------------------------------------------ puertas y ventanas sobre un muro
def jambs(rec):
    return tuple(rec['v'][0][:2]), tuple(rec['v'][1][:2])


def hosts(wall, op):
    """¿La puerta o ventana está sobre el eje de este muro?"""
    if wall.solid or not wall.segs:
        return False
    p1, p2 = jambs(op)
    if wall.nearest(p1)[1] > ON_AXIS or wall.nearest(p2)[1] > ON_AXIS:
        return False
    w = G.dist(p1, p2)
    run = abs(G.segs_param(wall.segs, p2) - G.segs_param(wall.segs, p1))
    if wall.closed:
        run = min(run, G.segs_length(wall.segs) - run)
    return abs(run - w) <= 0.15 * w + ON_AXIS       # a lo largo del muro, no de un brazo a otro


def opening_box(wall, op):
    """Rectángulo que la puerta o ventana quita del cuerpo del muro."""
    p1, p2 = jambs(op)
    u = G.norm(G.sub(p2, p1))
    n = G.perp(u)
    q, _d, i, t = wall.nearest(G.mid(p1, p2))
    sag = G.dist(q, G.mid(p1, p2)) + 0.002          # en muros curvos, la flecha del arco
    same = G.dot(wall.frame(i, t)[0], u) >= 0
    l, r = (wall.left, wall.right) if same else (wall.right, wall.left)
    l, r = l + sag, r + sag
    return polygon([G.add(p1, G.mul(n, l)), G.add(p2, G.mul(n, l)), G.sub(p2, G.mul(n, r)), G.sub(p1, G.mul(n, r))])


def adopt(wall, op):
    """La puerta o ventana con el espesor y la justificación del muro que la contiene (copia si cambian)."""
    p1, p2 = jambs(op)
    _q, _d, i, t = wall.nearest(G.mid(p1, p2))
    same = G.dot(wall.frame(i, t)[0], G.sub(p2, p1)) >= 0
    just = wall.rec['P'].get('just', 'C')
    if not same:
        just = {'I': 'D', 'D': 'I'}.get(just, just)
    esp = float(wall.rec['P']['esp'])
    if abs(float(op['P'].get('esp', 0)) - esp) < 1e-9 and op['P'].get('just') == just:
        return op
    op = copy.deepcopy(op)
    op['P'].update(esp=esp, just=just)
    return op


def along(seg, width):
    """Largo de muro que ocupa un vano de ese ancho: en un tramo curvo el ancho es la cuerda."""
    if seg[0] != 'A':
        return width
    r = seg[2]
    return 2 * r * math.asin(width / (2 * r)) if width < 2 * r else float('inf')


def place(segs, i, t, width, sign=1):
    """Jambas de un vano de ese ancho centrado en el parámetro t del tramo i (None si no cabe en el tramo)."""
    L = G.seg_length(segs[i])
    width = along(segs[i], width)
    if width > L + 1e-9 or t < -1e-9 or t > L + 1e-9:
        return None
    t = min(max(t, width / 2), L - width / 2)
    a, b = G.seg_point_at(segs[i], t - width / 2), G.seg_point_at(segs[i], t + width / 2)
    return (a, b) if sign >= 0 else (b, a)


def _with_jambs(op, r):
    out = copy.deepcopy(op)
    out['v'] = [[r[0][0], r[0][1], 0.0], [r[1][0], r[1][1], 0.0]]
    return out


def follow(old, new, op):
    """Vano op, que estaba en el muro old, llevado al muro new (mismo muro editado). None si ya no cabe.

    Conserva la distancia al extremo del tramo que no se movió, como al estirar un muro con una puerta."""
    a, b = old.rec['v'], new.rec['v']
    if len(a) != len(b) or old.closed != new.closed:
        return None
    so = G.pline_segs([tuple(x) for x in a], old.closed)
    sn = G.pline_segs([tuple(x) for x in b], new.closed)
    if len(so) != len(sn) or not so:
        return None
    p1, p2 = jambs(op)
    c, w = G.mid(p1, p2), G.dist(p1, p2)
    i = min(range(len(so)), key=lambda k: G.seg_nearest(so[k], c)[1])
    t = G.seg_nearest(so[i], c)[2]
    d = G.seg_dir_at(so[i], t)
    sign = G.dot((math.cos(d), math.sin(d)), G.sub(p2, p1))
    lo, ln = G.seg_length(so[i]), G.seg_length(sn[i])
    ds = G.sub(G.seg_start(sn[i]), G.seg_start(so[i]))
    de = G.sub(G.seg_end(sn[i]), G.seg_end(so[i]))
    if so[i][0] == 'L' and sn[i][0] == 'L' and (math.hypot(*ds) < 1e-9 or G.same(ds, de, 1e-9)):
        tn = t
    elif so[i][0] == 'L' and sn[i][0] == 'L' and math.hypot(*de) < 1e-9:
        tn = ln - (lo - t)
    else:
        tn = t / lo * ln
    r = place(sn, i, tn, w, sign)
    return None if r is None else _with_jambs(op, r)


def capture(walls, op):
    """Puerta o ventana suelta que quedó encima de un muro (dentro de su espesor y casi paralela): se lleva a su eje."""
    p1, p2 = jambs(op)
    c, w = G.mid(p1, p2), G.dist(p1, p2)
    u = G.norm(G.sub(p2, p1))
    best = None
    for wl in walls:
        if wl.solid or not wl.segs:
            continue
        _q, d, i, t = wl.nearest(c)
        if d > wl.left + wl.right or (best is not None and d >= best[0]):
            continue
        cos = G.dot(wl.frame(i, t)[0], u)
        if abs(cos) < math.cos(math.radians(5)):
            continue
        r = place(wl.segs, i, t, w, cos)
        if r is not None:
            best = (d, r)
    return None if best is None else _with_jambs(op, best[1])


def with_openings(doc, ents):
    """Añade a una selección las puertas y ventanas de los muros designados: se mueven, copian, giran y reflejan
    con su muro aunque no se hayan designado."""
    urb = doc.meta.get('urbanos') or {}
    if not any(r.get('tipo') in OPENINGS for r in urb.values()):
        return ents
    insts = {e.a.get('inst') for e in ents if e.a.get('inst')}
    walls = [Wall(i, urb[i]) for i in insts if (urb.get(i) or {}).get('tipo') in RANK]
    if not walls:
        return ents
    out = list(ents)
    for i, r in live_openings(doc).items():
        if i not in insts and any(hosts(w, r) for w in walls):
            out += U.entities_of(doc, i)
    return out


def wall_pose(walls, p, reach=0.5):
    """(punto en la cara del muro más cercano, giro) para apoyar un artefacto de espaldas al muro, o None.
    Los símbolos tienen su espalda en y = 0 y crecen hacia +y."""
    best = None
    for w in walls:
        if w.solid or not w.segs or not w.near((p[0], p[1], p[0], p[1]), reach):
            continue
        q, _d, i, t = w.nearest(p)
        u, n = w.frame(i, t)
        if abs(G.dot(G.sub(p, q), u)) > 0.02:       # más allá del extremo del muro
            continue
        side = G.dot(G.sub(p, q), n)
        s = 1.0 if side >= 0 else -1.0
        face = w.left if s > 0 else w.right
        gap = abs(side) - face
        if gap <= reach and (best is None or gap < best[0]):
            m = G.mul(n, s)
            best = (gap, G.add(q, G.mul(m, face)), math.atan2(m[1], m[0]) - math.pi / 2)
    return (best[1], best[2]) if best else None


# ------------------------------------------------------------------ encuentros
def _ends(w):
    """Extremos libres: (punto, dirección hacia dentro del muro, ancho a la izquierda y a la derecha de ella)."""
    if w.solid or w.closed or not w.segs:
        return []
    a0 = G.seg_dir_at(w.segs[0], 0.0)
    s = w.segs[-1]
    a1 = G.seg_dir_at(s, G.seg_length(s))
    return [(G.seg_start(w.segs[0]), (math.cos(a0), math.sin(a0)), w.left, w.right),
            (G.seg_end(s), (-math.cos(a1), -math.sin(a1)), w.right, w.left)]


def _corner_patches(cluster):
    """Cuña que falta en el exterior de cada esquina donde se juntan los extremos de los muros.
    Devuelve {inst: [polígonos]}; cada cuña es de uno solo de los muros."""
    ends = [(w, e) for w in cluster for e in _ends(w)]
    out, used = {}, set()
    for k, (_w, e) in enumerate(ends):
        if k in used:
            continue
        group = [j for j in range(k, len(ends)) if j not in used and G.dist(ends[j][1][0], e[0]) <= EPS]
        used.update(group)
        if len(group) < 2:
            continue
        group.sort(key=lambda j: math.atan2(ends[j][1][1][1], ends[j][1][1][0]))
        for m, j in enumerate(group):
            wa, (c, a, la, _ra) = ends[j]
            wb, (_c, b, _lb, rb) = ends[group[(m + 1) % len(group)]]
            gap = G.norm_ang(math.atan2(b[1], b[0]) - math.atan2(a[1], a[0]))
            if gap <= math.pi + 1e-6:
                continue                    # solo el lado exterior (más de 180°) tiene la esquina mordida
            pa, pb = G.add(c, G.mul(G.perp(a), la)), G.sub(c, G.mul(G.perp(b), rb))
            den = G.cross(a, b)
            ring = [c, pa, pb]
            if abs(den) > 1e-9:
                tip = G.add(pa, G.mul(a, G.cross(G.sub(pb, pa), b) / den))
                if G.dist(tip, c) <= 6 * max(la, rb, 1e-6):
                    ring = [c, pa, tip, pb]
            g = polygon(ring)
            if not g.isGeosValid():
                g = g.makeValid()
            if g.area() > 1e-9:
                own = min(wa, wb, key=lambda x: x.inst)
                out.setdefault(own.inst, []).append(g)
    return out


class _Snap:
    """Devuelve las coordenadas exactas de los vértices originales, que las operaciones de polígonos corren un pelo."""

    def __init__(self, geoms):
        self.grid = {}
        for g in geoms:
            for ring in E.geom_lines(g):
                for p in ring:
                    self.grid.setdefault(self._key(p), p)

    @staticmethod
    def _key(p):
        return (int(round(p[0] / EPS)), int(round(p[1] / EPS)))

    def __call__(self, p):
        kx, ky = self._key(p)
        best = None
        for i in (kx, kx - 1, kx + 1):
            for j in (ky, ky - 1, ky + 1):
                q = self.grid.get((i, j))
                if q is not None and (best is None or G.dist(q, p) < G.dist(best, p)):
                    best = q
        if best is not None and G.dist(best, p) <= EPS / 5:
            return best
        return (round(p[0], 7), round(p[1], 7))


def _split_at(a, b, pts):
    """Puntos de pts que caen dentro del tramo a-b, en orden."""
    L = G.dist(a, b)
    if L < 1e-9:
        return []
    u = G.mul(G.sub(b, a), 1.0 / L)
    x0, x1 = min(a[0], b[0]) - EPS, max(a[0], b[0]) + EPS
    y0, y1 = min(a[1], b[1]) - EPS, max(a[1], b[1]) + EPS
    hits = []
    for p in pts:
        if not (x0 <= p[0] <= x1 and y0 <= p[1] <= y1):
            continue
        t = G.dot(G.sub(p, a), u)
        if 10 * EPS < t < L - 10 * EPS and abs(G.cross(u, G.sub(p, a))) <= EPS / 5:
            hits.append((t, p))
    return [p for _t, p in sorted(hits)]


def _tidy(pts, ring=False):
    """Quita vértices intermedios alineados."""
    out = []
    n = len(pts)
    for i, p in enumerate(pts):
        if not ring and i in (0, n - 1):
            out.append(p)
            continue
        a, b = (out[-1] if out else pts[i - 1]), pts[(i + 1) % n]
        u, v = G.sub(p, a), G.sub(b, p)
        if math.hypot(*u) < 1e-9 or (abs(G.cross(G.norm(u), G.norm(v))) < 1e-7 and G.dot(u, v) > 0):
            continue
        out.append(p)
    return out


def merge_cluster(cluster, cuts, higher):
    """Geometría de un grupo de muros de la misma clase que se tocan.

    cuts: {inst: [polígonos de sus vanos]}; higher: muros o pilares de clase superior, que los cortan.
    Devuelve {inst: (contornos [('line' | 'ring', puntos)], rellenos [polígonos])}."""
    cluster = sorted(cluster, key=lambda w: w.inst)
    patches = _corner_patches(cluster)
    shape = {}
    for w in cluster:
        g = _union([w.body] + patches.get(w.inst, []))
        for c in cuts.get(w.inst, []) + [h.body for h in higher if h.near(w)]:
            if g is not None and not g.isEmpty():
                g = g.difference(c)
        shape[w.inst] = g
    alive = [w for w in cluster if shape[w.inst] is not None and not shape[w.inst].isEmpty()]
    res = {w.inst: ([], []) for w in cluster}
    if not alive:
        return res
    whole = _grow(_union([_grow(shape[w.inst], EPS) for w in alive]), -EPS)
    snap = _Snap([shape[w.inst] for w in alive])
    corners = [G.add(c, G.mul(G.perp(d), k)) for w in alive for c, d, l, r in _ends(w) for k in (l, -r)]
    border = [(w, QgsGeometry(shape[w.inst].constGet().boundary())) for w in alive]

    def owner(a, b):
        m = QgsGeometry.fromPointXY(QgsPointXY(*G.mid(a, b)))
        best = None
        for w, g in border:
            d = g.distance(m)
            if d <= EPS:
                return w.inst
            if best is None or d < best[0]:
                best = (d, w.inst)
        return best[1]

    for part in polygons(whole):
        for ring in E.geom_lines(part):
            pts = []
            for p in ring:
                q = snap(p)
                if not pts or G.dist(q, pts[-1]) > 2 * EPS:
                    pts.append(q)
            if len(pts) > 1 and G.dist(pts[0], pts[-1]) <= 2 * EPS:
                pts.pop()
            if len(pts) < 3:
                continue
            full = []
            for i, a in enumerate(pts):
                full.append(a)
                full += _split_at(a, pts[(i + 1) % len(pts)], corners)
            n = len(full)
            own = [owner(full[i], full[(i + 1) % n]) for i in range(n)]
            if len(set(own)) == 1:
                res[own[0]][0].append(('ring', _tidy(full, True)))
                continue
            start = next(i for i in range(n) if own[i] != own[i - 1])
            i = start
            while i < start + n:
                j = i
                line = [full[i % n]]
                while j < start + n and own[j % n] == own[i % n]:
                    j += 1
                    line.append(full[j % n])
                res[own[i % n]][0].append(('line', _tidy(line)))
                i = j
    done = []
    for w in alive:
        g = shape[w.inst]
        for o in done:
            if o.near(w) and not g.isEmpty():
                g = g.difference(shape[o.inst])     # cada zona la rellena un solo muro (no se oscurece)
        res[w.inst][1].extend(polygons(g))
        done.append(w)
    return res


def wall_geo(w, shape=None):
    """Geometría (como urban.build) de un muro: la suya propia o la que le tocó en un grupo."""
    if shape is None:
        return U.build(w.rec)
    tipo = w.rec['tipo']
    lay = WALL_LAYER[tipo]
    fill = WALL_FILL[tipo](w.rec['P'])
    out = [(lay, 'fill', g, dict(fill)) for g in shape[1]] if fill else []
    return out + [(lay, k, pts, {}) for k, pts in shape[0]]


# ------------------------------------------------------------------ llevar la geometría al dibujo
def _same_item(e, kind, g, a):
    if kind != e.kind:
        return False
    if kind == 'PLINE':
        d, v = e.d, a['datos']
        return bool(d.get('closed')) == v['closed'] and len(d.get('v', [])) == len(v['v']) and all(
            abs(x - y) <= 1e-8 for p, q in zip(d['v'], v['v']) for x, y in zip(p, q))
    if e.key == 'pol':
        return g.isGeosEqual(e.geom)
    p, q = E.point_of(e.geom), E.point_of(g)
    return G.dist(p, q) <= 1e-8 and e.a.get('texto') == a.get('texto') and \
        abs((e.a.get('altura') or 0) - (a.get('altura') or 0)) < 1e-9 and \
        abs((e.a.get('rotacion') or 0) - (a.get('rotacion') or 0)) < 1e-9


KEEP = ('capa', 'color', 'tipo_linea', 'grosor', 'transparencia')


def sync(doc, inst, geo, old):
    """Deja las entidades del elemento iguales a geo tocando solo lo que cambió: así se conservan sus
    identificadores (selección, cotas y sombreados asociados) y las propiedades puestas a mano."""
    items = U.make_items(doc, geo, inst)
    old = sorted(old, key=lambda e: e.a.get('orden') or 0)
    one_layer = len({it[2]['capa'] for it in items}) <= 1
    model = {}
    for e in old:
        model.setdefault(e.kind, {k: e.a[k] for k in KEEP if k in e.a})
    todo = []
    for it in items:                    # primero, los que ya están igual
        hit = next((e for e in old if _same_item(e, *it)), None)
        if hit is None:
            todo.append(it)
        else:
            old.remove(hit)
    if not todo and not old:
        return False
    new = []
    for kind, g, a in todo:
        hit = next((e for e in old if e.kind == kind and (one_layer or e.a.get('capa') == a['capa'])), None)
        if hit is None:
            if one_layer:
                a.update(model.get(kind, {}))       # trozo nuevo de un muro: con la capa y el color del resto
            new.append((kind, g, a))
            continue
        old.remove(hit)
        ch = {k: a[k] for k in ('datos', 'texto', 'altura', 'rotacion', 'justif') if k in a}
        if not one_layer:
            ch.update({k: a.get(k, E.DEFAULTS[k]) for k in ('tipo_linea', 'escala_tl', 'grosor')})
        doc.update(hit, g, **ch)
    if old:
        doc.delete(old)
    if new:
        doc.add_many(new)
    return True


def regenerate(doc, insts):
    """Vuelve a generar, sin cambiar sus identificadores, los elementos cuyo dibujo no escala ni se refleja tal
    cual: rótulos con medidas («P1 30/30»), superficies, flechas de tamaño fijo, textos a un lado."""
    urb = doc.meta.get('urbanos') or {}
    insts = [i for i in insts if i in urb and (urb[i]['tipo'] in U.FREE_TYPES or urb[i]['tipo'] in U.RELABEL)]
    ents = _entities(doc, insts)
    return sum(sync(doc, i, U.build(urb[i]), ents[i]) for i in insts if ents[i])


def _entities(doc, insts):
    out = {i: [] for i in insts}
    if insts:
        expr = '"inst" IN (%s)' % ','.join(QgsExpression.quotedValue(i) for i in out)
        for e in doc.entities(expr=expr, visible_only=False):
            out[e.a['inst']].append(e)
    return out


def _clusters(walls, seeds, join):
    """Grupos de muros de igual clase en contacto que incluyen alguno de los muros seeds (conjunto de inst)."""
    left = {w.inst: w for w in walls if not w.solid}
    out = []
    for s in sorted(seeds):
        w = left.pop(s, None)
        if w is None:
            continue
        group, queue = [w], [w] if join else []
        while queue:
            a = queue.pop()
            for i, b in list(left.items()):
                if b.rank == a.rank and a.touches(b):
                    group.append(left.pop(i))
                    queue.append(b)
        out.append(group)
    return out


# ------------------------------------------------------------------ recintos
def room_at(walls, p):
    """Contorno de la superficie libre entre muros y pilares que contiene p (caras interiores, con los vanos
    cerrados), o None. No lo alteran los muebles ni el abatimiento de las puertas."""
    bodies = [_grow(w.body, EPS) for w in walls if not w.body.isEmpty()]
    if not bodies:
        return None
    whole = _grow(QgsGeometry.unaryUnion(bodies), -EPS)
    pt = QgsGeometry.fromPointXY(QgsPointXY(*p))
    best = None
    for part in polygons(whole):
        for ring in E.geom_lines(part)[1:]:         # los anillos interiores son los recintos
            g = polygon(ring[:-1])
            if g.contains(pt) and (best is None or g.area() < best.area()):
                best = g
    if best is None or whole.contains(pt):
        return None
    snap = _Snap([w.body for w in walls])
    ring = _tidy([snap(q) for q in E.geom_lines(best)[0][:-1]], True)
    return ring if len(ring) >= 3 else None


def _update_rooms(doc, walls, areas, live):
    """Rehace los RECINTO de la zona modificada: contorno, superficie y perímetro. El punto del rótulo (v[0]) dice
    de qué recinto se trata; si un muro nuevo lo divide, queda con la parte donde está el rótulo."""
    urb = doc.meta.get('urbanos') or {}
    new = {}
    for i, r in urb.items():
        if r.get('tipo') != ROOM or i not in live or r['P'].get('manual') or len(r['v']) < 4:
            continue
        ring = [tuple(v[:2]) for v in r['v'][1:]]
        xs, ys = [q[0] for q in ring], [q[1] for q in ring]
        if not any(a[0] <= max(xs) + .01 and min(xs) <= a[2] + .01 and a[1] <= max(ys) + .01 and min(ys) <= a[3] + .01
                   for a in areas):
            continue
        p = tuple(r['v'][0][:2])
        g = polygon(ring)
        if not g.contains(QgsGeometry.fromPointXY(QgsPointXY(*p))):
            c = g.pointOnSurface().asPoint()        # el rótulo se sacó fuera del recinto
            p = (c.x(), c.y())
        free = room_at(walls, p)
        if free is None or polygon(free).isGeosEqual(g):
            continue
        rec = copy.deepcopy(r)
        rec['v'] = [list(r['v'][0])] + [[q[0], q[1], 0.0] for q in free]
        new[i] = rec
    if not new:
        return 0
    urb = dict(urb)
    urb.update(new)
    doc.set_meta('urbanos', urb)
    ents = _entities(doc, list(new))
    return sum(sync(doc, i, U.build(r), ents[i]) for i, r in new.items())


# ------------------------------------------------------------------ al cerrar cada operación
def _relevant(rec):
    return is_wall(rec) or (bool(rec) and rec.get('tipo') in OPENINGS)


def on_commit(doc, ops):
    """Document.end: rehace los muros, vanos y recintos afectados por esta operación."""
    now = doc.meta.get('urbanos') or {}
    if not now:
        return 0
    before = now
    erased, loose, seen = set(), set(), set()
    for op in ops:
        if op[0] == 'meta':
            if op[1] == 'urbanos':
                before = op[2] or {}
        elif op[0] == 'upd':
            a, b = op[3][1].get('inst'), op[4][1].get('inst')
            seen.add(a)
            if a and a != b:
                loose.add(a)                # DESCOMPONER: deja de ser un elemento, pero no se borró
        else:
            seen.add(op[4].get('inst'))
            if op[0] == 'del':
                erased.add(op[4].get('inst'))
    changed = {i for i in seen if i}
    if before is not now:
        changed |= {i for i in set(before) | set(now) if before.get(i) != now.get(i)}
    changed = {i for i in changed if _relevant(now.get(i)) or _relevant(before.get(i))}
    if not changed:
        return 0
    return refresh(doc, changed, before, erased - loose)


def refresh(doc, changed, before=None, erased=()):
    """Rehace lo que depende de los elementos changed (inst). before: registros anteriores a la operación."""
    before = before if before is not None else (doc.meta.get('urbanos') or {})
    urb = dict(doc.meta.get('urbanos') or {})
    live = doc.used_insts()
    walls = live_walls(doc, live, solids=True)
    by = {w.inst: w for w in walls}
    ops = live_openings(doc, live)
    new_ops = {}                            # vanos cuyo registro cambia aquí
    drop = []
    old_walls = {i: Wall(i, before[i]) for i in changed if is_wall(before.get(i)) and (i in by or i in erased)}
    # lo que dejó de ser muro (DESCOMPONER) también libera a sus vecinos
    freed = [Wall(i, before[i]) for i in changed if is_wall(before.get(i)) and i not in by and i not in erased]

    # 1. los vanos siguen a su muro, o se van con él
    for i, r in ops.items():
        if i in changed and before.get(i) != urb.get(i):
            continue                        # se movió él mismo (con su muro o solo): manda su posición
        was = [w for w in old_walls.values() if hosts(w, r)]
        if not was or any(hosts(w, r) for w in walls):
            continue
        new = next((x for x in (follow(w, by[w.inst], r) for w in was if w.inst in by) if x is not None), None)
        if new is None:
            drop.append(i)
        else:
            new_ops[i] = new
    for i in drop:
        ops.pop(i)
    ops.update(new_ops)

    # 2. un vano nuevo o movido que cae sobre un muro se lleva a su eje; y todos toman el espesor de su muro
    home = {}
    for i, r in list(ops.items()):
        host = [w for w in walls if hosts(w, r)]
        if not host and i in changed:
            c = capture(walls, r)
            if c is not None:
                r = c
                host = [w for w in walls if hosts(w, r)]
        if host:
            r = adopt(max(host, key=lambda w: w.rank), r)
        home[i] = host
        if r is not ops[i]:
            new_ops[i] = ops[i] = r

    # 3. zonas tocadas: cuerpos de antes y de ahora, y los vanos que cambiaron
    areas = [w.box for w in list(old_walls.values()) + freed] + [by[i].box for i in changed if i in by]
    for i in set(changed) | set(new_ops) | set(drop):
        for r in (before.get(i), ops.get(i), urb.get(i)):
            if r and r.get('tipo') in OPENINGS:
                p1, p2 = jambs(r)
                areas.append((min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1])))
    if not areas:
        return 0
    join = enabled(doc)
    hit = {w.inst for w in walls if not w.solid and any(w.near(a) for a in areas)}
    cuts = {}
    for i, r in ops.items():
        for w in home[i]:
            cuts.setdefault(w.inst, []).append(opening_box(w, r))

    if new_ops:
        urb.update({i: copy.deepcopy(r) for i, r in new_ops.items()})
        doc.set_meta('urbanos', urb)
    n = 0
    redo = sorted(i for i in set(changed) | set(new_ops) if i in ops)
    groups = _clusters(walls, hit, join)
    ents = _entities(doc, [w.inst for g in groups for w in g] + redo + drop)
    gone = [e for i in drop for e in ents[i]]
    if gone:
        doc.delete(gone)
        n += len(drop)
    for g in groups:
        higher = [w for w in walls if join and w.rank > g[0].rank and any(w.touches(x) for x in g)]
        if len(g) == 1 and not higher and not cuts.get(g[0].inst) and not (join and _self_joined(g[0])):
            n += sync(doc, g[0].inst, wall_geo(g[0]), ents[g[0].inst])
            continue
        shapes = merge_cluster(g, cuts, higher)
        for w in g:
            n += sync(doc, w.inst, wall_geo(w, shapes[w.inst]), ents[w.inst])
    for i in redo:
        n += sync(doc, i, U.build(ops[i]), ents[i])
    return n + _update_rooms(doc, walls, areas, live)


def _self_joined(w):
    """Muro abierto cuyo final llega a su propio inicio: también necesita la esquina cerrada."""
    e = _ends(w)
    return len(e) == 2 and len(w.segs) > 1 and G.dist(e[0][0], e[1][0]) <= EPS


def refresh_all(doc):
    """Rehace todos los muros y vanos (al cambiar WALLJOIN o en dibujos hechos con una versión anterior)."""
    urb = doc.meta.get('urbanos') or {}
    return refresh(doc, {i for i, r in urb.items() if _relevant(r)})


@command('WALLJOIN', ['UNIRMUROS', 'LIMPIARMUROS', 'ENCUENTROS'], es='UNIRMUROS',
         note='1 = los encuentros entre muros, tabiques y pilares se limpian solos (por defecto); 0 = cada muro con su '
              'contorno completo. Al responder se rehacen los muros del dibujo: sirve también para limpiar uno antiguo.')
def WALLJOIN(ctx):
    from ..engine.requests import GetNumber
    v = yield GetNumber('Limpiar los encuentros de muros (1 = sí, 0 = no)', default=int(ctx.var('WALLJOIN', 1)),
                        integer=True)
    if v is None or int(v) not in (0, 1):
        ctx.msg('UNIRMUROS admite 0 o 1.')
        return
    ctx.set_var('WALLJOIN', int(v))
    n = refresh_all(ctx.doc)
    ctx.msg('UNIRMUROS = %d: %s %d elemento(s) actualizados.' % (
        int(v), 'encuentros limpios.' if int(v) else 'cada muro con su contorno completo.', n))
