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

from . import command, alias, FULL, PARTIAL
from ._util import is_kw, new_id, ensure
from .annotate import arrow_poly
from ..core import entities as E
from ..core import geom as G
from ..engine.engine import CommandError
from ..engine.requests import GetPoint, GetDist, GetAngle, GetNumber, GetKeyword, GetString, Kw


def dvars(ctx, scale=None):
    k = scale or float(ctx.var('DIMSCALE', 1.0)) or 1.0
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


def dim_style(ctx, data):
    """Tamaños de la cota. Una cota nueva toma los del estilo actual y los guarda en sus datos."""
    if 'st' not in data and 'anno_k' not in data:
        from ..core import anno as A
        if A.is_on(ctx.doc):
            data['anno_k'] = A.k_of(ctx.doc)        # cota anotativa: tamaños de papel a la escala de anotación
    if 'st' not in data and 'ajuste' not in data:
        data['ajuste'] = int(ctx.var('DIMFIT', 1) or 0)    # las cotas ya dibujadas no cambian de aspecto
    d = dict(dvars(ctx, data.get('anno_k') if 'st' not in data else None))
    d.update(data.get('st', {}))
    data['st'] = {k: d[k] for k in ('txt', 'asz', 'exo', 'exe', 'gap', 'dec', 'post', 'lfac', 'tsz')}
    return d


def _label(data, s):
    return data['override'].replace('<>', s) if data.get('override') else s


def linear_layout(data, d):
    """Líneas, flechas y número de una cota lineal o alineada: (líneas, [(punta, ángulo)], número, afuera).

    Si el número no cabe entre las líneas de referencia pasa afuera, sobre la prolongación de la línea de cota; si
    no caben las flechas, apuntan desde afuera (DIMFIT = 1)."""
    p1, p2, pd = tuple(data['p1']), tuple(data['p2']), tuple(data['pd'])
    ang = data.get('ang', 0.0) if data['tipo'] == 'lin' else G.angle_of(p1, p2)
    u = (math.cos(ang), math.sin(ang))
    n = G.perp(u)
    off1 = G.dot(G.sub(pd, p1), n)
    off2 = G.dot(G.sub(pd, p2), n)
    d1 = G.add(p1, G.mul(n, off1))
    d2 = G.add(p2, G.mul(n, off2))
    val = abs(G.dot(G.sub(p2, p1), u)) * d['lfac']
    lines = []
    for p, dd, off in ((p1, d1, off1), (p2, d2, off2)):
        sg = 1 if off >= 0 else -1
        if abs(off) > d['exo']:
            lines.append([G.add(p, G.mul(n, sg * d['exo'])), G.add(dd, G.mul(n, sg * d['exe']))])
    dirv = G.angle_of(d1, d2) if not G.same(d1, d2) else ang
    rot = _readable(dirv)
    up = G.perp((math.cos(math.radians(rot)), math.sin(math.radians(rot))))
    L = G.dist(d1, d2)
    w = E.text_size(_label(data, fmt_value(val, d)), d['txt'])[0]
    fit = bool(data.get('ajuste')) and L > 1e-9
    outside = fit and not data.get('tp') and data.get('trot') is None and not data.get('dentro') and w > L
    flip = fit and d['tsz'] <= 0 and L < 2.2 * d['asz']
    a, b, mid = d1, d2, G.mid(d1, d2)
    if flip:
        a, b = G.polar(d1, dirv, -2 * d['asz']), G.polar(d2, dirv, 2 * d['asz'])
    if outside:
        start = (2 * d['asz'] if flip else d['exe']) + d['gap']
        mid = G.polar(d2, dirv, start + w / 2)
        b = G.polar(d2, dirv, start + w)
    lines.append([a, b])
    turn = math.pi if flip else 0.0
    arrows = [(d1, dirv + math.pi + turn), (d2, dirv + turn)]
    tp = tuple(data.get('tp') or G.add(mid, G.mul(up, d['gap'])))
    return lines, arrows, (tp, val, rot), outside


def _cut_lines(lines, points, r):
    """Abre un hueco de radio r en las líneas donde pasan por esos puntos (INTERRUPCIÓNCOTA)."""
    for q in points:
        out = []
        for l in lines:
            if len(l) != 2 or G.same(l[0], l[1]):
                out.append(l)
                continue
            a, b = l
            L, u = G.dist(a, b), G.norm(G.sub(b, a))
            rel = G.sub(tuple(q), a)
            t = G.dot(rel, u)
            if abs(G.dot(rel, G.perp(u))) > r * 0.1 or not 0 < t < L:
                out.append(l)
                continue
            if t - r > 0:
                out.append([a, G.polar(a, G.angle_of(a, b), t - r)])
            if t + r < L:
                out.append([G.polar(a, G.angle_of(a, b), t + r), b])
        lines = out
    return lines


def build_dim(ctx, data, inst=None):
    """Crea las entidades de una cota a partir de sus datos. Devuelve inst."""
    inst = inst or new_id()
    if 'assoc' not in data and data.get('tipo') != 'ang':
        from . import dimassoc
        if dimassoc.enabled(ctx.doc):
            dimassoc.associate(ctx.doc, data)
    d = dim_style(ctx, data)
    t = data['tipo']
    lines, arrows, text = [], [], None
    lay = ctx.var('DIMLAYER', '') or None
    if t in ('lin', 'ali'):
        lines, tips, (tp, val, rot), _out = linear_layout(data, d)
        if data.get('cortes'):
            lines = _cut_lines(lines, data['cortes'], cut_radius(d))
        arrows += [_arrow_or_tick(p, a, d) for p, a in tips]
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
    s = _label(data, s)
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
    if 'tp' in changes:
        data.pop('tidy', None)          # número puesto a mano: ORDENARCOTAS ya no lo mueve
    data.update(changes)
    for k, v in list(data.items()):
        if v is None and k in ('tp', 'override', 'trot'):
            data.pop(k)
    replace_parts(ctx, head, data)


# lo que se le haya puesto a cada pieza (número en otro color, capa propia...) sobrevive al regenerarla
KEEP = ('capa', 'color', 'tipo_linea', 'escala_tl', 'grosor', 'transparencia', 'grupo', 'url')


def replace_parts(ctx, head, data):
    """Vuelve a crear las piezas de la cota con los datos nuevos, conservando el aspecto de cada una."""
    inst = head.a['inst']
    old = dim_parts(ctx, inst)
    look = {}
    for e in [head] + old:
        look.setdefault(e.kind, {k: e.a.get(k) for k in KEEP + (('estilo',) if e.kind == 'DIMTEXT' else ())})
    ctx.delete(old)
    build_dim(ctx, data, inst)
    for e in dim_parts(ctx, inst):
        want = look.get(e.kind) or look['DIM']
        ch = {k: v for k, v in want.items() if v is not None and e.a.get(k) != v}
        if ch:
            ctx.update(e, None, **ch)


def edit_number(ctx, ent, altura=None, rotacion=None, tp=None):
    """Cambia el tamaño, el giro o el lugar del número de una cota. Se guarda en los datos de la cota, así que
    se conserva al estirarla o al cambiar el objeto acotado. Las líneas y las flechas no cambian."""
    from ..engine import selection as SEL
    if not SEL.own_dim(ctx.doc, ent):
        return False
    _head, data = dim_data(ctx, ent)
    ch = {}
    if altura is not None and altura > 0:
        ch['st'] = dict(data.get('st') or {}, txt=float(altura))
        if data.get('tipo') in ('lin', 'ali') and not linear_layout(data, dim_style(ctx, dict(data)))[3]:
            ch['dentro'] = 1            # al agrandarlo a mano no debe saltar afuera de la cota
    if rotacion is not None:
        ch['trot'] = float(rotacion)
    if tp is not None:
        ch['tp'] = list(tp)
    if ch:
        rebuild(ctx, ent, **ch)
    return True


def arrow_tips(data):
    """Puntas de las flechas (o trazos oblicuos) de una cota: [(punta, ángulo hacia donde apunta)]."""
    t, st = data.get('tipo'), data.get('st')
    if not st:
        return []
    if t in ('lin', 'ali'):
        return linear_layout(data, st)[1]
    if t in ('rad', 'dia', 'jog'):
        c = tuple(data['c'])
        a = G.angle_of(c, tuple(data['pa']))
        tips = [(G.polar(c, a, data['r']), a)]
        return tips + [(G.polar(c, a + math.pi, data['r']), a + math.pi)] if t == 'dia' else tips
    if t in ('ang', 'arclen'):
        v, a0 = tuple(data['v']), data['a0']
        a1, R = a0 + G.norm_ang(data['a1'] - a0), G.dist(v, tuple(data['pd']))
        return [(G.polar(v, a0, R), a0 - math.pi / 2), (G.polar(v, a1, R), a1 + math.pi / 2)]
    return []


def arrow_key(data):
    """Dato que guarda el tamaño de las puntas: el del trazo oblicuo si la cota lo usa, o el de la flecha."""
    return 'tsz' if float(data['st'].get('tsz') or 0) > 0 else 'asz'


def arrow_grips(data):
    """Un pinzamiento por flecha, en el centro de su base (en el trazo oblicuo, en un extremo)."""
    tips = arrow_tips(data)
    if not tips:
        return []
    key = arrow_key(data)
    turn = math.pi if key == 'asz' else math.pi / 4
    return [(G.polar(p, a + turn, float(data['st'][key])), 'ta', i) for i, (p, a) in enumerate(tips)]


def arrow_size_at(data, idx, p):
    """Tamaño de las flechas al llevar el pinzamiento idx hasta p."""
    return max(G.dist(arrow_tips(data)[idx][0], p), float(data['st'][arrow_key(data)]) * 0.05)


def arrow_preview(data, size):
    """Contorno de las flechas de la cota con otro tamaño."""
    data = dict(data, st=dict(data['st'], **{arrow_key(data): size}))
    out = []
    for p, a in arrow_tips(data):
        kind, obj = _arrow_or_tick(p, a, data['st'])
        out += E.geom_lines(obj) if kind == 'poly' else [obj]
    return out


def edit_arrows(ctx, ent, size):
    """Cambia el tamaño de las flechas de una sola cota. Se guarda en ella; el número y la medida no cambian."""
    _head, data = dim_data(ctx, ent)
    if not data or not size > 0 or not arrow_tips(data):
        return False
    rebuild(ctx, ent, st=dict(data['st'], **{arrow_key(data): float(size)}))
    return True


def set_text_height(ctx, ent, h):
    """Altura de un texto cualquiera; en el número de una cota queda guardada en la cota."""
    if ent.kind != 'DIMTEXT' or not edit_number(ctx, ent, altura=h):
        ctx.update(ent, None, altura=h)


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


def _sector(v, a0, a1, e0, e1, p):
    """De los cuatro ángulos que forman dos líneas al cruzarse en v, el que contiene el punto p."""
    rays = sorted((G.norm_ang(a), e) for a, e in ((a0, e0), (a1, e1), (a0 + math.pi, None), (a1 + math.pi, None)))
    ang = G.angle_of(v, p)
    i = min(range(4), key=lambda k: G.norm_ang(ang - rays[k][0]))       # último rayo antes del cursor
    (b0, f0), (b1, f1) = rays[i], rays[(i + 1) % 4]
    # del lado opuesto no hay línea que acotar: la línea de referencia parte del vértice
    return {'a0': b0, 'a1': b1, 'e0': list(f0 or v), 'e1': list(f1 or v)}


@command('DIMANGULAR', ['DAN', 'ACOANGULO', 'DIMANG'], es='ACOÁNGULO',
         note='Entre dos líneas, de un arco, de un círculo con dos puntos o por tres puntos (Intro).')
def DIMANGULAR(ctx):
    two_lines = False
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
            two_lines = True
    data = {'tipo': 'ang', 'v': list(v), 'a0': a0, 'a1': a1, 'e0': list(e0) if e0 else None, 'e1': list(e1) if e1 else None}

    def mk(pd):
        dd = dict(data)
        dd['pd'] = list(pd)
        # el cursor decide qué ángulo se acota: entre dos líneas, uno de los cuatro (siempre menor que 180°);
        # en arcos, círculos y tres puntos, el interior o el exterior
        if two_lines:
            dd.update(_sector(v, a0, a1, e0, e1, pd))
        elif G.norm_ang(G.angle_of(v, pd) - a0) > G.norm_ang(a1 - a0):
            dd.update(a0=a1, a1=a0, e0=data['e1'], e1=data['e0'])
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


def cut_radius(d):
    return max(d['gap'], d['txt'] * 0.3)


def _all_dim_segs(doc, rect):
    """Tramos rectos de las cotas que pasan por el rectángulo: [(inst, a, b)]."""
    out = []
    for e in doc.entities(rect=rect, keys=('lin',)):
        if e.kind == 'DIM' and e.d.get('tipo') in ('lin', 'ali'):
            out += [(e.a.get('inst'), a, b) for a, b in (l for l in E.geom_lines(e.geom) if len(l) == 2)]
    return out


@command('DIMBREAK', ['INTERRUPCIONCOTA', 'CORTARCOTAS'], es='INTERRUPCIÓNCOTA',
         note='Abre un hueco en las líneas de referencia de las cotas designadas donde cruzan otras cotas. Quitar las '
              'vuelve a dejar enteras. Para cotas lineales y alineadas.')
def DIMBREAK(ctx):
    k = yield GetKeyword('Interrupción de cotas', options=['Automática', 'Quitar'], default='Automática')
    ents = yield from ctx.select('Designe cotas', filt=_is_dim)
    insts = []
    for e in ents or []:
        if e.a['inst'] not in insts:
            insts.append(e.a['inst'])
    ready = []
    for inst in insts:
        head, data = dim_data(ctx, dim_parts(ctx, inst)[0])
        if data and data.get('tipo') in ('lin', 'ali'):
            if data.get('cortes'):
                rebuild(ctx, head, cortes=[])
            ready.append(inst)
    if str(k).startswith('Q'):
        ctx.msg('%d cota(s) sin interrupciones.' % len(ready))
        return
    done, total = [], 0
    for inst in ready:
        head, data = dim_data(ctx, dim_parts(ctx, inst)[0])
        d = dim_style(ctx, dict(data))
        r = cut_radius(d)
        tips = [p for p, _a in linear_layout(data, d)[1]]
        others = [s for s in _all_dim_segs(ctx.doc, head.geom.boundingBox()) if s[0] != inst]
        cuts = []
        for a, b in (l for l in linear_layout(data, d)[0][:-1]):        # solo las líneas de referencia
            for _i, p, q in others:
                x = G._line_line(a, b, p, q)
                if x is None or min(G.dist(x, tip) for tip in tips) <= 2 * r:
                    continue
                if any(G.dist(x, c) < r for c in done + cuts):
                    continue            # la otra cota ya se abrió en este cruce
                if all(r < G.dot(G.sub(x, m), G.norm(G.sub(o, m))) < G.dist(m, o) - r for m, o in ((a, b), (p, q))):
                    cuts.append(x)
        if cuts:
            rebuild(ctx, head, cortes=[list(c) for c in cuts])
            done += cuts
            total += len(cuts)
    ctx.msg('%d cruce(s) abiertos en %d cota(s).' % (total, len(ready)) if total else 'Las cotas designadas no cruzan otras cotas.')


# ------------------------------------------------------------------ números que no se pisan
def _number_box(tp, rot, w, h, pad):
    a = math.radians(rot)
    u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))

    def at(x, y):
        return G.add(tp, G.add(G.mul(u, x), G.mul(n, y)))
    c = [at(-w / 2 - pad, -pad), at(w / 2 + pad, -pad), at(w / 2 + pad, h + pad), at(-w / 2 - pad, h + pad)]
    return QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in c + [c[0]]]])


def tidy(ctx, dims, obstacles=()):
    """Elige el lugar de cada número para que no se encime con otro. dims: datos de cotas lineales, que se modifican;
    obstacles: zonas ocupadas (polígonos). Devuelve cuántos números cambió de lugar."""
    boxes, todo = list(obstacles), []
    for data in dims:
        d = dim_style(ctx, data)
        if data.get('tidy'):
            data.pop('tp', None)
            data.pop('tidy', None)
        lines, tips, (tp, val, rot), out = linear_layout(data, d)
        w = E.text_size(_label(data, fmt_value(val, d)), d['txt'])[0]
        rot = data['trot'] if data.get('trot') is not None else rot
        item = (data, d, tp, rot, w, G.mid(tips[0][0], tips[1][0]))
        if data.get('tp') or not (out or w > G.dist(tips[0][0], tips[1][0])):
            boxes.append(_number_box(tp, rot, w, d['txt'], d['txt'] * 0.05))     # caben: se quedan donde están
            if not data.get('tp'):
                todo.append((item, len(boxes) - 1))
        else:
            todo.append((item, None))
    moved = 0
    for (data, d, tp, rot, w, mid), own in sorted(todo, key=lambda t: t[1] is None):
        h = d['txt']
        up = (-math.sin(math.radians(rot)), math.cos(math.radians(rot)))
        spots = [tp] + [G.add(mid, G.mul(up, y)) for k in (1, 2, 3)
                        for y in (d['gap'] + h * 1.35 * k, -d['gap'] - h * (1.35 * k - 0.35))]
        for i, q in enumerate(spots):
            box = _number_box(q, rot, w, h, h * 0.05)
            if not any(j != own and box.intersects(b) for j, b in enumerate(boxes)):
                break
        else:
            i, box = 0, _number_box(tp, rot, w, h, h * 0.05)
        if own is None:
            boxes.append(box)
        else:
            boxes[own] = box
        if i:
            data['tp'], data['tidy'] = list(spots[i]), 1
            moved += 1
    return moved


def number_boxes(doc, skip=()):
    """Zona que ocupa el número de cada cota del dibujo, salvo las de skip."""
    out = []
    for e in doc.entities(expr='"entidad" = \'DIMTEXT\'', keys=('pto',)):
        if e.a.get('inst') not in skip:
            out.append(E.outline_geom(e))
    return out


@command('DIMTIDY', ['ORDENARCOTAS', 'DESPEJARCOTAS'], es='ORDENARCOTAS',
         note='Reacomoda los números de las cotas lineales designadas que se enciman o no caben. No mueve los que se '
              'pusieron a mano, ni cambia las medidas.')
def DIMTIDY(ctx):
    ents = yield from ctx.select('Designe cotas que desea ordenar', filt=_is_dim)
    heads = {}
    for e in ents or []:
        if e.a['inst'] not in heads:
            head, data = dim_data(ctx, e)
            if data and data.get('tipo') in ('lin', 'ali'):
                heads[e.a['inst']] = (head, data)
    if not heads:
        ctx.msg('No se designaron cotas lineales ni alineadas.')
        return
    before = {i: json.dumps(d, sort_keys=True) for i, (_h, d) in heads.items()}
    for _h, d in heads.values():
        d['ajuste'] = 1
    tidy(ctx, [d for _h, d in heads.values()], number_boxes(ctx.doc, heads))
    n = 0
    for i, (head, data) in heads.items():
        if json.dumps(data, sort_keys=True) != before[i]:
            replace_parts(ctx, head, data)
            n += 1
    ctx.msg('%d de %d cota(s) reacomodadas.' % (n, len(heads)))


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


@command('DIMSTYLE', ['D', 'DST', 'ESTILOCOTA', 'DDIM'], undo=False, es='ESTILOCOTA',
         note='Líneas, flechas o trazos oblicuos, texto, ajuste (DIMSCALE), unidades (decimales, sufijo, factor). '
              'Los cambios afectan a las cotas nuevas.')
def DIMSTYLE(ctx):
    from ..ui.dialogs import DimStyleDialog
    dlg = DimStyleDialog(ctx.dialog_parent(), {k: ctx.var(k) for k in ('DIMTXT', 'DIMASZ', 'DIMEXO', 'DIMEXE', 'DIMGAP', 'DIMDEC',
                                                                        'DIMPOST', 'DIMLFAC', 'DIMTSZ', 'DIMSCALE', 'DIMCEN', 'DIMDLI',
                                                                        'DIMTFILL', 'DIMFIT')})
    if dlg.run():
        for k, v in dlg.values().items():
            ctx.set_var(k, v)
        ctx.doc.dirty_style = True
        ctx.msg('Estilo de cota actualizado (afecta a las cotas nuevas; las existentes se actualizan con DIMEDIT Inicio).')
