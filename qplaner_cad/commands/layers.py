"""Capas CAD, propiedades de objeto y grupos."""
import copy

from qgis.core import QgsExpression
from . import command, alias, FULL, PARTIAL, INFO, QGIS
from ._util import is_kw, new_id
from ..core import entities as E
from ..engine.requests import GetPoint, GetKeyword, GetString, GetNumber


def _layer_of_pick(ctx, prompt):
    r = yield from ctx.entity(prompt, allow_none=True)
    return r[0].a['capa'] if r else None


def _set_layers(ctx, names, **changes):
    caps = copy.deepcopy(ctx.doc.cad_layers())
    for l in caps:
        if l['nombre'] in names:
            l.update(changes)
    ctx.doc.set_meta('capas', caps)
    ctx.doc.dirty_style = True


@command('LAYER', ['LA', 'CAPA', 'DDLMODES', 'LAYERPALETTE'], undo=False, es='CAPA',
         note='Abre el administrador de capas: crear, renombrar, suprimir, actual, activar, inutilizar, bloquear, '
              'trazar, color, tipo de línea, grosor, transparencia y descripción.')
def LAYER(ctx):
    ctx.engine.plugin.show_layer_manager()


@command('-LAYER', ['-LA', '-CAPA'], es='-CAPA',
         note='Versión de línea de comandos (para guiones). Mismo orden que AutoCAD: opción, valor y luego capas.')
def LAYER_CMD(ctx):
    opts = ['?', 'CRear', 'Definir', 'Nueva', 'REnombrar', 'Act', 'Des', 'Color', 'TLínea', 'GLínea', 'TRansparencia',
            'INutilizar', 'Reutilizar', 'Bloquear', 'DESBloquear', 'DEScripción', 'Estado']
    while True:
        k = yield GetKeyword('Indique una opción', options=opts, allow_none=True)
        if k is None:
            return
        k = str(k)
        if k == '?':
            for l in ctx.doc.cad_layers():
                ctx.msg('%-20s %s %s %s %s' % (l['nombre'], 'act' if l['activada'] else 'des',
                                                  'inu' if l['inutilizada'] else '   ', l['color'], l['tipo_linea']))
            continue
        if k == 'ESTADO':
            yield from LAYERSTATE(ctx)
            continue
        if k in ('CREAR', 'DEFINIR'):
            n = yield GetString('Indique nombre de capa para %s' % ('crear y hacer actual' if k == 'CREAR' else 'hacer actual'),
                                default=ctx.doc.current_layer)
            n = (n or '').strip()
            if not n:
                continue
            if k == 'DEFINIR' and not ctx.doc.cad_layer(n):
                ctx.msg('No se encuentra la capa "%s".' % n)
                continue
            ctx.doc.ensure_layer(n)
            ctx.doc.set_meta('capa_actual', ctx.doc.cad_layer(n)['nombre'])
            continue
        if k == 'RENOMBRAR':
            old = yield GetString('Indique capa que desea renombrar')
            new = yield GetString('Indique nombre nuevo para la capa')
            if old and new and ctx.doc.cad_layer(old) and not ctx.doc.cad_layer(new) and old != '0':
                _set_layers(ctx, [old], nombre=new)
                for e in list(ctx.doc.entities(expr='"capa" = %s' % QgsExpression.quotedValue(old), visible_only=False)):
                    ctx.update(e, None, capa=new)
                if ctx.doc.meta.get('capa_actual') == old:
                    ctx.doc.set_meta('capa_actual', new)
            else:
                ctx.msg('No se puede renombrar.')
            continue
        # primero el valor (como en AutoCAD), después las capas
        value = None
        if k == 'COLOR':
            from ..ui.colors import parse_color
            c = yield GetString('Indique color (número ACI 1-255, nombre o #rrggbb)', default='7')
            value = {'color': parse_color(c) or '#ffffff'}
        elif k == 'TLÍNEA':
            value = {'tipo_linea': (yield GetString('Indique tipo de línea', default='Continuous')) or 'Continuous'}
        elif k == 'GLÍNEA':
            value = {'grosor': (yield GetNumber('Indique grosor de línea (mm)', default=0.25))}
        elif k == 'TRANSPARENCIA':
            value = {'transparencia': (yield GetNumber('Indique transparencia (0-90)', default=0, integer=True))}
        elif k == 'DESCRIPCIÓN':
            value = {'descripcion': (yield GetString('Indique descripción', spaces=True)) or ''}
        names = yield GetString('Indique nombre(s) de capa (separados por comas)', default=ctx.doc.current_layer)
        names = [n.strip() for n in (names or '').split(',') if n.strip()]
        if k == 'NUEVA':
            for n in names:
                ctx.doc.ensure_layer(n)
        elif value is not None:
            _set_layers(ctx, names, **value)
        else:
            flags = {'ACT': {'activada': True}, 'DES': {'activada': False}, 'INUTILIZAR': {'inutilizada': True},
                     'REUTILIZAR': {'inutilizada': False}, 'BLOQUEAR': {'bloqueada': True},
                     'DESBLOQUEAR': {'bloqueada': False}}[k]
            if k == 'INUTILIZAR' and ctx.doc.current_layer in names:
                ctx.msg('No se puede inutilizar la capa actual.')
                names = [n for n in names if n != ctx.doc.current_layer]
            _set_layers(ctx, names, **flags)


@command('CLAYER', ['CAPAACTUAL'], es='CAPAACTUAL')
def CLAYER(ctx):
    n = yield GetString('Indique nuevo valor para CLAYER', default=ctx.doc.current_layer)
    if ctx.doc.cad_layer(n):
        ctx.doc.set_meta('capa_actual', ctx.doc.cad_layer(n)['nombre'])
    else:
        ctx.msg('No existe la capa "%s".' % n)


@command('LAYMCUR', ['CAPAACT', 'AI_MOLC'], es='CAPAACT')
def LAYMCUR(ctx):
    name = yield from _layer_of_pick(ctx, 'Designe objeto cuya capa será la capa actual')
    if name:
        ctx.doc.set_meta('capa_actual', name)
        ctx.msg('%s es ahora la capa actual.' % name)


@command('LAYMCH', ['IGUALARCAPA'], es='IGUALARCAPA')
def LAYMCH(ctx):
    ents = yield from ctx.select('Designe objetos que desea cambiar')
    if not ents:
        return
    r = yield from ctx.entity('Designe objeto en la capa de destino', options=['Nombre'])
    if is_kw(r, 'NOMBRE'):
        name = yield GetString('Nombre de capa de destino')
        ctx.doc.ensure_layer(name)
    elif r:
        name = r[0].a['capa']
    else:
        return
    for e in ents:
        ctx.update(e, None, capa=name)
    ctx.msg('%d objeto(s) cambiado(s) a la capa "%s".' % (len(ents), name))


@command('LAYISO', ['AISLARCAPA'], es='AISLARCAPA', note='Desactiva las demás capas (opción Bloquear y atenuar no disponible).')
def LAYISO(ctx):
    ents = yield from ctx.select('Designe objetos en las capas que desea aislar')
    if not ents:
        return
    keep = {e.a['capa'] for e in ents}
    prev = {l['nombre']: l['activada'] for l in ctx.doc.cad_layers()}
    ctx.doc.set_meta('layiso_prev', prev)
    _set_layers(ctx, {l['nombre'] for l in ctx.doc.cad_layers()} - keep, activada=False)
    ctx.doc.set_meta('capa_actual', sorted(keep)[0])
    ctx.msg('Capas aisladas: %s' % ', '.join(sorted(keep)))


@command('LAYUNISO', ['DESAISLARCAPA'], es='DESAISLARCAPA')
def LAYUNISO(ctx):
    prev = ctx.doc.meta.get('layiso_prev')
    if not prev:
        ctx.msg('No hay capas aisladas con LAYISO.')
        return
    caps = copy.deepcopy(ctx.doc.cad_layers())
    for l in caps:
        if l['nombre'] in prev:
            l['activada'] = prev[l['nombre']]
    ctx.doc.set_meta('capas', caps)
    ctx.doc.set_meta('layiso_prev', None)
    ctx.doc.dirty_style = True


def _pick_layers(ctx, prompt, action, **changes):
    while True:
        r = yield from ctx.entity(prompt, allow_none=True)
        if not r:
            return
        name = r[0].a['capa']
        if 'activada' in changes and name == ctx.doc.current_layer:
            ctx.msg('La capa "%s" es la actual; se desactiva igualmente.' % name)
        if 'inutilizada' in changes and name == ctx.doc.current_layer:
            ctx.msg('No se puede inutilizar la capa actual.')
            continue
        _set_layers(ctx, {name}, **changes)
        ctx.doc.refresh()
        ctx.msg('Capa "%s" %s.' % (name, action))


@command('LAYOFF', ['DESACTIVARCAPA'], es='DESACTIVARCAPA')
def LAYOFF(ctx):
    yield from _pick_layers(ctx, 'Designe un objeto en la capa que desea desactivar', 'desactivada', activada=False)


@command('LAYFRZ', ['INUTILIZARCAPA'], es='INUTILIZARCAPA')
def LAYFRZ(ctx):
    yield from _pick_layers(ctx, 'Designe un objeto en la capa que desea inutilizar', 'inutilizada', inutilizada=True)


@command('LAYLCK', ['BLOQUEARCAPA'], es='BLOQUEARCAPA')
def LAYLCK(ctx):
    yield from _pick_layers(ctx, 'Designe un objeto en la capa que desea bloquear', 'bloqueada', bloqueada=True)


@command('LAYULK', ['DESBLOQUEARCAPA'], es='DESBLOQUEARCAPA')
def LAYULK(ctx):
    r = yield GetPoint('Designe un objeto en la capa que desea desbloquear')
    if r is None:
        return
    from ..engine import selection as SEL
    ent = SEL.pick_at(ctx.doc, r, ctx.tol())
    if ent:
        _set_layers(ctx, {ent.a['capa']}, bloqueada=False)
        ctx.msg('Capa "%s" desbloqueada.' % ent.a['capa'])


@command('LAYON', ['ACTIVARCAPAS'], es='ACTIVARCAPAS')
def LAYON(ctx):
    _set_layers(ctx, {l['nombre'] for l in ctx.doc.cad_layers()}, activada=True)
    ctx.msg('Todas las capas están activadas.')


@command('LAYTHW', ['REUTILIZARCAPAS'], es='REUTILIZARCAPAS')
def LAYTHW(ctx):
    _set_layers(ctx, {l['nombre'] for l in ctx.doc.cad_layers()}, inutilizada=False)
    ctx.msg('Todas las capas están reutilizadas.')


@command('LAYERP', ['CAPAP'], es='CAPAP', note='Deshace el último cambio en la configuración de capas.')
def LAYERP(ctx):
    for i in range(len(ctx.doc.undo_stack) - 1, -1, -1):
        tx = ctx.doc.undo_stack[i]
        if all(op[0] == 'meta' and op[1] in ('capas', 'capa_actual', 'layiso_prev') for op in tx['ops']):
            ctx.doc.undo_stack.pop(i)
            for op in reversed(tx['ops']):
                ctx.doc._apply_op(op, reverse=True)
            ctx.msg('Restaurado el estado de capas anterior a: %s' % tx['name'])
            return
    ctx.msg('No hay cambios de capa previos.')


@command('LAYWALK', ['RECORRERCAPAS'], undo=False, es='RECORRERCAPAS')
def LAYWALK(ctx):
    from ..ui.dialogs import LayWalkDialog
    LayWalkDialog(ctx.dialog_parent(), ctx).run()


@command('LAYMRG', ['FUSIONARCAPAS'], es='FUSIONARCAPAS')
def LAYMRG(ctx):
    names = set()
    while True:
        r = yield from ctx.entity('Designe objeto en la capa que desea fusionar', options=['Nombre'], allow_none=True)
        if r is None:
            break
        if is_kw(r, 'NOMBRE'):
            n = yield GetString('Nombre de capa')
            if ctx.doc.cad_layer(n):
                names.add(ctx.doc.cad_layer(n)['nombre'])
            continue
        names.add(r[0].a['capa'])
        ctx.msg('Capas designadas: %s' % ', '.join(sorted(names)))
    if not names:
        return
    r = yield from ctx.entity('Designe objeto en la capa de destino', options=['Nombre'])
    if is_kw(r, 'NOMBRE'):
        target = yield GetString('Nombre de capa de destino')
        ctx.doc.ensure_layer(target)
    elif r:
        target = r[0].a['capa']
    else:
        return
    names.discard(target)
    k = yield GetKeyword('¿Continuar?', options=['Sí', 'No'], default='No')
    if not str(k).upper().startswith('S'):
        return
    n = 0
    for e in list(ctx.doc.entities(visible_only=False)):
        if e.a['capa'] in names:
            ctx.update(e, None, capa=target)
            n += 1
    ctx.doc.set_meta('capas', [l for l in ctx.doc.cad_layers() if l['nombre'] not in names or l['nombre'] == '0'])
    ctx.doc.dirty_style = True
    ctx.msg('%d objeto(s) movido(s) a "%s"; capas suprimidas: %s' % (n, target, ', '.join(sorted(names))))


@command('LAYDEL', ['SUPRIMIRCAPA'], es='SUPRIMIRCAPA')
def LAYDEL(ctx):
    r = yield from ctx.entity('Designe objeto en la capa que desea suprimir', options=['Nombre'])
    if is_kw(r, 'NOMBRE'):
        name = yield GetString('Nombre de capa')
    elif r:
        name = r[0].a['capa']
    else:
        return
    if name in ('0', ctx.doc.current_layer):
        ctx.msg('No se puede suprimir la capa 0 ni la capa actual.')
        return
    ents = [e for e in ctx.doc.entities(visible_only=False) if e.a['capa'] == name]
    k = yield GetKeyword('Se suprimirán %d objeto(s) de la capa "%s". ¿Continuar?' % (len(ents), name),
                         options=['Sí', 'No'], default='No')
    if not str(k).upper().startswith('S'):
        return
    ctx.delete(ents)
    ctx.doc.set_meta('capas', [l for l in ctx.doc.cad_layers() if l['nombre'] != name])
    ctx.doc.dirty_style = True


@command('COPYTOLAYER', ['COPIARACAPA'], es='COPIARACAPA')
def COPYTOLAYER(ctx):
    ents = yield from ctx.select('Designe objetos que desea copiar')
    if not ents:
        return
    r = yield from ctx.entity('Designe objeto en la capa de destino', options=['Nombre'])
    if is_kw(r, 'NOMBRE'):
        name = yield GetString('Nombre de la capa de destino')
        ctx.doc.ensure_layer(name)
    elif r:
        name = r[0].a['capa']
    else:
        return
    items = []
    for e in ents:
        a = {k: v for k, v in e.a.items() if k not in ('uid', 'orden')}
        a['capa'] = name
        a['_key'] = e.key
        items.append((e.kind, e.geom, a))
    ctx.add_many(items)
    ctx.msg('%d objeto(s) copiado(s) en la capa "%s".' % (len(ents), name))


@command('LAYERSTATE', ['ESTADOCAPA', 'LAS'], es='ESTADOCAPA', note='Guardar, Restaurar, Suprimir y listar estados de capa.')
def LAYERSTATE(ctx):
    states = dict(ctx.doc.meta.get('estados_capa') or {})
    ctx.msg('Estados de capa: %s' % (', '.join(states) or '(ninguno)'))
    k = yield GetKeyword('Indique una opción', options=['Guardar', 'Restaurar', 'Suprimir', '?'], default='?')
    if str(k) == '?':
        return
    name = yield GetString('Nombre del estado de capa')
    if not name:
        return
    if str(k) == 'GUARDAR':
        states[name] = {'capas': copy.deepcopy(ctx.doc.cad_layers()), 'actual': ctx.doc.current_layer}
        ctx.doc.set_meta('estados_capa', states)
    elif str(k) == 'RESTAURAR':
        st = states.get(name)
        if not st:
            ctx.msg('No existe el estado "%s".' % name)
            return
        cur = {l['nombre']: l for l in ctx.doc.cad_layers()}
        for l in st['capas']:
            cur[l['nombre']] = l
        ctx.doc.set_meta('capas', list(cur.values()))
        ctx.doc.set_meta('capa_actual', st['actual'])
        ctx.doc.dirty_style = True
    elif str(k) == 'SUPRIMIR':
        states.pop(name, None)
        ctx.doc.set_meta('estados_capa', states)


@command('VPLAYER', ['CAPAVENTANA'], status=QGIS, undo=False, es='CAPAVENTANA',
         note='En QGIS cada ventana de una composición puede tener su propio "tema de mapa" (capas visibles).')
def VPLAYER(ctx):
    ctx.msg('En QGIS: cree un tema de mapa (Ver > Temas de mapa) con las capas visibles deseadas y asígnelo al '
            'elemento de mapa de la composición en "Seguir tema de mapa".')
    ctx.engine.plugin.open_map_themes()


# ------------------------------------------------------------------ propiedades
def _set_prop(ctx, field, value):
    ents = yield from ctx.select()
    for e in ents:
        ctx.update(e, None, **{field: value})
    ctx.msg('%d objeto(s) cambiado(s).' % len(ents))


@command('COLOR', ['COL', 'COLOUR', 'DDCOLOR'], es='COLOR',
         note='Sin selección cambia el color actual (CECOLOR); con objetos seleccionados, su color.')
def COLOR(ctx):
    from ..ui.colors import pick_color
    sel = list(ctx.engine.selection)
    c = pick_color(ctx.dialog_parent(), ctx.var('CECOLOR', 'PorCapa'))
    if c is None:
        return
    if sel:
        ents = yield from ctx.select()
        for e in ents:
            ctx.update(e, None, color=c)
    else:
        ctx.set_var('CECOLOR', c)
        ctx.msg('Color actual para objetos nuevos: %s' % c)


@command('LWEIGHT', ['LW', 'LINEWEIGHT', 'GROSORLIN'], es='GROSORLIN', note='Grosor actual (CELWEIGHT) y LWDISPLAY.')
def LWEIGHT(ctx):
    from ..ui.dialogs import LineweightDialog
    dlg = LineweightDialog(ctx.dialog_parent(), float(ctx.var('CELWEIGHT', -1.0)), bool(int(ctx.var('LWDISPLAY', 1))))
    if dlg.run():
        ctx.set_var('CELWEIGHT', dlg.weight)
        ctx.set_var('LWDISPLAY', int(dlg.display))
        ctx.doc.dirty_style = True
        if ctx.engine.selection:
            ents = yield from ctx.select()
            for e in ents:
                ctx.update(e, None, grosor=dlg.weight)


@command('LINETYPE', ['LT', 'LTYPE', 'TIPOLIN', 'DDLTYPE'], es='TIPOLIN',
         note='Cargar, definir y establecer el tipo de línea actual; escala global y de objeto.')
def LINETYPE(ctx):
    from ..ui.dialogs import LinetypeDialog
    dlg = LinetypeDialog(ctx.dialog_parent(), dict(ctx.doc.meta.get('tipos_linea') or {}), ctx.var('CELTYPE', 'PorCapa'),
                         float(ctx.var('LTSCALE', 1.0)), float(ctx.var('CELTSCALE', 1.0)))
    if dlg.run():
        ctx.doc.set_meta('tipos_linea', dlg.types)
        ctx.set_var('CELTYPE', dlg.current)
        ctx.set_var('LTSCALE', dlg.ltscale)
        ctx.set_var('CELTSCALE', dlg.celtscale)
        ctx.doc.dirty_style = True
        if ctx.engine.selection:
            ents = yield from ctx.select()
            for e in ents:
                ctx.update(e, None, tipo_linea=dlg.current)


@command('LTSCALE', ['LTS', 'ESCALATL'], es='ESCALATL')
def LTSCALE(ctx):
    v = yield GetNumber('Indique nuevo factor de escala de tipo de línea', default=float(ctx.var('LTSCALE', 1.0)))
    if v:
        ctx.set_var('LTSCALE', v)
        ctx.doc.dirty_style = True
        ctx.msg('Regenerando modelo.')


@command('PROPERTIES', ['PR', 'CH', 'MO', 'PROPS', 'PROPIEDADES', 'DDMODIFY'], undo=False, es='PROPIEDADES',
         note='Paleta Propiedades (Ctrl+1).')
def PROPERTIES(ctx):
    ctx.engine.plugin.show_properties()


@command('CHPROP', ['CAMBIAPROP', 'CHANGE', '-CH'], es='CAMBIAPROP')
def CHPROP(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    while True:
        k = yield GetKeyword('Indique propiedad para cambiar', options=['Color', 'Capa', 'TLínea', 'ESCtl', 'GLínea',
                                                                         'TRansparencia', 'Altura 3D'], allow_none=True)
        if k is None:
            return
        k = str(k)
        if k == 'COLOR':
            from ..ui.colors import parse_color
            v = parse_color((yield GetString('Nuevo color (PorCapa, ACI, nombre o #rrggbb)', default='PorCapa')))
            field = 'color'
        elif k == 'CAPA':
            v = yield GetString('Nombre de capa nuevo', default=ents[0].a['capa'])
            ctx.doc.ensure_layer(v)
            field = 'capa'
        elif k == 'TLÍNEA':
            v = yield GetString('Tipo de línea nuevo', default='PorCapa')
            field = 'tipo_linea'
        elif k == 'ESCTL':
            v = yield GetNumber('Escala de tipo de línea nueva', default=1.0)
            field = 'escala_tl'
        elif k == 'GLÍNEA':
            v = yield GetNumber('Grosor de línea nuevo en mm (-1 = PorCapa)', default=-1.0)
            field = 'grosor'
        elif k == 'TRANSPARENCIA':
            v = yield GetNumber('Transparencia nueva (0-90, -1 = PorCapa)', default=-1, integer=True)
            field = 'transparencia'
        else:
            v = yield GetNumber('Altura de extrusión', default=0.0)
            field = 'altura_3d'
        for e in ents:
            ctx.update(e, None, **{field: v})


# ------------------------------------------------------------------ grupos
@command('GROUP', ['G', 'GRUPO'], es='GRUPO')
def GROUP(ctx):
    name = None
    desc = ''
    ents = []
    while True:
        r = yield from ctx.entity('Designe objetos o', options=['Nombre', 'Descripción'], allow_none=True)
        if r is None:
            break
        if is_kw(r, 'NOMBRE'):
            name = yield GetString('Indique un nombre de grupo')
            continue
        if is_kw(r, 'DESCRIPCIÓN'):
            desc = yield GetString('Indique una descripción', spaces=True)
            continue
        more = yield from ctx.select('Designe objetos', pickfirst=False)
        ents = [r[0]] + more
        break
    if not ents:
        return
    groups = dict(ctx.doc.meta.get('grupos') or {})
    if not name:
        i = 1
        while '*A%d' % i in groups:
            i += 1
        name = '*A%d' % i
    gid = new_id()
    groups[name] = {'id': gid, 'descripcion': desc}
    ctx.doc.set_meta('grupos', groups)
    for e in ents:
        ctx.update(e, None, grupo=gid)
    ctx.msg('Se ha creado el grupo "%s" con %d objetos.' % (name, len(ents)))


@command('UNGROUP', ['DESAGRUPAR'], es='DESAGRUPAR')
def UNGROUP(ctx):
    r = yield from ctx.entity('Designe el grupo', filt=lambda e: bool(e.a.get('grupo')))
    if not r:
        return
    gid = r[0].a['grupo']
    for e in [e for e in ctx.doc.by_attr('grupo', gid)]:
        ctx.update(e, None, grupo='')
    groups = {k: v for k, v in (ctx.doc.meta.get('grupos') or {}).items() if v.get('id') != gid}
    ctx.doc.set_meta('grupos', groups)
    ctx.msg('Grupo desagrupado.')


@command('GROUPEDIT', ['EDITARGRUPO'], es='EDITARGRUPO', note='Añadir objetos, Eliminar objetos y Cambiar nombre.')
def GROUPEDIT(ctx):
    r = yield from ctx.entity('Designe grupo', filt=lambda e: bool(e.a.get('grupo')))
    if not r:
        return
    gid = r[0].a['grupo']
    k = yield GetKeyword('Indique una opción', options=['Añadir objetos', 'Eliminar objetos', 'Cambiar nombre'])
    if str(k).startswith('A'):
        ents = yield from ctx.select(pickfirst=False)
        for e in ents:
            ctx.update(e, None, grupo=gid)
    elif str(k).startswith('E'):
        old = ctx.var('PICKSTYLE', 1)
        ctx.set_var('PICKSTYLE', 0)
        try:
            ents = yield from ctx.select('Designe objetos que desea quitar del grupo', pickfirst=False)
        finally:
            ctx.set_var('PICKSTYLE', old)      # también si se cancela con Esc (si no, quedaba en 0 para siempre)
        for e in ents:
            if e.a.get('grupo') == gid:
                ctx.update(e, None, grupo='')
    else:
        groups = dict(ctx.doc.meta.get('grupos') or {})
        old = [k2 for k2, v in groups.items() if v.get('id') == gid]
        new = yield GetString('Nuevo nombre del grupo')
        if old and new:
            groups[new] = groups.pop(old[0])
            ctx.doc.set_meta('grupos', groups)


@command('PICKSTYLE', ['SELGRUPO'], undo=False, es='SELGRUPO', note='Activa o desactiva la selección de grupos (Ctrl+Mayús+A).')
def PICKSTYLE(ctx):
    v = int(ctx.var('PICKSTYLE', 1))
    nv = 0 if v in (1, 3) else 1
    ctx.set_var('PICKSTYLE', nv)
    ctx.msg('<Grupos %s>' % ('activados' if nv else 'desactivados'))


@command('CLASSICGROUP', ['GRUPOCLASICO'], undo=False, es='GRUPOCLÁSICO')
def CLASSICGROUP(ctx):
    from ..ui.dialogs import GroupManagerDialog
    GroupManagerDialog(ctx.dialog_parent(), ctx).run()
