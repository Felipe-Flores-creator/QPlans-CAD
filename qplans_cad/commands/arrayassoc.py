"""Matrices asociativas (ARRAYASSOCIATIVITY).

Una matriz (MATRIZRECT, MATRIZPOLAR, MATRIZTRAYECTORIA) guarda su definición en meta 'matrices':
    inst -> {'tipo': 'rect' | 'polar' | 'path', 'src': [uids de los objetos de origen], ...parámetros}

- Editar un objeto de origen (estirarlo, pinzamientos, propiedades, color, capa) rehace todas las copias.
- Editar la curva de una matriz de trayectoria reacomoda los elementos sobre ella.
- Mover, girar, escalar o reflejar la matriz entera transforma su definición (transform_arrays, desde
  apply_transform), así una edición posterior no la devuelve a su lugar. Copiarla entera crea otra matriz.
Todo ocurre dentro de la operación (un solo deshacer).
"""
import copy as _copy
import math

from ..core import entities as E
from ..core import geom as G
from ..core.log import ignorado


def arrays(doc):
    return dict(doc.meta.get('matrices') or {})


# ------------------------------------------------------------------ definición que sigue a las transformaciones
def transform_meta(meta, M, uid_map=None, path_moved=True):
    m = _copy.deepcopy(meta)
    if uid_map:
        m['src'] = [uid_map.get(u, u) for u in m.get('src') or []]
    t = m.get('tipo')
    if t == 'rect':
        m['rot'] = m.get('rot', 0.0) + M.rotation
        m['dx'] = m['dx'] * M.scale
        m['dy'] = m['dy'] * M.scale * (-1 if M.mirrored else 1)
    elif t == 'polar':
        m['c'] = list(M.apply(tuple(m['c'])))
        if M.mirrored:
            m['fill'] = -m['fill']
    elif t == 'path':
        m['spacing'] = m['spacing'] * M.scale
        if uid_map and m.get('path') in uid_map:
            m['path'] = uid_map[m['path']]
        elif not path_moved:
            m['path'] = None             # la matriz se fue de su curva: deja de seguirla
        if m.get('base'):
            m['base'] = list(M.apply(tuple(m['base'])))
            m['a0'] = m.get('a0', 0.0) + M.rotation
    return m


def transform_arrays(ctx, ents, M, out=None):
    """Desde apply_transform. Sin out: se transformó la matriz (o parte de ella). Con out: son copias."""
    mats = arrays(ctx.doc)
    if not mats:
        return
    insts = {e.a.get('inst') for e in ents if e.a.get('inst') in mats}
    if not insts:
        return
    uids = {e.uid for e in ents}
    changed = False
    if out is None:
        for inst in insts:
            members = {e.uid for e in ctx.doc.by_attr('inst', inst)}
            if not members <= uids:
                continue                  # solo una parte: es una edición del origen, la resuelve on_commit
            mats[inst] = transform_meta(mats[inst], M, path_moved=mats[inst].get('path') in uids)
            changed = True
    else:
        # emparejar original -> copia por capa, en orden (add_many agrupa por capa)
        by_key_o, by_key_n = {}, {}
        for e in ents:
            by_key_o.setdefault(e.key, []).append(e)
        for e in out:
            by_key_n.setdefault(e.key, []).append(e)
        uid_map = {}
        for key, lst in by_key_o.items():
            for o, n in zip(lst, by_key_n.get(key, [])):
                uid_map[o.uid] = n.uid
        new_inst = {}
        for o in ents:
            n = ctx.doc.get(o.key, uid_map.get(o.uid))
            if o.a.get('inst') in insts and n is not None:
                new_inst[o.a['inst']] = n.a.get('inst')
        for inst, ni in new_inst.items():
            members = {e.uid for e in ctx.doc.by_attr('inst', inst)}
            if ni and members <= uids:
                mats[ni] = transform_meta(mats[inst], M, uid_map, path_moved=mats[inst].get('path') in uids)
                changed = True
    if changed:
        ctx.doc.set_meta('matrices', mats)


# ------------------------------------------------------------------ regeneración
def _get(doc, uid):
    for key in ('lin', 'pol', 'pto'):
        e = doc.get(key, uid)
        if e is not None:
            return e
    return None


def regenerate(ctx, inst, meta):
    """Borra las copias y las vuelve a crear a partir del origen actual y la definición."""
    from .modify import _do_rect, _do_polar, _do_path
    doc = ctx.doc
    members = doc.by_attr('inst', inst)
    src_ids = set(meta.get('src') or [])
    src = [e for e in members if e.uid in src_ids]
    if not src:
        return False
    ctx.delete([e for e in members if e.uid not in src_ids])
    t = meta.get('tipo')
    if t == 'rect':
        _do_rect(ctx, src, meta['cols'], meta['rows'], meta['dx'], meta['dy'], inst, meta.get('rot', 0.0))
    elif t == 'polar':
        _do_polar(ctx, src, tuple(meta['c']), meta['n'], meta['fill'], meta['rot'], inst)
    elif t == 'path':
        path = _get(doc, meta.get('path')) if meta.get('path') else None
        if path is None:
            return False
        _do_path(ctx, src, path, meta['n'], meta['spacing'], meta['align'], inst, meta)
    return True


def _refit_source(ctx, meta, path):
    """La curva cambió: el origen va al nuevo inicio de la curva (y gira con su primera dirección)."""
    segs = E.entity_segs(path)
    if not segs or not meta.get('base'):
        return meta
    base = G.seg_start(segs[0])
    a0 = G.seg_dir_at(segs[0], 0)
    old, olda = tuple(meta['base']), meta.get('a0', a0)
    M = G.Affine.translate(base[0] - old[0], base[1] - old[1])
    if meta.get('align'):
        M = G.Affine.rotate(a0 - olda, base) * M
    if G.dist(base, old) > 1e-12 or abs(a0 - olda) > 1e-12:
        mirr = bool(int(ctx.var('MIRRTEXT', 0)))
        for uid in meta.get('src') or []:
            e = _get(ctx.doc, uid)
            if e is not None:
                g, ch = E.transform_entity(e, M, mirr)
                ctx.update(e, g, **ch)
    m = dict(meta)
    m['base'], m['a0'] = list(base), a0
    total = G.segs_length(segs)
    if m.get('metodo') == 'Dividir' and m['n'] > 1:
        m['spacing'] = total / (m['n'] - 1)
    return m


def on_commit(doc, ops):
    """Document.end: rehace las matrices cuyo origen o curva cambió en esta operación."""
    mats = arrays(doc)
    if not mats:
        return 0
    changed = set()
    upd_by_inst = {}
    for op in ops:
        if op[0] != 'upd':
            continue
        attrs = op[4][1]
        before = op[3][1]
        same_geom = False
        try:
            same_geom = op[3][0].isGeosEqual(op[4][0])
        except Exception:
            ignorado('commands.arrayassoc.on_commit')
        if same_geom and all(before.get(k) == v for k, v in attrs.items() if k not in ('inst', 'orden')):
            continue                       # solo se marcó como parte de la matriz: no es una edición
        changed.add(op[2])
        if attrs.get('inst'):
            upd_by_inst.setdefault(attrs['inst'], set()).add(op[2])
    if not changed:
        return 0
    from .dimassoc import _DocCtx
    ctx = _DocCtx(doc)
    n = 0
    for inst, meta in mats.items():
        src = set(meta.get('src') or [])
        others = upd_by_inst.get(inst, set()) - src
        if others:
            continue                       # se editó la matriz entera (o una copia): no se regenera
        src_hit = bool(src & changed)
        path_hit = meta.get('tipo') == 'path' and meta.get('path') in changed
        if not (src_hit or path_hit):
            continue
        if path_hit:
            path = _get(doc, meta['path'])
            if path is None:
                continue
            meta = _refit_source(ctx, meta, path)
        if regenerate(ctx, inst, meta):
            n += 1
    return n
