"""Bloques, atributos y editor de bloques.

Definición (en ajustes 'bloques'):
    nombre -> {'base': [x, y], 'desc': '', 'ents': [{'key', 'kind', 'wkt', 'a'}...]}
Las entidades se guardan relativas al punto base. Cada inserción crea copias
de las entidades con bloque=nombre e inst=id, y se registra en 'inserciones'
para poder regenerarla al redefinir el bloque (BEDIT, ATTSYNC, BLOCKREPLACE).
"""
import csv
import json
import math
import os

from qgis.core import QgsGeometry, QgsPointXY

from . import command, alias, FULL, PARTIAL, INFO
from ._util import is_kw, new_id, ensure, outline_pts
from ..core import entities as E
from ..core import geom as G
from ..engine.engine import CommandError
from ..engine.requests import GetPoint, GetDist, GetAngle, GetNumber, GetKeyword, GetString, Kw

EDIT_TAG = 'BEDIT:'


def blocks(doc):
    return dict(doc.meta.get('bloques') or {})


def define_block(ctx, name, base, ents, desc=''):
    M = G.Affine.translate(-base[0], -base[1])
    items = []
    for e in ents:
        g, ch = E.transform_entity(e, M)
        a = {k: v for k, v in e.a.items() if k not in ('uid', 'orden', 'inst', 'bloque', 'grupo')}
        a.update(ch)
        items.append({'key': e.key, 'kind': e.kind, 'wkt': g.asWkt(), 'a': a})
    b = blocks(ctx.doc)
    b[name] = {'base': [0.0, 0.0], 'desc': desc, 'ents': items}
    ctx.doc.set_meta('bloques', b)


def insert_matrix(p, sx, sy, rot):
    return G.Affine.translate(p[0], p[1]) * G.Affine.rotate(rot) * G.Affine.scale_xy(sx, sy)


class _Tmp:
    """Entidad temporal (de una definición) para poder transformarla."""

    def __init__(self, item):
        self.key = item['key']
        self.geom = QgsGeometry.fromWkt(item['wkt'])
        self.a = dict(item['a'])
        self.a['entidad'] = item['kind']
        self._d = None

    kind = property(lambda s: s.a['entidad'])
    uid = property(lambda s: s.a.get('uid'))

    @property
    def d(self):
        if self._d is None:
            try:
                self._d = json.loads(self.a.get('datos') or '{}')
            except ValueError:
                self._d = {}
        return self._d


_LINES_CACHE = {}


def block_lines(bdef):
    """Contornos de la definición de un bloque (en sus coordenadas), leídos una sola vez: las vistas previas
    se llaman en cada movimiento del ratón y antes interpretaban el WKT de cada pieza cada vez."""
    ents = bdef.get('ents') or []
    hit = _LINES_CACHE.get(id(ents))
    if hit is not None and hit[0] is ents:
        return hit[1]
    lines = []
    for it in ents[:300]:
        t = _Tmp(it)
        lines.extend(E.geom_lines(t.geom) if t.key != 'pto' else [[E.point_of(t.geom)] * 2])
    if len(_LINES_CACHE) > 64:
        _LINES_CACHE.clear()
    _LINES_CACHE[id(ents)] = (ents, lines)      # se guarda la lista para que su id no se reutilice
    return lines


def block_preview(ctx, name, p, sx=1.0, sy=1.0, rot=0.0):
    bdef = (ctx.doc.meta.get('bloques') or {}).get(name)
    if not bdef:
        return []
    M = insert_matrix(p, sx, sy, rot)
    return [[M.apply(q) for q in part] for part in block_lines(bdef)]


def insert_block(ctx, name, p, sx=1.0, sy=1.0, rot=0.0, attrs=None, ask_attrs=False, inst=None, layer=None):
    bdef = blocks(ctx.doc).get(name)
    if not bdef:
        raise CommandError('El bloque "%s" no existe.' % name)
    M = insert_matrix(p, sx, sy, rot)
    inst = inst or new_id()
    layer = layer or ctx.doc.current_layer
    color = ctx.var('CECOLOR', 'PorCapa')
    items = []
    attrs = attrs or {}
    for it in bdef['ents']:
        t = _Tmp(it)
        g, ch = E.transform_entity(t, M)
        a = dict(t.a)
        a.update(ch)
        a.pop('uid', None)
        a.pop('orden', None)
        if a.get('capa') == '0':
            a['capa'] = layer
        if a.get('color') == 'PorBloque':
            a['color'] = color
        a['bloque'] = name
        a['inst'] = inst
        a['_key'] = t.key
        kind = t.kind
        if kind == 'ATTDEF':
            tag = t.d.get('tag') or a.get('texto')
            kind = 'ATTRIB'
            a['texto'] = attrs.get(tag, t.d.get('default', ''))
            d = dict(t.d)
            d['tag'] = tag
            a['datos'] = json.dumps(d)
        items.append((kind, g, a))
    ents = ctx.add_many(items)
    ins = dict(ctx.doc.meta.get('inserciones') or {})
    ins[inst] = {'name': name, 'p': list(p), 'sx': sx, 'sy': sy, 'rot': rot, 'capa': layer}
    ctx.doc.set_meta('inserciones', ins)
    return inst, ents


def instance_attrs(ctx, inst):
    return {e.d.get('tag', ''): e.a['texto'] for e in ctx.doc.by_attr('inst', inst) if e.kind == 'ATTRIB'}


def reinsert(ctx, inst, new_name=None):
    ins = (ctx.doc.meta.get('inserciones') or {}).get(inst)
    if not ins:
        return False
    vals = instance_attrs(ctx, inst)
    ctx.delete([e for e in ctx.doc.by_attr('inst', inst)])
    insert_block(ctx, new_name or ins['name'], tuple(ins['p']), ins['sx'], ins['sy'], ins['rot'], vals, inst=inst,
                 layer=ins.get('capa'))
    return True


def instances_of(ctx, name):
    return [k for k, v in (ctx.doc.meta.get('inserciones') or {}).items() if v.get('name') == name]


# ------------------------------------------------------------------ BLOCK / WBLOCK
@command('BLOCK', ['B', 'BLOQUE', '-BLOCK'], es='BLOQUE', note='Nombre, punto base, objetos y Retener / Convertir en bloque / Suprimir.')
def BLOCK(ctx):
    name = yield GetString('Indique nombre de bloque o [?]')
    if not name:
        return
    if name == '?':
        ctx.msg('Bloques definidos: ' + (', '.join(sorted(blocks(ctx.doc))) or '(ninguno)'))
        return
    if name in blocks(ctx.doc):
        k = yield GetKeyword('El bloque "%s" ya existe. ¿Redefinirlo?' % name, options=['Sí', 'No'], default='No')
        if not str(k).upper().startswith('S'):
            return
    base = yield GetPoint('Precise punto base de inserción')
    ents = yield from ctx.select('Designe objetos')
    if not ents:
        return
    k = yield GetKeyword('Objetos de origen', options=['Retener', 'Convertir en bloque', 'Suprimir'], default='Convertir en bloque')
    define_block(ctx, name, base, ents)
    if str(k).startswith('C') or str(k).startswith('S'):
        ctx.delete(ents)
    if str(k).startswith('C'):
        insert_block(ctx, name, base, attrs={}, layer=ents[0].a['capa'])
    for inst in instances_of(ctx, name):
        reinsert(ctx, inst)
    ctx.msg('Bloque "%s" definido con %d objetos.' % (name, len(ents)))


@command('WBLOCK', ['W', 'BLOQUEDISC'], es='BLOQUEDISC', note='Guarda un bloque, una selección o todo el dibujo como un dibujo nuevo (.gpkg).')
def WBLOCK(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    k = yield GetKeyword('Origen', options=['Bloque', 'Dibujo completo', 'Objetos'], default='Objetos')
    k = str(k)
    if k == 'BLOQUE':
        name = yield GetString('Nombre de bloque')
        bdef = blocks(ctx.doc).get(name)
        ensure(bdef, 'No existe el bloque.')
        ents = [_Tmp(it) for it in bdef['ents']]
        base = (0.0, 0.0)
    elif k == 'DIBUJO COMPLETO':
        ents = list(ctx.doc.entities(visible_only=False))
        base = (0.0, 0.0)
    else:
        base = yield GetPoint('Precise punto base')
        ents = yield from ctx.select()
    if not ents:
        return
    path, _ = QFileDialog.getSaveFileName(ctx.dialog_parent(), 'Escribir bloque', ctx.engine.plugin.default_folder(),
                                          'Dibujo QPlaner-CAD (*.gpkg)')
    if not path:
        return
    if not path.lower().endswith('.gpkg'):
        path += '.gpkg'
    from ..core.document import CadDocument
    nd = CadDocument.create(path, ctx.doc.crs)
    nd.set_meta('capas', ctx.doc.cad_layers(), undo=False)
    M = G.Affine.translate(-base[0], -base[1])
    items = []
    for e in ents:
        g, ch = E.transform_entity(e, M)
        a = {kk: v for kk, v in e.a.items() if kk not in ('uid', 'orden', 'inst', 'bloque')}
        a.update(ch)
        a['_key'] = e.key
        items.append((e.kind, g, a))
    with nd.transaction('WBLOCK'):
        nd.add_many(items)
    ctx.msg('Se han escrito %d objetos en %s' % (len(items), path))


def load_file_as_block(ctx, path):
    from ..core.document import CadDocument
    ensure(os.path.normcase(os.path.abspath(path)) != os.path.normcase(os.path.abspath(ctx.doc.path)),
           'No se puede insertar un dibujo dentro de sí mismo.')
    name = os.path.splitext(os.path.basename(path))[0]
    with CadDocument.reading(path) as other:
        ents = list(other.entities(visible_only=False))
        other_blocks = other.meta.get('bloques') or {}
        other_layers = list(other.cad_layers())
    # traer también sus bloques
    b = blocks(ctx.doc)
    for k, v in other_blocks.items():
        b.setdefault(k, v)
    ctx.doc.set_meta('bloques', b)
    for l in other_layers:
        ctx.doc.ensure_layer(l['nombre'], l.get('color', '#ffffff'))
    define_block(ctx, name, (0.0, 0.0), ents)
    return name


# ------------------------------------------------------------------ INSERT
def ask_attributes(ctx, name):
    bdef = blocks(ctx.doc).get(name) or {}
    vals = {}
    for it in bdef.get('ents', []):
        if it['kind'] == 'ATTDEF':
            d = json.loads(it['a'].get('datos') or '{}')
            if d.get('const'):
                continue
            tag = d.get('tag') or it['a'].get('texto')
            if int(ctx.var('ATTREQ', 1)):
                v = yield GetString(d.get('prompt') or tag, default=d.get('default', ''), spaces=True)
            else:
                v = d.get('default', '')
            vals[tag] = v
    return vals


@command('INSERT', ['I', 'INSERTAR', 'DDINSERT', '-INSERT', 'CLASSICINSERT'], es='INSERTAR',
         note='Paleta de bloques del dibujo o de otro archivo, escala, rotación, atributos y Descomponer.')
def INSERT(ctx):
    from ..ui.dialogs import InsertDialog
    name = ctx.args.strip() if ctx.args else None
    opts = {'sx': 1.0, 'sy': 1.0, 'rot': 0.0, 'explode': False, 'ask_scale': False, 'ask_rot': False}
    if not name:
        dlg = InsertDialog(ctx.dialog_parent(), ctx)
        if not dlg.run():
            return
        name = dlg.block
        opts.update(dlg.options)
        if dlg.file:
            name = load_file_as_block(ctx, dlg.file)
    ensure(name in blocks(ctx.doc), 'El bloque "%s" no existe.' % name)
    sx, sy, rot = opts['sx'], opts['sy'], math.radians(opts['rot'])
    while True:
        p = yield GetPoint('Precise punto de inserción', options=['Punto base', 'Escala', 'X', 'Y', 'Girar'],
                           preview=lambda q: block_preview(ctx, name, q, sx, sy, rot))
        if is_kw(p, 'ESCALA'):
            sx = sy = (yield GetNumber('Precise factor de escala para los ejes XYZ', default=sx)) or sx
            continue
        if is_kw(p, 'X'):
            sx = (yield GetNumber('Precise factor de escala X', default=sx)) or sx
            continue
        if is_kw(p, 'Y'):
            sy = (yield GetNumber('Precise factor de escala Y', default=sy)) or sy
            continue
        if is_kw(p, 'GIRAR'):
            rot = (yield GetAngle('Precise ángulo de rotación', default=0.0)) or 0.0
            continue
        if is_kw(p, 'PUNTO BASE'):
            ctx.msg('El punto base del bloque se fija al definirlo (BLOCK o BEDIT).')
            continue
        break
    if p is None:
        return
    if opts.get('ask_scale'):
        k = yield GetNumber('Indique factor de escala X', default=1.0)
        sx = sy = k
    if opts.get('ask_rot'):
        rot = (yield GetAngle('Precise ángulo de rotación', base=p, default=0.0)) or 0.0
    vals = yield from ask_attributes(ctx, name)
    inst, ents = insert_block(ctx, name, p, sx, sy, rot, vals)
    if opts.get('explode'):
        for e in ents:
            ctx.update(e, None, inst='', bloque='')


@command('BLOCKSPALETTE', ['PALETABLOQUES'], undo=False, es='PALETABLOQUES')
def BLOCKSPALETTE(ctx):
    ctx.engine.plugin.show_blocks_palette()


@command('BLOCKREPLACE', ['REEMPLAZARBLOQUE'], es='REEMPLAZARBLOQUE')
def BLOCKREPLACE(ctx):
    ctx.msg('Bloques: ' + ', '.join(sorted(blocks(ctx.doc))))
    old = yield GetString('Indique nombre del bloque que desea reemplazar')
    new = yield GetString('Indique nombre del bloque nuevo')
    ensure(old in blocks(ctx.doc) and new in blocks(ctx.doc), 'Ambos bloques deben existir.')
    n = 0
    for inst in instances_of(ctx, old):
        reinsert(ctx, inst, new)
        n += 1
    k = yield GetKeyword('¿Limpiar el bloque "%s" que ya no se usa?' % old, options=['Sí', 'No'], default='Sí')
    if str(k).upper().startswith('S'):
        b = blocks(ctx.doc)
        b.pop(old, None)
        ctx.doc.set_meta('bloques', b)
    ctx.msg('%d inserciones reemplazadas.' % n)


@command('BCONVERT', ['CONVERTIRBLOQUE'], status=PARTIAL, es='CONVERTIRBLOQUE',
         note='Busca geometría idéntica (solo desplazada, sin giro) a la seleccionada y la convierte en inserciones de bloque.')
def BCONVERT(ctx):
    ents = yield from ctx.select('Designe la geometría de referencia')
    if not ents:
        return
    base = yield GetPoint('Precise punto base del bloque')
    name = yield GetString('Nombre del bloque nuevo', default='Bloque%d' % (len(blocks(ctx.doc)) + 1))
    define_block(ctx, name, base, ents)
    ref = ents[0]
    rp = E.geom_lines(ref.geom)[0][0] if ref.key != 'pto' else E.point_of(ref.geom)

    def sig(e, origin):
        g = QgsGeometry(e.geom)
        g.translate(-origin[0], -origin[1])
        return (e.kind, e.key, g.asWkt(4), e.a.get('texto'))
    rel = [sig(e, rp) for e in ents]
    found = 0
    used = {e.uid for e in ents}
    for cand in list(ctx.doc.entities()):
        if cand.uid in used or cand.kind != ref.kind or cand.a.get('inst'):
            continue
        cp = E.geom_lines(cand.geom)[0][0] if cand.key != 'pto' else E.point_of(cand.geom)
        if sig(cand, cp) != rel[0]:
            continue
        dx, dy = cp[0] - rp[0], cp[1] - rp[1]
        group = []
        for e, s in zip(ents, rel):
            match = None
            bb = e.geom.boundingBox()
            bb.grow(1e-6)
            from qgis.core import QgsRectangle
            r = QgsRectangle(bb.xMinimum() + dx, bb.yMinimum() + dy, bb.xMaximum() + dx, bb.yMaximum() + dy)
            for c2 in ctx.doc.entities(rect=r):
                if c2.uid not in used and sig(c2, (cp[0] + (s and 0), cp[1])) == s:
                    match = c2
                    break
            if match is None:
                break
            group.append(match)
        if len(group) == len(ents):
            for g in group:
                used.add(g.uid)
            ctx.delete(group)
            insert_block(ctx, name, (base[0] + dx, base[1] + dy), layer=group[0].a['capa'])
            found += 1
    ctx.delete(ents)
    insert_block(ctx, name, base, layer=ents[0].a['capa'])
    ctx.msg('Bloque "%s" creado; %d copias adicionales convertidas en inserciones.' % (name, found))


# ------------------------------------------------------------------ atributos
@command('ATTDEF', ['ATT', 'ATRDEF', 'DDATTDEF'], es='ATRDEF', note='Etiqueta, mensaje, valor por defecto y modo Constante.')
def ATTDEF(ctx):
    from ..ui.dialogs import AttDefDialog
    dlg = AttDefDialog(ctx.dialog_parent(), float(ctx.var('TEXTSIZE', 2.5)))
    if not dlg.run():
        return
    v = dlg.values()
    p = yield GetPoint('Precise punto inicial')
    if p is None:
        return
    ctx.add_text(p, v['tag'], v['h'], 0.0, v['just'], kind='ATTDEF',
                 datos={'tag': v['tag'], 'prompt': v['prompt'], 'default': v['default'], 'const': v['const']})


def _pick_instance(ctx, prompt='Designe referencia a bloque'):
    r = yield from ctx.entity(prompt, filt=lambda e: bool(e.a.get('bloque')))
    return r[0].a['inst'] if r else None


@command('EATTEDIT', ['ATTEDIT', 'ATE', 'EDITATR', 'DDATTE'], es='EDITATR')
def EATTEDIT(ctx):
    inst = yield from _pick_instance(ctx)
    if not inst:
        return
    for e in [e for e in ctx.doc.by_attr('inst', inst) if e.kind == 'ATTRIB']:
        v = yield GetString('%s' % e.d.get('prompt') or e.d.get('tag'), default=e.a['texto'], spaces=True)
        if v is not None:
            ctx.update(e, None, texto=v)


@command('BATTMAN', ['ADMINATR'], status=PARTIAL, es='ADMINATR', note='Cambia mensaje y valor por defecto de los atributos de un bloque.')
def BATTMAN(ctx):
    name = yield GetString('Nombre del bloque', default=sorted(blocks(ctx.doc))[0] if blocks(ctx.doc) else '')
    b = blocks(ctx.doc)
    bdef = b.get(name)
    ensure(bdef, 'No existe el bloque.')
    for it in bdef['ents']:
        if it['kind'] == 'ATTDEF':
            d = json.loads(it['a'].get('datos') or '{}')
            d['prompt'] = yield GetString('Mensaje de %s' % d.get('tag'), default=d.get('prompt', ''), spaces=True)
            d['default'] = yield GetString('Valor por defecto de %s' % d.get('tag'), default=d.get('default', ''), spaces=True)
            it['a']['datos'] = json.dumps(d)
    ctx.doc.set_meta('bloques', b)
    k = yield GetKeyword('¿Sincronizar las inserciones (ATTSYNC)?', options=['Sí', 'No'], default='Sí')
    if str(k).upper().startswith('S'):
        for inst in instances_of(ctx, name):
            reinsert(ctx, inst)


@command('ATTSYNC', ['SINCATR'], es='SINCATR')
def ATTSYNC(ctx):
    name = yield GetString('Indique nombre del bloque a sincronizar o [?/Designar]', default='Designar')
    if name in ('Designar', 'D'):
        inst = yield from _pick_instance(ctx)
        if not inst:
            return
        name = ctx.doc.meta['inserciones'][inst]['name']
    n = 0
    for inst in instances_of(ctx, name):
        reinsert(ctx, inst)
        n += 1
    ctx.msg('ATTSYNC: %d inserciones de "%s" actualizadas.' % (n, name))


# ------------------------------------------------------------------ editor de bloques
@command('BEDIT', ['BE', 'EDITARBLOQUE'], es='EDITARBLOQUE',
         note='El contenido del bloque se coloca en el punto base (0,0). Edítelo y escriba BCLOSE para guardar.')
def BEDIT(ctx):
    names = sorted(blocks(ctx.doc))
    ensure(names, 'No hay bloques definidos.')
    ctx.msg('Bloques: ' + ', '.join(names))
    name = ctx.args.strip() if ctx.args else None
    if not name:
        name = yield GetString('Nombre del bloque que desea editar', default=names[0])
    yield from _start_edit(ctx, name)


def _start_edit(ctx, name):
    bdef = blocks(ctx.doc).get(name)
    ensure(bdef, 'No existe el bloque "%s".' % name)
    if ctx.doc.meta.get('bedit'):
        raise CommandError('Ya hay un bloque en edición: use BCLOSE primero.')
    items = []
    for it in bdef['ents']:
        a = dict(it['a'])
        a['grupo'] = EDIT_TAG + name
        a['_key'] = it['key']
        items.append((it['kind'], QgsGeometry.fromWkt(it['wkt']), a))
    ctx.add_many(items)
    ctx.doc.set_meta('bedit', {'name': name, 'order': ctx.doc.max_order})
    ctx.doc.isolated = {e.uid for e in ctx.doc.entities(visible_only=False)
                        if e.a.get('grupo') == EDIT_TAG + name}
    ctx.engine.plugin.zoom_to_rect(-50, -50, 50, 50, entities=True)
    ctx.msg('Editor de bloques: "%s". Dibuje o modifique libremente; BSAVE guarda, BCLOSE cierra.' % name)
    yield from ()  # generador sin preguntas (se usa con yield from)


def _edit_ents(ctx):
    st = ctx.doc.meta.get('bedit') or {}
    tag = EDIT_TAG + st.get('name', '')
    from qgis.core import QgsExpression
    expr = '"grupo" = %s OR ("orden" > %d AND coalesce("inst", \'\') = \'\')' % (
        QgsExpression.quotedValue(tag), int(st.get('order', 10 ** 12)))
    return list(ctx.doc.entities(expr=expr, visible_only=False))


@command('BSAVE', ['GUARDARBLOQUE'], es='GUARDARBLOQUE')
def BSAVE(ctx):
    st = ctx.doc.meta.get('bedit')
    ensure(st, 'No hay ningún bloque en edición.')
    ents = _edit_ents(ctx)
    define_block(ctx, st['name'], (0.0, 0.0), ents)
    ctx.msg('Bloque "%s" guardado (%d objetos).' % (st['name'], len(ents)))


@command('BSAVEAS', ['GUARDARBLOQUECOMO'], es='GUARDARBLOQUECOMO')
def BSAVEAS(ctx):
    st = ctx.doc.meta.get('bedit')
    ensure(st, 'No hay ningún bloque en edición.')
    name = yield GetString('Nombre nuevo del bloque')
    if name:
        define_block(ctx, name, (0.0, 0.0), _edit_ents(ctx))
        ctx.msg('Guardado como "%s".' % name)


@command('BCLOSE', ['CERRARBLOQUE', 'REFCLOSE'], es='CERRARBLOQUE')
def BCLOSE(ctx):
    st = ctx.doc.meta.get('bedit')
    ensure(st, 'No hay ningún bloque en edición.')
    k = yield GetKeyword('¿Guardar los cambios en "%s"?' % st['name'], options=['Guardar', 'Descartar'], default='Guardar')
    ents = _edit_ents(ctx)
    if str(k).startswith('G'):
        define_block(ctx, st['name'], (0.0, 0.0), ents)
    ctx.delete(ents)
    ctx.doc.set_meta('bedit', None)
    ctx.doc.isolated = None
    n = 0
    if str(k).startswith('G'):
        for inst in instances_of(ctx, st['name']):
            reinsert(ctx, inst)
            n += 1
    ctx.engine.plugin.zoom_extents()
    ctx.msg('Editor de bloques cerrado. %d inserciones actualizadas.' % n)


@command('REFEDIT', ['EDITREF'], status=PARTIAL, es='EDITREF', note='Abre el bloque designado en el editor de bloques.')
def REFEDIT(ctx):
    inst = yield from _pick_instance(ctx, 'Designe referencia')
    if inst:
        name = ctx.doc.meta['inserciones'][inst]['name']
        yield from _start_edit(ctx, name)


@command('BTESTBLOCK', ['PROBARBLOQUE'], status=INFO, es='PROBARBLOQUE',
         note='Sin parámetros dinámicos no hay nada que probar: inserte el bloque con INSERT para verlo.')
def BTESTBLOCK(ctx):
    ctx.msg('QPlaner-CAD no tiene bloques dinámicos. Inserte el bloque con INSERT para comprobarlo.')


@command('BATTORDER', ['ORDENATR'], status=PARTIAL, es='ORDENATR', note='Ordena las definiciones de atributo del bloque en edición.')
def BATTORDER(ctx):
    st = ctx.doc.meta.get('bedit')
    ensure(st, 'Use BATTORDER dentro del editor de bloques (BEDIT).')
    atts = [e for e in _edit_ents(ctx) if e.kind == 'ATTDEF']
    ctx.msg('Orden actual: ' + ', '.join(e.d.get('tag', e.a['texto']) for e in atts))
    order = yield GetString('Escriba las etiquetas en el orden deseado, separadas por comas', spaces=True)
    tags = [t.strip() for t in (order or '').split(',') if t.strip()]
    base = min((e.a.get('orden', 0) for e in atts), default=0)
    for i, t in enumerate(tags):
        for e in atts:
            if e.d.get('tag', e.a['texto']) == t:
                ctx.update(e, None, orden=base + i)


# ------------------------------------------------------------------ COUNT
@command('COUNT', ['CONTAR'], es='CONTAR', note='Cuenta las inserciones de cada bloque; permite seleccionarlas e insertar una tabla.')
def COUNT(ctx):
    ins = ctx.doc.meta.get('inserciones') or {}
    present = {e.a['inst'] for e in ctx.doc.entities() if e.a.get('inst') in ins}
    counts = {}
    for inst in present:
        counts[ins[inst]['name']] = counts.get(ins[inst]['name'], 0) + 1
    if not counts:
        ctx.msg('No hay bloques insertados.')
        return
    for k2, v in sorted(counts.items()):
        ctx.msg('  %-30s %d' % (k2, v))
    k = yield GetKeyword('Opción', options=['Seleccionar', 'Tabla', 'Salir'], default='Salir')
    if str(k) == 'SELECCIONAR':
        name = yield GetString('Bloque', default=sorted(counts)[0])
        ctx.engine.set_selection([e for e in ctx.doc.entities() if e.a.get('inst') in present and e.a.get('bloque') == name])
    elif str(k) == 'TABLA':
        p = yield GetPoint('Precise punto de inserción de la tabla')
        from .annotate import build_table
        h = float(ctx.var('TEXTSIZE', 2.5))
        cells = [['Recuento de bloques', ''], ['Bloque', 'Cantidad']] + [[k2, str(v)] for k2, v in sorted(counts.items())]
        build_table(ctx, new_id(), {'ins': list(p), 'cw': h * 12, 'rh': h * 2.4, 'h': h, 'cells': cells, 'title': True})


for _n, _t in (('BTABLE', 'Tabla de propiedades de bloque dinámico.'),
               ('BVSTATE', 'Estados de visibilidad de un bloque dinámico.'),
               ('BAUTHORPALETTE', 'Paletas de creación de parámetros y acciones dinámicas.'),
               ('BPARAMETER', 'Parámetros de bloque dinámico.'), ('BACTION', 'Acciones de bloque dinámico.')):
    def _mk(n, t):
        @command(n, [], status=INFO, undo=False, needs_doc=False,
                 note='QPlaner-CAD no tiene bloques dinámicos. Alternativa: cree un bloque por variante (Puerta80, '
                      'Puerta90) o use BLOCKREPLACE para cambiar de variante.')
        def _f(ctx):
            ctx.msg('%s: %s No disponible; cree un bloque por cada variante y cámbielos con BLOCKREPLACE.' % (n, t))
        return _f
    _mk(_n, _t)
