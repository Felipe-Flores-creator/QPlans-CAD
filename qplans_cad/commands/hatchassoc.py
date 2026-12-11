"""Sombreados asociativos (HPASSOC = 1, como en AutoCAD).

Cada sombreado o degradado asociativo guarda en datos['hassoc']:
    {'modo': 'obj', 'uids': [...]}            hecho con Seleccionar objetos: la unión de esos contornos cerrados
    {'modo': 'pto', 'pt': [x, y], 'uids': [...]}   hecho con un punto interno: se vuelve a detectar el contorno
                                                    alrededor de 'pt'; 'uids' son los objetos de su borde
Al cerrar cada operación del dibujo (Document.end), los sombreados cuyo contorno cambió se rehacen en la misma
operación (un solo deshacer). Mover o copiar el sombreado junto con su contorno funciona (el punto interno se
mueve con él). Se disocia si el contorno se borra o se abre, o si se mueve el sombreado solo.
"""
from qgis.core import QgsExpression, QgsGeometry, QgsPointXY

from . import command
from ._util import find_area, poly_from_closed
from ..core import entities as E
from ..core.log import ignorado

HATCH_KINDS = ('HATCH', 'GRADIENT')
SKIP_KINDS = HATCH_KINDS + ('WIPEOUT', 'DIMARROW', 'DIM', 'DIMTEXT', 'LEADER')
TOL = 1e-6


def enabled(doc):
    try:
        return bool(int(doc.var('HPASSOC', 1)))
    except (TypeError, ValueError):
        return True


def _rings_geom(g):
    out = []
    for part in E.geom_lines(g):
        if len(part) >= 2:
            out.append([QgsPointXY(*p) for p in part])
    return QgsGeometry.fromMultiPolylineXY(out) if out else None


def border_uids(doc, g, exclude=()):
    """Objetos (líneas, polilíneas, arcos...) que tocan el borde del área g."""
    bnd = _rings_geom(g)
    if bnd is None:
        return []
    r = g.boundingBox()
    r.grow(TOL * 10)
    out = []
    for e in doc.entities(rect=r, keys=('lin', 'pol'), visible_only=False):
        if e.kind in SKIP_KINDS or e.uid in exclude:
            continue
        try:
            if e.geom.distance(bnd) <= TOL:
                out.append(e.uid)
        except Exception:
            ignorado('commands.hatchassoc.border_uids')
            continue
    return out


def data_for_objects(ents):
    return {'modo': 'obj', 'uids': [e.uid for e in ents]}


def data_for_point(doc, pt, g):
    return {'modo': 'pto', 'pt': list(pt), 'uids': border_uids(doc, g)}


def _objects_geom(doc, uids):
    polys = []
    for uid in uids:
        e = None
        for key in ('lin', 'pol'):
            e = doc.get(key, uid)
            if e is not None:
                break
        if e is None:
            continue
        p = poly_from_closed(e)
        if p is not None and not p.isEmpty():
            polys.append(p)
    if not polys:
        return None
    return polys[0] if len(polys) == 1 else QgsGeometry.unaryUnion(polys)


def recompute(doc, hatch, assoc):
    """Geometría nueva del sombreado y su asociación actualizada, o (None, None) si hay que disociarlo."""
    if assoc.get('modo') == 'obj':
        g = _objects_geom(doc, assoc.get('uids') or [])
        if g is None or g.isEmpty():
            return None, None
        return g, dict(assoc)
    pt = tuple(assoc.get('pt') or ())
    if len(pt) != 2:
        return None, None
    g = find_area(doc, pt)
    if g is None or g.isEmpty() or not g.contains(QgsGeometry.fromPointXY(QgsPointXY(*pt))):
        return None, None
    a = dict(assoc)
    a['uids'] = border_uids(doc, g, exclude=(hatch.uid,))
    return g, a


def _rebind(doc, hatch, assoc):
    """Sombreado recién creado con datos copiados (COPIA, matriz, bloque): se engancha a los objetos que
    realmente lo rodean ahora, no a los del original."""
    a = dict(assoc)
    near = border_uids(doc, hatch.geom, exclude=(hatch.uid,))
    if a.get('modo') == 'obj':
        a['uids'] = [u for u in near if _objects_geom(doc, [u]) is not None]
    else:
        a['uids'] = near
    return a if a['uids'] else None


def _geom_changed(op):
    try:
        return not op[3][0].isGeosEqual(op[4][0])
    except Exception:
        return True


def on_commit(doc, ops):
    """Document.end: rehace los sombreados asociativos cuyo contorno cambió en esta operación."""
    changed, moved, added = set(), set(), set()
    for op in ops:
        if op[0] not in ('upd', 'del', 'add'):
            continue
        attrs = op[4][1] if op[0] == 'upd' else op[4]
        kind = attrs.get('entidad')
        if kind in HATCH_KINDS:
            if op[0] == 'upd' and _geom_changed(op):
                moved.add(op[2])
            elif op[0] == 'add' and '"hassoc"' in str(attrs.get('datos') or ''):
                added.add(op[2])
        elif kind not in SKIP_KINDS and op[0] != 'add':
            changed.add(op[2])
    if not (changed or moved or added):
        return 0
    expr = '"entidad" IN (\'HATCH\', \'GRADIENT\') AND "datos" LIKE %s' % QgsExpression.quotedValue('%"hassoc"%')
    n = 0
    for h in list(doc.entities(expr=expr, keys=('pol',), visible_only=False)):
        d = dict(h.d)
        assoc = d.get('hassoc') or {}
        uids = set(assoc.get('uids') or [])
        if h.uid in added:
            a = _rebind(doc, h, assoc)
            if a is None:
                d.pop('hassoc', None)
            else:
                d['hassoc'] = a
            doc.update(h, None, datos=d)
            continue
        hit = bool(uids & changed)
        if h.uid in moved and not hit:
            d.pop('hassoc', None)                   # se movió el sombreado solo: se disocia (como AutoCAD)
            doc.update(h, None, datos=d)
            continue
        if not hit:
            continue
        g, a = recompute(doc, h, assoc)
        if g is None:
            d.pop('hassoc', None)                   # el contorno se abrió o se borró: queda la forma actual
            doc.update(h, None, datos=d)
            continue
        d['hassoc'] = a
        if not g.isGeosEqual(h.geom):
            doc.update(h, g, datos=d)
            n += 1
        elif a != assoc:
            doc.update(h, None, datos=d)
    return n


# ------------------------------------------------------------------ comandos
@command('HPASSOC', ['SOMBREADOASOCIATIVO'], undo=False, es='SOMBREADOASOCIATIVO',
         note='1 = los sombreados nuevos siguen a su contorno al modificarlo (por defecto); 0 = independientes.')
def HPASSOC(ctx):
    from ..engine.requests import GetNumber
    v = yield GetNumber('Indique nuevo valor para HPASSOC (0 o 1)', default=int(ctx.var('HPASSOC', 1)))
    if v is None or int(v) not in (0, 1):
        return
    ctx.set_var('HPASSOC', int(v))
    ctx.msg('HPASSOC = %d: %s' % (int(v), 'los sombreados nuevos siguen a su contorno.' if int(v)
                                     else 'sombreados independientes.'))


@command('HATCHDISASSOCIATE', ['DISOCIARSOMBREADO'], es='DISOCIARSOMBREADO',
         note='Quita la asociación de los sombreados designados: dejan de seguir a su contorno.')
def HATCHDISASSOCIATE(ctx):
    ents = yield from ctx.select('Designe sombreados', keys=('pol',))
    n = 0
    for e in ents or []:
        if e.kind in HATCH_KINDS and e.d.get('hassoc'):
            d = dict(e.d)
            d.pop('hassoc')
            ctx.update(e, None, datos=d)
            n += 1
    ctx.msg('%d sombreado(s) disociado(s).' % n)
