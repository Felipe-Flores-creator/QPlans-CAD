"""Cotas asociativas (DIMASSOC = 2, como en AutoCAD).

Al crear una cota, cada punto de definición que cae exactamente sobre un objeto (extremo o vértice, punto
medio, centro, punto) queda enganchado a ese objeto: data['assoc'] = {'p1': ref, 'p2': ref} en las cotas
lineales y alineadas, {'obj': ref} en las de radio, diámetro y longitud de arco, {'p': ref} en las de
coordenadas.   ref = {'uid', 'key', 't': 'v' | 'm' | 'c' | 'p', 'i': índice}

Cuando una operación del dibujo termina (comando, pinzamiento, paleta Propiedades...), Document.end llama a
on_commit con lo que cambió: las cotas cuyos objetos se movieron, estiraron, giraron o cambiaron de radio se
regeneran en la misma operación (un solo deshacer). La línea de cota conserva su separación.

Una cota se disocia sola si su objeto se borra, o si se mueve la cota sin el objeto (igual que AutoCAD).
La cota angular entre dos líneas no se asocia.
"""
import json
import math
from types import SimpleNamespace

from qgis.core import QgsExpression, QgsRectangle

from . import command
from ..core import entities as E
from ..core import geom as G
from ..engine.requests import GetPoint

DIM_KINDS = ('DIM', 'DIMTEXT', 'DIMARROW')
TOL = 1e-6
POINT_KEYS = {'lin': ('p1', 'p2'), 'ali': ('p1', 'p2'), 'ord': ('p',)}
OBJ_TYPES = ('rad', 'dia', 'jog', 'arclen')


def enabled(doc):
    try:
        return int(doc.var('DIMASSOC', 2)) == 2
    except (TypeError, ValueError):
        return True


# ------------------------------------------------------------------ referencias
def _verts(segs):
    return [G.seg_start(segs[0])] + [G.seg_end(s) for s in segs] if segs else []


def ref_point(ent, ref):
    """Punto actual del objeto al que apunta la referencia, o None si ya no existe."""
    if ent is None:
        return None
    t = ref.get('t')
    try:
        if t == 'p':
            return E.point_of(ent.geom)
        if t == 'c':
            c = ent.d.get('c')
            return tuple(c) if c else None
        segs = E.entity_segs(ent)
        i = int(ref.get('i', 0))
        if t == 'v':
            vs = _verts(segs)
            return tuple(vs[i]) if 0 <= i < len(vs) else None
        if t == 'm':
            return tuple(G.seg_mid(segs[i])) if 0 <= i < len(segs) else None
    except Exception:
        return None
    return None


def _near(doc, p, r, keys):
    rect = QgsRectangle(p[0] - r, p[1] - r, p[0] + r, p[1] + r)
    return [e for e in doc.entities(rect=rect, keys=keys) if e.kind not in DIM_KINDS]


def find_ref(doc, p):
    """Referencia al objeto que tiene exactamente el punto p (extremo, centro, punto medio o punto)."""
    p = tuple(p)
    cands = _near(doc, p, TOL * 10, ('lin', 'pto', 'pol'))
    order = {'lin': 0, 'pto': 1, 'pol': 2}
    cands.sort(key=lambda e: order.get(e.key, 3))
    for e in cands:
        base = {'uid': e.uid, 'key': e.key}
        if e.key == 'pto':
            if e.kind == 'POINT' and G.dist(E.point_of(e.geom), p) <= TOL:
                return dict(base, t='p')
            continue
        segs = E.entity_segs(e)
        for i, v in enumerate(_verts(segs)):
            if G.dist(v, p) <= TOL:
                return dict(base, t='v', i=i)
        if e.kind in ('CIRCLE', 'ARC', 'ELLIPSE') and e.d.get('c') and G.dist(tuple(e.d['c']), p) <= TOL:
            return dict(base, t='c')
        for i, s in enumerate(segs):
            if G.dist(G.seg_mid(s), p) <= TOL:
                return dict(base, t='m', i=i)
    return None


def _find_curve(doc, c, r, kinds=('CIRCLE', 'ARC')):
    for e in _near(doc, (c[0] + r, c[1]), TOL * 10 + r * 1e-9, ('lin',)) + _near(doc, c, r + TOL, ('lin',)):
        if e.kind in kinds and e.d.get('c') and G.dist(tuple(e.d['c']), c) <= TOL and abs(e.d.get('r', -1) - r) <= TOL:
            return {'uid': e.uid, 'key': e.key, 't': 'c'}
    return None


def associate(doc, data):
    """Engancha los puntos de definición de una cota nueva a los objetos que pasan por ellos."""
    t = data.get('tipo')
    assoc = {}
    if t in POINT_KEYS:
        for k in POINT_KEYS[t]:
            if data.get(k):
                ref = find_ref(doc, data[k])
                if ref:
                    assoc[k] = ref
    elif t in ('rad', 'dia', 'jog') and data.get('c'):
        ref = _find_curve(doc, data['c'], data['r'])
        if ref:
            assoc['obj'] = ref
    elif t == 'arclen' and data.get('v'):
        ref = _find_curve(doc, data['v'], data['r'], ('ARC',))
        if ref:
            assoc['obj'] = ref
    data['assoc'] = assoc
    return assoc


# ------------------------------------------------------------------ regeneración
def _frame(data, p1, p2, fallback):
    if data['tipo'] == 'lin':
        a = data.get('ang', 0.0)
    else:
        a = G.angle_of(p1, p2) if not G.same(p1, p2) else fallback
    u = (math.cos(a), math.sin(a))
    return a, u, G.perp(u)


def _move_with(q, m0, u0, n0, m1, u1, n1):
    rel = G.sub(tuple(q), m0)
    a, b = G.dot(rel, u0), G.dot(rel, n0)
    return list(G.add(G.add(m1, G.mul(u1, a)), G.mul(n1, b)))


def regenerate(data, new):
    """Datos de la cota con los puntos nuevos de sus objetos. new: {'p1': punto, ...} o {'obj': entidad}."""
    d = dict(data)
    t = d['tipo']
    if t in ('lin', 'ali'):
        o1, o2 = tuple(d['p1']), tuple(d['p2'])
        n1, n2 = tuple(new.get('p1', o1)), tuple(new.get('p2', o2))
        a0, u0, nn0 = _frame(d, o1, o2, 0.0)
        _a1, u1, nn1 = _frame(d, n1, n2, a0)
        m0, m1 = G.mid(o1, o2), G.mid(n1, n2)
        d['pd'] = _move_with(d['pd'], m0, u0, nn0, m1, u1, nn1)
        if d.get('tp'):
            d['tp'] = _move_with(d['tp'], m0, u0, nn0, m1, u1, nn1)
        d['p1'], d['p2'] = list(n1), list(n2)
    elif t == 'ord':
        o, n = tuple(d['p']), tuple(new['p'])
        delta = G.sub(n, o)
        d['p'] = list(n)
        d['q'] = list(G.add(tuple(d['q']), delta))
    elif t in ('rad', 'dia', 'jog'):
        e = new['obj']
        c0, r0 = tuple(d['c']), d['r'] or 1e-9
        c1, r1 = tuple(e.d['c']), e.d['r']
        pa = tuple(d['pa'])
        d['pa'] = list(G.polar(c1, G.angle_of(c0, pa), G.dist(c0, pa) * r1 / r0))
        if d.get('tp'):
            d['tp'] = list(G.add(tuple(d['tp']), G.sub(c1, c0)))
        d['c'], d['r'] = list(c1), r1
    elif t == 'arclen':
        e = new['obj']
        v0, r0, a00 = tuple(d['v']), d['r'], d['a0']
        v1, r1 = tuple(e.d['c']), e.d['r']
        pd = tuple(d['pd'])
        d['pd'] = list(G.polar(v1, G.angle_of(v0, pd) + (e.d['a0'] - a00), G.dist(v0, pd) - r0 + r1))
        d.pop('tp', None)
        d['v'], d['r'], d['a0'], d['a1'] = list(v1), r1, e.d['a0'], e.d['a0'] + e.d['sw']
    return d


class _DocCtx:
    """Lo mínimo de un CommandContext para regenerar cotas fuera de un comando."""

    def __init__(self, doc):
        self.doc = doc
        self.engine = SimpleNamespace(last_dim=None, last_dim_ref=None, last_entity=None)

    def var(self, name, default=None):
        return self.doc.var(name, default)

    def add_many(self, items):
        return self.doc.add_many(items)

    def delete(self, ents):
        self.doc.delete(list(ents))

    def update(self, ent, geom=None, **ch):
        return self.doc.update(ent, geom, **ch)


def _rebuild(doc, head, data):
    from .dims import build_dim
    ctx = _DocCtx(doc)
    inst = head.a['inst']
    capa = head.a['capa']
    parts = doc.by_attr('inst', inst)
    doc.delete(parts)
    build_dim(ctx, data, inst)
    for e in doc.by_attr('inst', inst):
        if e.a.get('capa') != capa:
            doc.update(e, None, capa=capa)


def _same_pt(a, b):
    return a is not None and b is not None and G.dist(tuple(a), tuple(b)) <= TOL * 100


def on_commit(doc, ops):
    """Document.end: regenera las cotas cuyos objetos cambiaron en esta operación."""
    changed, touched = set(), set()
    for op in ops:
        if op[0] not in ('upd', 'del', 'add'):
            continue
        attrs = op[4][1] if op[0] == 'upd' else op[4]
        kind = attrs.get('entidad')
        if kind in DIM_KINDS:
            if attrs.get('inst'):
                touched.add(attrs['inst'])
        elif op[0] != 'add':
            changed.add(op[2])
    if not changed and not touched:
        return 0
    expr = '"entidad" = \'DIM\' AND "datos" LIKE %s' % QgsExpression.quotedValue('%"assoc": {"%')
    n = 0
    for head in list(doc.entities(expr=expr, keys=('lin',), visible_only=False)):
        data = dict(head.d)
        assoc = dict(data.get('assoc') or {})
        inst = head.a.get('inst')
        if not assoc or not (inst in touched or any(r.get('uid') in changed for r in assoc.values())):
            continue
        new, keep = {}, {}
        for k, ref in assoc.items():
            ent = doc.get(ref.get('key'), ref.get('uid'))
            if ent is None:
                continue                                    # objeto borrado: ese punto queda libre
            if k == 'obj':
                if ref['uid'] in changed and ent.kind in ('CIRCLE', 'ARC') and ent.d.get('c'):
                    new['obj'] = ent
                if inst in touched and ref['uid'] not in changed:
                    c_old = data.get('c') or data.get('v')
                    if not _same_pt(c_old, ent.d.get('c')):
                        continue                            # se movió la cota sola: se disocia
                keep[k] = ref
                continue
            p = ref_point(ent, ref)
            if p is None:
                continue
            if inst in touched and ref['uid'] not in changed:
                if not _same_pt(p, data.get(k)):
                    continue
                keep[k] = ref
                continue
            keep[k] = ref
            if not _same_pt(p, data.get(k)):
                new[k] = p
        data['assoc'] = keep
        if new:
            _rebuild(doc, head, regenerate(data, new))
            n += 1
        elif keep != assoc:
            doc.update(head, None, datos=json.dumps(data))
    return n


# ------------------------------------------------------------------ comandos
@command('DIMASSOC', ['ASOCCOTA'], undo=False, es='ASOCCOTA',
         note='2 = las cotas nuevas se asocian a los objetos y se actualizan al modificarlos (por defecto); '
              '0 o 1 = cotas independientes.')
def DIMASSOC(ctx):
    from ..engine.requests import GetNumber
    cur = int(ctx.var('DIMASSOC', 2))
    v = yield GetNumber('Indique nuevo valor para DIMASSOC (0, 1 o 2)', default=cur)
    if v is None:
        return
    v = int(v)
    if v not in (0, 1, 2):
        ctx.msg('DIMASSOC admite 0, 1 o 2.')
        return
    ctx.set_var('DIMASSOC', v)
    ctx.msg('DIMASSOC = %d: %s' % (v, 'las cotas nuevas siguen a sus objetos.' if v == 2 else 'cotas independientes.'))


def _is_dim(e):
    return bool(e.a.get('inst')) and e.kind in DIM_KINDS


@command('DIMDISASSOCIATE', ['DDA', 'DISOCIARCOTA'], es='DISOCIARCOTA',
         note='Quita la asociación de las cotas designadas: dejan de seguir a sus objetos.')
def DIMDISASSOCIATE(ctx):
    from .dims import dim_data
    ents = yield from ctx.select('Designe cotas que desea disociar')
    n = 0
    for inst in {e.a['inst'] for e in ents or [] if _is_dim(e)}:
        head = next((e for e in ctx.doc.by_attr('inst', inst) if e.kind == 'DIM'), None)
        if head is None:
            continue
        _h, data = dim_data(ctx, head)
        if data and data.get('assoc'):
            data['assoc'] = {}
            ctx.update(head, None, datos=json.dumps(data))
            n += 1
    ctx.msg('%d cota(s) disociada(s).' % n)


@command('DIMREASSOCIATE', ['DRE', 'REASOCIARCOTA'], es='REASOCIARCOTA',
         note='Vuelve a asociar una cota: indique de nuevo sus puntos sobre los objetos (use las referencias). '
              'Intro conserva el punto actual.')
def DIMREASSOCIATE(ctx):
    from .dims import dim_data, rebuild
    r = yield from ctx.entity('Designe cota', filt=_is_dim)
    if not r:
        return
    head, data = dim_data(ctx, r[0])
    if not data:
        return
    t = data.get('tipo')
    if t in OBJ_TYPES:
        data.pop('assoc', None)
        a = associate(ctx.doc, data)
        rebuild(ctx, head, assoc=a)
        ctx.msg('Cota %s.' % ('asociada al arco o círculo' if a else 'sin objeto que coincida'))
        return
    if t not in POINT_KEYS:
        ctx.msg('Esta cota no se puede asociar (solo lineales, alineadas, de coordenadas, radio, diámetro y arco).')
        return
    ch = {}
    labels = {'p1': 'Precise origen de la primera línea de referencia', 'p2': 'Precise origen de la segunda línea de referencia',
              'p': 'Precise punto de la cota de coordenadas'}
    for k in POINT_KEYS[t]:
        p = yield GetPoint(labels[k] + ' <actual>', allow_none=True, base=tuple(data[k]))
        ch[k] = list(p) if isinstance(p, tuple) else data[k]
    data.update(ch)
    data.pop('assoc', None)
    a = associate(ctx.doc, data)
    ch['assoc'] = a
    if t == 'ord':
        ch['q'] = list(G.add(tuple(data['q']), G.sub(tuple(ch['p']), tuple(head.d['p']))))
    else:
        ch['tp'] = None
    rebuild(ctx, head, **ch)
    ctx.msg('%d de %d punto(s) asociado(s).' % (len(a), len(POINT_KEYS[t])))
