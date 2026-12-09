"""Cotas: lineales, alineadas, angulares, radiales, coordenadas, línea base, continuas...

Una cota se guarda como tres tipos de entidad con el mismo "inst":
    DIM      líneas de cota y de referencia (con los datos de la medida)
    DIMARROW flechas rellenas
    DIMTEXT  texto
Al editarla se borran y se vuelven a crear a partir de los datos de DIM.
"""
import json
import math

from qgis.core import QgsGeometry, QgsPointXY

from . import command, alias, FULL, PARTIAL, INFO
from ._util import is_kw, new_id, ensure
from .annotate import arrow_poly
from ..core import entities as E
from ..core import geom as G
from ..engine.engine import CommandError
from ..engine.requests import GetPoint, GetDist, GetAngle, GetNumber, GetKeyword, GetString, Kw


def dvars(ctx):
    k = float(ctx.var('DIMSCALE', 1.0)) or 1.0
    return {'txt': float(ctx.var('DIMTXT', 2.5)) * k, 'asz': float(ctx.var('DIMASZ', 2.5)) * k,
            'exo': float(ctx.var('DIMEXO', 0.625)) * k, 'exe': float(ctx.var('DIMEXE', 1.25)) * k,
            'gap': float(ctx.var('DIMGAP', 0.625)) * k, 'dec': int(ctx.var('DIMDEC', 2)),
            'post': ctx.var('DIMPOST', '') or '', 'lfac': float(ctx.var('DIMLFAC', 1.0)),
            'tsz': float(ctx.var('DIMTSZ', 0.0)) * k, 'cen': float(ctx.var('DIMCEN', 2.5)) * k,
            'dli': float(ctx.var('DIMDLI', 3.75)) * k}


def fmt_value(v, d, prefix=''):
    s = ('%.' + str(d['dec']) + 'f') % v
    post = d['post']
    if post:
        s = post.replace('<>', s) if '<>' in post else s + post
    return prefix + s


def _readable(ang):
    a = math.degrees(ang) % 360.0
    if 90 < a <= 270:
        a -= 180
    return a


def _arrow_or_tick(tip, ang, d):
    if d['tsz'] > 0:
        L = d['tsz']
        return ('line', [G.polar(tip, ang + math.pi / 4, L), G.polar(tip, ang + math.pi / 4 + math.pi, L)])
    return ('poly', arrow_poly(tip, ang, d['asz']))


def build_dim(ctx, data, inst=None):
    """Crea las entidades de una cota a partir de sus datos. Devuelve inst."""
    inst = inst or new_id()
    d = dict(dvars(ctx))
    d.update(data.get('st', {}))
    data['st'] = {k: d[k] for k in ('txt', 'asz', 'exo', 'exe', 'gap', 'dec', 'post', 'lfac', 'tsz')}
    t = data['tipo']
    lines, arrows, text = [], [], None
    lay = ctx.var('DIMLAYER', '') or None
    if t in ('lin', 'ali'):
        p1, p2, pd = tuple(data['p1']), tuple(data['p2']), tuple(data['pd'])
        ang = data.get('ang', 0.0) if t == 'lin' else G.angle_of(p1, p2)
        u = (math.cos(ang), math.sin(ang))
        n = G.perp(u)
        off1 = G.dot(G.sub(pd, p1), n)
        off2 = G.dot(G.sub(pd, p2), n)
        d1 = G.add(p1, G.mul(n, off1))
        d2 = G.add(p2, G.mul(n, off2))
        val = abs(G.dot(G.sub(p2, p1), u)) * d['lfac']
        for p, dd, off in ((p1, d1, off1), (p2, d2, off2)):
            sg = 1 if off >= 0 else -1
            a = G.add(p, G.mul(n, sg * d['exo']))
            b = G.add(dd, G.mul(n, sg * d['exe']))
            if abs(off) > d['exo']:
                lines.append([a, b])
        lines.append([d1, d2])
        dirv = G.angle_of(d1, d2) if not G.same(d1, d2) else ang
        arrows += [_arrow_or_tick(d1, dirv + math.pi, d), _arrow_or_tick(d2, dirv, d)]
        rot = _readable(dirv)
        up = G.perp((math.cos(math.radians(rot)), math.sin(math.radians(rot))))
        tp = tuple(data.get('tp') or G.add(G.mid(d1, d2), G.mul(up, d['gap'])))
        text = (tp, val, rot, 'BC', '')
    elif t in ('rad', 'dia', 'jog'):
        c, pa = tuple(data['c']), tuple(data['pa'])
        r = data['r']
        a = G.angle_of(c, pa)
        edge = G.polar(c, a, r)
        if t == 'dia':
            other = G.polar(c, a + math.pi, r)
            lines.append([other, edge])
            arrows += [_arrow_or_tick(edge, a, d), _arrow_or_tick(other, a + math.pi, d)]
            val = 2 * r * d['lfac']
            prefix = 'Ø'
        else:
            start = c if t == 'rad' else G.polar(c, a, r * 0.4)
            if t == 'jog':
                jog = G.polar(start, a + math.pi / 2, r * 0.1)
                lines.append([start, jog, G.polar(jog, a, r * 0.2)])
                start = G.polar(jog, a, r * 0.2)
            lines.append([start, edge])
            arrows.append(_arrow_or_tick(edge, a, d))
            val = r * d['lfac']
            prefix = 'R'
        ext = G.dist(c, pa) > r
        if ext:
            lines.append([edge, pa])
        rot = _readable(a)
        up = G.perp((math.cos(math.radians(rot)), math.sin(math.radians(rot))))
        tp = tuple(data.get('tp') or G.add(G.mid(c if t != 'dia' else G.polar(c, a + math.pi, r), pa if ext else edge),
                                           G.mul(up, d['gap'])))
        text = (tp, val, rot, 'BC', prefix)
    elif t in ('ang', 'arclen'):
        v, a0, a1 = tuple(data['v']), data['a0'], data['a1']
        R = G.dist(v, tuple(data['pd']))
        sw = G.norm_ang(a1 - a0)
        arc = ('A', v, R, a0, sw)
        lines.append(G.seg_densify(arc))
        if t == 'ang':
            for a, p in ((a0, data.get('e0')), (a1, data.get('e1'))):
                if p:
                    dp = G.dist(v, tuple(p))
                    if R > dp:
                        lines.append([G.polar(v, a, dp + d['exo']), G.polar(v, a, R + d['exe'])])
            val = math.degrees(sw)
            prefix = ''
        else:
            r0 = data['r']
            for a in (a0, a1):
                lines.append([G.polar(v, a, r0 + d['exo']), G.polar(v, a, R + d['exe'])])
            val = sw * r0 * d['lfac']
            prefix = '⌒'
        s = G.seg_start(arc)
        e = G.seg_end(arc)
        arrows += [_arrow_or_tick(s, a0 - math.pi / 2, d), _arrow_or_tick(e, a0 + sw + math.pi / 2, d)]
        mid_a = a0 + sw / 2
        rot = _readable(mid_a + math.pi / 2)
        tp = tuple(data.get('tp') or G.polar(v, mid_a, R + d['gap']))
        text = (tp, val, rot, 'BC', prefix)
        if t == 'ang':
            fmt_dec = int(ctx.var('DIMADEC', d['dec'] if d['dec'] < 2 else 0))
            data['angdec'] = fmt_dec
    elif t == 'ord':
        p, q = tuple(data['p']), tuple(data['q'])
        axis = data['axis']
        o = tuple(data.get('o', (0.0, 0.0)))
        val = (p[0] - o[0]) if axis == 'X' else (p[1] - o[1])
        if axis == 'X':
            lines.append([G.add(p, (0, d['exo'] * (1 if q[1] > p[1] else -1))), (p[0], (p[1] + q[1]) / 2),
                          (q[0], (p[1] + q[1]) / 2), q])
            rot = 90.0
        else:
            lines.append([G.add(p, (d['exo'] * (1 if q[0] > p[0] else -1), 0)), ((p[0] + q[0]) / 2, p[1]),
                          ((p[0] + q[0]) / 2, q[1]), q])
            rot = 0.0
        tp = tuple(data.get('tp') or q)
        text = (tp, val * d['lfac'], rot, 'ML' if (axis == 'Y' and q[0] >= p[0]) or (axis == 'X' and q[1] >= p[1]) else 'MR', '')
    else:
        raise CommandError('Tipo de cota desconocido.')
    data['val'] = text[1]
    common = {'inst': inst}
    if lay:
        ctx.doc.ensure_layer(lay)
        common['capa'] = lay
    items = [('DIM', E.geom_from_parts(lines), dict(common, datos=data))]
    for kind, obj in arrows:
        if kind == 'poly':
            items.append(('DIMARROW', obj, dict(common)))
        else:
            items.append(('DIM', E.geom_from_points(obj), dict(common)))
    tp, val, rot, just, prefix = text
    if t == 'ang':
        s = ('%.' + str(data.get('angdec', 0)) + 'f°') % val
    else:
        s = fmt_value(val, d, prefix)
    if data.get('override'):
        s = data['override'].replace('<>', s)
    if data.get('trot') is not None:
        rot = data['trot']
    items.append(('DIMTEXT', QgsGeometry.fromPointXY(QgsPointXY(*tp)),
                  dict(common, texto=s, altura=d['txt'], rotacion=rot, justif=just,
                       estilo=ctx.var('TEXTSTYLE', 'Standard'))))
    if data.get('inspect'):
        w, h = E.text_size(s, d['txt'])
        cx = tp
        box = [G.add(cx, (-w / 2 - d['gap'], -d['gap'])), G.add(cx, (w / 2 + d['gap'], -d['gap'])),
               G.add(cx, (w / 2 + d['gap'], h + d['gap'])), G.add(cx, (-w / 2 - d['gap'], h + d['gap']))]
        items.append(('DIM', E.geom_from_points(box + [box[0]]), dict(common)))
    ctx.add_many(items)
    ctx.engine.last_dim = data
    ctx.engine.last_dim_ref = (ctx.doc, inst)     # para comprobar que sigue existiendo (y en este dibujo)
    return inst


def dim_parts(ctx, inst):
    return [e for e in ctx.doc.by_attr('inst', inst)]


def dim_data(ctx, ent):
    for e in dim_parts(ctx, ent.a.get('inst')):
        if e.kind == 'DIM' and e.d.get('tipo'):
            return e, dict(e.d)
    return None, None


def rebuild(ctx, ent, **changes):
    head, data = dim_data(ctx, ent)
    if not data:
        return
    data.update(changes)
    for k, v in list(data.items()):
        if v is None and k in ('tp', 'override', 'trot'):
            data.pop(k)
    inst = ent.a['inst']
    capa = head.a['capa']
    ctx.delete(dim_parts(ctx, inst))
    build_dim(ctx, data, inst)
    if capa:
        for e in dim_parts(ctx, inst):
            ctx.update(e, None, capa=capa)


def edit_dim_text(ctx, text_ent, value):
    rebuild(ctx, text_ent, override=value if value and value != '<>' else None)


def _is_dim(e):
    return bool(e.a.get('inst')) and e.kind in ('DIM', 'DIMTEXT', 'DIMARROW')


# ------------------------------------------------------------------ comandos de cota
def _text_options(ctx, data, req_prompt, base, preview):
    while True:
        p = yield GetPoint(req_prompt, base=base, options=['Mtexto', 'Texto', 'ÁNgulo'], preview=preview)
        if is_kw(p, 'MTEXTO', 'TEXTO'):
            v = yield GetString('Indique texto de cota (<> = medida automática)', default='<>', spaces=True)
            if v and v != '<>':
                data['override'] = v
            continue
        if is_kw(p, 'ÁNGULO'):
            a = yield GetAngle('Precise ángulo del texto de cota', default=0.0)
            data['trot'] = math.degrees(a)
            continue
        return p


def _preview_dim(ctx, data_fn):
    def prev(p):
        try:
            data = data_fn(p)
            return _dim_lines(ctx, data)
        except Exception:
            return []
    return prev


def _dim_lines(ctx, data):
    t = data['tipo']
    d = dvars(ctx)
    if t in ('lin', 'ali'):
        p1, p2, pd = tuple(data['p1']), tuple(data['p2']), tuple(data['pd'])
        ang = data.get('ang', 0.0) if t == 'lin' else G.angle_of(p1, p2)
        u = (math.cos(ang), math.sin(ang))
        n = G.perp(u)
        d1 = G.add(p1, G.mul(n, G.dot(G.sub(pd, p1), n)))
        d2 = G.add(p2, G.mul(n, G.dot(G.sub(pd, p2), n)))
        return [[p1, d1], [p2, d2], [d1, d2]]
    if t in ('rad', 'dia', 'jog'):
        c = tuple(data['c'])
        pa = tuple(data['pa'])
        return [[c if t != 'dia' else G.polar(c, G.angle_of(c, pa) + math.pi, data['r']), pa]]
    if t in ('ang', 'arclen'):
        v = tuple(data['v'])
        R = G.dist(v, tuple(data['pd']))
        return [G.seg_densify(('A', v, R, data['a0'], G.norm_ang(data['a1'] - data['a0'])))]
    return []


def _linear(ctx, p1, p2, kind):
    data = {'tipo': 'lin' if kind != 'ali' else 'ali', 'p1': list(p1), 'p2': list(p2)}
    fixed = {'H': 0.0, 'V': math.pi / 2}.get(kind)

    def mk(p):
        dd = dict(data)
        dd['pd'] = list(p)
        if dd['tipo'] == 'lin':
            if fixed is not None:
                dd['ang'] = fixed
            elif data.get('ang') is not None:
                dd['ang'] = data['ang']
            else:
                xmin, xmax = min(p1[0], p2[0]), max(p1[0], p2[0])
                dd['ang'] = math.pi / 2 if (p[0] < xmin or p[0] > xmax) and (min(p1[1], p2[1]) <= p[1] <= max(p1[1], p2[1])) else 0.0
        return dd
    while True:
        p = yield GetPoint('Precise ubicación de línea de cota', base=None,
                           options=['Mtexto', 'Texto', 'ÁNgulo', 'Horizontal', 'Vertical', 'Girada'],
                           preview=_preview_dim(ctx, mk))
        if is_kw(p, 'HORIZONTAL'):
            fixed = 0.0
            continue
        if is_kw(p, 'VERTICAL'):
            fixed = math.pi / 2
            continue
        if is_kw(p, 'GIRADA'):
            fixed = yield GetAngle('Precise ángulo de línea de cota', default=0.0)
            continue
        if is_kw(p, 'MTEXTO', 'TEXTO'):
            v = yield GetString('Indique texto de cota', default='<>', spaces=True)
            if v and v != '<>':
                data['override'] = v
            continue
        if is_kw(p, 'ÁNGULO'):
            data['trot'] = math.degrees((yield GetAngle('Precise ángulo del texto de cota', default=0.0)))
            continue
        break
    final = mk(p)
    final.update({k: v for k, v in data.items() if k in ('override', 'trot')})
    build_dim(ctx, final)
    ctx.msg('Texto de cota = %s' % fmt_value(final['val'], dvars(ctx)))
    return final


def _two_points_or_object(ctx):
    p1 = yield GetPoint('Precise origen de la primera línea de referencia o <seleccionar objeto>', allow_none=True)
    if p1 is None:
        r = yield from ctx.entity('Designe objeto que desea acotar', keys=('lin',))
        if not r:
            return None
        segs = E.entity_segs(r[0])
        i = min(range(len(segs)), key=lambda k: G.seg_nearest(segs[k], r[1])[1])
        s = segs[i]
        return G.seg_start(s), G.seg_end(s)
    p2 = yield GetPoint('Precise origen de la segunda línea de referencia', base=p1)
    return p1, p2


@command('DIMLINEAR', ['DLI', 'ACOLINEAL', 'DIMLIN'], es='ACOLINEAL')
def DIMLINEAR(ctx):
    pts = yield from _two_points_or_object(ctx)
    if pts:
        yield from _linear(ctx, pts[0], pts[1], 'auto')


@command('DIMALIGNED', ['DAL', 'ACOALINEADA', 'DIMALI'], es='ACOALINEADA')
def DIMALIGNED(ctx):
    pts = yield from _two_points_or_object(ctx)
    if pts:
        yield from _linear(ctx, pts[0], pts[1], 'ali')


def _radial(ctx, tipo):
    r = yield from ctx.entity('Designe arco o círculo', keys=('lin',), filt=lambda e: e.kind in ('CIRCLE', 'ARC'))
    if not r:
        return
    e = r[0]
    c, rad = tuple(e.d['c']), e.d['r']
    data = {'tipo': tipo, 'c': list(c), 'r': rad}
    ctx.msg('Texto de cota = %s' % fmt_value(rad * (2 if tipo == 'dia' else 1), dvars(ctx), 'Ø' if tipo == 'dia' else 'R'))
    if tipo == 'jog':
        yield GetPoint('Precise ubicación del centro alternativo', base=c)

    def mk(p):
        dd = dict(data)
        dd['pa'] = list(p)
        return dd
    p = yield from _text_options(ctx, data, 'Precise ubicación de línea de cota', c, _preview_dim(ctx, mk))
    dd = mk(p)
    dd.update({k: v for k, v in data.items() if k in ('override', 'trot')})
    build_dim(ctx, dd)


@command('DIMRADIUS', ['DRA', 'ACORADIO', 'DIMRAD'], es='ACORADIO')
def DIMRADIUS(ctx):
    yield from _radial(ctx, 'rad')


@command('DIMDIAMETER', ['DDI', 'ACODIAMETRO', 'DIMDIA'], es='ACODIÁMETRO')
def DIMDIAMETER(ctx):
    yield from _radial(ctx, 'dia')


@command('DIMJOGGED', ['DJO', 'JOG', 'ACORADIOQUEBRADO'], es='ACORADIOQUEBRADO')
def DIMJOGGED(ctx):
    yield from _radial(ctx, 'jog')


def _angular_from(ctx, e1, p1, e2, p2):
    s1 = min(E.entity_segs(e1), key=lambda s: G.seg_nearest(s, p1)[1])
    s2 = min(E.entity_segs(e2), key=lambda s: G.seg_nearest(s, p2)[1])
    v = G._line_line(s1[1], s1[2], s2[1], s2[2])
    ensure(v, 'Las líneas son paralelas.')
    q1 = G.seg_nearest(s1, p1)[0]
    q2 = G.seg_nearest(s2, p2)[0]
    a0 = G.angle_of(v, q1 if not G.same(q1, v) else (s1[2] if not G.same(s1[2], v) else s1[1]))
    a1 = G.angle_of(v, q2 if not G.same(q2, v) else (s2[2] if not G.same(s2[2], v) else s2[1]))
    far1 = s1[1] if G.dist(s1[1], v) > G.dist(s1[2], v) else s1[2]
    far2 = s2[1] if G.dist(s2[1], v) > G.dist(s2[2], v) else s2[2]
    return v, a0, a1, far1, far2


@command('DIMANGULAR', ['DAN', 'ACOANGULO', 'DIMANG'], es='ACOÁNGULO',
         note='Entre dos líneas, de un arco, de un círculo con dos puntos o por tres puntos (Intro).')
def DIMANGULAR(ctx):
    r = yield from ctx.entity('Designe arco, círculo, línea o <precisar vértice>', keys=('lin',), allow_none=True)
    if r is None:
        v = yield GetPoint('Precise vértice del ángulo')
        q1 = yield GetPoint('Precise punto final del primer ángulo', base=v)
        q2 = yield GetPoint('Precise punto final del segundo ángulo', base=v)
        a0, a1, e0, e1 = G.angle_of(v, q1), G.angle_of(v, q2), q1, q2
    else:
        e, p = r
        if e.kind == 'ARC':
            v = tuple(e.d['c'])
            a0, a1 = e.d['a0'], e.d['a0'] + e.d['sw']
            e0 = e1 = None
        elif e.kind == 'CIRCLE':
            v = tuple(e.d['c'])
            q2 = yield GetPoint('Precise segundo punto final del ángulo', base=v)
            a0, a1 = G.angle_of(v, p), G.angle_of(v, q2)
            e0 = e1 = None
        else:
            r2 = yield from ctx.entity('Designe segunda línea', keys=('lin',))
            if not r2:
                return
            v, a0, a1, e0, e1 = _angular_from(ctx, e, p, r2[0], r2[1])
    data = {'tipo': 'ang', 'v': list(v), 'a0': a0, 'a1': a1, 'e0': list(e0) if e0 else None, 'e1': list(e1) if e1 else None}

    def mk(pd):
        dd = dict(data)
        dd['pd'] = list(pd)
        # el cuadrante lo decide el cursor: si está fuera del ángulo se usa el suplementario
        ang = G.angle_of(v, pd)
        if G.norm_ang(ang - a0) > G.norm_ang(a1 - a0):
            dd['a0'], dd['a1'] = a1, a0
            if G.norm_ang(ang - a1) > G.norm_ang(a0 - a1):
                dd['a0'], dd['a1'] = a0 + math.pi, a1 + math.pi
        return dd
    p = yield from _text_options(ctx, data, 'Precise ubicación del arco de cota', v, _preview_dim(ctx, mk))
    dd = mk(p)
    dd.update({k: v2 for k, v2 in data.items() if k in ('override', 'trot')})
    build_dim(ctx, dd)


@command('DIMARC', ['DAR', 'ACOARCO'], es='ACOARCO')
def DIMARC(ctx):
    r = yield from ctx.entity('Designe un segmento de arco o de polilínea curva', keys=('lin',), filt=lambda e: e.kind == 'ARC')
    if not r:
        return
    e = r[0]
    data = {'tipo': 'arclen', 'v': e.d['c'], 'a0': e.d['a0'], 'a1': e.d['a0'] + e.d['sw'], 'r': e.d['r']}

    def mk(p):
        dd = dict(data)
        dd['pd'] = list(p)
        return dd
    p = yield from _text_options(ctx, data, 'Precise ubicación de cota de longitud de arco', tuple(e.d['c']), _preview_dim(ctx, mk))
    dd = mk(p)
    dd.update({k: v for k, v in data.items() if k in ('override', 'trot')})
    build_dim(ctx, dd)


@command('DIMORDINATE', ['DOR', 'ACOCOORDENADA'], es='ACOCOORDENADA', note='Coordenadas X o Y respecto al origen del SCP actual.')
def DIMORDINATE(ctx):
    p = yield GetPoint('Precise ubicación del punto')
    axis = None
    while True:
        q = yield GetPoint('Precise punto final de directriz', base=p, options=['Xdato', 'Ydato', 'Mtexto', 'Texto'])
        if is_kw(q, 'XDATO'):
            axis = 'X'
            continue
        if is_kw(q, 'YDATO'):
            axis = 'Y'
            continue
        if isinstance(q, Kw):
            continue
        break
    if axis is None:
        axis = 'X' if abs(q[1] - p[1]) > abs(q[0] - p[0]) else 'Y'
    build_dim(ctx, {'tipo': 'ord', 'p': list(p), 'q': list(q), 'axis': axis, 'o': list(ctx.ucs.origin)})


def _last_linear_dim(ctx):
    """Última cota lineal creada, solo si todavía existe en el dibujo actual (pudo borrarse, deshacerse o ser
    de otro dibujo: antes se continuaba desde ella igual)."""
    last = getattr(ctx.engine, 'last_dim', None)
    ref = getattr(ctx.engine, 'last_dim_ref', None)
    if not last or last.get('tipo') not in ('lin', 'ali') or not ref or ref[0] is not ctx.doc:
        return None
    return last if ctx.doc.by_attr('inst', ref[1]) else None


def _pick_linear_dim(ctx, prompt):
    r = yield from ctx.entity(prompt, filt=_is_dim)
    if not r:
        return None
    _, data = dim_data(ctx, r[0])
    if not data or data.get('tipo') not in ('lin', 'ali'):
        ctx.msg('La cota de referencia debe ser lineal o alineada.')
        return None
    return data


def _chain(ctx, baseline):
    last = _last_linear_dim(ctx)
    if last is None:
        last = yield from _pick_linear_dim(ctx, 'Designe cota lineal de referencia')
        if last is None:
            return
    d = dvars(ctx)
    base = dict(last)
    made = []          # (inst, base anterior): para la opción Deshacer
    while True:
        p = yield GetPoint('Precise origen de la segunda línea de referencia', options=['Seleccionar', 'Deshacer'],
                           allow_none=True)
        if p is None:
            return
        if is_kw(p, 'SELECCIONAR'):
            picked = yield from _pick_linear_dim(ctx, 'Designe cota de referencia')
            if picked is not None:
                base = picked
            continue
        if is_kw(p, 'DESHACER'):
            if made:
                inst, base = made.pop()
                ctx.delete(dim_parts(ctx, inst))
            else:
                ctx.msg('No hay cotas que deshacer en este comando.')
            continue
        ang = base.get('ang', 0.0) if base['tipo'] == 'lin' else G.angle_of(tuple(base['p1']), tuple(base['p2']))
        n = G.perp((math.cos(ang), math.sin(ang)))
        pd = tuple(base['pd'])
        if baseline:
            first = tuple(base['p1'])
            side = 1 if G.dot(G.sub(pd, first), n) >= 0 else -1
            newpd = G.add(pd, G.mul(n, side * d['dli']))
            nd = {'tipo': 'lin', 'ang': ang, 'p1': base['p1'], 'p2': list(p), 'pd': list(newpd)}
        else:
            nd = {'tipo': 'lin', 'ang': ang, 'p1': base['p2'], 'p2': list(p), 'pd': list(pd)}
        made.append((build_dim(ctx, nd), base))
        base = dict(nd)


@command('DIMBASELINE', ['DBA', 'ACOLINEABASE'], es='ACOLINEABASE')
def DIMBASELINE(ctx):
    yield from _chain(ctx, True)


@command('DIMCONTINUE', ['DCO', 'ACOCONTINUA'], es='ACOCONTINUA')
def DIMCONTINUE(ctx):
    yield from _chain(ctx, False)


@command('DIM', ['ACOTAR'], es='ACOTAR',
         note='Cota inteligente: designe una línea (alineada), un arco (radio) o un círculo (diámetro), '
              'o precise dos puntos (lineal). Opciones Línea base y Continua.')
def DIM(ctx):
    while True:
        p = yield GetPoint('Designe objetos o precise origen de la primera línea de referencia',
                           options=['ÁNgulo', 'Línea base', 'Continua', 'Coordenada', 'aLinear', 'Capa', 'Deshacer'],
                           allow_none=True)
        if p is None:
            return
        if is_kw(p, 'LÍNEA BASE'):
            return (yield from _chain(ctx, True))
        if is_kw(p, 'CONTINUA'):
            return (yield from _chain(ctx, False))
        if is_kw(p, 'COORDENADA'):
            return (yield from DIMORDINATE(ctx))
        if is_kw(p, 'ÁNGULO'):
            return (yield from DIMANGULAR(ctx))
        if is_kw(p, 'CAPA'):
            name = yield GetString('Indique nombre de capa para cotas nuevas ("." = actual)', default='.')
            ctx.set_var('DIMLAYER', '' if name in ('.', '') else name)
            continue
        if is_kw(p, 'ALINEAR'):
            yield from DIMSPACE(ctx)
            continue
        if isinstance(p, Kw):
            continue
        from ..engine import selection as SEL
        ent = SEL.pick_at(ctx.doc, p, ctx.tol(), keys=('lin',))
        if ent is not None and ent.kind in ('LINE', 'ARC', 'CIRCLE', 'PLINE'):
            if ent.kind == 'CIRCLE':
                data = {'tipo': 'dia', 'c': ent.d['c'], 'r': ent.d['r']}
            elif ent.kind == 'ARC':
                data = {'tipo': 'rad', 'c': ent.d['c'], 'r': ent.d['r']}
            else:
                s = min(E.entity_segs(ent), key=lambda s: G.seg_nearest(s, p)[1])
                if s[0] == 'A':
                    data = {'tipo': 'rad', 'c': list(s[1]), 'r': s[2]}
                else:
                    yield from _linear(ctx, s[1], s[2], 'ali')
                    continue

            def mk(q, data=data):
                dd = dict(data)
                dd['pa'] = list(q)
                return dd
            q = yield GetPoint('Precise ubicación de cota', base=tuple(data['c']), preview=_preview_dim(ctx, mk))
            if q is not None:
                build_dim(ctx, mk(q))
            continue
        p2 = yield GetPoint('Precise origen de la segunda línea de referencia', base=p)
        if p2 is None:
            return
        yield from _linear(ctx, p, p2, 'auto')


@command('QDIM', ['ACOTARRAPIDO'], status=PARTIAL, es='ACOTARRÁPIDO',
         note='Cotas Continuas o en Línea base (horizontales o verticales) entre todos los extremos de los objetos.')
def QDIM(ctx):
    ents = yield from ctx.select('Designe geometría que desea acotar', keys=('lin',))
    if not ents:
        return
    pts = []
    for e in ents:
        for s in E.entity_segs(e):
            pts += [G.seg_start(s), G.seg_end(s)]
    if len(pts) < 2:
        ctx.msg('Los objetos designados no tienen extremos que acotar.')
        return
    mode = 'CONTINUA'
    while True:
        p = yield GetPoint('Precise posición de línea de cota', options=['Continua', 'Línea base', 'Escalonada'])
        if isinstance(p, Kw):
            mode = str(p)
            continue
        break
    xs = sorted(set(round(q[0], 9) for q in pts))
    ys = sorted(set(round(q[1], 9) for q in pts))
    horizontal = abs(p[1] - sum(q[1] for q in pts) / len(pts)) >= abs(p[0] - sum(q[0] for q in pts) / len(pts))
    vals = xs if horizontal else ys
    ang = 0.0 if horizontal else math.pi / 2
    d = dvars(ctx)

    def pt(v):
        cand = [q for q in pts if abs((q[0] if horizontal else q[1]) - v) < 1e-8]
        return min(cand, key=lambda q: G.dist(q, p))
    for i in range(1, len(vals)):
        a = pt(vals[0] if mode == 'LÍNEA BASE' else vals[i - 1])
        b = pt(vals[i])
        pd = p if mode == 'CONTINUA' else (G.add(p, (0, d['dli'] * (i - 1))) if horizontal else G.add(p, (d['dli'] * (i - 1), 0)))
        build_dim(ctx, {'tipo': 'lin', 'ang': ang, 'p1': list(a), 'p2': list(b), 'pd': list(pd)})


@command('DIMSPACE', ['ESPACIOACOTACION'], es='ESPACIOACOTACIÓN')
def DIMSPACE(ctx):
    r = yield from ctx.entity('Designe cota base', filt=_is_dim)
    if not r:
        return
    _, base = dim_data(ctx, r[0])
    if not base or base.get('tipo') not in ('lin', 'ali'):
        ctx.msg('La cota base debe ser lineal o alineada.')
        return
    others = yield from ctx.select('Designe cotas que desea espaciar', filt=_is_dim, pickfirst=False)
    v = yield GetDist('Indique valor o', options=['Auto'], default='Auto')
    step = dvars(ctx)['txt'] * 2 if (is_kw(v, 'AUTO') or v == 'Auto') else v
    insts = []
    for e in others:
        if e.a['inst'] not in insts and e.a['inst'] != r[0].a['inst']:
            insts.append(e.a['inst'])
    ang = base.get('ang', 0.0) if base['tipo'] == 'lin' else G.angle_of(tuple(base['p1']), tuple(base['p2']))
    n = G.perp((math.cos(ang), math.sin(ang)))
    side = 1 if G.dot(G.sub(tuple(base['pd']), tuple(base['p1'])), n) >= 0 else -1
    moved = 0
    for inst in insts:
        parts = dim_parts(ctx, inst)
        _, data = dim_data(ctx, parts[0]) if parts else (None, None)
        if not data or data.get('tipo') not in ('lin', 'ali'):
            continue        # solo cotas lineales y alineadas (las angulares quedarían lejos de su vértice)
        moved += 1          # se cuenta aparte: una cota omitida no deja un hueco en la serie
        newpd = G.add(tuple(base['pd']), G.mul(n, side * step * moved))
        rebuild(ctx, parts[0], pd=list(newpd), tp=None)
    if moved < len(insts):
        ctx.msg('%d cota(s) no lineales omitidas.' % (len(insts) - moved))


@command('DIMBREAK', ['INTERRUPCIONCOTA'], status=INFO, es='INTERRUPCIÓNCOTA',
         note='Las cotas de QPlaner-CAD no se interrumpen automáticamente: use una cobertura (WIPEOUT) para tapar el cruce.')
def DIMBREAK(ctx):
    ctx.msg('En AutoCAD corta las líneas de cota donde cruzan otros objetos. En QPlaner-CAD dibuje una cobertura '
            '(WIPEOUT) pequeña sobre el cruce y envíela atrás con DRAWORDER.')


@command('DIMJOGLINE', ['LINEARECODOCOTA'], status=PARTIAL, es='LÍNEARECODOCOTA',
         note='Añade el símbolo de recodo como texto "≈" junto a la medida.')
def DIMJOGLINE(ctx):
    r = yield from ctx.entity('Designe cota para añadir un recodo', filt=_is_dim)
    if r:
        rebuild(ctx, r[0], override='<> ≈')


@command('DIMINSPECT', ['INSPECCIONCOTA'], status=PARTIAL, es='INSPECCIÓNCOTA', note='Enmarca el texto de la cota.')
def DIMINSPECT(ctx):
    ents = yield from ctx.select('Designe cotas', filt=_is_dim)
    done = set()
    for e in ents:
        if e.a['inst'] in done:
            continue
        done.add(e.a['inst'])
        _, data = dim_data(ctx, e)
        if data:
            rebuild(ctx, e, inspect=not data.get('inspect'))


@command('TOLERANCE', ['TOL', 'TOLERANCIA'], status=PARTIAL, es='TOLERANCIA',
         note='Cuadro de control con símbolo y valores escritos (⌖ posición, ⏥ planitud, ⟂ perpendicularidad, ∥ paralelismo, ○ redondez...).')
def TOLERANCE(ctx):
    sym = yield GetKeyword('Característica', options=['Posición', 'Concentricidad', 'Simetría', 'Paralelismo', 'Perpendicularidad',
                                                      'ANgularidad', 'Cilindricidad', 'Planitud', 'Redondez', 'Rectitud',
                                                      'perFil', 'Oscilación'], default='Posición')
    char = {'POSICIÓN': '⌖', 'CONCENTRICIDAD': '◎', 'SIMETRÍA': '⌯', 'PARALELISMO': '∥', 'PERPENDICULARIDAD': '⟂',
            'ANGULARIDAD': '∠', 'CILINDRICIDAD': '⌭', 'PLANITUD': '⏥', 'REDONDEZ': '○', 'RECTITUD': '⏤',
            'PERFIL': '⌓', 'OSCILACIÓN': '↗'}.get(str(sym), '⌖')
    tol = yield GetString('Tolerancia (por ejemplo Ø0.05)', default='0.05', spaces=False)
    datum = yield GetString('Referencias (por ejemplo A B)', default='', spaces=True)
    p = yield GetPoint('Indique ubicación de tolerancia')
    h = dvars(ctx)['txt']
    cells = [char, tol] + [x for x in (datum or '').split() if x]
    inst = new_id()
    x = p[0]
    items = []
    for c in cells:
        w = max(E.text_size(c, h)[0] + h, h * 2)
        box = [(x, p[1]), (x + w, p[1]), (x + w, p[1] + h * 2), (x, p[1] + h * 2), (x, p[1])]
        items.append(('DIM', E.geom_from_points(box), {'inst': inst}))
        items.append(('DIMTEXT', QgsGeometry.fromPointXY(QgsPointXY(x + w / 2, p[1] + h)),
                      {'inst': inst, 'texto': c, 'altura': h, 'justif': 'MC'}))
        x += w
    ctx.add_many(items)


@command('CENTERMARK', ['CM', 'MARCACENTRO'], es='MARCACENTRO')
def CENTERMARK(ctx):
    while True:
        r = yield from ctx.entity('Designe el círculo o el arco en el que desea añadir una marca de centro', keys=('lin',),
                                  filt=lambda e: e.kind in ('CIRCLE', 'ARC'), allow_none=True)
        if not r:
            return
        c, rad = tuple(r[0].d['c']), r[0].d['r']
        s = dvars(ctx)['cen']
        ext = rad + dvars(ctx)['exe']
        inst = new_id()
        ctx.add_many([
            ('CENTERMARK', E.geom_from_points([(c[0] - s, c[1]), (c[0] + s, c[1])]), {'inst': inst}),
            ('CENTERMARK', E.geom_from_points([(c[0], c[1] - s), (c[0], c[1] + s)]), {'inst': inst}),
            ('CENTERMARK', E.geom_from_points([(c[0] - ext, c[1]), (c[0] - s * 1.5, c[1])]), {'inst': inst, 'tipo_linea': 'CENTER'}),
            ('CENTERMARK', E.geom_from_points([(c[0] + s * 1.5, c[1]), (c[0] + ext, c[1])]), {'inst': inst, 'tipo_linea': 'CENTER'}),
            ('CENTERMARK', E.geom_from_points([(c[0], c[1] - ext), (c[0], c[1] - s * 1.5)]), {'inst': inst, 'tipo_linea': 'CENTER'}),
            ('CENTERMARK', E.geom_from_points([(c[0], c[1] + s * 1.5), (c[0], c[1] + ext)]), {'inst': inst, 'tipo_linea': 'CENTER'}),
        ])


@command('CENTERLINE', ['CL', 'EJE'], es='EJE')
def CENTERLINE(ctx):
    r1 = yield from ctx.entity('Designe la primera línea', keys=('lin',), filt=lambda e: e.kind == 'LINE')
    r2 = yield from ctx.entity('Designe la segunda línea', keys=('lin',), filt=lambda e: e.kind == 'LINE')
    if not r1 or not r2:
        return
    s1 = E.entity_segs(r1[0])[0]
    s2 = E.entity_segs(r2[0])[0]
    if G.dist(s1[1], s2[1]) + G.dist(s1[2], s2[2]) > G.dist(s1[1], s2[2]) + G.dist(s1[2], s2[1]):
        s2 = G.seg_reverse(s2)
    a, b = G.mid(s1[1], s2[1]), G.mid(s1[2], s2[2])
    ext = dvars(ctx)['exe']
    ang = G.angle_of(a, b)
    ctx.add('CENTERMARK', E.geom_from_points([G.polar(a, ang, -ext), G.polar(b, ang, ext)]), tipo_linea='CENTER')


@command('DIMEDIT', ['DED', 'EDITCOTA'], es='EDITCOTA', note='Inicio, Nuevo, Girar y Oblicuo (este último no se dibuja).')
def DIMEDIT(ctx):
    k = yield GetKeyword('Indique el tipo de edición de cota', options=['Inicio', 'Nuevo', 'Girar', 'Oblicuo'], default='Inicio')
    k = str(k)
    val = None
    if k == 'NUEVO':
        val = yield GetString('Indique el texto nuevo (<> = medida)', default='<>', spaces=True)
    elif k == 'GIRAR':
        val = math.degrees((yield GetAngle('Precise ángulo para texto de cota', default=0.0)))
    elif k == 'OBLICUO':
        ctx.msg('El ángulo oblicuo de las líneas de referencia no está disponible.')
        return
    ents = yield from ctx.select('Designe objetos', filt=_is_dim)
    done = set()
    for e in ents:
        if e.a['inst'] in done:
            continue
        done.add(e.a['inst'])
        if k == 'INICIO':
            rebuild(ctx, e, tp=None, trot=None)
        elif k == 'NUEVO':
            rebuild(ctx, e, override=val if val != '<>' else None)
        elif k == 'GIRAR':
            rebuild(ctx, e, trot=val)


@command('DIMTEDIT', ['DIMTED', 'EDITTEXTOCOTA'], es='EDITTEXTOCOTA', note='Nueva ubicación del texto, Inicio y Ángulo.')
def DIMTEDIT(ctx):
    r = yield from ctx.entity('Designe cota', filt=_is_dim)
    if not r:
        return
    p = yield GetPoint('Precise nueva ubicación para el texto de cota', options=['Izquierda', 'Derecha', 'Centro', 'Inicio', 'Ángulo'])
    if is_kw(p, 'INICIO', 'CENTRO'):
        return rebuild(ctx, r[0], tp=None)
    if is_kw(p, 'ÁNGULO'):
        a = yield GetAngle('Precise ángulo para texto de cota', default=0.0)
        return rebuild(ctx, r[0], trot=math.degrees(a))
    if is_kw(p, 'IZQUIERDA', 'DERECHA'):
        _, data = dim_data(ctx, r[0])
        if data and data.get('tipo') in ('lin', 'ali'):
            t = 0.2 if str(p) == 'IZQUIERDA' else 0.8
            ang = data.get('ang', 0.0) if data['tipo'] == 'lin' else G.angle_of(tuple(data['p1']), tuple(data['p2']))
            n = G.perp((math.cos(ang), math.sin(ang)))
            pd = tuple(data['pd'])
            d1 = G.add(tuple(data['p1']), G.mul(n, G.dot(G.sub(pd, tuple(data['p1'])), n)))
            d2 = G.add(tuple(data['p2']), G.mul(n, G.dot(G.sub(pd, tuple(data['p2'])), n)))
            q = G.add(d1, G.mul(G.sub(d2, d1), t))
            q = G.add(q, G.mul(G.perp(G.norm(G.sub(d2, d1))), dvars(ctx)['gap']))
            return rebuild(ctx, r[0], tp=list(q))
        return
    rebuild(ctx, r[0], tp=list(p))


@command('DIMREASSOCIATE', ['DRE', 'REASOCIARCOTA'], status=PARTIAL, es='REASOCIARCOTA',
         note='Las cotas no son asociativas: este comando vuelve a medir la cota con dos puntos nuevos.')
def DIMREASSOCIATE(ctx):
    r = yield from ctx.entity('Designe cota lineal', filt=_is_dim)
    if not r:
        return
    _, data = dim_data(ctx, r[0])
    if not data or data.get('tipo') not in ('lin', 'ali'):
        ctx.msg('Solo cotas lineales y alineadas.')
        return
    p1 = yield GetPoint('Precise origen de la primera línea de referencia')
    p2 = yield GetPoint('Precise origen de la segunda línea de referencia', base=p1)
    rebuild(ctx, r[0], p1=list(p1), p2=list(p2), tp=None)


@command('DIMDISASSOCIATE', ['DDA', 'DISOCIARCOTA'], status=INFO, es='DISOCIARCOTA',
         note='Las cotas de QPlaner-CAD ya son independientes de la geometría.')
def DIMDISASSOCIATE(ctx):
    ctx.msg('Las cotas de QPlaner-CAD no están asociadas a la geometría: al modificar un objeto, edite su cota '
            'con DIMREASSOCIATE o los pinzamientos.')


@command('DIMSTYLE', ['D', 'DST', 'ESTILOCOTA', 'DDIM'], undo=False, es='ESTILOCOTA',
         note='Líneas, flechas o trazos oblicuos, texto, ajuste (DIMSCALE), unidades (decimales, sufijo, factor). '
              'Los cambios afectan a las cotas nuevas.')
def DIMSTYLE(ctx):
    from ..ui.dialogs import DimStyleDialog
    dlg = DimStyleDialog(ctx.dialog_parent(), {k: ctx.var(k) for k in ('DIMTXT', 'DIMASZ', 'DIMEXO', 'DIMEXE', 'DIMGAP', 'DIMDEC',
                                                                        'DIMPOST', 'DIMLFAC', 'DIMTSZ', 'DIMSCALE', 'DIMCEN', 'DIMDLI')})
    if dlg.run():
        for k, v in dlg.values().items():
            ctx.set_var(k, v)
        ctx.msg('Estilo de cota actualizado (afecta a las cotas nuevas; las existentes se actualizan con DIMEDIT Inicio).')
