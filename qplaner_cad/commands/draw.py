"""Pestaña Inicio > panel Dibujo."""
import math

from qgis.core import Qgis, QgsGeometry, QgsPointXY

from . import command, alias, FULL, PARTIAL
from ._util import is_kw, rect_pts, find_area, geom_to_rings, poly_from_closed, ensure, new_id
from ..core import entities as E
from ..core import geom as G
from ..engine.engine import CommandError
from ..engine.requests import GetPoint, GetCorner, GetDist, GetAngle, GetNumber, GetKeyword, GetString, Kw

BIG = 1.0e6


# ------------------------------------------------------------------ LINE
@command('LINE', ['L', 'LINEA', 'LÍNEA'], es='LÍNEA')
def LINE(ctx):
    p1 = yield GetPoint('Precise primer punto', allow_none=True)
    if p1 is None:
        if ctx.last_point is None:
            return
        p1 = ctx.last_point
    pts = [p1]
    made = []
    while True:
        opts = ['Deshacer'] + (['Cerrar'] if len(pts) >= 3 else [])
        p = yield GetPoint('Precise punto siguiente', base=pts[-1], options=opts, allow_none=True)
        if p is None:
            return
        if is_kw(p, 'DESHACER'):
            if made:
                ctx.delete([made.pop()])
                pts.pop()
                ctx.engine.last_point = pts[-1]
            else:
                ctx.msg('Todos los segmentos ya se han deshecho.')
            continue
        if is_kw(p, 'CERRAR'):
            ctx.add_line(pts[-1], pts[0])
            ctx.engine.last_point = pts[0]
            return
        if G.same(p, pts[-1], 1e-12):
            continue
        made.append(ctx.add_line(pts[-1], p))
        pts.append(p)


# ------------------------------------------------------------------ LÍNEA POR PUNTOS
@command('PTLINE', ['LP', 'LINEAPUNTOS', 'LÍNEAPUNTOS', 'PUNTOSLINEA', 'PUNTOSEGMENTO'], es='LÍNEAPUNTOS',
         note='Cada clic deja un punto y lo une con un segmento al punto anterior (puntos y segmentos '
              'independientes, como PUNTO + LÍNEA). Deshacer quita el último punto y su segmento; Cerrar une con el primero.')
def PTLINE(ctx):
    p1 = yield GetPoint('Precise primer punto', allow_none=True)
    if p1 is None:
        return

    def put_point(p):
        return ctx.add('POINT', QgsGeometry.fromPointXY(QgsPointXY(*p)))

    pts = [p1]
    made = [(put_point(p1), None)]          # (punto, segmento que llega a él)
    while True:
        opts = ['Deshacer'] + (['Cerrar'] if len(pts) >= 3 else [])
        p = yield GetPoint('Precise punto siguiente (Intro para terminar)', base=pts[-1], options=opts, allow_none=True)
        if p is None:
            break
        if is_kw(p, 'DESHACER'):
            if len(made) > 1:
                pt, seg = made.pop()
                ctx.delete([pt, seg])
                pts.pop()
                ctx.engine.last_point = pts[-1]
            else:
                ctx.msg('No hay más puntos que deshacer.')
            continue
        if is_kw(p, 'CERRAR'):
            ctx.add_line(pts[-1], pts[0])
            ctx.engine.last_point = pts[0]
            break
        if G.same(p, pts[-1], 1e-12):
            continue
        seg = ctx.add_line(pts[-1], p)
        made.append((put_point(p), seg))
        pts.append(p)
    ctx.msg('%d puntos y %d segmentos.' % (len(pts), len(pts) - 1 + (1 if is_kw(p, 'CERRAR') else 0)))


# ------------------------------------------------------------------ PLINE
def _pline_preview(verts, tail):
    segs = G.pline_segs(verts + [tail] if tail else verts)
    return [G.segs_points(segs)] if segs else []


@command('PLINE', ['PL', 'POL', 'POLILINEA'], es='POL',
         note='Admite tramos rectos y de arco, grosor constante, Longitud, Cerrar y Deshacer. '
              'El grosor inicial y final distinto se guarda como grosor constante.')
def PLINE(ctx):
    p0 = yield GetPoint('Precise punto inicial')
    if p0 is None:
        return
    width = float(ctx.var('PLINEWID', 0.0))
    ctx.msg('El grosor de línea actual es %s' % ctx.fmt(width))
    verts = [[p0[0], p0[1], 0.0]]
    mode = 'L'
    while True:
        last = (verts[-1][0], verts[-1][1])
        if mode == 'L':
            opts = ['Arco', 'Mitad grosor', 'LOngitud', 'Deshacer', 'Grosor'] + (['Cerrar'] if len(verts) > 2 else [])

            def prev(p, verts=verts):
                return _pline_preview(verts, [p[0], p[1], 0.0])
            p = yield GetPoint('Precise punto siguiente', base=last, options=opts, allow_none=True, preview=prev)
        else:
            tan = _end_tangent(verts)
            opts = ['Línea', 'Segundo pt', 'CErrar', 'Deshacer', 'Grosor', 'Mitad grosor', 'Radio', 'Ángulo']

            def prev(p, verts=verts, tan=tan):
                s = G.arc_start_end_dir((verts[-1][0], verts[-1][1]), p, tan) if tan is not None else None
                v = [list(x) for x in verts]
                if s and s[0] == 'A':
                    v[-1][2] = G.arc_bulge(s)
                return _pline_preview(v, [p[0], p[1], 0.0])
            p = yield GetPoint('Precise punto final del arco (mantenga pulsada Ctrl para cambiar de dirección)',
                               base=last, options=opts, allow_none=True, preview=prev, rubber=False)
        if p is None:
            break
        if isinstance(p, Kw):
            k = str(p)
            if k == 'ARCO':
                mode = 'A'
            elif k in ('LÍNEA', 'LINEA'):
                mode = 'L'
            elif k == 'DESHACER':
                if len(verts) > 1:
                    verts.pop()
                    verts[-1][2] = 0.0
            elif k in ('GROSOR', 'MITAD GROSOR'):
                w = yield GetDist('Precise grosor inicial', base=last, default=width)
                if w is not None:
                    width = w * (2 if k == 'MITAD GROSOR' else 1)
                    ctx.set_var('PLINEWID', width)
            elif k == 'LONGITUD':
                L = yield GetDist('Precise longitud de línea', base=last)
                if L:
                    ang = _end_tangent(verts)
                    if ang is None:
                        ang = 0.0
                    q = G.polar(last, ang, L)
                    verts.append([q[0], q[1], 0.0])
            elif k in ('CERRAR',):
                if len(verts) > 2:
                    return _finish_pline(ctx, verts, True, width)
            elif k in ('SEGUNDO PT',):
                p2 = yield GetPoint('Precise segundo punto del arco', base=last)
                p3 = yield GetPoint('Precise punto final del arco', base=p2)
                if p2 and p3:
                    s = G.arc_3p(last, p2, p3)
                    if s:
                        verts[-1][2] = G.arc_bulge(s)
                        verts.append([p3[0], p3[1], 0.0])
            elif k == 'RADIO':
                r = yield GetDist('Precise radio del arco', base=last)
                pe = yield GetPoint('Precise punto final del arco', base=last)
                if r and pe:
                    s = G.arc_start_end_radius(last, pe, r)
                    if s:
                        verts[-1][2] = G.arc_bulge(s)
                        verts.append([pe[0], pe[1], 0.0])
            elif k in ('ÁNGULO', 'ANGULO'):
                a = yield GetNumber('Precise ángulo incluido (grados)')
                pe = yield GetPoint('Precise punto final del arco', base=last)
                if a and pe:
                    verts[-1][2] = math.tan(math.radians(a) / 4)
                    verts.append([pe[0], pe[1], 0.0])
            continue
        if mode == 'A':
            tan = _end_tangent(verts)
            s = G.arc_start_end_dir(last, p, tan) if tan is not None else None
            if s and s[0] == 'A':
                verts[-1][2] = G.arc_bulge(s)
        verts.append([p[0], p[1], 0.0])
    if len(verts) > 1:
        _finish_pline(ctx, verts, False, width)


def _end_tangent(verts):
    if len(verts) < 2:
        return None
    segs = G.pline_segs([tuple(v) for v in verts])
    if not segs:
        return None
    s = segs[-1]
    return G.seg_dir_at(s, G.seg_length(s))


def _finish_pline(ctx, verts, closed, width):
    if closed and len(verts) > 2 and G.same(tuple(verts[0][:2]), tuple(verts[-1][:2])):
        verts = verts[:-1]
    ctx.add_pline(verts, closed, altura=width)


@command('3DPOLY', ['3P', '3DPOL'], status=PARTIAL, es='3DPOL',
         note='Se dibuja como polilínea 2D sin arcos; la elevación se guarda en la propiedad Elevación.')
def POLY3D(ctx):
    pts = []
    while True:
        p = yield GetPoint('Precise punto' + (' siguiente' if pts else ' inicial'), base=pts[-1] if pts else None,
                           options=(['Deshacer'] + (['Cerrar'] if len(pts) > 2 else [])) if pts else [],
                           allow_none=bool(pts))
        if p is None:
            break
        if is_kw(p, 'DESHACER'):
            if pts:
                pts.pop()
            continue
        if is_kw(p, 'CERRAR'):
            ctx.add_pline([[x, y, 0.0] for x, y in pts], True)
            return
        pts.append(p)
    if len(pts) > 1:
        ctx.add_pline([[x, y, 0.0] for x, y in pts], False)


# ------------------------------------------------------------------ CIRCLE
def _circle_prev(c):
    return lambda p: [G.segs_points([('A', c, max(G.dist(c, p), 1e-9), 0, G.TAU)])]


def _offset_curves(ent, r):
    """Curvas desfasadas una distancia r (para círculos tangentes)."""
    out = []
    for s in E.entity_segs(ent):
        if s[0] == 'L':
            n = G.mul(G.perp(G.norm(G.sub(s[2], s[1]))), r)
            out.append(('L', G.add(s[1], n), G.add(s[2], n)))
            out.append(('L', G.sub(s[1], n), G.sub(s[2], n)))
        else:
            out.append(('A', s[1], s[2] + r, 0, G.TAU))
            if abs(s[2] - r) > 1e-12:
                out.append(('A', s[1], abs(s[2] - r), 0, G.TAU))
    return out


def _tangent_point(ent, c):
    best = None
    for s in E.entity_segs(ent):
        if s[0] == 'L':
            q = G.seg_nearest(('L', s[1], s[2]), c)[0]
            d = G.seg_param(s, c)
            dirv = G.norm(G.sub(s[2], s[1]))
            q = G.add(s[1], G.mul(dirv, d))
        else:
            q = G.polar(s[1], G.angle_of(s[1], c), s[2])
        dd = G.dist(q, c)
        if best is None or dd < best[1]:
            best = (q, dd)
    return best[0] if best else c


def _ttr(e1, p1, e2, p2, r):
    best = None
    for o1 in _offset_curves(e1, r):
        for o2 in _offset_curves(e2, r):
            for c in G.seg_intersections(o1, o2, ext1=o1[0] == 'L', ext2=o2[0] == 'L'):
                t1 = _tangent_point(e1, c)
                t2 = _tangent_point(e2, c)
                score = G.dist(t1, p1) + G.dist(t2, p2)
                if best is None or score < best[0]:
                    best = (score, c)
    return best[1] if best else None


def _ttt_lines(ents_pts):
    best = None
    lines = []
    for ent, p in ents_pts:
        segs = [s for s in E.entity_segs(ent) if s[0] == 'L']
        if not segs:
            return None
        s = min(segs, key=lambda s: G.seg_nearest(s, p)[1])
        n = G.perp(G.norm(G.sub(s[2], s[1])))
        lines.append((n, G.dot(n, s[1]), p))
    import itertools
    for signs in itertools.product((1, -1), repeat=3):
        # sgn*(n·x - c) = r  ->  sgn*n·x - r = sgn*c
        A = [[sg * l[0][0], sg * l[0][1], -1.0] for sg, l in zip(signs, lines)]
        b = [sg * l[1] for sg, l in zip(signs, lines)]
        sol = _solve3(A, b)
        if sol is None or sol[2] <= 1e-9:
            continue
        c = (sol[0], sol[1])
        score = 0
        for (n, cc, p) in lines:
            d = G.dot(n, c) - cc
            t = G.sub(c, G.mul(n, d))
            score += G.dist(t, p)
        if best is None or score < best[0]:
            best = (score, c, sol[2])
    return best[1:] if best else None


def _solve3(A, b):
    import copy
    M = [row[:] + [bb] for row, bb in zip(copy.deepcopy(A), b)]
    for i in range(3):
        piv = max(range(i, 3), key=lambda r: abs(M[r][i]))
        if abs(M[piv][i]) < 1e-12:
            return None
        M[i], M[piv] = M[piv], M[i]
        for r in range(3):
            if r != i:
                f = M[r][i] / M[i][i]
                for k in range(i, 4):
                    M[r][k] -= f * M[i][k]
    return [M[i][3] / M[i][i] for i in range(3)]


@command('CIRCLE', ['C', 'CIRCULO', 'CÍRCULO'], es='CÍRCULO',
         note='Centro-Radio, Centro-Diámetro, 2P, 3P, Ttr y Tan-Tan-Tan (TTT para tres líneas).')
def CIRCLE(ctx):
    c = yield GetPoint('Precise punto central para círculo', options=['3P', '2P', 'Ttr (tangente tangente radio)', 'TTT'])
    if c is None:
        return
    if is_kw(c, '3P'):
        p1 = yield GetPoint('Precise primer punto del círculo')
        p2 = yield GetPoint('Precise segundo punto del círculo', base=p1)
        p3 = yield GetPoint('Precise tercer punto del círculo', base=p2,
                            preview=lambda p: [G.segs_points([('A', r[0], r[1], 0, G.TAU)])] if (r := G.circle_3p(p1, p2, p)) else [])
        res = G.circle_3p(p1, p2, p3) if p3 else None
        ensure(res, 'Los tres puntos están alineados: no definen un círculo.')
        return ctx.add_curve('CIRCLE', {'c': list(res[0]), 'r': res[1]})
    if is_kw(c, '2P'):
        p1 = yield GetPoint('Precise primer extremo del diámetro del círculo')
        p2 = yield GetPoint('Precise segundo extremo del diámetro del círculo', base=p1,
                            preview=lambda p: [G.segs_points([('A', G.mid(p1, p), G.dist(p1, p) / 2 + 1e-12, 0, G.TAU)])])
        return ctx.add_curve('CIRCLE', {'c': list(G.mid(p1, p2)), 'r': G.dist(p1, p2) / 2})
    if is_kw(c, 'TTR (TANGENTE TANGENTE RADIO)'):
        r1 = yield from ctx.entity('Precise punto en objeto para la primera tangente del círculo', keys=('lin',))
        r2 = yield from ctx.entity('Precise punto en objeto para la segunda tangente del círculo', keys=('lin',))
        if not r1 or not r2:
            return
        r = yield GetDist('Precise radio de círculo', default=float(ctx.var('CIRCLERAD', 1.0) or 1.0))
        cc = _ttr(r1[0], r1[1], r2[0], r2[1], r)
        ensure(cc, 'El círculo no existe.')
        ctx.set_var('CIRCLERAD', r)
        return ctx.add_curve('CIRCLE', {'c': list(cc), 'r': r})
    if is_kw(c, 'TTT'):
        picks = []
        for i in range(3):
            res = yield from ctx.entity('Designe la %s línea tangente' % ('primera', 'segunda', 'tercera')[i], keys=('lin',))
            if not res:
                return
            picks.append(res)
        sol = _ttt_lines(picks)
        ensure(sol, 'No se encontró un círculo tangente (TTT funciona con tres líneas).')
        return ctx.add_curve('CIRCLE', {'c': list(sol[0]), 'r': sol[1]})
    last_r = float(ctx.var('CIRCLERAD', 1.0) or 1.0)
    r = yield GetDist('Precise radio de círculo', base=c, options=['Diámetro'], default=last_r, preview=_circle_prev(c))
    if is_kw(r, 'DIÁMETRO'):
        d = yield GetDist('Precise diámetro de círculo', base=c, default=last_r * 2,
                          preview=lambda p: [G.segs_points([('A', c, max(G.dist(c, p) / 2, 1e-9), 0, G.TAU)])])
        r = d / 2.0
    ensure(r and r > 0, 'El radio debe ser mayor que cero.')
    ctx.set_var('CIRCLERAD', r)
    ctx.add_curve('CIRCLE', {'c': list(c), 'r': r})


# ------------------------------------------------------------------ ARC
def _add_arc(ctx, seg):
    ensure(seg and seg[0] == 'A' and seg[2] > 1e-12, 'No se puede crear el arco con esos datos.')
    return ctx.add_segs([seg])


def _arc_prev(fn):
    def prev(p):
        try:
            s = fn(p)
        except Exception:
            s = None
        return [G.seg_densify(s)] if s else []
    return prev


@command('ARC', ['A', 'ARCO'], es='ARCO',
         note='Los 11 métodos: 3 puntos; Inicio-Centro-Fin/Ángulo/Longitud; Inicio-Fin-Ángulo/Dirección/Radio; '
              'Centro-Inicio-Fin/Ángulo/Longitud y Continuar (Intro en el primer punto).')
def ARC(ctx):
    s = yield GetPoint('Precise punto inicial del arco', options=['CEntro'], allow_none=True)
    if s is None:
        # Continuar: tangente al último elemento
        if ctx.last_point is None:
            return
        s = ctx.last_point
        tan = _last_tangent(ctx)
        e = yield GetPoint('Precise punto final del arco', base=s,
                           preview=_arc_prev(lambda p: G.arc_start_end_dir(s, p, tan)))
        return _add_arc(ctx, G.arc_start_end_dir(s, e, tan if tan is not None else G.angle_of(s, e)))
    if is_kw(s, 'CENTRO'):
        c = yield GetPoint('Precise centro del arco')
        s = yield GetPoint('Precise punto inicial del arco', base=c)
        return (yield from _arc_cs(ctx, c, s))
    p2 = yield GetPoint('Precise segundo punto del arco', base=s, options=['CEntro', 'Final'])
    if is_kw(p2, 'CENTRO'):
        c = yield GetPoint('Precise centro del arco', base=s)
        return (yield from _arc_cs(ctx, c, s))
    if is_kw(p2, 'FINAL'):
        e = yield GetPoint('Precise punto final del arco', base=s)
        k = yield GetPoint('Precise centro del arco', base=e, options=['Ángulo', 'Dirección', 'Radio'],
                           preview=_arc_prev(lambda p: G.arc_from_center(p, s, e)))
        if is_kw(k, 'ÁNGULO'):
            a = yield GetAngle('Precise ángulo incluido', base=s)
            return _add_arc(ctx, G.arc_start_end_angle(s, e, a))
        if is_kw(k, 'DIRECCIÓN'):
            d = yield GetAngle('Precise dirección tangente del punto inicial del arco', base=s)
            return _add_arc(ctx, G.arc_start_end_dir(s, e, d))
        if is_kw(k, 'RADIO'):
            r = yield GetDist('Precise radio del arco', base=e)
            return _add_arc(ctx, G.arc_start_end_radius(s, e, abs(r), r > 0))
        return _add_arc(ctx, G.arc_from_center(k, s, e))
    e = yield GetPoint('Precise punto final del arco', base=p2, preview=_arc_prev(lambda p: G.arc_3p(s, p2, p)))
    _add_arc(ctx, G.arc_3p(s, p2, e))


def _arc_cs(ctx, c, s):
    r = G.dist(c, s)
    k = yield GetPoint('Precise punto final del arco (mantenga pulsada Ctrl para cambiar de dirección)', base=c,
                       options=['Ángulo', 'Longitud de cuerda'], preview=_arc_prev(lambda p: G.arc_from_center(c, s, p)))
    if is_kw(k, 'ÁNGULO'):
        a = yield GetAngle('Precise ángulo incluido', base=c)
        return _add_arc(ctx, ('A', c, r, G.angle_of(c, s), a))
    if is_kw(k, 'LONGITUD DE CUERDA'):
        L = yield GetDist('Precise longitud de cuerda', base=s)
        ensure(abs(L) <= 2 * r, 'La cuerda es más larga que el diámetro.')
        sw = 2 * math.asin(abs(L) / (2 * r))
        if L < 0:
            sw = G.TAU - sw
        return _add_arc(ctx, ('A', c, r, G.angle_of(c, s), sw))
    _add_arc(ctx, G.arc_from_center(c, s, k))


def _last_tangent(ctx):
    uid = ctx.engine.last_entity
    if not uid:
        return None
    e = ctx.doc.get('lin', uid)
    if not e:
        return None
    segs = E.entity_segs(e)
    if not segs:
        return None
    s = segs[-1]
    return G.seg_dir_at(s, G.seg_length(s))


# ------------------------------------------------------------------ RECTANG
@command('RECTANG', ['REC', 'RECTANGLE'], es='RECTANG',
         note='Chaflán, Empalme, Elevación, Grosor, Área, Cotas y Rotación. "Altura de objeto" crea un sólido extruido.')
def RECTANG(ctx):
    cham = None
    fil = 0.0
    width = 0.0
    elev = float(ctx.var('ELEVATION', 0.0))
    thick = 0.0
    rot = 0.0
    while True:
        p1 = yield GetPoint('Precise primer punto de esquina',
                            options=['Chaflán', 'Elevación', 'Empalme', 'Altura de objeto', 'Grosor'])
        if p1 is None:
            return
        if not isinstance(p1, Kw):
            break
        k = str(p1)
        if k == 'CHAFLÁN':
            a = yield GetDist('Precise primera distancia de chaflán para rectángulos', default=0.0)
            b = yield GetDist('Precise segunda distancia de chaflán para rectángulos', default=a)
            cham = (a, b) if a or b else None
            fil = 0.0
        elif k == 'EMPALME':
            fil = (yield GetDist('Precise radio de empalme para rectángulos', default=0.0)) or 0.0
            cham = None
        elif k == 'ELEVACIÓN':
            elev = (yield GetDist('Precise elevación para rectángulos', default=elev)) or 0.0
        elif k == 'ALTURA DE OBJETO':
            thick = (yield GetDist('Precise altura de objeto para rectángulos', default=0.0)) or 0.0
        elif k == 'GROSOR':
            width = (yield GetDist('Precise grosor de línea para rectángulos', default=0.0)) or 0.0

    def corners(p2):
        if rot:
            v = G.sub(p2, p1)
            ca, sa = math.cos(-rot), math.sin(-rot)
            lx, ly = v[0] * ca - v[1] * sa, v[0] * sa + v[1] * ca
            pts = [(0, 0), (lx, 0), (lx, ly), (0, ly)]
            c, s = math.cos(rot), math.sin(rot)
            return [(p1[0] + x * c - y * s, p1[1] + x * s + y * c) for x, y in pts]
        return [p1, (p2[0], p1[1]), p2, (p1[0], p2[1])]

    while True:
        p2 = yield GetCorner('Precise otro punto de esquina', base=p1, options=['Área', 'Cotas', 'Rotación'],
                             preview=lambda p: [corners(p) + [corners(p)[0]]])
        if is_kw(p2, 'ROTACIÓN'):
            rot = (yield GetAngle('Precise ángulo de rotación', base=p1, default=0.0)) or 0.0
            continue
        if is_kw(p2, 'COTAS'):
            L = yield GetDist('Precise longitud de rectángulos', default=10.0)
            W = yield GetDist('Precise anchura de rectángulos', default=10.0)
            q = yield GetPoint('Precise otro punto de esquina (para elegir el cuadrante)', base=p1)
            sx = 1 if q[0] >= p1[0] else -1
            sy = 1 if q[1] >= p1[1] else -1
            p2 = (p1[0] + sx * L, p1[1] + sy * W)
            break
        if is_kw(p2, 'ÁREA'):
            A = yield GetNumber('Precise área de rectángulo en unidades actuales', default=100.0)
            k = yield GetKeyword('Calcular cotas de rectángulo basándose en', options=['Longitud', 'Anchura'],
                                 default='Longitud')
            if str(k).upper().startswith('A'):
                W = yield GetDist('Precise anchura de rectángulo', default=10.0)
                L = A / W
            else:
                L = yield GetDist('Precise longitud de rectángulo', default=10.0)
                W = A / L
            p2 = (p1[0] + L, p1[1] + W)
            break
        break
    if p2 is None:
        return
    pts = corners(p2)
    verts = _rect_verts(pts, fil, cham)
    ent = ctx.add_pline(verts, True, altura=width, elev=elev)
    if thick:
        poly = QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in G.segs_points(G.pline_segs(verts, True))]])
        ctx.add('SOLID3D', poly, altura_3d=thick, elev=elev)


def _rect_verts(pts, fil, cham):
    if not fil and not cham:
        return [[x, y, 0.0] for x, y in pts]
    out = []
    n = len(pts)
    for i in range(n):
        p = pts[i]
        a = pts[i - 1]
        b = pts[(i + 1) % n]
        da = G.norm(G.sub(a, p))
        db = G.norm(G.sub(b, p))
        if fil:
            q1 = G.add(p, G.mul(da, fil))
            q2 = G.add(p, G.mul(db, fil))
            bulge = math.tan(math.radians(90) / 4)
            if G.cross(G.sub(p, a), G.sub(b, p)) < 0:
                bulge = -bulge
            out.append([q1[0], q1[1], bulge])
            out.append([q2[0], q2[1], 0.0])
        else:
            q1 = G.add(p, G.mul(da, cham[0]))
            q2 = G.add(p, G.mul(db, cham[1]))
            out.append([q1[0], q1[1], 0.0])
            out.append([q2[0], q2[1], 0.0])
    return out


# ------------------------------------------------------------------ POLYGON
def _poly_pts(c, n, r, start, inscribed):
    if not inscribed:
        r = r / math.cos(math.pi / n)
        start = start + math.pi / n
    return [G.polar(c, start + i * G.TAU / n, r) for i in range(n)]


@command('POLYGON', ['POL', 'POLIGONO', 'POLÍGONO'], es='POLÍGONO')
def POLYGON(ctx):
    n = yield GetNumber('Indique número de lados', default=int(ctx.var('POLYSIDES', 4)), integer=True, minimum=3)
    ctx.set_var('POLYSIDES', n)
    c = yield GetPoint('Precise centro de polígono', options=['Lado'])
    if is_kw(c, 'LADO'):
        p1 = yield GetPoint('Precise primer punto final de lado')

        def edge_pts(p2):
            L = G.dist(p1, p2)
            R = L / (2 * math.sin(math.pi / n))
            m = G.mid(p1, p2)
            h = L / (2 * math.tan(math.pi / n))
            cc = G.add(m, G.mul(G.perp(G.norm(G.sub(p2, p1))), h))
            return _poly_pts(cc, n, R, G.angle_of(cc, p1), True)
        p2 = yield GetPoint('Precise segundo punto final de lado', base=p1,
                            preview=lambda p: [edge_pts(p) + [edge_pts(p)[0]]])
        return ctx.add_pline([[x, y, 0] for x, y in edge_pts(p2)], True)
    mode = yield GetKeyword('Indique una opción', options=['Inscrito en el círculo', 'Circunscrito alrededor del círculo'],
                            default='I')
    ins = not str(mode).upper().startswith('C')

    def pts_for(p):
        return _poly_pts(c, n, G.dist(c, p), G.angle_of(c, p), ins)
    r = yield GetPoint('Precise radio de círculo', base=c, preview=lambda p: [pts_for(p) + [pts_for(p)[0]]])
    if r is None:
        return
    pts = pts_for(r)
    ctx.add_pline([[x, y, 0] for x, y in pts], True)


# ------------------------------------------------------------------ ELLIPSE
@command('ELLIPSE', ['EL', 'ELIPSE'], es='ELIPSE')
def ELLIPSE(ctx):
    p1 = yield GetPoint('Precise punto final de eje de la elipse', options=['Arco', 'Centro'])
    arc = False
    if is_kw(p1, 'ARCO'):
        arc = True
        p1 = yield GetPoint('Precise punto final de eje de la elipse', options=['Centro'])
    if is_kw(p1, 'CENTRO'):
        c = yield GetPoint('Precise centro de elipse')
        a = yield GetPoint('Precise punto final de eje', base=c)
        rx = G.dist(c, a)
        rot = G.angle_of(c, a)
    else:
        p2 = yield GetPoint('Precise otro punto final del eje', base=p1)
        c = G.mid(p1, p2)
        rx = G.dist(p1, p2) / 2
        rot = G.angle_of(p1, p2)

    def prev(p):
        ry = abs(G.dot(G.sub(p, c), (-math.sin(rot), math.cos(rot)))) or 1e-9
        return [G.ellipse_points(c, rx, ry, rot)]
    ry = yield GetDist('Precise distancia al otro eje', base=c, options=['Rotación'], preview=prev)
    if is_kw(ry, 'ROTACIÓN'):
        ang = yield GetAngle('Precise rotación alrededor del eje mayor', base=c)
        ry = rx * abs(math.cos(ang))
    d = {'c': list(c), 'rx': rx, 'ry': ry, 'rot': rot}
    if rx < ry:
        d = {'c': list(c), 'rx': ry, 'ry': rx, 'rot': rot + math.pi / 2}
    if arc:
        a0 = yield GetAngle('Precise ángulo inicial', base=c)
        a1 = yield GetAngle('Precise ángulo final', base=c)
        d['a0'] = a0 - d['rot']
        d['a1'] = a1 - d['rot']
    ctx.add_curve('ELLIPSE', d)


# ------------------------------------------------------------------ SPLINE
@command('SPLINE', ['SPL'], es='SPLINE', note='Método Ajuste (pasa por los puntos) y Vértices de control (CV).')
def SPLINE(ctx):
    method = ctx.engine.settings.get('SPLMETHOD', 'AJUSTE')
    pts = []
    closed = False
    while True:
        if not pts:
            p = yield GetPoint('Precise primer punto', options=['Método', 'Nudos', 'Objeto'])
        else:
            def prev(q, pts=pts):
                tmp = pts + [q]
                return [G.spline_points(tmp) if method == 'AJUSTE' else G.bspline_points(tmp, 3, 120), tmp] \
                    if len(tmp) > 2 else [tmp]
            p = yield GetPoint('Indique punto siguiente', base=pts[-1], options=['Cerrar', 'Deshacer'],
                               allow_none=True, preview=prev)
        if p is None:
            break
        if is_kw(p, 'MÉTODO'):
            k = yield GetKeyword('Indique método de creación de spline', options=['Ajuste', 'Vértices de control'],
                                 default='Ajuste')
            method = 'AJUSTE' if str(k).upper().startswith('A') else 'CV'
            ctx.engine.settings.set('SPLMETHOD', method)
            continue
        if is_kw(p, 'NUDOS'):
            ctx.msg('Parametrización de nudos: QPlaner-CAD usa siempre la cuerda (centrípeta).')
            continue
        if is_kw(p, 'OBJETO'):
            res = yield from ctx.entity('Designe polilínea para convertir en spline', keys=('lin',))
            if res:
                e = res[0]
                v = [(x, y) for x, y in E.geom_lines(e.geom)[0]]
                ctx.add_curve('SPLINE', {'ctrl': [list(q) for q in v], 'deg': 3})
                ctx.delete([e])
            return
        if is_kw(p, 'DESHACER'):
            if pts:
                pts.pop()
            continue
        if is_kw(p, 'CERRAR'):
            closed = True
            break
        pts.append(p)
    if len(pts) < 2:
        return
    if method == 'AJUSTE':
        ctx.add_curve('SPLINE', {'fit': [list(q) for q in pts], 'closed': closed})
    else:
        ctrl = pts + ([pts[0]] if closed else [])
        ctx.add_curve('SPLINE', {'ctrl': [list(q) for q in ctrl], 'deg': 3, 'closed': closed})


# ------------------------------------------------------------------ XLINE / RAY
@command('XLINE', ['XL', 'LINEAX'], es='LINEAX',
         note='Se dibuja como una línea muy larga (±1 000 000 unidades). Opciones Hor, Ver, Ang, Bisect y Desplazamiento.')
def XLINE(ctx):
    p = yield GetPoint('Precise un punto', options=['Hor', 'Ver', 'Ang', 'Bisect', 'Desplazamiento'])
    if p is None:
        return

    def add(c, ang):
        ctx.add('XLINE', E.geom_from_points([G.polar(c, ang, -BIG), G.polar(c, ang, BIG)]))

    def prev_dir(ang):
        return lambda q: [[G.polar(q, ang, -BIG), G.polar(q, ang, BIG)]]
    if is_kw(p, 'HOR', 'VER'):
        ang = 0.0 if str(p) == 'HOR' else math.pi / 2
        ang += ctx.ucs.angle
        while True:
            q = yield GetPoint('Precise punto de paso', allow_none=True, preview=prev_dir(ang))
            if q is None:
                return
            add(q, ang)
    if is_kw(p, 'ANG'):
        ang = yield GetAngle('Indique ángulo de línea de construcción (0)', default=0.0)
        while True:
            q = yield GetPoint('Precise punto de paso', allow_none=True, preview=prev_dir(ang))
            if q is None:
                return
            add(q, ang)
    if is_kw(p, 'BISECT'):
        v = yield GetPoint('Precise punto de vértice de ángulo')
        a = yield GetPoint('Precise punto de inicio de ángulo', base=v)
        while True:
            b = yield GetPoint('Precise punto final de ángulo', base=v, allow_none=True)
            if b is None:
                return
            add(v, (G.angle_of(v, a) + G.angle_of(v, b)) / 2 + (math.pi if abs(G.angle_of(v, a) - G.angle_of(v, b)) > math.pi else 0))
    if is_kw(p, 'DESPLAZAMIENTO'):
        d = yield GetDist('Precise distancia de desplazamiento', default=float(ctx.var('OFFSETDIST', 1.0)))
        res = yield from ctx.entity('Designe un objeto de línea', keys=('lin',))
        if not res:
            return
        e = res[0]
        s = E.entity_segs(e)[0]
        side = yield GetPoint('Precise lado de desplazamiento')
        n = G.perp(G.norm(G.sub(s[2], s[1])))
        if G.dot(G.sub(side, s[1]), n) < 0:
            n = G.mul(n, -1)
        add(G.add(s[1], G.mul(n, d)), G.angle_of(s[1], s[2]))
        return
    while True:
        q = yield GetPoint('Precise punto de paso', base=p, allow_none=True,
                           preview=lambda q: [[G.polar(p, G.angle_of(p, q), -BIG), G.polar(p, G.angle_of(p, q), BIG)]])
        if q is None:
            return
        add(p, G.angle_of(p, q))


@command('RAY', ['RAYO'], es='RAYO', note='Se dibuja como una línea de 1 000 000 unidades.')
def RAY(ctx):
    p = yield GetPoint('Precise punto inicial')
    while p is not None:
        q = yield GetPoint('Precise punto de paso', base=p, allow_none=True,
                           preview=lambda q: [[p, G.polar(p, G.angle_of(p, q), BIG)]])
        if q is None:
            return
        ctx.add('RAY', E.geom_from_points([p, G.polar(p, G.angle_of(p, q), BIG)]))


# ------------------------------------------------------------------ POINT / PTYPE
@command('POINT', ['PO', 'PUNTO'], es='PUNTO', note='Repite hasta pulsar Intro o Esc (Punto múltiple de la cinta).')
def POINT(ctx):
    ctx.msg('Modos actuales de punto:  PDMODE=%s  PDSIZE=%s' % (ctx.var('PDMODE', 0), ctx.var('PDSIZE', 0)))
    while True:
        p = yield GetPoint('Precise un punto', allow_none=True)
        if p is None:
            return
        ctx.add('POINT', QgsGeometry.fromPointXY(QgsPointXY(*p)))


@command('PTYPE', ['DDPTYPE', 'ESTILOPUNTO'], undo=False, es='DDPTYPE')
def PTYPE(ctx):
    from ..ui.dialogs import PointStyleDialog
    dlg = PointStyleDialog(ctx.dialog_parent(), int(ctx.var('PDMODE', 0)), float(ctx.var('PDSIZE', 0)))
    if dlg.run():
        ctx.set_var('PDMODE', dlg.mode)
        ctx.set_var('PDSIZE', dlg.size)
        ctx.doc.dirty_style = True
        ctx.doc.refresh()


# ------------------------------------------------------------------ DIVIDE / MEASURE
def _place_along(ctx, ent, positions, block=None, align=True):
    segs = E.entity_segs(ent)
    total = G.segs_length(segs)
    from .blocks import insert_block
    for t in positions:
        if t <= 1e-9 or t >= total - 1e-9:
            continue
        i, tl = G.segs_locate(segs, t)
        p = G.seg_point_at(segs[i], tl)
        if block:
            insert_block(ctx, block, p, 1.0, 1.0, G.seg_dir_at(segs[i], tl) if align else 0.0, ask_attrs=False)
        else:
            ctx.add('POINT', QgsGeometry.fromPointXY(QgsPointXY(*p)))


@command('DIVIDE', ['DIV', 'DIVIDE'], es='DIVIDE')
def DIVIDE(ctx):
    res = yield from ctx.entity('Designe objeto a dividir', keys=('lin',))
    if not res:
        return
    ent = res[0]
    n = yield GetNumber('Indique el número de segmentos', options=['Bloque'], integer=True, minimum=2)
    block = None
    align = True
    if is_kw(n, 'BLOQUE'):
        block = yield GetString('Indique nombre de bloque a insertar')
        a = yield GetKeyword('¿Alinear bloque con objeto?', options=['Sí', 'No'], default='S')
        align = not str(a).upper().startswith('N')
        n = yield GetNumber('Indique el número de segmentos', integer=True, minimum=2)
    total = G.segs_length(E.entity_segs(ent))
    _place_along(ctx, ent, [total * i / n for i in range(1, n + (1 if ent.d.get('closed') or ent.kind == 'CIRCLE' else 0))],
                 block, align)
    if not block and int(ctx.var('PDMODE', 0)) == 0:
        ctx.msg('Consejo: los puntos se ven mejor con DDPTYPE (estilo de punto).')


@command('MEASURE', ['ME', 'GRADUA'], es='GRADUA')
def MEASURE(ctx):
    res = yield from ctx.entity('Designe objeto a medir', keys=('lin',))
    if not res:
        return
    ent, pick = res
    L = yield GetDist('Precise longitud de segmento', options=['Bloque'])
    block = None
    if is_kw(L, 'BLOQUE'):
        block = yield GetString('Indique nombre de bloque a insertar')
        L = yield GetDist('Precise longitud de segmento')
    segs = E.entity_segs(ent)
    total = G.segs_length(segs)
    # se mide desde el extremo más cercano al punto designado
    if G.dist(pick, G.seg_end(segs[-1])) < G.dist(pick, G.seg_start(segs[0])):
        positions = [total - L * i for i in range(1, int(total / L) + 1)]
    else:
        positions = [L * i for i in range(1, int(total / L) + 1)]
    _place_along(ctx, ent, positions, block)


# ------------------------------------------------------------------ HATCH / GRADIENT / BOUNDARY / REGION
def _hatch_settings(ctx):
    return {'patron': ctx.var('HPNAME', 'ANSI31'), 'escala': float(ctx.var('HPSCALE', 1.0)),
            'angulo': float(ctx.var('HPANG', 0.0))}


def _hatch(ctx, kind):
    from ..ui.dialogs import HatchDialog
    from . import hatchassoc as HA
    st = _hatch_settings(ctx)
    assoc = HA.enabled(ctx.doc)
    separate = False
    areas = []
    while True:
        p = yield GetPoint('Designe punto interno', options=['Seleccionar objetos', 'Patrón', 'Escala', 'Ángulo',
                                                             'Configuración', 'Deshacer'], allow_none=True)
        if p is None:
            break
        if is_kw(p, 'PATRÓN'):
            from ..core.styling import HATCH_PATTERNS
            ctx.msg('Patrones: ' + ', '.join(HATCH_PATTERNS))
            name = yield GetString('Indique un nombre de patrón', default=st['patron'])
            if name:
                from ..core.patterns import canonical
                st['patron'] = canonical(name)     # acepta CÉSPED, CERÁMICA, ADOQUÍN, PASTO...
                if st['patron'] not in HATCH_PATTERNS:
                    ctx.msg('Patrón desconocido: %s (se dibujará como ANSI31).' % st['patron'])
            continue
        if is_kw(p, 'ESCALA'):
            st['escala'] = (yield GetNumber('Especifique escala para el patrón', default=st['escala'])) or st['escala']
            continue
        if is_kw(p, 'ÁNGULO'):
            st['angulo'] = (yield GetNumber('Especifique ángulo para el patrón', default=st['angulo'])) or 0.0
            continue
        if is_kw(p, 'CONFIGURACIÓN'):
            dlg = HatchDialog(ctx.dialog_parent(), st, kind == 'GRADIENT')
            if dlg.run():
                st = dlg.values()
                separate = dlg.separate
            continue
        if is_kw(p, 'DESHACER'):
            if areas:
                ctx.delete([areas.pop()])
            continue
        if is_kw(p, 'SELECCIONAR OBJETOS'):
            ents = yield from ctx.select('Designe objetos', keys=('lin', 'pol'))
            pairs = [(e, g) for e, g in ((e, poly_from_closed(e)) for e in ents
                                         if e.kind not in ('HATCH', 'GRADIENT')) if g is not None]
            if not pairs:
                ctx.msg('No se encontró ningún contorno cerrado válido.')
                continue
            groups = [([e], g) for e, g in pairs] if separate else \
                [([e for e, _g in pairs], QgsGeometry.unaryUnion([g for _e, g in pairs]))]
            for src, g in groups:
                extra = {'datos': {'hassoc': HA.data_for_objects(src)}} if assoc else {}
                areas.append(ctx.add(kind, g, patron=st['patron'], escala_pat=st['escala'], angulo_pat=st['angulo'],
                                     **extra))
            continue
        ctx.msg('Analizando contornos...')
        g = find_area(ctx.doc, p)
        if g is None:
            ctx.msg('No se ha encontrado un contorno válido alrededor del punto (¿está abierto el contorno?).')
            continue
        extra = {'datos': {'hassoc': HA.data_for_point(ctx.doc, p, g)}} if assoc else {}
        areas.append(ctx.add(kind, g, patron=st['patron'], escala_pat=st['escala'], angulo_pat=st['angulo'], **extra))
    ctx.set_var('HPNAME', st['patron'])
    ctx.set_var('HPSCALE', st['escala'])
    ctx.set_var('HPANG', st['angulo'])


@command('HATCH', ['H', 'BH', 'SB', 'SOMBREA'], es='SOMBREA',
         note='Detección de contornos por punto interno (con islas) o por objetos. Los patrones ANSI y los más usados '
              'se dibujan con simbología QGIS; algunos son aproximados. Es asociativo (HPASSOC = 1): sigue a su '
              'contorno al moverlo, estirarlo o editarlo.')
def HATCH(ctx):
    yield from _hatch(ctx, 'HATCH')


@command('GRADIENT', ['GD', 'DEGRADADO'], status=PARTIAL, es='DEGRADADO',
         note='Degradado lineal de un color al color de fondo; el ángulo se controla con Ángulo.')
def GRADIENT(ctx):
    yield from _hatch(ctx, 'GRADIENT')


@command('BOUNDARY', ['BO', 'CONTORNO'], es='CONTORNO')
def BOUNDARY(ctx):
    k = yield GetKeyword('Tipo de objeto', options=['Polilínea', 'Región'], default='Polilínea')
    region = str(k).upper().startswith('R')
    n = 0
    while True:
        p = yield GetPoint('Designe punto interno', allow_none=True)
        if p is None:
            break
        g = find_area(ctx.doc, p)
        if g is None:
            ctx.msg('No se ha encontrado un contorno válido.')
            continue
        if region:
            ctx.add('REGION', g)
            n += 1
            continue
        for poly in geom_to_rings(g):
            for ring in poly:
                ctx.add_pline([[x, y, 0.0] for x, y in ring[:-1]], True)
                n += 1
    ctx.msg('BOUNDARY ha creado %d %s' % (n, 'regiones' if region else 'polilíneas'))


@command('REGION', ['REG'], es='REGION')
def REGION(ctx):
    ents = yield from ctx.select('Designe objetos', keys=('lin',))
    n = 0
    for e in ents:
        g = poly_from_closed(e)
        if g is None:
            continue
        ctx.add('REGION', g, capa=e.a['capa'], color=e.a['color'])
        ctx.delete([e])
        n += 1
    ctx.msg('%d bucles extraídos. %d regiones creadas.' % (n, n))


@command('WIPEOUT', ['COBERTURA'], es='COBERTURA', note='Por puntos o a partir de una polilínea cerrada.')
def WIPEOUT(ctx):
    p = yield GetPoint('Precise primer punto', options=['Polilínea', 'Marcos'])
    if is_kw(p, 'MARCOS'):
        ctx.msg('Los marcos de cobertura no se dibujan en QPlaner-CAD (la cobertura solo tapa con el color de fondo).')
        return
    if is_kw(p, 'POLILÍNEA'):
        res = yield from ctx.entity('Designe una polilínea cerrada', keys=('lin',))
        if res:
            g = poly_from_closed(res[0])
            ensure(g, 'La polilínea debe estar cerrada.')
            ctx.add('WIPEOUT', g)
            k = yield GetKeyword('¿Borrar polilínea?', options=['Sí', 'No'], default='No')
            if str(k).upper().startswith('S'):
                ctx.delete([res[0]])
        return
    pts = [p]
    while True:
        q = yield GetPoint('Precise punto siguiente', base=pts[-1], options=['Deshacer'], allow_none=True,
                           preview=lambda q: [pts + [q, pts[0]]])
        if q is None:
            break
        if is_kw(q, 'DESHACER'):
            if len(pts) > 1:
                pts.pop()
            continue
        pts.append(q)
    if len(pts) >= 3:
        ctx.add('WIPEOUT', QgsGeometry.fromPolygonXY([[QgsPointXY(*x) for x in pts + [pts[0]]]]))


# ------------------------------------------------------------------ REVCLOUD
def cloud_verts(pts, arclen, closed=True):
    if closed and G.polygon_area(pts) < 0:
        pts = list(reversed(pts))
    out = []
    n = len(pts)
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        a, b = pts[i], pts[(i + 1) % n]
        L = G.dist(a, b)
        k = max(1, int(round(L / max(arclen, 1e-9))))
        for j in range(k):
            p = G.add(a, G.mul(G.sub(b, a), j / float(k)))
            out.append([p[0], p[1], -0.5])
    if not closed:
        out.append([pts[-1][0], pts[-1][1], 0.0])
    return out


@command('REVCLOUD', ['NUBEREV'], es='NUBEREV', note='Rectangular, Poligonal, Mano alzada y Objeto; Longitud de arco.')
def REVCLOUD(ctx):
    arclen = float(ctx.var('REVCLOUDARC', 5.0))
    mode = ctx.engine.settings.get('REVCLOUDMODE', 'RECTANGULAR')
    while True:
        ctx.msg('Longitud de arco mínima: %s   Estilo: Normal   Tipo: %s' % (ctx.fmt(arclen), mode.title()))
        p = yield GetPoint('Precise primer punto', options=['Longitud de arco', 'Objeto', 'Rectangular', 'Poligonal',
                                                            'Mano alzada', 'eStilo', 'Modificar'])
        if p is None:
            return
        if is_kw(p, 'LONGITUD DE ARCO'):
            arclen = (yield GetDist('Precise longitud de arco', default=arclen)) or arclen
            ctx.set_var('REVCLOUDARC', arclen)
            continue
        if is_kw(p, 'RECTANGULAR', 'POLIGONAL', 'MANO ALZADA'):
            mode = str(p)
            ctx.engine.settings.set('REVCLOUDMODE', mode)
            continue
        if is_kw(p, 'ESTILO', 'MODIFICAR'):
            ctx.msg('Esta opción no está disponible; la nube usa el estilo Normal.')
            continue
        if is_kw(p, 'OBJETO'):
            res = yield from ctx.entity('Designe objeto', keys=('lin',))
            if not res:
                return
            e = res[0]
            pts = G.segs_points(E.entity_segs(e), math.radians(15))
            closed = G.same(pts[0], pts[-1], 1e-6)
            if closed:
                pts = pts[:-1]
            ctx.add_pline(cloud_verts(pts, arclen, closed), closed, kind='PLINE')
            ctx.delete([e])
            return
        break
    if mode == 'RECTANGULAR':
        q = yield GetCorner('Precise esquina opuesta', base=p)
        pts = rect_pts(p, q)[:-1]
    else:
        pts = [p]
        while True:
            q = yield GetPoint('Precise punto siguiente', base=pts[-1], allow_none=True,
                               preview=lambda q: [pts + [q, pts[0]]])
            if q is None:
                break
            pts.append(q)
        if len(pts) < 3:
            return
    ctx.add_pline(cloud_verts(pts, arclen), True)


# ------------------------------------------------------------------ DONUT
@command('DONUT', ['DO', 'ARANDELA'], es='ARANDELA')
def DONUT(ctx):
    di = yield GetDist('Precise diámetro interior de la arandela', default=float(ctx.var('DONUTID', 0.5)))
    do = yield GetDist('Precise diámetro exterior de la arandela', default=float(ctx.var('DONUTOD', 1.0)))
    ctx.set_var('DONUTID', di)
    ctx.set_var('DONUTOD', do)
    while True:
        c = yield GetPoint('Precise centro de arandela', allow_none=True,
                           preview=lambda c: [G.segs_points([('A', c, do / 2, 0, G.TAU)])])
        if c is None:
            return
        outer = G.segs_points([('A', c, do / 2, 0, G.TAU)])
        rings = [outer]
        if di > 0:
            rings.append(list(reversed(G.segs_points([('A', c, di / 2, 0, G.TAU)]))))
        ctx.add('DONUT', QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in r] for r in rings]),
                datos={'c': list(c), 'r': do / 2, 'ri': di / 2})


# ------------------------------------------------------------------ HELIX
@command('HELIX', ['HELICE', 'HÉLICE'], status=PARTIAL, es='HÉLICE',
         note='Se dibuja la proyección en planta (espiral). La altura se guarda en los datos de la entidad.')
def HELIX(ctx):
    c = yield GetPoint('Precise punto central de la base')
    rb = yield GetDist('Precise radio de la base', base=c, default=1.0)
    rt = yield GetDist('Precise radio superior', default=rb)
    turns = yield GetNumber('Indique número de vueltas', default=3.0)
    h = yield GetDist('Precise altura de la hélice', default=1.0)
    n = max(24, int(turns * 48))
    pts = [G.polar(c, G.TAU * turns * i / n, rb + (rt - rb) * i / n) for i in range(n + 1)]
    ctx.add('HELIX', E.geom_from_points(pts), datos={'c': list(c), 'rb': rb, 'rt': rt, 'turns': turns, 'h': h})


# ------------------------------------------------------------------ SKETCH
@command('SKETCH', ['BOCETO'], es='BOCETO',
         note='Haga clic para bajar o levantar la pluma; Intro para terminar. Tipo Polilínea, incremento SKETCHINC.')
def SKETCH(ctx):
    inc = float(ctx.var('SKETCHINC', 1.0))
    ctx.msg('Tipo = Polilínea   Incremento = %s   Tolerancia = 0.5' % ctx.fmt(inc))
    p = yield GetPoint('Precise boceto (clic para bajar la pluma)', options=['Incremento'])
    if is_kw(p, 'INCREMENTO'):
        inc = yield GetDist('Precise incremento de boceto', default=inc)
        ctx.set_var('SKETCHINC', inc)
        p = yield GetPoint('Precise boceto (clic para bajar la pluma)')
    stroke = [p]
    while True:
        q = yield GetPoint('Precise boceto (clic para levantar la pluma, Intro para terminar)', base=stroke[-1],
                           sketch=True, allow_none=True, rubber=False, preview=lambda q: [stroke + [q]])
        if q is None or is_kw(q):
            if len(stroke) > 1:
                ctx.add_pline([[x, y, 0.0] for x, y in stroke], False)
            if q is None:
                return
            stroke = []
            p = yield GetPoint('Precise boceto (clic para bajar la pluma, Intro para terminar)', allow_none=True)
            if p is None:
                return
            stroke = [p]
            continue
        stroke.append(q)


# ------------------------------------------------------------------ MLINE
@command('MLINE', ['ML', 'LINEAM'], status=PARTIAL, es='LINEAM',
         note='Crea dos líneas paralelas agrupadas (estilo STANDARD). Justificación Superior/Cero/Inferior y Escala. '
              'MLEDIT no está disponible: use RECORTA y EMPALME sobre las líneas.')
def MLINE(ctx):
    scale = float(ctx.var('MLINESCALE', 0.15))
    if scale == 20.0 and int(ctx.var('INSUNITS', 6)) == 6:
        scale = 0.15        # 20 es el valor de AutoCAD para milímetros: en un dibujo en metros serían 20 m
    just = int(ctx.var('MLINEJUST', 0))
    while True:
        ctx.msg('Configuración actual: Justificación = %s, Escala = %s, Estilo = STANDARD' %
                (('Superior', 'Cero', 'Inferior')[just], ctx.fmt(scale)))
        p = yield GetPoint('Precise punto inicial', options=['Justificación', 'Escala', 'eStilo'])
        if is_kw(p, 'JUSTIFICACIÓN'):
            k = yield GetKeyword('Indique tipo de justificación', options=['Superior', 'Cero', 'Inferior'], default='S')
            just = {'S': 0, 'C': 1, 'I': 2}[str(k)[0]]
            ctx.set_var('MLINEJUST', just)
            continue
        if is_kw(p, 'ESCALA'):
            scale = (yield GetNumber('Indique escala de líneas múltiples (= separación entre las líneas, p. ej. 0.15 para un muro)',
                                     default=scale)) or scale
            ctx.set_var('MLINESCALE', scale)
            continue
        if is_kw(p, 'ESTILO'):
            ctx.msg('Solo está disponible el estilo STANDARD (dos líneas a ±0.5 × escala).')
            continue
        break
    if p is None:
        return
    pts = [p]
    closed = False
    while True:
        q = yield GetPoint('Precise punto siguiente', base=pts[-1], options=['Deshacer'] + (['Cerrar'] if len(pts) > 2 else []),
                           allow_none=True)
        if q is None:
            break
        if is_kw(q, 'DESHACER'):
            if len(pts) > 1:
                pts.pop()
            continue
        if is_kw(q, 'CERRAR'):
            closed = True
            break
        pts.append(q)
    if len(pts) < 2:
        return
    offs = {0: (0.0, -1.0), 1: (0.5, -0.5), 2: (1.0, 0.0)}[just]
    base = QgsGeometry.fromPolylineXY([QgsPointXY(*x) for x in (pts + [pts[0]] if closed else pts)])
    inst = new_id()
    for o in offs:
        d = o * scale
        g = base if abs(d) < 1e-12 else base.offsetCurve(d, 8, Qgis.JoinStyle.Miter, 5.0)
        if g is None or g.isEmpty():
            continue
        for part in E.geom_lines(g):
            ctx.add_pline([[x, y, 0.0] for x, y in part], False, kind='MLINE', inst=inst)


@command('MLSTYLE', ['ESTILOLM'], status=PARTIAL, undo=False, es='ESTILOLM',
         note='Solo existe el estilo STANDARD; la separación se controla con la Escala de MLINE.')
def MLSTYLE(ctx):
    ctx.msg('Estilo de línea múltiple STANDARD: dos elementos con desfase +0.5 y -0.5 (× escala MLINESCALE=%s).'
            % ctx.var('MLINESCALE', 0.15))
