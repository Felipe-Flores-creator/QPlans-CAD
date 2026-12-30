"""Vista: zoom, encuadre, vistas guardadas, SCP, aislar/ocultar, 3D y portapapeles."""
import json
import math

from qgis.core import QgsGeometry, QgsPointXY, QgsRectangle

from . import command, alias, FULL, PARTIAL, INFO, QGIS
from ._util import is_kw, new_id, ensure, apply_transform
from ..core import entities as E
from ..core import geom as G
from ..engine import inputparse as IP
from ..engine.requests import GetPoint, GetCorner, GetDist, GetAngle, GetNumber, GetKeyword, GetString, Kw


def _canvas_zoom(ctx, rect, pad=0.05):
    c = ctx.canvas
    if c is None or rect is None or rect.isEmpty() and rect.width() == 0 and rect.height() == 0:
        if c is not None and rect is not None:
            c.setCenter(rect.center())
            c.refresh()
        return
    r = QgsRectangle(rect)
    if pad:
        r.scale(1 + pad)
    ctx.engine.plugin.push_view()
    c.setExtent(r)
    c.refresh()


@command('ZOOM', ['Z', 'ZOOM'], undo=False, repeatable=False, es='ZOOM',
         note='Todo, Centro, Dinámico, Extensión, Previo, Escala (nX), Ventana, Objeto y tiempo real (rueda del ratón).')
def ZOOM(ctx):
    c = ctx.canvas
    p = yield GetPoint('Precise esquina de ventana, indique un factor de escala (nX o nXP), o',
                       options=['Todo', 'Centro', 'Dinámico', 'Extensión', 'Previo', 'Escala', 'Ventana', 'Objeto'],
                       default='tiempo real', free_text=True)
    if p == 'tiempo real' or p is None:
        ctx.msg('Use la rueda del ratón para ampliar o reducir. Doble clic en la rueda = Extensión.')
        return
    if isinstance(p, Kw):
        k = str(p)
        if k == 'TODO':
            ext = ctx.doc.extent() or QgsRectangle()
            lim = QgsRectangle(QgsPointXY(*ctx.var('LIMMIN')), QgsPointXY(*ctx.var('LIMMAX')))
            if ext and not ext.isEmpty():
                lim.combineExtentWith(ext)
            _canvas_zoom(ctx, lim)
        elif k == 'EXTENSIÓN':
            ctx.engine.plugin.zoom_extents()
        elif k == 'PREVIO':
            ctx.engine.plugin.pop_view()
        elif k == 'CENTRO':
            q = yield GetPoint('Precise punto central')
            h = yield GetDist('Indique altura o factor de ampliación', base=q, default=c.extent().height())
            if not h or h <= 0:
                return
            r = QgsRectangle(q[0] - h * c.extent().width() / c.extent().height() / 2, q[1] - h / 2,
                             q[0] + h * c.extent().width() / c.extent().height() / 2, q[1] + h / 2)
            _canvas_zoom(ctx, r, 0)
        elif k == 'ESCALA':
            t = yield GetString('Indique un factor de escala (nX o nXP)', default='1X')
            _zoom_factor(ctx, t)
        elif k in ('VENTANA', 'DINÁMICO'):
            a = yield GetPoint('Precise primera esquina')
            b = yield GetCorner('Precise esquina opuesta', base=a)
            _canvas_zoom(ctx, QgsRectangle(QgsPointXY(*a), QgsPointXY(*b)), 0)
        elif k == 'OBJETO':
            ents = yield from ctx.select()
            if ents:
                r = QgsRectangle(ents[0].geom.boundingBox())
                for e in ents[1:]:
                    r.combineExtentWith(e.geom.boundingBox())
                _canvas_zoom(ctx, r)
        return
    if isinstance(p, str):
        _zoom_factor(ctx, p)
        return
    b = yield GetCorner('Precise esquina opuesta', base=p)
    if b is not None:
        _canvas_zoom(ctx, QgsRectangle(QgsPointXY(*p), QgsPointXY(*b)), 0)


def _zoom_factor(ctx, t):
    t = (t or '').strip().upper()
    try:
        if t.endswith('XP'):
            f = float(t[:-2])
        elif t.endswith('X'):
            f = float(t[:-1])
        else:
            f = float(t)
    except ValueError:
        ctx.msg('Factor no válido.')
        return
    if f <= 0:
        ctx.msg('El factor debe ser mayor que cero.')
        return
    ctx.engine.plugin.push_view()
    ctx.canvas.zoomByFactor(1.0 / f if f else 1.0)


@command('PAN', ['P', 'ENCUADRE', '-PAN'], undo=False, repeatable=False, es='ENCUADRE',
         note='Arrastre con el botón central (rueda) o indique dos puntos.')
def PAN(ctx):
    a = yield GetPoint('Precise punto base o desplazamiento (o pulse la rueda y arrastre)', allow_none=True)
    if a is None:
        return
    b = yield GetPoint('Precise segundo punto', base=a)
    if b is None:
        return
    c = ctx.canvas
    ctx.engine.plugin.push_view()
    ctr = c.center()
    c.setCenter(QgsPointXY(ctr.x() - (b[0] - a[0]), ctr.y() - (b[1] - a[1])))
    c.refresh()


@command('REGEN', ['RE', 'REGENERAR', 'REGENALL', 'REA', 'REDRAW', 'R', 'REDRAWALL', 'RA'], undo=False, es='REGENERAR',
         note='Vuelve a leer el dibujo y aplicar estilos (REDRAW y REGENALL hacen lo mismo).')
def REGEN(ctx):
    ctx.doc.rebuild_index()
    ctx.doc.dirty_style = True
    ctx.doc.refresh()
    ctx.msg('Regenerando modelo.')


@command('VIEW', ['V', 'VISTA', 'DDVIEW', '-VIEW'], undo=True, es='VISTA',
         note='Guardar, Restaurar, Suprimir y listar vistas con nombre (también como marcadores espaciales de QGIS).')
def VIEW(ctx):
    vistas = dict(ctx.doc.meta.get('vistas') or {})
    ctx.msg('Vistas guardadas: %s' % (', '.join(sorted(vistas)) or '(ninguna)'))
    k = yield GetKeyword('Indique una opción', options=['?', 'Restituir', 'Guardar', 'Suprimir', 'Ventana', 'Marcador QGIS'],
                         default='Restituir')
    k = str(k)
    if k == '?':
        return
    if k == 'MARCADOR QGIS':
        ctx.engine.plugin.add_bookmark()
        return
    name = yield GetString('Indique nombre de vista')
    if not name:
        return
    c = ctx.canvas
    if k in ('GUARDAR', 'VENTANA'):
        if k == 'VENTANA':
            a = yield GetPoint('Precise primera esquina')
            b = yield GetCorner('Precise esquina opuesta', base=a)
            r = QgsRectangle(QgsPointXY(*a), QgsPointXY(*b))
        else:
            r = c.extent()
        vistas[name] = {'r': [r.xMinimum(), r.yMinimum(), r.xMaximum(), r.yMaximum()], 'rot': c.rotation(),
                        'scp': {'o': list(ctx.ucs.origin), 'a': ctx.ucs.angle}}
        ctx.doc.set_meta('vistas', vistas)
    elif k == 'RESTITUIR':
        v = vistas.get(name)
        if not v:
            ctx.msg('No se encuentra la vista "%s".' % name)
            return
        _canvas_zoom(ctx, QgsRectangle(*v['r']), 0)
        c.setRotation(v.get('rot', 0.0))
    elif k == 'SUPRIMIR':
        vistas.pop(name, None)
        ctx.doc.set_meta('vistas', vistas)


@command('VPORTS', ['VENTANAS', '-VPORTS'], status=QGIS, undo=False, es='VENTANAS',
         note='Abre una vista de mapa adicional de QGIS (Ver > Nueva vista de mapa 2D).')
def VPORTS(ctx):
    k = yield GetKeyword('Indique una opción', options=['Nueva', 'Unir', '2', '3', '4'], default='2')
    n = {'NUEVA': 1, 'UNIR': 0}.get(str(k), int(str(k)) - 1 if str(k).isdigit() else 1)
    for _ in range(n):
        ctx.engine.plugin.new_map_view()
    if n == 0:
        ctx.msg('Cierre las vistas de mapa adicionales con la X de su panel.')


# ------------------------------------------------------------------ SCP
def _set_ucs(ctx, o, a, name=None):
    ctx.engine.ucs = IP.Ucs(tuple(o), a)
    ctx.doc.set_meta('scp_actual', {'o': list(o), 'a': a, 'nombre': name or ''})
    prev = list(ctx.doc.meta.get('scp_previos') or [])
    ctx.engine.plugin.ucs_changed()


@command('UCS', ['SCP', 'DDUCS'], es='SCP',
         note='Origen, Universal, Objeto, Previo, Vista, 3 puntos, Z (girar), Guardar, Restituir, Suprimir. Solo 2D (rotación en el plano).')
def UCS(ctx):
    u = ctx.ucs
    cur = {'o': list(u.origin), 'a': u.angle}
    while True:
        p = yield GetPoint('Precise origen del SCP o',
                           options=['Cara', 'GUardar', 'RESTituir', 'SUprimir', 'Objeto', 'Previo', 'Vista', 'Universal',
                                    'X', 'Y', 'Z', 'ejeZ', '?'], default='Universal')
        if isinstance(p, tuple):
            q = yield GetPoint('Precise punto en el eje X', base=p, default='Aceptar')
            a = u.angle if (q is None or q == 'Aceptar' or isinstance(q, str)) else G.angle_of(p, q)
            _push_prev(ctx, cur)
            _set_ucs(ctx, p, a)
            return
        k = str(p)
        if k == 'UNIVERSAL':
            _push_prev(ctx, cur)
            _set_ucs(ctx, (0.0, 0.0), 0.0)
        elif k == 'PREVIO':
            prev = list(ctx.doc.meta.get('scp_previos') or [])
            if not prev:
                ctx.msg('No hay SCP previo.')
                return
            last = prev.pop()
            ctx.doc.set_meta('scp_previos', prev)
            _set_ucs(ctx, last['o'], last['a'])
        elif k == 'OBJETO':
            r = yield from ctx.entity('Designe objeto para alinear el SCP')
            if not r:
                return
            e, pt = r
            if e.key == 'pto':
                o = E.point_of(e.geom)
                a = math.radians(e.a.get('rotacion') or 0.0)
            else:
                s = min(E.entity_segs(e), key=lambda s: G.seg_nearest(s, pt)[1])
                o = G.seg_start(s) if s[0] == 'L' else s[1]
                a = G.seg_dir_at(s, 0.0) if s[0] == 'L' else G.angle_of(s[1], G.seg_start(s))
            _push_prev(ctx, cur)
            _set_ucs(ctx, o, a)
        elif k == 'VISTA':
            _push_prev(ctx, cur)
            _set_ucs(ctx, u.origin, -math.radians(ctx.canvas.rotation()))
        elif k == 'Z':
            a = yield GetAngle('Precise ángulo de rotación alrededor del eje Z', default=90.0)
            _push_prev(ctx, cur)
            _set_ucs(ctx, u.origin, u.angle + a)
        elif k in ('X', 'Y', 'EJEZ', 'CARA'):
            ctx.msg('Rotaciones fuera del plano XY no se admiten: QPlans-CAD dibuja en planta (2D).')
            continue
        elif k == 'GUARDAR':
            name = yield GetString('Indique nombre para guardar el SCP actual')
            scps = dict(ctx.doc.meta.get('scps') or {})
            scps[name] = cur
            ctx.doc.set_meta('scps', scps)
        elif k == 'RESTITUIR':
            name = yield GetString('Indique nombre del SCP que desea restituir')
            s = (ctx.doc.meta.get('scps') or {}).get(name)
            if s:
                _push_prev(ctx, cur)
                _set_ucs(ctx, s['o'], s['a'], name)
            else:
                ctx.msg('No se encuentra el SCP "%s".' % name)
        elif k == 'SUPRIMIR':
            name = yield GetString('Indique nombre del SCP que desea suprimir')
            scps = dict(ctx.doc.meta.get('scps') or {})
            scps.pop(name, None)
            ctx.doc.set_meta('scps', scps)
        elif k == '?':
            for n, s in (ctx.doc.meta.get('scps') or {}).items():
                ctx.msg('%s: origen %s, ángulo %s' % (n, ctx.fmt_pt(tuple(s['o'])), G.fmt(math.degrees(s['a']), 2)))
        return


def _push_prev(ctx, cur):
    prev = list(ctx.doc.meta.get('scp_previos') or [])
    prev.append(cur)
    ctx.doc.set_meta('scp_previos', prev[-10:])


@command('UCSMAN', ['ADMINSCP', 'UC', 'DDUCSP'], status=PARTIAL, es='ADMINSCP', note='Lista y restituye los SCP guardados.')
def UCSMAN(ctx):
    scps = ctx.doc.meta.get('scps') or {}
    opts = ['Universal'] + list(scps)
    ctx.msg('SCP con nombre: ' + ', '.join(opts))
    n = yield GetString('Nombre del SCP que desea hacer actual', default='Universal')
    if n == 'Universal':
        _set_ucs(ctx, (0, 0), 0.0)
    elif n in scps:
        _set_ucs(ctx, scps[n]['o'], scps[n]['a'], n)


@command('UCSICON', ['ICONOSCP'], undo=False, es='ICONOSCP', note='Act, Des, Todo, No origen, ORigen.')
def UCSICON(ctx):
    k = yield GetKeyword('Indique una opción', options=['ACT', 'DES', 'Todo', 'No origen', 'ORigen', 'Propiedades'], default='ACT')
    k = str(k)
    if k in ('ACT', 'DES'):
        ctx.settings.set('UCSICON', k == 'ACT')
    elif k == 'ORIGEN':
        ctx.settings.set('UCSICONORIGIN', True)
    elif k == 'NO ORIGEN':
        ctx.settings.set('UCSICONORIGIN', False)
    ctx.engine.plugin.apply_settings()


@command('PLAN', ['PLANTA'], undo=False, es='PLANTA', note='Gira la vista para que el SCP actual quede horizontal.')
def PLAN(ctx):
    k = yield GetKeyword('Indique una opción', options=['SCP actual', 'Scp', 'Universal'], default='SCP actual')
    ang = 0.0 if str(k) == 'UNIVERSAL' else ctx.ucs.angle
    ctx.canvas.setRotation(-math.degrees(ang))
    ctx.engine.plugin.zoom_extents()


# ------------------------------------------------------------------ aislar / ocultar
@command('ISOLATEOBJECTS', ['AISLAROBJETOS', 'ISOLATE'], undo=False, es='AISLAROBJETOS')
def ISOLATEOBJECTS(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    ctx.doc.isolated = {e.uid for e in ents}
    ctx.doc.refresh()
    ctx.engine.plugin.set_isolation_flag(True)


@command('HIDEOBJECTS', ['OCULTAROBJETOS', 'HIDE'], undo=False, es='OCULTAROBJETOS')
def HIDEOBJECTS(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    ctx.doc.hidden |= {e.uid for e in ents}
    ctx.doc.refresh()
    ctx.engine.plugin.set_isolation_flag(True)


@command('UNISOLATEOBJECTS', ['DESAISLAROBJETOS', 'UNHIDE', 'UNISOLATE'], undo=False, es='DESAISLAROBJETOS')
def UNISOLATEOBJECTS(ctx):
    ctx.doc.isolated = None
    ctx.doc.hidden = set()
    ctx.doc.refresh()
    ctx.engine.plugin.set_isolation_flag(False)
    ctx.msg('Todos los objetos visibles.')


# ------------------------------------------------------------------ 3D y estilos visuales
@command('3DORBIT', ['3DO', 'ORBITA3D', 'ORBIT', '3DFORBIT', '3DCORBIT', 'NAVVCUBE', 'NAVSWHEEL', 'VIEWCUBE', '3DWALK', '3DFLY'],
         status=QGIS, undo=False, es='ÓRBITA3D',
         note='Abre la vista 3D de QGIS con los objetos que tienen altura de extrusión (EXTRUDE, BOX...). '
              'Botón central + Mayús o arrastre con el botón izquierdo para orbitar.')
def ORBIT3D(ctx):
    ctx.engine.plugin.open_3d_view()


@command('VSCURRENT', ['VS', 'ESTILOVISUAL', 'SHADEMODE', 'VISUALSTYLES', 'ESTILOSVISUALES', 'SHADE'], status=PARTIAL, undo=False,
         es='ESTILOVISUAL', note='Estructura alámbrica (sin rellenos) o Realista/Sombreado (con rellenos). Los estilos 3D están en la vista 3D de QGIS.')
def VSCURRENT(ctx):
    k = yield GetKeyword('Indique una opción', options=['Estructura alámbrica 2D', 'Estructura alámbrica', 'Oculto', 'Realista',
                                                        'Conceptual', 'Sombreado', 'Rayos X'], default='Realista')
    wire = str(k).startswith('ESTRUCTURA')
    ctx.set_var('FILLMODE', 0 if wire else 1)
    ctx.doc.dirty_style = True
    ctx.set_var('XRAY', 1 if str(k) == 'RAYOS X' else 0)     # antes quedaba encendido para siempre
    ctx.doc.refresh()


@command('FILL', ['RELLENAR'], undo=False, es='RELLENAR')
def FILL(ctx):
    k = yield GetKeyword('Indique modo', options=['ACT', 'DES'], default='ACT' if int(ctx.var('FILLMODE', 1)) else 'DES')
    ctx.set_var('FILLMODE', 1 if str(k) == 'ACT' else 0)
    ctx.doc.dirty_style = True


@command('QTEXT', ['TEXTORAPIDO'], undo=False, es='TEXTORÁPIDO', note='Muestra los textos como rectángulos (acelera dibujos grandes).')
def QTEXT(ctx):
    k = yield GetKeyword('Indique modo', options=['ACT', 'DES'], default='DES' if int(ctx.var('QTEXTMODE', 0)) else 'ACT')
    ctx.set_var('QTEXTMODE', 1 if str(k) == 'ACT' else 0)
    ctx.doc.dirty_style = True


@command('HIDE3D', ['OCULTA'], status=QGIS, undo=False, es='OCULTA', note='La eliminación de líneas ocultas se ve en la vista 3D.')
def HIDE3D(ctx):
    ctx.engine.plugin.open_3d_view()


# ------------------------------------------------------------------ portapapeles
_CLIP_MIME = 'application/x-qplans-cad'


def _to_clip(ctx, ents, base=None):
    from qgis.PyQt.QtWidgets import QApplication
    from qgis.PyQt.QtCore import QMimeData
    from .walls import with_openings
    ents = with_openings(ctx.doc, ents)
    data = {'base': list(base or (0.0, 0.0)),
            'ents': [{'key': e.key, 'kind': e.kind, 'wkt': e.geom.asWkt(),
                      'a': {k: v for k, v in e.a.items() if k not in ('uid', 'orden')}} for e in ents]}
    # registros de elementos urbanos e inserciones de bloque, y las definiciones de esos bloques: sin ellos lo
    # pegado quedaba como piezas sueltas (no se editaban por medidas, BEDIT y CONTAR no las veían)
    insts = {e.a.get('inst') for e in ents if e.a.get('inst')}
    urb = ctx.doc.meta.get('urbanos') or {}
    ins = ctx.doc.meta.get('inserciones') or {}
    data['urbanos'] = {i: urb[i] for i in insts if i in urb}
    data['inserciones'] = {i: ins[i] for i in insts if i in ins}
    names = {r.get('name') for r in data['inserciones'].values()} | {e.a.get('bloque') for e in ents if e.a.get('bloque')}
    bdefs = ctx.doc.meta.get('bloques') or {}
    data['bloques'] = {n: bdefs[n] for n in names if n in bdefs}
    md = QMimeData()
    txt = json.dumps(data, default=str)
    md.setData(_CLIP_MIME, txt.encode('utf-8'))
    md.setText('\n'.join(e.geom.asWkt(4) for e in ents))
    QApplication.clipboard().setMimeData(md)
    ctx.engine.clipboard = data


def _from_clip(ctx):
    from qgis.PyQt.QtWidgets import QApplication
    md = QApplication.clipboard().mimeData()
    if md is not None and md.hasFormat(_CLIP_MIME):
        return json.loads(bytes(md.data(_CLIP_MIME)).decode('utf-8'))
    return getattr(ctx.engine, 'clipboard', None)


@command('COPYCLIP', ['COPIARPP'], undo=False, es='COPIARPP', note='Ctrl+C')
def COPYCLIP(ctx):
    ents = yield from ctx.select()
    if ents:
        bb = ents[0].geom.boundingBox()
        for e in ents[1:]:
            bb.combineExtentWith(e.geom.boundingBox())
        _to_clip(ctx, ents, (bb.xMinimum(), bb.yMinimum()))
        ctx.msg('%d objetos copiados al portapapeles.' % len(ents))


@command('COPYBASE', ['COPIABASE'], undo=False, es='COPIABASE', note='Ctrl+Mayús+C')
def COPYBASE(ctx):
    base = yield GetPoint('Precise punto base')
    ents = yield from ctx.select()
    if ents:
        _to_clip(ctx, ents, base)


@command('CUTCLIP', ['CORTARPP'], es='CORTARPP', note='Ctrl+X')
def CUTCLIP(ctx):
    ents = yield from ctx.select()
    if ents:
        bb = ents[0].geom.boundingBox()
        for e in ents[1:]:
            bb.combineExtentWith(e.geom.boundingBox())
        _to_clip(ctx, ents, (bb.xMinimum(), bb.yMinimum()))
        ctx.delete(ents)


def _paste_records(ctx, data, inst_map, M):
    """Crea los registros (urbanos, inserciones y bloques que falten) de lo pegado."""
    from ._util import transform_insertions
    from . import urban
    bdefs = ctx.doc.meta.get('bloques') or {}
    missing = {n: v for n, v in (data.get('bloques') or {}).items() if n not in bdefs}
    if missing:
        nb = dict(bdefs)
        nb.update(missing)
        ctx.doc.set_meta('bloques', nb)
    for key in ('urbanos', 'inserciones'):
        src = data.get(key) or {}
        recs = {new: src[old] for old, new in inst_map.items() if old in src}
        if not recs:
            continue
        cur = dict(ctx.doc.meta.get(key) or {})
        cur.update(recs)
        ctx.doc.set_meta(key, cur)
        pairs = [(n, n) for n in recs]
        if key == 'urbanos':
            urban.transform_records(ctx, pairs, M)
        else:
            transform_insertions(ctx, pairs, M)


def _paste(ctx, data, M):
    inst_map = {}
    ents = ctx.add_many(_paste_items(data, M, inst_map))
    _paste_records(ctx, data, inst_map, M)
    return ents


def _paste_items(data, M, inst_map=None):
    from ._util import new_id as nid
    items = []
    inst_map = {} if inst_map is None else inst_map

    class T:
        pass
    for it in data['ents']:
        t = T()
        t.key = it['key']
        t.geom = QgsGeometry.fromWkt(it['wkt'])
        t.a = dict(it['a'])
        t.kind = it['kind']
        try:
            t.d = json.loads(t.a.get('datos') or '{}')
        except ValueError:
            t.d = {}
        g, ch = E.transform_entity(t, M)
        a = dict(t.a)
        a.update(ch)
        if a.get('inst'):
            a['inst'] = inst_map.setdefault(a['inst'], nid())
        a['_key'] = t.key
        items.append((t.kind, g, a))
    return items


@command('PASTECLIP', ['PEGARPP'], es='PEGARPP', note='Ctrl+V')
def PASTECLIP(ctx):
    data = _from_clip(ctx)
    if not data or not data.get('ents'):
        ctx.msg('El portapapeles no contiene objetos de QPlans-CAD.')
        return
    base = tuple(data['base'])
    tmp = _paste_items(data, G.Affine.translate(0, 0))

    def prev(p):
        out = []
        for _, g, _a in tmp[:300]:
            for part in E.geom_lines(g) if g.type() != 0 else [[E.point_of(g)] * 2]:
                out.append([(q[0] + p[0] - base[0], q[1] + p[1] - base[1]) for q in part])
        return out
    p = yield GetPoint('Precise punto de inserción', preview=prev)
    if p is None:
        return
    ents = _paste(ctx, data, G.Affine.translate(p[0] - base[0], p[1] - base[1]))
    ctx.engine.set_selection(ents)


@command('PASTEORIG', ['PEGARORIG'], es='PEGARORIG')
def PASTEORIG(ctx):
    data = _from_clip(ctx)
    if data and data.get('ents'):
        _paste(ctx, data, G.Affine.translate(0, 0))


@command('PASTEBLOCK', ['PEGARBLOQUE'], es='PEGARBLOQUE', note='Ctrl+Mayús+V: pega como bloque con nombre automático.')
def PASTEBLOCK(ctx):
    data = _from_clip(ctx)
    if not data or not data.get('ents'):
        return
    from .blocks import blocks as _blocks, insert_block
    b = _blocks(ctx.doc)
    i = 1
    while 'A$C%04d' % i in b:
        i += 1
    name = 'A$C%04d' % i
    base = data['base']
    items = []
    for it in data['ents']:
        g = QgsGeometry.fromWkt(it['wkt'])
        g.translate(-base[0], -base[1])
        a = dict(it['a'])
        try:
            d = json.loads(a.get('datos') or '{}')
        except ValueError:
            d = {}
        if d:
            a['datos'] = json.dumps(E.transform_data(it['kind'], d, G.Affine.translate(-base[0], -base[1])))
        items.append({'key': it['key'], 'kind': it['kind'], 'wkt': g.asWkt(), 'a': a})
    b[name] = {'base': [0, 0], 'desc': 'Pegado', 'ents': items}
    ctx.doc.set_meta('bloques', b)
    p = yield GetPoint('Precise punto de inserción')
    if p:
        insert_block(ctx, name, p)


@command('TOOLPALETTES', ['TP', 'PALETAS', 'PALETASHERRAMIENTAS'], undo=False, es='PALETASHERRAMIENTAS',
         note='Paleta de bloques y comandos favoritos.')
def TOOLPALETTES(ctx):
    ctx.engine.plugin.show_blocks_palette()


@command('CLEANSCREENON', ['PANTALLALIMPIA'], undo=False, needs_doc=False, es='PANTALLALIMPIA', note='Ctrl+0')
def CLEANSCREENON(ctx):
    ctx.engine.plugin.toggle_clean_screen()


@command('CADFULLSCREEN', ['PANTALLACOMPLETA', 'PCOMPLETA', 'ESPACIOCAD'], undo=False, needs_doc=False,
         es='PANTALLACOMPLETA', note='Ctrl+Mayús+F o el botón ⛶ de la cinta; Esc para volver. Oculta menús, barras y paneles de QGIS.')
def CADFULLSCREEN(ctx):
    ctx.engine.plugin.toggle_cad_fullscreen()


@command('NAVBAR', ['BARRANAV'], status=QGIS, undo=False, needs_doc=False, es='BARRANAV',
         note='Las herramientas de navegación de QGIS (Desplazar, Zoom) están en la barra Navegación de mapas.')
def NAVBAR(ctx):
    ctx.msg('Use la barra "Navegación de mapas" de QGIS o la rueda del ratón (zoom) y el botón central (encuadre).')
