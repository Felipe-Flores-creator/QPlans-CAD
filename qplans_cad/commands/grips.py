"""Pinzamientos (grips): puntos azules de los objetos seleccionados.

Al pulsar un pinzamiento se vuelve rojo (caliente). El siguiente clic lo
estira; con Intro o Espacio se cambia el modo como en AutoCAD:
ESTIRAR -> DESPLAZAR -> GIRAR -> ESCALA -> SIMETRÍA.
"""
import json
import math

from qgis.core import QgsGeometry, QgsPointXY

from . import command
from ._util import apply_transform
from ..core import entities as E
from ..core import geom as G

MODES = ['ESTIRAR', 'DESPLAZAR', 'GIRAR', 'ESCALA', 'SIMETRÍA']


def grips_for(doc, ent):
    """Lista de (punto, tipo, índice). tipo: 'v' vértice, 'm' mover, 'q' cuadrante, 'mid' punto medio, 't' texto de cota."""
    k = ent.kind
    d = ent.d
    out = []
    from . import urban
    inst, rec = urban.record_of(doc, ent)
    if rec:
        return urban.grips(doc, inst, rec)
    if ent.a.get('inst') and (ent.a.get('bloque') or k in ('DIM', 'DIMTEXT', 'DIMARROW', 'TABLE', 'LEADER')):
        ins = (doc.meta.get('inserciones') or {}).get(ent.a['inst'])
        if ins:
            out = [(tuple(ins['p']), 'm', 0)]
            if str(ins.get('name', '')).startswith(('URB_', 'NET_', 'VIV_', 'EST_')):
                from . import urban
                out.append((urban.symbol_grip(doc, ins), 'us', 0))     # agrandar / achicar el símbolo
            return out
        if k == 'DIMTEXT':
            return [(E.point_of(ent.geom), 't', 0)] + text_grips(ent)
        if k == 'DIM' and d.get('tipo') in ('lin', 'ali'):
            from .dims import arrow_grips
            return [(tuple(d['p1']), 'dp', 'p1'), (tuple(d['p2']), 'dp', 'p2'), (tuple(d['pd']), 'dp', 'pd')] + arrow_grips(d)
        if k == 'DIM' and d.get('tipo') in ('ang', 'arclen'):
            v, pd = tuple(d['v']), tuple(d['pd'])       # en el medio del arco: lo acerca o aleja del vértice
            from .dims import arrow_grips
            return [(G.polar(v, d['a0'] + G.norm_ang(d['a1'] - d['a0']) / 2, G.dist(v, pd)), 'dp', 'pd')] + arrow_grips(d)
        if k == 'DIM' and d.get('tipo') in ('rad', 'dia', 'jog'):
            from .dims import arrow_grips
            return arrow_grips(d)
        if k == 'LEADER' and d.get('pts'):
            return [(tuple(p), 'lv', i) for i, p in enumerate(d['pts'])]
        return []
    if ent.key == 'pto' and k in E.TEXT_KINDS:
        return [(E.point_of(ent.geom), 'm', 0)] + text_grips(ent)
    if ent.key == 'pto':
        return [(E.point_of(ent.geom), 'm', 0)]
    if k == 'LINE':
        s = E.entity_segs(ent)[0]
        return [(s[1], 'v', 0), (G.mid(s[1], s[2]), 'm', 0), (s[2], 'v', 1)]
    if k == 'CIRCLE':
        c, r = tuple(d['c']), d['r']
        return [(c, 'm', 0)] + [(G.polar(c, i * math.pi / 2, r), 'q', i) for i in range(4)]
    if k == 'ARC':
        s = E.entity_segs(ent)[0]
        return [(G.seg_start(s), 'a', 0), (G.seg_mid(s), 'a', 1), (G.seg_end(s), 'a', 2), (tuple(d['c']), 'm', 0)]
    if k == 'ELLIPSE':
        c = tuple(d['c'])
        return [(c, 'm', 0), (G.polar(c, d.get('rot', 0.0), d['rx']), 'ex', 0), (G.polar(c, d.get('rot', 0.0) + math.pi / 2, d['ry']), 'ey', 0)]
    if k == 'SPLINE':
        key = 'ctrl' if d.get('ctrl') else 'fit'
        return [(tuple(p), 'sp', i) for i, p in enumerate(d.get(key, []))]
    if 'v' in d:
        v = d['v']
        out = [((x[0], x[1]), 'v', i) for i, x in enumerate(v)]
        n = len(v) if d.get('closed') else len(v) - 1
        segs = G.pline_segs([tuple(x) for x in v], d.get('closed', False))
        from .smooth import fillet_segments
        curves = set(fillet_segments(d))
        for i, s in enumerate(segs[:n]):
            # curva suavizada: su pinzamiento central cambia la curvatura (hacia la esquina la cierra)
            out.append((G.seg_mid(s), 'sr' if i in curves else 'mid', i))
        return out
    if ent.key == 'pol':
        c = ent.geom.centroid().asPoint()
        return [((c.x(), c.y()), 'm', 0)]
    pts = E.geom_lines(ent.geom)
    if pts:
        return [(pts[0][0], 'm', 0)]
    return []


# ---- textos: girar ('tr') y cambiar el tamaño ('th') con pinzamientos
def text_grips(ent):
    """Pinzamiento de giro (a la derecha del texto) y de tamaño (esquina más alejada del punto de inserción)."""
    box = E.text_box(ent)
    p0 = E.point_of(ent.geom)
    h = float(ent.a.get('altura') or 2.5)
    rot = math.radians(ent.a.get('rotacion') or 0.0)
    # sobre la línea base que pasa por el punto de inserción: el texto apunta exactamente hacia el cursor
    u = (math.cos(rot), math.sin(rot))
    along = max(G.dot(G.sub(q, p0), u) for q in box) + h
    out = [(G.add(p0, G.mul(u, max(along, h))), 'tr', 0)]
    far = max(box, key=lambda q: G.dist(p0, q))
    if G.dist(p0, far) > 1e-9:
        out.append((far, 'th', 0))
    return out


def text_grip_attrs(ent, kind, p, base):
    """Atributos nuevos del texto al llevar su pinzamiento de giro o de tamaño desde base hasta p."""
    p0 = E.point_of(ent.geom)
    if kind == 'tr':
        if G.dist(p0, p) < 1e-9:
            return {}
        da = math.degrees(G.angle_of(p0, p) - G.angle_of(p0, base))
        return {'rotacion': round(((ent.a.get('rotacion') or 0.0) + da) % 360.0, 6)}
    d0 = G.dist(p0, base)
    if d0 < 1e-9:
        return {}
    s = max(G.dist(p0, p) / d0, 0.01)
    return {'altura': max(float(ent.a.get('altura') or 2.5) * s, 1e-4)}


def text_grip_preview(ent, kind, p, base):
    tmp = E.Entity(ent.key, ent.fid, ent.geom, dict(ent.a))
    tmp.a.update(text_grip_attrs(ent, kind, p, base))
    box = E.text_box(tmp)
    return [box + [box[0]], [E.point_of(ent.geom), p]]


def dim_grip_preview(doc, ent, idx, p):
    """Líneas de la cota al llevar uno de sus pinzamientos hasta p."""
    from .dimassoc import _DocCtx
    from .dims import _dim_lines
    return _dim_lines(_DocCtx(doc), dict(ent.d, **{idx: list(p)}))


def _stretch(ctx, ent, kind, idx, p, base):
    d = json.loads(json.dumps(ent.d))
    k = ent.kind
    if kind == 'u':
        from . import urban
        urban.grip_edit(ctx, ent, idx, p, base)
        return
    if kind == 'us':
        from . import urban
        urban.symbol_scale(ctx, ent.a.get('inst'), p)
        return
    if kind in ('tr', 'th'):
        attrs = text_grip_attrs(ent, kind, p, base)
        if attrs:
            if k == 'DIMTEXT':
                from .dims import edit_number
                edit_number(ctx, ent, **attrs)      # queda guardado en la cota; líneas y flechas no cambian
            else:
                ctx.update(ent, None, **attrs)
            if 'altura' in attrs:
                ctx.msg('Altura del texto = %s' % ctx.fmt_len(attrs['altura']))
            else:
                ctx.msg('Rotación del texto = %s°' % G.fmt(attrs['rotacion'], 2))
        return
    if kind == 'ta':
        from .dims import arrow_size_at, edit_arrows
        size = arrow_size_at(d, idx, p)
        if edit_arrows(ctx, ent, size):
            ctx.msg('Tamaño de las flechas = %s' % ctx.fmt_len(size))
        return
    if kind == 'm':
        group = ctx.doc.related(ent)
        M = G.Affine.translate(p[0] - base[0], p[1] - base[1])
        apply_transform(ctx, group, M)      # también actualiza el registro de la inserción
        return
    if kind == 't':
        from .dims import rebuild
        rebuild(ctx, ent, tp=list(p))
        return
    if kind == 'dp':
        from .dims import rebuild
        rebuild(ctx, ent, **{idx: list(p)}, tp=None)
        return
    if kind == 'sr':
        from .smooth import grip_apply
        grip_apply(ctx, ent, idx, p)
        return
    if kind == 'lv':
        pts = [list(q) for q in d['pts']]
        pts[idx] = list(p)
        d['pts'] = pts
        ctx.update(ent, E.geom_from_points([tuple(q) for q in pts]), datos=d)
        return
    if k == 'LINE':
        s = E.entity_segs(ent)[0]
        a, b = (p, s[2]) if idx == 0 else (s[1], p)
        ctx.update(ent, E.geom_from_points([a, b]))
        return
    if kind == 'q':
        d['r'] = G.dist(tuple(d['c']), p)
    elif kind == 'a':
        s = E.entity_segs(ent)[0]
        pts = [G.seg_start(s), G.seg_mid(s), G.seg_end(s)]
        pts[idx] = p
        arc = G.arc_3p(*pts)
        if arc is None:
            return
        a0, sw = (arc[3], arc[4]) if arc[4] > 0 else (arc[3] + arc[4], -arc[4])
        d.update({'c': list(arc[1]), 'r': arc[2], 'a0': G.norm_ang(a0), 'sw': sw})
    elif kind == 'ex':
        d['rx'] = G.dist(tuple(d['c']), p)
        d['rot'] = G.angle_of(tuple(d['c']), p)
    elif kind == 'ey':
        d['ry'] = G.dist(tuple(d['c']), p)
    elif kind == 'sp':
        key = 'ctrl' if d.get('ctrl') else 'fit'
        d[key][idx] = list(p)
    elif kind == 'v':
        d['v'][idx][0], d['v'][idx][1] = p
    elif kind == 'mid':
        dx, dy = p[0] - base[0], p[1] - base[1]
        n = len(d['v'])
        for j in (idx, (idx + 1) % n):
            d['v'][j][0] += dx
            d['v'][j][1] += dy
    else:
        return
    ctx.update(ent, E.curve_geom(k, d), datos=d)


@command('GRIPEDIT', [], undo=True, repeatable=False, es='PINZAMIENTO', note='Interno: edición con pinzamientos.')
def GRIPEDIT(ctx):
    req = ctx.engine.grip_request
    ctx.engine.grip_request = None
    if not req:
        return
    ents, grip, mode, p = req['ents'], req['grip'], req['mode'], req['p']
    base = grip['pt']
    if mode == 'ESTIRAR':
        cur = ctx.doc.get(grip['ent'].key, grip['ent'].uid)
        if cur:
            _stretch(ctx, cur, grip['kind'], grip['idx'], p, base)
        return
    ents = [ctx.doc.get(e.key, e.uid) for e in ents]
    ents = [e for e in ents if e]
    if mode == 'DESPLAZAR':
        M = G.Affine.translate(p[0] - base[0], p[1] - base[1])
    elif mode == 'GIRAR':
        M = G.Affine.rotate(G.angle_of(base, p), base)
    elif mode == 'ESCALA':
        M = G.Affine.scale_about(max(G.dist(base, p), 1e-9), base)
    else:
        M = G.Affine.mirror(base, p)
    apply_transform(ctx, ents, M, copy=req.get('copy', False))
