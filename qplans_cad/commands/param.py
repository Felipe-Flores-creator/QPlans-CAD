"""Paramétrico: restricciones geométricas y de cota.

En AutoCAD las restricciones quedan activas y mantienen la geometría. En
QPlans-CAD las restricciones geométricas (GC*) se aplican una vez: mueven o
giran el segundo objeto para cumplirla. Las restricciones de cota (DC*) sí
se guardan como parámetros con nombre (d1, rad1, ang1...): al cambiar su
valor o su expresión con PARAMETERS, la geometría se vuelve a ajustar.
"""
import math

from qgis.core import QgsGeometry, QgsPointXY

from . import command, alias, FULL, PARTIAL, INFO
from ._util import is_kw, ensure
from ..core import entities as E
from ..core import geom as G
from ..engine.engine import CommandError
from ..engine.requests import GetPoint, GetNumber, GetKeyword, GetString
from ..core.log import ignorado


# ------------------------------------------------------------------ segmentos editables
def pick_seg(ent, p):
    segs = E.entity_segs(ent)
    ensure(segs, 'El objeto no tiene segmentos.')
    i = min(range(len(segs)), key=lambda k: G.seg_nearest(segs[k], p)[1])
    return i, segs[i]


def set_line(ctx, ent, idx, p0, p1):
    """Cambia los extremos del segmento recto idx de una línea o polilínea."""
    _check_free(ent)
    if ent.kind == 'LINE':
        ctx.update(ent, E.geom_from_points([p0, p1]))
        return
    if ent.kind == 'PLINE':
        d = dict(ent.d)
        v = [list(x) for x in d['v']]
        n = len(v)
        v[idx][0], v[idx][1] = p0
        j = (idx + 1) % n
        v[j][0], v[j][1] = p1
        d['v'] = v
        ctx.update(ent, E.curve_geom('PLINE', d), datos=d)
        return
    raise CommandError('Solo líneas y segmentos de polilínea.')


def _check_free(ent):
    # RGFIJA marcaba el objeto como fijo pero ninguna restricción lo comprobaba
    if ent.d.get('fijo'):
        raise CommandError('El objeto está fijado con RGFIJA: suprima esa restricción (SUPRESTRICCIÓN) para cambiarlo.')


def set_circle(ctx, ent, c=None, r=None):
    _check_free(ent)
    if r is not None and r <= 0:
        raise CommandError('El radio debe ser mayor que cero.')
    d = dict(ent.d)
    if c is not None:
        d['c'] = list(c)
    if r is not None:
        d['r'] = r
    ctx.update(ent, E.curve_geom(ent.kind, d), datos=d)


def _line_pick(ctx, prompt):
    r = yield from ctx.entity(prompt, keys=('lin',), filt=lambda e: e.kind in ('LINE', 'PLINE'))
    if not r:
        return None
    i, s = pick_seg(r[0], r[1])
    ensure(s[0] == 'L', 'Designe un segmento recto.')
    return r[0], i, s, r[1]


def _keep_near(s, p):
    """(fijo, móvil) según qué extremo queda más cerca del punto designado."""
    a, b = s[1], s[2]
    return (a, b, False) if G.dist(a, p) <= G.dist(b, p) else (b, a, True)


def _orient(ctx, ent, i, s, p, ang):
    fixed, moving, swapped = _keep_near(s, p)
    L = G.dist(fixed, moving)
    d = G.sub(moving, fixed)
    # se conserva el sentido general (no da la vuelta a la línea)
    if math.cos(G.angle_of(fixed, moving) - ang) < 0:
        ang += math.pi
    q = G.polar(fixed, ang, L)
    if swapped:
        set_line(ctx, ent, i, q, fixed)
    else:
        set_line(ctx, ent, i, fixed, q)


# ------------------------------------------------------------------ restricciones geométricas
@command('GCHORIZONTAL', ['RGHORIZONTAL', 'GCH'], status=PARTIAL, es='RGHORIZONTAL', note='Gira la línea alrededor del extremo más cercano al punto designado.')
def GCHORIZONTAL(ctx):
    r = yield from _line_pick(ctx, 'Designe un objeto')
    if r:
        _orient(ctx, r[0], r[1], r[2], r[3], ctx.ucs.angle)


@command('GCVERTICAL', ['RGVERTICAL', 'GCV'], status=PARTIAL, es='RGVERTICAL')
def GCVERTICAL(ctx):
    r = yield from _line_pick(ctx, 'Designe un objeto')
    if r:
        _orient(ctx, r[0], r[1], r[2], r[3], ctx.ucs.angle + math.pi / 2)


@command('GCPARALLEL', ['RGPARALELA', 'GCPA'], status=PARTIAL, es='RGPARALELA')
def GCPARALLEL(ctx):
    a = yield from _line_pick(ctx, 'Designe primer objeto')
    b = yield from _line_pick(ctx, 'Designe segundo objeto')
    if a and b:
        _orient(ctx, b[0], b[1], b[2], b[3], G.angle_of(a[2][1], a[2][2]))


@command('GCPERPENDICULAR', ['RGPERPENDICULAR', 'GCPE'], status=PARTIAL, es='RGPERPENDICULAR')
def GCPERPENDICULAR(ctx):
    a = yield from _line_pick(ctx, 'Designe primer objeto')
    b = yield from _line_pick(ctx, 'Designe segundo objeto')
    if a and b:
        _orient(ctx, b[0], b[1], b[2], b[3], G.angle_of(a[2][1], a[2][2]) + math.pi / 2)


@command('GCCOLLINEAR', ['RGCOLINEAL', 'GCCOL'], status=PARTIAL, es='RGCOLINEAL')
def GCCOLLINEAR(ctx):
    a = yield from _line_pick(ctx, 'Designe primer objeto')
    b = yield from _line_pick(ctx, 'Designe segundo objeto')
    if not (a and b):
        return
    p0, p1 = a[2][1], a[2][2]
    u = G.norm(G.sub(p1, p0))

    def proj(q):
        return G.add(p0, G.mul(u, G.dot(G.sub(q, p0), u)))
    L = G.dist(b[2][1], b[2][2])
    q0 = proj(b[2][1])
    sg = 1 if G.dot(G.sub(b[2][2], b[2][1]), u) >= 0 else -1
    set_line(ctx, b[0], b[1], q0, G.add(q0, G.mul(u, sg * L)))


@command('GCEQUAL', ['RGIGUAL'], status=PARTIAL, es='RGIGUAL', note='Iguala longitudes de líneas o radios de arcos y círculos.')
def GCEQUAL(ctx):
    r1 = yield from ctx.entity('Designe primer objeto', keys=('lin',))
    r2 = yield from ctx.entity('Designe segundo objeto', keys=('lin',))
    if not (r1 and r2):
        return
    e1, e2 = r1[0], r2[0]
    if e1.kind in ('CIRCLE', 'ARC') and e2.kind in ('CIRCLE', 'ARC'):
        set_circle(ctx, e2, r=e1.d['r'])
        return
    i1, s1 = pick_seg(e1, r1[1])
    i2, s2 = pick_seg(e2, r2[1])
    ensure(s1[0] == 'L' and s2[0] == 'L', 'Designe dos líneas o dos arcos/círculos.')
    fixed, moving, swapped = _keep_near(s2, r2[1])
    q = G.polar(fixed, G.angle_of(fixed, moving), G.dist(s1[1], s1[2]))
    set_line(ctx, e2, i2, *((q, fixed) if swapped else (fixed, q)))


@command('GCCONCENTRIC', ['RGCONCENTRICA', 'GCCON'], status=PARTIAL, es='RGCONCÉNTRICA')
def GCCONCENTRIC(ctx):
    f = lambda e: e.kind in ('CIRCLE', 'ARC', 'ELLIPSE')
    r1 = yield from ctx.entity('Designe primer círculo, arco o elipse', keys=('lin',), filt=f)
    r2 = yield from ctx.entity('Designe segundo círculo, arco o elipse', keys=('lin',), filt=f)
    if r1 and r2:
        set_circle(ctx, r2[0], c=r1[0].d['c'])


@command('GCCOINCIDENT', ['RGCOINCIDENTE', 'GCCOI'], status=PARTIAL, es='RGCOINCIDENTE',
         note='Lleva el extremo más cercano del segundo objeto al punto precisado del primero (alargando o acortando).')
def GCCOINCIDENT(ctx):
    p = yield GetPoint('Precise primer punto (use referencias a objetos)')
    r = yield from _line_pick(ctx, 'Designe el objeto cuyo extremo desea llevar a ese punto')
    if p is None or not r:
        return
    ent, i, s, pk = r
    if G.dist(s[1], pk) <= G.dist(s[2], pk):
        set_line(ctx, ent, i, p, s[2])
    else:
        set_line(ctx, ent, i, s[1], p)


@command('GCTANGENT', ['RGTANGENTE', 'GCT'], status=PARTIAL, es='RGTANGENTE', note='Desplaza el círculo o arco hasta que sea tangente a la línea.')
def GCTANGENT(ctx):
    a = yield from _line_pick(ctx, 'Designe la línea')
    r = yield from ctx.entity('Designe círculo o arco', keys=('lin',), filt=lambda e: e.kind in ('CIRCLE', 'ARC'))
    if not (a and r):
        return
    p0, p1 = a[2][1], a[2][2]
    c = tuple(r[0].d['c'])
    u = G.norm(G.sub(p1, p0))
    n = G.perp(u)
    dd = G.dot(G.sub(c, p0), n)
    side = 1 if dd >= 0 else -1
    foot = G.sub(c, G.mul(n, dd))
    set_circle(ctx, r[0], c=G.add(foot, G.mul(n, side * r[0].d['r'])))


@command('GCSYMMETRIC', ['RGSIMETRICO', 'GCSY'], status=PARTIAL, es='RGSIMÉTRICO',
         note='Coloca el segundo objeto como simétrico del primero respecto a la línea de simetría.')
def GCSYMMETRIC(ctx):
    r1 = yield from ctx.entity('Designe primer objeto', keys=('lin',))
    r2 = yield from ctx.entity('Designe segundo objeto', keys=('lin',))
    ax = yield from _line_pick(ctx, 'Designe línea de simetría')
    if not (r1 and r2 and ax):
        return
    ensure(r1[0].kind == r2[0].kind and r1[0].uid != r2[0].uid,
           'Los dos objetos deben ser distintos y del mismo tipo.')
    _check_free(r2[0])
    M = G.Affine.mirror(ax[2][1], ax[2][2])
    g, ch = E.transform_entity(r1[0], M)
    ctx.update(r2[0], g, **ch)


@command('GCFIX', ['RGFIJA', 'GCF'], status=PARTIAL, es='RGFIJA', note='Bloquea el objeto frente a las demás restricciones (no frente a MOVE).')
def GCFIX(ctx):
    r = yield from ctx.entity('Designe objeto')
    if r:
        d = dict(r[0].d)
        d['fijo'] = True
        ctx.update(r[0], None, datos=d)
        ctx.msg('Objeto marcado como fijo.')


@command('GCSMOOTH', ['RGSUAVE'], status=INFO, es='RGSUAVE', note='Para unir con continuidad de curvatura use BLEND (curva de enlace).')
def GCSMOOTH(ctx):
    ctx.msg('Use BLEND (FUNDIRCURVAS) para crear una spline de enlace suave entre dos curvas.')


@command('AUTOCONSTRAIN', ['AUTORESTRINGIR'], status=PARTIAL, es='AUTORESTRINGIR',
         note='Endereza las líneas casi horizontales o casi verticales (tolerancia de 1°) y une extremos casi coincidentes.')
def AUTOCONSTRAIN(ctx):
    ents = yield from ctx.select(keys=('lin',), filt=lambda e: e.kind in ('LINE', 'PLINE'))
    tol_a = math.radians(1.0)
    n = 0
    for e in ents:
        for i, s in enumerate(E.entity_segs(e)):
            if s[0] != 'L' or e.d.get('fijo'):
                continue
            a = G.angle_of(s[1], s[2]) - ctx.ucs.angle
            for target in (0, math.pi / 2, math.pi, -math.pi / 2):
                if 1e-12 < abs(G.norm_ang(a - target + math.pi) - math.pi) < tol_a:
                    _orient(ctx, e, i, s, s[1], target + ctx.ucs.angle)
                    e = ctx.doc.get(e.key, e.uid)
                    n += 1
                    break
    ctx.msg('%d restricciones aplicadas.' % n)


@command('CONSTRAINTBAR', ['BARRARESTRICCION', 'CBAR', 'CONSTRAINTSETTINGS', 'CSETTINGS'], status=INFO, undo=False,
         es='BARRARESTRICCIÓN', note='Las restricciones geométricas no quedan guardadas: no hay barras que mostrar. '
                                       'Las de cota se ven y editan con PARAMETERS.')
def CONSTRAINTBAR(ctx):
    ctx.msg('En QPlans-CAD las restricciones geométricas se aplican una vez. Las restricciones de cota se listan en PARAMETERS.')


# ------------------------------------------------------------------ restricciones de cota
def params(doc):
    return dict(doc.meta.get('parametros') or {})


def _new_name(doc, prefix):
    p = params(doc)
    i = 1
    while '%s%d' % (prefix, i) in p:
        i += 1
    return '%s%d' % (prefix, i)


def evaluate_all(doc):
    """Evalúa los parámetros en orden (las expresiones pueden usar otros)."""
    from ..engine.inputparse import safe_eval
    p = params(doc)
    vals = {}
    for _ in range(len(p) + 1):
        changed = False
        for k, v in p.items():
            if k in vals:
                continue
            try:
                vals[k] = float(safe_eval(str(v.get('expr', v.get('valor'))), vals))
                changed = True
            except Exception:
                ignorado('commands.param.evaluate_all')
        if not changed:
            break
    return vals


def apply_param(ctx, name, value):
    p = params(ctx.doc).get(name)
    if not p or not p.get('uid'):
        return
    ent = ctx.doc.get('lin', p['uid'])
    if ent is None:
        return
    t = p['tipo']
    if t in ('rad', 'dia'):
        set_circle(ctx, ent, r=value / (2 if t == 'dia' else 1))
        return
    segs = E.entity_segs(ent)
    i = p.get('seg', 0)
    if i >= len(segs) or segs[i][0] != 'L':
        return
    s = segs[i]
    a, b = s[1], s[2]
    if t == 'ang':
        ref = ctx.doc.get('lin', p.get('ref', ''))
        if ref is None:
            return
        rsegs = E.entity_segs(ref)
        if p.get('refseg', 0) >= len(rsegs):
            return
        rs = rsegs[p.get('refseg', 0)]
        base = G.angle_of(rs[1], rs[2])
        if p.get('fin'):        # el giro es alrededor del extremo final del segmento
            q = G.polar(b, base + math.radians(value) * p.get('sg', 1), G.dist(a, b))
            set_line(ctx, ent, i, q, b)
        else:
            q = G.polar(a, base + math.radians(value) * p.get('sg', 1), G.dist(a, b))
            set_line(ctx, ent, i, a, q)
        return
    if value <= 0:
        return
    if t == 'hor':
        q = (a[0] + math.copysign(value, b[0] - a[0] or 1), b[1])
    elif t == 'ver':
        q = (b[0], a[1] + math.copysign(value, b[1] - a[1] or 1))
    else:
        q = G.polar(a, G.angle_of(a, b), value)
    set_line(ctx, ent, i, a, q)


def _eval_value(ctx, v):
    from ..engine.inputparse import safe_eval
    try:
        return float(safe_eval(v, evaluate_all(ctx.doc)))
    except Exception:
        raise CommandError('Expresión no válida.')


def _store(ctx, name, data):
    p = params(ctx.doc)
    p[name] = data
    ctx.doc.set_meta('parametros', p)


def _dc_line(ctx, tipo, prefix):
    r = yield from _line_pick(ctx, 'Designe un segmento')
    if not r:
        return
    ent, i, s, pk = r
    _check_free(ent)        # antes de preguntar y guardar: si no, la restricción quedaba guardada igual
    cur = {'hor': abs(s[2][0] - s[1][0]), 'ver': abs(s[2][1] - s[1][1])}.get(tipo, G.dist(s[1], s[2]))
    name = _new_name(ctx.doc, prefix)
    v = yield GetString('Cota = %s=%s. Indique valor o expresión (puede usar otros parámetros)' % (name, ctx.fmt(cur)),
                        default=ctx.fmt(cur))
    val = _eval_value(ctx, v)
    ensure(val > 0, 'El valor debe ser mayor que cero.')
    _store(ctx, name, {'expr': v, 'valor': val, 'uid': ent.uid, 'seg': i, 'tipo': tipo})
    apply_param(ctx, name, val)
    ctx.msg('Restricción %s = %s' % (name, ctx.fmt(val)))


@command('DCLINEAR', ['RCLINEAL', 'DCL'], status=PARTIAL, es='RCLINEAL')
def DCLINEAR(ctx):
    k = yield GetKeyword('Tipo', options=['Horizontal', 'Vertical', 'Alineada'], default='Alineada')
    yield from _dc_line(ctx, {'HORIZONTAL': 'hor', 'VERTICAL': 'ver'}.get(str(k), 'len'), 'd')


@command('DCHORIZONTAL', ['RCHORIZONTAL'], status=PARTIAL, es='RCHORIZONTAL')
def DCHORIZONTAL(ctx):
    yield from _dc_line(ctx, 'hor', 'd')


@command('DCVERTICAL', ['RCVERTICAL'], status=PARTIAL, es='RCVERTICAL')
def DCVERTICAL(ctx):
    yield from _dc_line(ctx, 'ver', 'd')


@command('DCALIGNED', ['RCALINEADA', 'DCA'], status=PARTIAL, es='RCALINEADA')
def DCALIGNED(ctx):
    yield from _dc_line(ctx, 'len', 'd')


def _dc_circle(ctx, tipo):
    r = yield from ctx.entity('Designe arco o círculo', keys=('lin',), filt=lambda e: e.kind in ('CIRCLE', 'ARC'))
    if not r:
        return
    _check_free(r[0])
    cur = r[0].d['r'] * (2 if tipo == 'dia' else 1)
    name = _new_name(ctx.doc, 'rad' if tipo == 'rad' else 'dia')
    v = yield GetString('Cota = %s=%s. Indique valor o expresión' % (name, ctx.fmt(cur)), default=ctx.fmt(cur))
    val = _eval_value(ctx, v)
    ensure(val > 0, 'El valor debe ser mayor que cero.')
    _store(ctx, name, {'expr': v, 'valor': val, 'uid': r[0].uid, 'tipo': tipo})
    apply_param(ctx, name, val)


@command('DCRADIUS', ['RCRADIO', 'DCR'], status=PARTIAL, es='RCRADIO')
def DCRADIUS(ctx):
    yield from _dc_circle(ctx, 'rad')


@command('DCDIAMETER', ['RCDIAMETRO', 'DCD'], status=PARTIAL, es='RCDIÁMETRO')
def DCDIAMETER(ctx):
    yield from _dc_circle(ctx, 'dia')


@command('DCANGULAR', ['RCANGULAR', 'DCAN'], status=PARTIAL, es='RCANGULAR',
         note='Gira la segunda línea alrededor de su extremo más cercano a la primera.')
def DCANGULAR(ctx):
    a = yield from _line_pick(ctx, 'Designe primera línea')
    b = yield from _line_pick(ctx, 'Designe segunda línea')
    if not (a and b):
        return
    ent, i, s, pk = b
    _check_free(ent)
    # se gira alrededor del extremo más cercano a la primera línea. Antes se invertía el segmento en el dibujo,
    # lo que en una polilínea movía sus vértices y deformaba los tramos vecinos
    fin = G.dist(s[2], a[2][1]) + G.dist(s[2], a[2][2]) < G.dist(s[1], a[2][1]) + G.dist(s[1], a[2][2])
    piv, other = (s[2], s[1]) if fin else (s[1], s[2])
    base = G.angle_of(a[2][1], a[2][2])
    cur = G.norm_ang(G.angle_of(piv, other) - base)
    sg = 1 if cur <= math.pi else -1
    cur_deg = math.degrees(cur if sg > 0 else G.TAU - cur)
    name = _new_name(ctx.doc, 'ang')
    v = yield GetString('Cota = %s=%s. Indique valor (grados) o expresión' % (name, G.fmt(cur_deg, 4)), default=G.fmt(cur_deg, 4))
    val = _eval_value(ctx, v)
    _store(ctx, name, {'expr': v, 'valor': val, 'uid': ent.uid, 'seg': i, 'tipo': 'ang', 'ref': a[0].uid,
                       'refseg': a[1], 'sg': sg, 'fin': fin})
    apply_param(ctx, name, val)


@command('DIMCONSTRAINT', ['RESTRICCIONCOTA', 'DCON'], status=PARTIAL, es='RESTRICCIÓNCOTA')
def DIMCONSTRAINT(ctx):
    k = yield GetKeyword('Indique tipo de restricción', options=['Lineal', 'Horizontal', 'Vertical', 'Alineada', 'ÁNgular',
                                                                  'Radial', 'Diámetro'], default='Alineada')
    k = str(k)
    if k in ('RADIAL', 'DIÁMETRO'):
        yield from _dc_circle(ctx, 'rad' if k == 'RADIAL' else 'dia')
    elif k == 'ÁNGULAR':
        yield from DCANGULAR(ctx)
    else:
        yield from _dc_line(ctx, {'HORIZONTAL': 'hor', 'VERTICAL': 'ver'}.get(k, 'len'), 'd')


@command('PARAMETERS', ['PARAMETROS', 'PARÁMETROS', 'PAR', '-PARAMETERS'], es='PARÁMETROS',
         note='Lista y edita parámetros (variables de usuario y restricciones de cota). Los nombres se pueden usar en '
              'cualquier valor numérico que se escriba, por ejemplo  @ancho,0  o  ancho*2.')
def PARAMETERS(ctx):
    while True:
        vals = evaluate_all(ctx.doc)
        p = params(ctx.doc)
        for k, v in sorted(p.items()):
            ctx.msg('  %-10s = %-14s %s' % (k, G.fmt(vals.get(k, float('nan')), 4), v.get('expr', '')))
        k = yield GetKeyword('Indique una opción', options=['Nuevo', 'Editar', 'Renombrar', 'Suprimir', '?'], allow_none=True)
        if k is None:
            return
        k = str(k)
        if k == '?':
            continue
        if k == 'NUEVO':
            name = yield GetString('Nombre del parámetro de usuario', default=_new_name(ctx.doc, 'usuario'))
            expr = yield GetString('Expresión', default='1', spaces=True)
            _store(ctx, name, {'expr': expr})
        elif k == 'EDITAR':
            name = yield GetString('Nombre del parámetro')
            ensure(name in p, 'No existe el parámetro.')
            expr = yield GetString('Nueva expresión', default=p[name].get('expr', ''), spaces=True)
            q = dict(p[name])
            q['expr'] = expr
            _store(ctx, name, q)
            vals = evaluate_all(ctx.doc)
            for n2 in params(ctx.doc):
                if n2 in vals:
                    try:
                        apply_param(ctx, n2, vals[n2])
                    except CommandError as ex:
                        # objeto fijado, radio no válido...: se avisa y se siguen aplicando los demás
                        ctx.msg('%s no se aplicó: %s' % (n2, ex))
        elif k == 'RENOMBRAR':
            old = yield GetString('Nombre actual')
            new = yield GetString('Nombre nuevo')
            if old in p and new:
                p[new] = p.pop(old)
                ctx.doc.set_meta('parametros', p)
        elif k == 'SUPRIMIR':
            name = yield GetString('Nombre del parámetro')
            p.pop(name, None)
            ctx.doc.set_meta('parametros', p)


@command('DELCONSTRAINT', ['SUPRESTRICCION', 'DELCON'], es='SUPRESTRICCIÓN')
def DELCONSTRAINT(ctx):
    ents = yield from ctx.select()
    uids = {e.uid for e in ents}
    p = params(ctx.doc)
    gone = [k for k, v in p.items() if v.get('uid') in uids or v.get('ref') in uids]
    for k in gone:
        p.pop(k)
    ctx.doc.set_meta('parametros', p)
    for e in ents:
        if e.d.get('fijo'):
            d = dict(e.d)
            d.pop('fijo')
            ctx.update(e, None, datos=d)
    ctx.msg('%d restricciones suprimidas.' % len(gone))


@command('CONVTOMESH', ['CONVERTIRAMALLA'], status=INFO, undo=False, es='CONVERTIRAMALLA', note='No hay mallas 3D en QPlans-CAD.')
def CONVTOMESH(ctx):
    ctx.msg('QPlans-CAD solo tiene sólidos por extrusión de contornos (EXTRUDE). Las mallas no están disponibles.')
