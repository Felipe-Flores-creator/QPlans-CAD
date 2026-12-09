"""Geometría analítica 2D usada por los comandos de dibujo y edición.

Un "segmento" es una de estas tuplas:
    ('L', (x0, y0), (x1, y1))                 segmento recto
    ('A', (cx, cy), r, a0, sweep)             arco: ángulo inicial a0 (radianes)
                                              y barrido con signo (+ antihorario)
Las polilíneas se guardan como vértices (x, y, bulge) al estilo de AutoCAD:
bulge = tan(barrido / 4).
"""
import math

EPS = 1e-9
TAU = 2 * math.pi


# ---------------------------------------------------------------- vectores
def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def mul(a, k):
    return (a[0] * k, a[1] * k)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def norm(a):
    l = math.hypot(a[0], a[1])
    return (a[0] / l, a[1] / l) if l > EPS else (0.0, 0.0)


def angle_of(a, b):
    return math.atan2(b[1] - a[1], b[0] - a[0])


def polar(p, ang, d):
    return (p[0] + d * math.cos(ang), p[1] + d * math.sin(ang))


def mid(a, b):
    return ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)


def perp(v):
    return (-v[1], v[0])


def norm_ang(a):
    a = math.fmod(a, TAU)
    return a + TAU if a < 0 else a


def same(a, b, tol=1e-7):
    return dist(a, b) <= tol


# ---------------------------------------------------------------- círculos
def circle_3p(p1, p2, p3):
    ax, ay = p1
    bx, by = p2
    cx, cy = p3
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < EPS:
        return None
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    c = (ux, uy)
    return c, dist(c, p1)


def arc_3p(p1, p2, p3):
    """Arco que pasa por p1, p2 y p3 (en ese orden)."""
    res = circle_3p(p1, p2, p3)
    if not res:
        return None
    c, r = res
    a1 = angle_of(c, p1)
    a2 = angle_of(c, p2)
    a3 = angle_of(c, p3)
    ccw = norm_ang(a3 - a1)
    if norm_ang(a2 - a1) <= ccw:
        sweep = ccw
    else:
        sweep = ccw - TAU
    return ('A', c, r, a1, sweep)


def arc_from_center(c, p_start, p_end_dir, ccw=True):
    r = dist(c, p_start)
    a0 = angle_of(c, p_start)
    a1 = angle_of(c, p_end_dir)
    sw = norm_ang(a1 - a0)
    if sw < EPS:
        sw = TAU
    if not ccw:
        sw = sw - TAU
    return ('A', c, r, a0, sw)


def arc_start_end_radius(p0, p1, r, ccw=True):
    d = dist(p0, p1)
    if d < EPS or r < d / 2 - EPS:
        return None
    h = math.sqrt(max(r * r - d * d / 4, 0))
    m = mid(p0, p1)
    n = perp(norm(sub(p1, p0)))
    # centro a la izquierda para arco antihorario menor
    c = add(m, mul(n, h)) if ccw else sub(m, mul(n, h))
    a0 = angle_of(c, p0)
    a1 = angle_of(c, p1)
    sw = norm_ang(a1 - a0)
    if not ccw:
        sw = sw - TAU
    return ('A', c, r, a0, sw)


def arc_start_end_angle(p0, p1, included):
    """Arco de p0 a p1 con ángulo incluido (radianes, + antihorario)."""
    if abs(included) < EPS:
        return None
    b = math.tan(included / 4)
    return bulge_to_arc(p0, p1, b)


def arc_start_end_dir(p0, p1, tan_ang):
    """Arco de p0 a p1 con dirección tangente inicial tan_ang."""
    chord = angle_of(p0, p1)
    inc = 2 * (chord - tan_ang)
    inc = math.atan2(math.sin(inc), math.cos(inc))
    if abs(inc) < 1e-6:
        return None
    return bulge_to_arc(p0, p1, math.tan(inc / 4))


def bulge_to_arc(p0, p1, b):
    if abs(b) < 1e-12:
        return ('L', p0, p1)
    sweep = 4 * math.atan(b)
    d = dist(p0, p1)
    r = d / (2 * math.sin(abs(sweep) / 2))
    m = mid(p0, p1)
    n = perp(norm(sub(p1, p0)))
    sgn = 1 if b > 0 else -1
    # arco antihorario menor que 180: centro a la izquierda de la cuerda;
    # cos(|barrido|/2) se vuelve negativo para arcos mayores y lo invierte.
    c = add(m, mul(n, sgn * r * math.cos(abs(sweep) / 2)))
    a0 = angle_of(c, p0)
    return ('A', c, r, a0, sweep)


def arc_bulge(seg):
    return math.tan(seg[4] / 4.0)


# ---------------------------------------------------------------- segmentos
def seg_start(s):
    if s[0] == 'L':
        return s[1]
    return polar(s[1], s[3], s[2])


def seg_end(s):
    if s[0] == 'L':
        return s[2]
    return polar(s[1], s[3] + s[4], s[2])


def seg_length(s):
    if s[0] == 'L':
        return dist(s[1], s[2])
    return abs(s[2] * s[4])


def seg_point_at(s, t):
    """Punto a la distancia t desde el inicio del segmento."""
    if s[0] == 'L':
        L = seg_length(s)
        if L < EPS:
            return s[1]
        k = t / L
        return (s[1][0] + (s[2][0] - s[1][0]) * k, s[1][1] + (s[2][1] - s[1][1]) * k)
    if s[2] < EPS:
        return s[1]
    a = s[3] + math.copysign(t / s[2], s[4])
    return polar(s[1], a, s[2])


def seg_dir_at(s, t):
    """Ángulo de la tangente en la distancia t."""
    if s[0] == 'L':
        return angle_of(s[1], s[2])
    a = s[3] + math.copysign(t / max(s[2], EPS), s[4])
    return a + (math.pi / 2 if s[4] > 0 else -math.pi / 2)


def seg_mid(s):
    return seg_point_at(s, seg_length(s) / 2)


def seg_sub(s, t0, t1):
    """Parte del segmento entre las distancias t0 y t1 (t0 < t1)."""
    if s[0] == 'L':
        return ('L', seg_point_at(s, t0), seg_point_at(s, t1))
    sgn = 1 if s[4] > 0 else -1
    a0 = s[3] + sgn * t0 / s[2]
    return ('A', s[1], s[2], a0, sgn * (t1 - t0) / s[2])


def seg_reverse(s):
    if s[0] == 'L':
        return ('L', s[2], s[1])
    return ('A', s[1], s[2], s[3] + s[4], -s[4])


def seg_param(s, p):
    """Distancia desde el inicio hasta la proyección de p (sin recortar)."""
    if s[0] == 'L':
        d = sub(s[2], s[1])
        L = math.hypot(*d)
        if L < EPS:
            return 0.0
        return dot(sub(p, s[1]), d) / L
    a = angle_of(s[1], p)
    if s[4] > 0:
        da = norm_ang(a - s[3])
    else:
        da = norm_ang(s[3] - a)
    # si queda fuera del arco elegir el extremo más cercano en ángulo
    if da > abs(s[4]) + EPS:
        rest = TAU - da
        if rest < da - abs(s[4]):
            da = -rest
    return da * s[2]


def seg_nearest(s, p):
    """(punto, distancia, parámetro) más cercano a p dentro del segmento."""
    L = seg_length(s)
    t = min(max(seg_param(s, p), 0.0), L)
    q = seg_point_at(s, t)
    return q, dist(p, q), t


def seg_densify(s, max_angle=math.radians(4)):
    if s[0] == 'L':
        return [s[1], s[2]]
    n = max(2, int(math.ceil(abs(s[4]) / max_angle)) + 1)
    return [polar(s[1], s[3] + s[4] * i / (n - 1), s[2]) for i in range(n)]


def segs_points(segs, max_angle=math.radians(4)):
    pts = []
    for s in segs:
        d = seg_densify(s, max_angle)
        if pts and same(pts[-1], d[0], 1e-9):
            d = d[1:]
        pts.extend(d)
    return pts


def segs_length(segs):
    return sum(seg_length(s) for s in segs)


def segs_locate(segs, t):
    """Índice del segmento y distancia local para la distancia total t."""
    acc = 0.0
    for i, s in enumerate(segs):
        L = seg_length(s)
        if t <= acc + L + EPS or i == len(segs) - 1:
            return i, t - acc
        acc += L
    return len(segs) - 1, 0.0


def segs_point_at(segs, t):
    i, tl = segs_locate(segs, t)
    return seg_point_at(segs[i], tl)


def segs_param(segs, p):
    """Distancia total a lo largo de la cadena hasta el punto más cercano a p."""
    best = None
    acc = 0.0
    for s in segs:
        q, d, t = seg_nearest(s, p)
        if best is None or d < best[0] - 1e-12:
            best = (d, acc + t)
        acc += seg_length(s)
    return best[1] if best else 0.0


def segs_sub(segs, t0, t1):
    out = []
    acc = 0.0
    for s in segs:
        L = seg_length(s)
        a, b = max(t0, acc), min(t1, acc + L)
        if b - a > 1e-10:
            out.append(seg_sub(s, a - acc, b - acc))
        acc += L
    return out


def segs_reverse(segs):
    return [seg_reverse(s) for s in reversed(segs)]


def merge_segs(segs, tol=1e-9):
    """Une segmentos consecutivos colineales o arcos consecutivos del mismo círculo."""
    out = []
    for s in segs:
        if out:
            p = out[-1]
            if p[0] == 'L' and s[0] == 'L':
                d1 = norm(sub(p[2], p[1]))
                d2 = norm(sub(s[2], s[1]))
                if abs(cross(d1, d2)) < 1e-9 and dot(d1, d2) > 0 and same(p[2], s[1], 1e-7):
                    out[-1] = ('L', p[1], s[2])
                    continue
            if p[0] == 'A' and s[0] == 'A' and same(p[1], s[1], 1e-7) and abs(p[2] - s[2]) < 1e-7 \
                    and (p[4] > 0) == (s[4] > 0) and same(seg_end(p), seg_start(s), 1e-6):
                sw = p[4] + s[4]
                if abs(sw) > TAU:
                    sw = math.copysign(TAU, sw)
                out[-1] = ('A', p[1], p[2], p[3], sw)
                continue
        out.append(s)
    # cierre: unir el último con el primero si forman el mismo arco
    if len(out) > 1:
        a, b = out[-1], out[0]
        if a[0] == 'A' and b[0] == 'A' and same(a[1], b[1], 1e-7) and abs(a[2] - b[2]) < 1e-7 \
                and (a[4] > 0) == (b[4] > 0) and same(seg_end(a), seg_start(b), 1e-6) \
                and not same(seg_start(a), seg_end(b), 1e-6):
            out = [('A', a[1], a[2], a[3], a[4] + b[4])] + out[1:-1]
    return out


# ---------------------------------------------------------------- polilíneas
def pline_segs(verts, closed=False):
    segs = []
    n = len(verts)
    last = n if closed else n - 1
    for i in range(last):
        v0 = verts[i]
        v1 = verts[(i + 1) % n]
        p0, p1 = (v0[0], v0[1]), (v1[0], v1[1])
        if dist(p0, p1) < 1e-12:
            continue
        b = v0[2] if len(v0) > 2 else 0.0
        segs.append(bulge_to_arc(p0, p1, b))
    return segs


def segs_to_verts(segs):
    """Devuelve (vértices con bulge, cerrada)."""
    if not segs:
        return [], False
    verts = []
    for s in segs:
        p = seg_start(s)
        b = arc_bulge(s) if s[0] == 'A' else 0.0
        verts.append([p[0], p[1], b])
    end = seg_end(segs[-1])
    closed = same(end, seg_start(segs[0]), 1e-7) and len(segs) > 1
    if not closed:
        verts.append([end[0], end[1], 0.0])
    return verts, closed


# ---------------------------------------------------------------- intersecciones
def _line_line(p1, p2, p3, p4):
    d1 = sub(p2, p1)
    d2 = sub(p4, p3)
    den = cross(d1, d2)
    if abs(den) < 1e-14:
        return None
    t = cross(sub(p3, p1), d2) / den
    return add(p1, mul(d1, t))


def line_circle(p1, p2, c, r):
    d = sub(p2, p1)
    f = sub(p1, c)
    a = dot(d, d)
    if a < EPS:
        return []
    b = 2 * dot(f, d)
    cc = dot(f, f) - r * r
    disc = b * b - 4 * a * cc
    if disc < -1e-12:
        return []
    disc = math.sqrt(max(disc, 0))
    res = []
    for t in ((-b - disc) / (2 * a), (-b + disc) / (2 * a)):
        res.append(add(p1, mul(d, t)))
    if disc < 1e-12:
        res = res[:1]
    return res


def circle_circle(c1, r1, c2, r2):
    d = dist(c1, c2)
    if d < EPS or d > r1 + r2 + 1e-9 or d < abs(r1 - r2) - 1e-9:
        return []
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(r1 * r1 - a * a, 0))
    m = add(c1, mul(sub(c2, c1), a / d))
    off = mul(perp(norm(sub(c2, c1))), h)
    if h < 1e-12:
        return [m]
    return [add(m, off), sub(m, off)]


def on_seg(s, p, tol=1e-7, extend=False):
    if extend:
        return True
    L = seg_length(s)
    t = seg_param(s, p)
    if t < -tol or t > L + tol:
        return False
    return dist(seg_point_at(s, min(max(t, 0), L)), p) < max(tol * 10, 1e-6 * max(1.0, L))


def seg_intersections(s1, s2, ext1=False, ext2=False):
    """Puntos de intersección entre dos segmentos (opcionalmente prolongados)."""
    if s1[0] == 'L' and s2[0] == 'L':
        p = _line_line(s1[1], s1[2], s2[1], s2[2])
        cand = [p] if p else []
    elif s1[0] == 'L':
        cand = line_circle(s1[1], s1[2], s2[1], s2[2])
    elif s2[0] == 'L':
        cand = line_circle(s2[1], s2[2], s1[1], s1[2])
    else:
        cand = circle_circle(s1[1], s1[2], s2[1], s2[2])
    return [p for p in cand if on_seg(s1, p, extend=ext1) and on_seg(s2, p, extend=ext2)]


def segs_intersections(a, b):
    out = []
    for s1 in a:
        for s2 in b:
            out.extend(seg_intersections(s1, s2))
    return out


# ---------------------------------------------------------------- matrices afines
class Affine:
    """x' = a*x + b*y + c ; y' = d*x + e*y + f"""

    def __init__(self, a=1, b=0, c=0, d=0, e=1, f=0):
        self.m = (a, b, c, d, e, f)

    def __mul__(self, o):
        a, b, c, d, e, f = self.m
        A, B, C, D, E, F = o.m
        return Affine(a * A + b * D, a * B + b * E, a * C + b * F + c,
                      d * A + e * D, d * B + e * E, d * C + e * F + f)

    def apply(self, p):
        a, b, c, d, e, f = self.m
        return (a * p[0] + b * p[1] + c, d * p[0] + e * p[1] + f)

    @property
    def det(self):
        a, b, c, d, e, f = self.m
        return a * e - b * d

    @property
    def scale(self):
        return math.sqrt(abs(self.det))

    @property
    def rotation(self):
        """Ángulo en que gira el eje X."""
        a, b, c, d, e, f = self.m
        return math.atan2(d, a)

    @property
    def mirrored(self):
        return self.det < 0

    @staticmethod
    def translate(dx, dy):
        return Affine(1, 0, dx, 0, 1, dy)

    @staticmethod
    def rotate(ang, about=(0, 0)):
        c, s = math.cos(ang), math.sin(ang)
        x, y = about
        return Affine(c, -s, x - c * x + s * y, s, c, y - s * x - c * y)

    @staticmethod
    def scale_about(k, about=(0, 0)):
        x, y = about
        return Affine(k, 0, x - k * x, 0, k, y - k * y)

    @staticmethod
    def scale_xy(sx, sy):
        return Affine(sx, 0, 0, 0, sy, 0)

    @staticmethod
    def mirror(p1, p2):
        a = angle_of(p1, p2)
        c, s = math.cos(2 * a), math.sin(2 * a)
        x, y = p1
        # reflexión respecto a una recta que pasa por p1
        return Affine.translate(x, y) * Affine(c, s, 0, s, -c, 0) * Affine.translate(-x, -y)


def transform_seg(s, M):
    if s[0] == 'L':
        return ('L', M.apply(s[1]), M.apply(s[2]))
    c = M.apply(s[1])
    p0 = M.apply(seg_start(s))
    a0 = angle_of(c, p0)
    sw = -s[4] if M.mirrored else s[4]
    return ('A', c, s[2] * M.scale, a0, sw)


# ---------------------------------------------------------------- utilidades varias
def spline_points(fit, closed=False, per=12):
    """Spline Catmull-Rom centrípeta que pasa por los puntos de ajuste."""
    pts = list(fit)
    if len(pts) < 3:
        return pts
    if closed:
        P = [pts[-1]] + pts + [pts[0], pts[1]]
    else:
        P = [sub(mul(pts[0], 2), pts[1])] + pts + [sub(mul(pts[-1], 2), pts[-2])]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(per):
            t = k / float(per)
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(pts[0] if closed else pts[-1])
    return out


def bspline_points(ctrl, degree=3, n=200):
    """B-spline uniforme abierta (vértices de control)."""
    k = min(degree, len(ctrl) - 1)
    if k < 1:
        return list(ctrl)
    m = len(ctrl)
    knots = [0] * (k + 1) + list(range(1, m - k)) + [m - k] * (k + 1)
    kmax = float(m - k)

    def basis(i, p, t):
        if p == 0:
            if knots[i] <= t < knots[i + 1] or (t == kmax and knots[i + 1] == kmax and knots[i] < knots[i + 1]):
                return 1.0
            return 0.0
        a = 0.0
        if knots[i + p] != knots[i]:
            a = (t - knots[i]) / (knots[i + p] - knots[i]) * basis(i, p - 1, t)
        b = 0.0
        if knots[i + p + 1] != knots[i + 1]:
            b = (knots[i + p + 1] - t) / (knots[i + p + 1] - knots[i + 1]) * basis(i + 1, p - 1, t)
        return a + b

    out = []
    for j in range(n + 1):
        t = kmax * j / n
        x = y = 0.0
        for i, c in enumerate(ctrl):
            w = basis(i, k, t)
            x += w * c[0]
            y += w * c[1]
        out.append((x, y))
    return out


def ellipse_points(c, rx, ry, rot, a0=0.0, a1=TAU, n=96):
    sw = a1 - a0
    if sw <= 0:
        sw += TAU
    cnt = max(8, int(n * sw / TAU))
    cr, sr = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(cnt + 1):
        t = a0 + sw * i / cnt
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((c[0] + x * cr - y * sr, c[1] + x * sr + y * cr))
    return pts


def polygon_area(pts):
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a / 2.0


def fmt(v, prec=4):
    s = ("%." + str(prec) + "f") % v
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s
