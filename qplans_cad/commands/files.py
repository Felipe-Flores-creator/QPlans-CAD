"""Archivos: NEW, OPEN, SAVE, SAVEAS, EXPORT, IMPORT (DXF/DWG), PURGE, AUDIT, referencias externas..."""
import glob
import json
import math
import os
import shutil
import tempfile
import zipfile

from qgis.core import (QgsGeometry, QgsPointXY, QgsProject, QgsRasterLayer, QgsVectorLayer, QgsVectorFileWriter,
                       QgsCoordinateReferenceSystem)

from . import command, alias, FULL, PARTIAL, INFO, QGIS
from ._util import is_kw, new_id, ensure
from ..core import entities as E
from ..core import geom as G
from ..core import dxf as DXF
from ..engine.engine import CommandError
from ..engine.requests import GetPoint, GetNumber, GetKeyword, GetString, Kw
from ..core.log import ignorado

DRAWING_FILTER = 'Dibujo QPlans-CAD (*.gpkg);;Dibujo AutoCAD DXF (*.dxf);;Dibujo AutoCAD DWG (*.dwg)'


def _dlg():
    from qgis.PyQt.QtWidgets import QFileDialog
    return QFileDialog


# ------------------------------------------------------------------ DWG mediante ODA File Converter
def oda_converter():
    """Ruta de ODA File Converter (gratuito) si está instalado."""
    from qgis.core import QgsSettings
    p = QgsSettings().value('qplans_cad/oda_path', '')
    if p and os.path.exists(p):
        return p
    pats = [r'C:\Program Files\ODA\ODAFileConverter*\ODAFileConverter.exe',
            r'C:\Program Files (x86)\ODA\ODAFileConverter*\ODAFileConverter.exe',
            '/usr/bin/ODAFileConverter', '/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter']
    for pat in pats:
        found = sorted(glob.glob(pat))
        if found:
            return found[-1]
    return None


def convert_dwg(src, out_fmt):
    """DWG -> DXF o DXF -> DWG con ODA File Converter. Devuelve la ruta creada."""
    exe = oda_converter()
    if not exe:
        raise CommandError('Para leer o escribir DWG instale el programa gratuito "ODA File Converter" '
                           '(opendesign.com/guestfiles/oda_file_converter) y vuelva a intentarlo. '
                           'Mientras tanto, guarde el archivo como DXF desde AutoCAD.')
    tmp_in = tempfile.mkdtemp(prefix='qpc_in_')
    tmp_out = tempfile.mkdtemp(prefix='qpc_out_')
    # Solo se ejecuta ODA File Converter: un archivo existente con ese nombre. Los argumentos van como
    # lista (sin intérprete de comandos), así que el nombre del dibujo no puede inyectar órdenes.
    if not (os.path.isfile(exe) and os.path.basename(exe).lower().startswith('odafileconverter')):
        raise CommandError('La ruta de ODA File Converter no es válida: %s' % exe)
    if out_fmt.upper() not in ('DXF', 'DWG'):
        raise CommandError('Formato de conversión no admitido: %s' % out_fmt)
    shutil.copy(src, tmp_in)
    from qgis.PyQt.QtCore import QProcess
    proc = QProcess()
    proc.start(exe, [tmp_in, tmp_out, 'ACAD2018', out_fmt.upper(), '0', '1',
                     '*.' + os.path.splitext(src)[1][1:].upper()])
    if not proc.waitForFinished(300000):        # 5 minutos como máximo
        proc.kill()
        proc.waitForFinished(5000)
    res = glob.glob(os.path.join(tmp_out, '*.' + out_fmt.lower())) + glob.glob(os.path.join(tmp_out, '*.' + out_fmt.upper()))
    if not res:
        raise CommandError('ODA File Converter no pudo convertir %s.' % os.path.basename(src))
    return res[0]


# ------------------------------------------------------------------ importación DXF
class _Tmp:
    def __init__(self, key, kind, geom, a):
        self.key, self.kind, self.geom, self.a = key, kind, geom, a
        d = a.get('datos')
        self.d = d if isinstance(d, dict) else (json.loads(d) if d else {})


def _item(it):
    """Entidad intermedia del lector DXF -> (kind, geom, attrs)."""
    k = it['kind']
    a = dict(it['a'])
    if 'd' in it:
        g = E.curve_geom(k, it['d'])
        a['datos'] = it['d']
        return [(k, g, a)]
    if 'rings' in it:
        a['_key'] = 'pol'
        return [(k, E.polygon_geom([[tuple(p) for p in r] for r in it['rings']]), a)]
    if 'pt' in it:
        return [(k, QgsGeometry.fromPointXY(QgsPointXY(*it['pt'])), a)]
    if k == 'LEADER':
        pts = it['pts']
        inst = new_id()
        a['inst'] = inst
        a['datos'] = {'pts': [list(p) for p in pts]}
        from .annotate import arrow_poly
        sz = max(G.dist(pts[0], pts[1]) * 0.15, 1e-6)
        return [('LEADER', E.geom_from_points(pts), a),
                ('DIMARROW', arrow_poly(pts[0], G.angle_of(pts[1], pts[0]), min(sz, 2.5)), {'capa': a['capa'], 'inst': inst})]
    return [(k, E.geom_from_points(it['pts']), a)]


def _transform_items(items, M):
    out = []
    for kind, g, a in items:
        key = a.get('_key') or E.KIND_LAYER.get(kind, 'lin')
        aa = dict(a)
        if isinstance(aa.get('datos'), dict):
            aa['datos'] = json.dumps(aa['datos'])
        t = _Tmp(key, kind, g, aa)
        ng, ch = E.transform_entity(t, M)
        aa.update(ch)
        aa['_key'] = key
        out.append((kind, ng, aa))
    return out


def _expand(inter, blocks, M, depth=0, by_block=None):
    """Convierte entidades intermedias aplicando M y descomponiendo INSERT anidados."""
    items = []
    for it in inter:
        if it['kind'] == 'INSERT':
            b = blocks.get(it['name'])
            if not b or depth > 12:
                continue
            base = b['base']
            Mi = (M * G.Affine.translate(*it['p']) * G.Affine.rotate(it['rot']) * G.Affine.scale_xy(it['sx'], it['sy'])
                  * G.Affine.translate(-base[0], -base[1]))
            sub = _expand(b['ents'], blocks, Mi, depth + 1)
            for kind, g, a in sub:
                if a.get('capa') == '0':
                    a['capa'] = it['a'].get('capa', '0')
                if a.get('color') == 'PorBloque':
                    a['color'] = it['a'].get('color', 'PorCapa')
            items.extend(s for s in sub if s[0] != 'ATTDEF')
            continue
        items.extend(_transform_items(_item(it), M))
    return items


def import_dxf(ctx, path, offset=(0.0, 0.0), as_blocks=True):
    """Importa un DXF en el dibujo actual. Devuelve el número de objetos creados."""
    from .blocks import blocks as get_blocks, insert_block
    data = DXF.read(path)
    doc = ctx.doc
    caps = list(doc.cad_layers())
    names = {l['nombre'].lower() for l in caps}
    for l in data['layers']:
        if l['nombre'].lower() not in names:
            t = doc.layer_template(l['nombre'], l['color'])
            t.update({k: v for k, v in l.items() if k in ('tipo_linea', 'activada', 'inutilizada', 'bloqueada', 'grosor')})
            caps.append(t)
            names.add(l['nombre'].lower())
    doc.set_meta('capas', caps)
    lts = dict(doc.meta.get('tipos_linea') or {})
    for k, v in data['ltypes'].items():
        lts.setdefault(k, v)
    doc.set_meta('tipos_linea', lts)
    if data['units'] and doc.count() == 0:
        doc.set_var('INSUNITS', data['units'])
    M0 = G.Affine.translate(*offset)
    top = []
    inserts = []
    for it in data['entities']:
        if it['kind'] == 'INSERT' and as_blocks and not it.get('anon') and it['name'] in data['blocks']:
            inserts.append(it)
        else:
            top.append(it)
    # entidades normales y cotas (bloques anónimos) descompuestas
    plain = []
    for it in top:
        if it['kind'] == 'INSERT':
            sub = _expand([it], data['blocks'], M0)
            inst = new_id()
            for kind, g, a in sub:
                a['inst'] = inst
            plain.extend(sub)
        else:
            plain.extend(_transform_items(_item(it), M0))
    n = len(ctx.add_many(plain)) if plain else 0
    # definiciones de bloque usadas
    if inserts:
        bl = get_blocks(doc)
        for name in {it['name'] for it in inserts}:
            b = data['blocks'][name]
            Mb = G.Affine.translate(-b['base'][0], -b['base'][1])
            items = _expand(b['ents'], data['blocks'], Mb)
            defs = []
            for kind, g, a in items:
                aa = {k2: v for k2, v in a.items() if k2 != '_key'}
                if isinstance(aa.get('datos'), dict):
                    aa['datos'] = json.dumps(aa['datos'])
                defs.append({'key': a.get('_key') or E.KIND_LAYER.get(kind, 'lin'), 'kind': kind, 'wkt': g.asWkt(), 'a': aa})
            bl[name] = {'base': [0.0, 0.0], 'desc': 'Importado de %s' % os.path.basename(path), 'ents': defs}
        doc.set_meta('bloques', bl)
        for it in inserts:
            p = M0.apply(it['p'])
            insert_block(ctx, it['name'], p, it['sx'], it['sy'], it['rot'], it.get('attrs') or {},
                         layer=it['a'].get('capa', '0'))
            n += 1
    return n


# ------------------------------------------------------------------ comandos de archivo
@command('NEW', ['NUEVO', 'QNEW', 'RNUEVO'], undo=False, needs_doc=False, repeatable=False, es='NUEVO',
         note='Crea un dibujo (GeoPackage) eligiendo el sistema de referencia y, opcionalmente, una plantilla (.gpkg).')
def NEW(ctx):
    ctx.engine.plugin.new_drawing_dialog()


@command('OPEN', ['ABRE', 'ABRIR', 'FILEOPEN'], undo=False, needs_doc=False, repeatable=False, es='ABRE',
         note='Abre dibujos .gpkg de QPlans-CAD; los .dxf (y .dwg con ODA File Converter) se convierten a un dibujo nuevo.')
def OPEN(ctx):
    path, _ = _dlg().getOpenFileName(ctx.dialog_parent(), 'Seleccionar archivo', ctx.engine.plugin.default_folder(),
                                     DRAWING_FILTER)
    if path:
        open_any(ctx, path)


def open_any(ctx, path):
    plugin = ctx.engine.plugin
    ext = os.path.splitext(path)[1].lower()
    if ext == '.gpkg':
        plugin.open_document(path)
        return
    if ext not in ('.dxf', '.dwg'):
        raise CommandError('Formato no admitido: %s' % ext)
    target = os.path.splitext(path)[0] + '.gpkg'
    if os.path.exists(target):
        from qgis.PyQt.QtWidgets import QMessageBox
        r = QMessageBox.question(ctx.dialog_parent(), 'QPlans-CAD',
                                 'Ya existe %s.\n¿Sobrescribirlo con el contenido de %s?' % (os.path.basename(target),
                                                                                          os.path.basename(path)))
        if r != QMessageBox.StandardButton.Yes:
            plugin.open_document(target)
            return
    src = convert_dwg(path, 'DXF') if ext == '.dwg' else path
    doc = plugin.new_document(target, QgsProject.instance().crs() if QgsProject.instance().crs().isValid()
                              else QgsCoordinateReferenceSystem('EPSG:3857'))
    eng = ctx.engine
    from ..engine.engine import CommandContext
    c2 = CommandContext(eng, 'IMPORT')
    doc.begin('ABRIR')
    try:
        n = import_dxf(c2, src)
    finally:
        # si la importación falla, la transacción no puede quedar abierta para siempre en el dibujo nuevo
        doc.end()
    doc.undo_stack = []
    plugin.zoom_extents()
    ctx.msg('%s convertido a %s: %d objetos.' % (os.path.basename(path), os.path.basename(target), n))


@command('IMPORT', ['IMPORTAR', 'DXFIN', 'DWGIN'], es='IMPORTAR',
         note='Inserta un DXF/DWG en el dibujo actual (capas, bloques, textos, cotas), o capas vectoriales de QGIS.')
def IMPORT(ctx):
    path, _ = _dlg().getOpenFileName(ctx.dialog_parent(), 'Importar archivo', ctx.engine.plugin.default_folder(),
                                     'DXF / DWG (*.dxf *.dwg);;Capas vectoriales (*.shp *.geojson *.gpkg *.kml)')
    if not path:
        return
    ext = os.path.splitext(path)[1].lower()
    p = yield GetPoint('Precise punto de inserción (Intro = 0,0)', default=(0.0, 0.0))
    if ext in ('.dxf', '.dwg'):
        src = convert_dwg(path, 'DXF') if ext == '.dwg' else path
        n = import_dxf(ctx, src, p)
    else:
        n = import_vector(ctx, path, p)
    ctx.msg('%d objetos importados.' % n)


def import_vector(ctx, path, offset=(0.0, 0.0)):
    lyr = QgsVectorLayer(path, 'imp', 'ogr')
    ensure(lyr.isValid(), 'No se pudo leer %s' % path)
    from qgis.core import QgsCoordinateTransform
    tr = QgsCoordinateTransform(lyr.crs(), ctx.doc.crs, QgsProject.instance())
    name = os.path.splitext(os.path.basename(path))[0]
    ctx.doc.ensure_layer(name)
    items = []
    for f in lyr.getFeatures():
        g = QgsGeometry(f.geometry())
        if g.isEmpty():
            continue
        g.transform(tr)
        g.translate(offset[0], offset[1])
        t = g.type()
        from qgis.core import Qgis
        if t == Qgis.GeometryType.Point:
            for pt in (g.asMultiPoint() if g.isMultipart() else [g.asPoint()]):
                items.append(('POINT', QgsGeometry.fromPointXY(pt), {'capa': name}))
        elif t == Qgis.GeometryType.Line:
            for part in E.geom_lines(g):
                items.append(('PLINE' if len(part) > 2 else 'LINE', E.geom_from_points(part), {'capa': name}))
        elif t == Qgis.GeometryType.Polygon:
            for part in E.geom_lines(g):
                items.append(('PLINE', E.geom_from_points(part), {'capa': name,
                                                                  'datos': {'v': [[q[0], q[1], 0.0] for q in part[:-1]],
                                                                            'closed': True}}))
    for kind, g, a in items:
        if kind == 'PLINE' and 'datos' not in a:
            pts = E.geom_lines(g)[0]
            a['datos'] = {'v': [[q[0], q[1], 0.0] for q in pts], 'closed': False}
    return len(ctx.add_many(items))


@command('QSAVE', ['GUARDAR', 'GUARDARR', 'SAVE'], undo=False, repeatable=False, es='GUARDARR',
         note='Los cambios ya se escriben en el GeoPackage al hacerlos; GUARDAR además registra la fecha y el historial.')
def QSAVE(ctx):
    ctx.engine.plugin.save_document(ctx.doc)
    ctx.msg('Dibujo guardado: %s' % ctx.doc.path)


@command('SAVEAS', ['GUARDARCOMO', 'GCOMO'], undo=False, repeatable=False, es='GUARDARCOMO',
         note='Copia a otro .gpkg, o guarda como DXF R12 / DWG (con ODA File Converter).')
def SAVEAS(ctx):
    path, flt = _dlg().getSaveFileName(ctx.dialog_parent(), 'Guardar dibujo como', ctx.engine.plugin.default_folder(),
                                       DRAWING_FILTER)
    if not path:
        return
    ext = os.path.splitext(path)[1].lower()
    if not ext:
        ext = '.dxf' if 'DXF' in flt else ('.dwg' if 'DWG' in flt else '.gpkg')
        path += ext
    if ext in ('.dxf', '.dwg'):
        export_dxf(ctx, path)
        return
    ctx.engine.plugin.save_document(ctx.doc)
    if os.path.abspath(path) == os.path.abspath(ctx.doc.path):
        return
    shutil.copyfile(ctx.doc.path, path)
    ctx.engine.plugin.close_document(ctx.doc, ask=False)
    ctx.engine.plugin.open_document(path)
    ctx.msg('Guardado como %s' % path)


@command('SAVEALL', ['GUARDARTODO'], undo=False, needs_doc=False, es='GUARDARTODO')
def SAVEALL(ctx):
    for d in ctx.engine.plugin.documents:
        ctx.engine.plugin.save_document(d)
    ctx.msg('%d dibujos guardados.' % len(ctx.engine.plugin.documents))


@command('CLOSE', ['CERRAR'], undo=False, repeatable=False, es='CERRAR', note='Quita el dibujo actual del proyecto de QGIS (el archivo se conserva).')
def CLOSE(ctx):
    ctx.engine.plugin.close_document(ctx.doc)


@command('CLOSEALL', ['CERRARTODO'], undo=False, needs_doc=False, es='CERRARTODO')
def CLOSEALL(ctx):
    for d in list(ctx.engine.plugin.documents):
        ctx.engine.plugin.close_document(d)


@command('QUIT', ['EXIT', 'SALIR', 'FIN'], status=QGIS, undo=False, needs_doc=False, es='SALIR',
         note='Guarda los dibujos; cierre QGIS con su menú Proyecto > Salir.')
def QUIT(ctx):
    for d in ctx.engine.plugin.documents:
        ctx.engine.plugin.save_document(d)
    ctx.msg('Dibujos guardados. Para salir de QGIS use Proyecto > Salir de QGIS (Ctrl+Q).')


@command('DRAWINGS', ['DIBUJOS', 'FILETAB'], undo=False, needs_doc=False, es='DIBUJOS',
         note='Lista los dibujos abiertos y cambia el dibujo actual (como las fichas de archivo de AutoCAD).')
def DRAWINGS(ctx):
    docs = ctx.engine.plugin.documents
    if not docs:
        ctx.msg('No hay dibujos abiertos.')
        return
    for i, d in enumerate(docs):
        ctx.msg('%d %s %s' % (i + 1, '*' if d is ctx.doc else ' ', d.path))
    n = yield GetNumber('Número del dibujo que desea hacer actual', integer=True, minimum=1, allow_none=True)
    if n and n <= len(docs):
        ctx.engine.plugin.set_current(docs[n - 1])


def export_dxf(ctx, path, ents=None):
    target = path
    if path.lower().endswith('.dwg'):
        target = os.path.join(tempfile.mkdtemp(prefix='qpc_'), os.path.splitext(os.path.basename(path))[0] + '.dxf')
    ents = ents if ents is not None else [e for e in ctx.doc.entities(visible_only=False)
                                          if not e.a.get('grupo', '').startswith('BEDIT:')]
    n = DXF.write(target, ctx.doc, ents)
    if path.lower().endswith('.dwg'):
        out = convert_dwg(target, 'DWG')
        shutil.copyfile(out, path)
    ctx.msg('%d entidades escritas en %s' % (n, path))


@command('EXPORT', ['EXPORTAR', 'EXP', 'DXFOUT'], undo=False, es='EXPORTAR',
         note='DXF (AutoCAD), DWG (con ODA), PDF/PNG/SVG (como TRAZAR), Shapefile, GeoJSON o KML de las entidades.')
def EXPORT(ctx):
    path, flt = _dlg().getSaveFileName(ctx.dialog_parent(), 'Exportar datos', ctx.engine.plugin.default_folder(),
                                       'AutoCAD DXF (*.dxf);;AutoCAD DWG (*.dwg);;PDF (*.pdf);;Imagen PNG (*.png);;SVG (*.svg);;'
                                       'Shapefile (*.shp);;GeoJSON (*.geojson);;KML (*.kml)')
    if not path:
        return
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.dxf', '.dwg'):
        k = yield GetKeyword('Exportar', options=['Todo', 'Designar objetos'], default='Todo')
        ents = None
        if str(k).startswith('D'):
            ents = yield from ctx.select()
        export_dxf(ctx, path, ents)
    elif ext in ('.pdf', '.png', '.svg'):
        from .output import quick_export
        quick_export(ctx, path)
    else:
        drv = {'.shp': 'ESRI Shapefile', '.geojson': 'GeoJSON', '.kml': 'KML'}.get(ext, 'GPKG')
        base = os.path.splitext(path)[0]
        for key, lyr in ctx.doc.layers.items():
            o = QgsVectorFileWriter.SaveVectorOptions()
            o.driverName = drv
            out = '%s_%s%s' % (base, {'lin': 'lineas', 'pol': 'poligonos', 'pto': 'puntos'}[key], ext)
            QgsVectorFileWriter.writeAsVectorFormatV3(lyr, out, QgsProject.instance().transformContext(), o)
        ctx.msg('Exportado a %s_*%s' % (base, ext))


@command('ETRANSMIT', ['ETRANSMITIR'], undo=False, es='ETRANSMITIR',
         note='Empaqueta en un ZIP el dibujo, su DXF, las referencias externas y las imágenes adjuntas.')
def ETRANSMIT(ctx):
    path, _ = _dlg().getSaveFileName(ctx.dialog_parent(), 'Crear paquete de transmisión',
                                     os.path.splitext(ctx.doc.path)[0] + '.zip', 'ZIP (*.zip)')
    if not path:
        return
    ctx.engine.plugin.save_document(ctx.doc)
    tmp = os.path.join(tempfile.mkdtemp(prefix='qpc_'), os.path.splitext(os.path.basename(ctx.doc.path))[0] + '.dxf')
    DXF.write(tmp, ctx.doc, list(ctx.doc.entities(visible_only=False)))
    files = [ctx.doc.path, tmp]
    for x in (ctx.doc.meta.get('xrefs') or {}).values():
        if os.path.exists(x.get('path', '')):
            files.append(x['path'])
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, os.path.basename(f))
        z.writestr('LEAME.txt', 'Paquete creado por QPlans-CAD.\n'
                                'El .gpkg se abre en QGIS con el complemento QPlans-CAD.\n'
                                'El .dxf se abre en AutoCAD y otros programas CAD.\n')
    ctx.msg('Paquete creado: %s (%d archivos)' % (path, len(files) + 1))


@command('DWGPROPS', ['PROPSDIB'], es='PROPSDIB', note='Título, asunto, autor, palabras clave y comentarios.')
def DWGPROPS(ctx):
    from ..ui.dialogs import PropsDialog
    dlg = PropsDialog(ctx.dialog_parent(), dict(ctx.doc.meta.get('props') or {}), ctx.doc)
    if dlg.run():
        ctx.doc.set_meta('props', dlg.values())


@command('UNITS', ['UN', 'UNIDADES', 'DDUNITS'], es='UNIDADES',
         note='Tipo y precisión de longitudes y ángulos, dirección de 0°, sentido horario y unidades de inserción.')
def UNITS(ctx):
    from ..ui.dialogs import UnitsDialog
    dlg = UnitsDialog(ctx.dialog_parent(), {k: ctx.var(k) for k in ('LUNITS', 'LUPREC', 'AUNITS', 'AUPREC', 'ANGBASE', 'ANGDIR',
                                                                     'INSUNITS', 'LENUNIT')})
    if dlg.run():
        for k, v in dlg.values().items():
            ctx.set_var(k, v)


@command('AUDIT', ['REVISION', 'REVISIÓN'], es='REVISIÓN', note='Busca y corrige geometrías no válidas, entidades sin capa y referencias huérfanas.')
def AUDIT(ctx):
    k = yield GetKeyword('¿Corregir los errores detectados?', options=['Sí', 'No'], default='No')
    fix = str(k).startswith('S')
    errs = 0
    names = {l['nombre'] for l in ctx.doc.cad_layers()}
    ins = ctx.doc.meta.get('inserciones') or {}
    live = set()
    for e in list(ctx.doc.entities(visible_only=False)):
        if e.a.get('inst'):
            live.add(e.a['inst'])
        if e.geom is None or e.geom.isEmpty():
            errs += 1
            ctx.msg('Entidad %s (%s): geometría vacía' % (e.uid, e.kind))
            if fix:
                ctx.delete([e])
            continue
        if e.key == 'pol' and not e.geom.isGeosValid():
            errs += 1
            ctx.msg('Entidad %s (%s): polígono no válido' % (e.uid, e.kind))
            if fix:
                ctx.update(e, e.geom.makeValid())
        if e.a['capa'] not in names:
            errs += 1
            ctx.msg('Entidad %s: capa "%s" inexistente' % (e.uid, e.a['capa']))
            if fix:
                ctx.doc.ensure_layer(e.a['capa'])
                names.add(e.a['capa'])
    orphans = [k2 for k2 in ins if k2 not in live]
    if orphans:
        errs += len(orphans)
        ctx.msg('%d registros de inserción sin objetos.' % len(orphans))
        if fix:
            ctx.doc.set_meta('inserciones', {k2: v for k2, v in ins.items() if k2 in live})
    ctx.msg('Total de errores encontrados: %d, %s' % (errs, 'corregidos' if fix else 'sin corregir'))


@command('RECOVER', ['RECUPERAR', 'DRAWINGRECOVERY'], undo=False, needs_doc=False, es='RECUPERAR',
         note='Abre un dibujo y ejecuta REVISIÓN corrigiendo errores.')
def RECOVER(ctx):
    path, _ = _dlg().getOpenFileName(ctx.dialog_parent(), 'Recuperar dibujo', ctx.engine.plugin.default_folder(), DRAWING_FILTER)
    if path:
        open_any(ctx, path)
        ctx.engine.run_script('AUDIT\nS\n')


@command('PURGE', ['LIMPIA', 'PU', 'LIMPIAR'], es='LIMPIA',
         note='Elimina capas, bloques, tipos de línea, estilos de texto y grupos que no se usan.')
def PURGE(ctx):
    k = yield GetKeyword('Indique tipo de objetos sin usar que desea limpiar',
                         options=['Bloques', 'Capas', 'TIpos de línea', 'Estilos de texto', 'Grupos', 'Todo'], default='Todo')
    k = str(k)
    doc = ctx.doc
    ents = list(doc.entities(visible_only=False))
    used_layers = {e.a['capa'] for e in ents} | {'0', doc.current_layer}
    used_blocks = {e.a['bloque'] for e in ents if e.a.get('bloque')}
    used_lt = {e.a['tipo_linea'] for e in ents} | {l['tipo_linea'] for l in doc.cad_layers()} | {'Continuous'}
    used_st = {e.a['estilo'] for e in ents if e.a.get('estilo')} | {'Standard', ctx.var('TEXTSTYLE', 'Standard')}
    used_gr = {e.a['grupo'] for e in ents if e.a.get('grupo')}
    removed = []
    if k in ('CAPAS', 'TODO'):
        keep = [l for l in doc.cad_layers() if l['nombre'] in used_layers]
        removed += ['capa ' + l['nombre'] for l in doc.cad_layers() if l['nombre'] not in used_layers]
        doc.set_meta('capas', keep)
    if k in ('BLOQUES', 'TODO'):
        b = dict(doc.meta.get('bloques') or {})
        for n in [n for n in b if n not in used_blocks]:
            removed.append('bloque ' + n)
            b.pop(n)
        doc.set_meta('bloques', b)
    if k in ('TIPOS DE LÍNEA', 'TODO'):
        lt = dict(doc.meta.get('tipos_linea') or {})
        for n in [n for n in lt if n not in used_lt]:
            removed.append('tipo de línea ' + n)
            lt.pop(n)
        doc.set_meta('tipos_linea', lt)
    if k in ('ESTILOS DE TEXTO', 'TODO'):
        st = dict(doc.meta.get('estilos_texto') or {})
        for n in [n for n in st if n not in used_st]:
            removed.append('estilo ' + n)
            st.pop(n)
        doc.set_meta('estilos_texto', st)
    if k in ('GRUPOS', 'TODO'):
        g = {n: v for n, v in (doc.meta.get('grupos') or {}).items() if v.get('id') in used_gr}
        removed += ['grupo ' + n for n in (doc.meta.get('grupos') or {}) if n not in g]
        doc.set_meta('grupos', g)
    for r in removed:
        ctx.msg('Eliminando %s.' % r)
    ctx.msg('%d elementos limpiados.' % len(removed))
    doc.dirty_style = True


# ------------------------------------------------------------------ referencias externas y adjuntos
@command('ATTACH', ['ADJUNTAR', 'IMAGEATTACH', 'IMAGE', 'IM', 'PDFATTACH', 'DGNATTACH', 'DWFATTACH', 'POINTCLOUDATTACH'],
         status=QGIS, undo=False, es='ADJUNTAR',
         note='Añade al proyecto de QGIS una imagen, PDF georreferenciado, nube de puntos, capa vectorial u otro dibujo.')
def ATTACH(ctx):
    path, _ = _dlg().getOpenFileName(ctx.dialog_parent(), 'Seleccionar archivo de referencia', ctx.engine.plugin.default_folder(),
                                     'Todos los admitidos (*.gpkg *.dxf *.dwg *.tif *.tiff *.jpg *.jpeg *.png *.pdf *.ecw *.las *.laz '
                                     '*.shp *.geojson);;Todos (*.*)')
    if path:
        yield from attach_file(ctx, path)


def attach_file(ctx, path):
    ext = os.path.splitext(path)[1].lower()
    name = os.path.splitext(os.path.basename(path))[0]
    prj = QgsProject.instance()
    if ext in ('.gpkg', '.dxf', '.dwg'):
        src = path
        if ext == '.dwg':
            src = convert_dwg(path, 'DXF')
        if ext == '.gpkg':
            lyrs = [QgsVectorLayer('%s|layername=%s' % (path, t), '%s (%s)' % (name, t), 'ogr')
                    for t in ('QP_Poligonos', 'QP_Lineas', 'QP_Puntos')]
            lyrs = [l for l in lyrs if l.isValid()]
        else:
            lyrs = [QgsVectorLayer('%s|layername=entities|geometrytype=%s' % (src, gt), '%s (%s)' % (name, gt), 'ogr')
                    for gt in ('Polygon', 'LineString', 'Point')]
            lyrs = [l for l in lyrs if l.isValid() and l.featureCount() > 0]
        ensure(lyrs, 'No se pudo cargar %s' % path)
        root = prj.layerTreeRoot()
        grp = root.addGroup('Ref. externa: %s' % name)
        for l in lyrs:
            prj.addMapLayer(l, False)
            grp.addLayer(l)
            l.setReadOnly(True)
        if ext == '.gpkg':
            _style_xref(path, lyrs)
        x = dict(ctx.doc.meta.get('xrefs') or {})
        x[name] = {'path': path, 'tipo': 'Superponer', 'capas': [l.id() for l in lyrs]}
        ctx.doc.set_meta('xrefs', x)
        ctx.msg('Referencia externa "%s" enlazada (solo lectura). Para editarla ábrala con OPEN.' % name)
    else:
        if ext in ('.las', '.laz'):
            from qgis.core import QgsPointCloudLayer
            lyr = QgsPointCloudLayer(path, name, 'pdal')
        else:
            lyr = QgsRasterLayer(path, name)
        ensure(lyr.isValid(), 'QGIS no pudo leer %s' % path)
        if not lyr.crs().isValid() or (ext in ('.jpg', '.jpeg', '.png') and not os.path.exists(os.path.splitext(path)[0] + '.wld')
                                         and not os.path.exists(path + '.aux.xml')):
            ctx.msg('La imagen no tiene georreferencia: se coloca en su tamaño de píxel. Use el Georreferenciador de '
                    'QGIS (Capa > Georreferenciador) para escalarla y situarla.')
        prj.addMapLayer(lyr)
        x = dict(ctx.doc.meta.get('xrefs') or {})
        x[name] = {'path': path, 'tipo': 'Imagen', 'capas': [lyr.id()]}
        ctx.doc.set_meta('xrefs', x)
    yield from ()  # generador sin preguntas (se usa con yield from)


def _style_xref(path, lyrs):
    """Aplica a las capas de otro dibujo el estilo CAD de ese dibujo."""
    try:
        from ..core.document import CadDocument
        from ..core import styling
        roles = {'QP_Poligonos': 'pol', 'QP_Lineas': 'lin', 'QP_Puntos': 'pto'}
        with CadDocument.reading(path) as other:
            styling.apply(other)
            for l in lyrs:
                for t, key in roles.items():
                    if t in l.source():
                        l.setRenderer(other.layers[key].renderer().clone())
                        if other.layers[key].labeling():
                            l.setLabeling(other.layers[key].labeling().clone())
                            l.setLabelsEnabled(True)
                        l.setOpacity(0.7)
    except Exception:
        ignorado('commands.files._style_xref')


@command('XATTACH', ['XA', 'REFX', 'XREF', 'XR', 'EXTERNALREFERENCES', 'REFEXTERNAS', 'XOPEN', 'XBIND', 'XCLIP', 'CLASSICXREF'],
         status=PARTIAL, undo=False, es='REFEXTERNAS',
         note='Enlaza otro dibujo (.gpkg/.dxf/.dwg) como capas de solo lectura; lista, recarga, desenlaza o abre las referencias.')
def XATTACH(ctx):
    x = dict(ctx.doc.meta.get('xrefs') or {})
    for n, v in x.items():
        ctx.msg('  %-20s %-10s %s' % (n, v.get('tipo'), v.get('path')))
    k = yield GetKeyword('Indique una opción', options=['Enlazar', 'Desenlazar', 'Recargar', 'Abrir', 'Unir'], default='Enlazar')
    k = str(k)
    if k == 'ENLAZAR':
        return (yield from ATTACH(ctx))
    name = yield GetString('Nombre de la referencia', default=next(iter(x), ''))
    ref = x.get(name)
    ensure(ref, 'No existe la referencia "%s".' % name)
    prj = QgsProject.instance()
    if k == 'DESENLAZAR':
        for lid in ref.get('capas', []):
            if prj.mapLayer(lid):
                prj.removeMapLayer(lid)
        grp = prj.layerTreeRoot().findGroup('Ref. externa: %s' % name)
        if grp:
            prj.layerTreeRoot().removeChildNode(grp)
        x.pop(name)
        ctx.doc.set_meta('xrefs', x)
    elif k == 'RECARGAR':
        for lid in ref.get('capas', []):
            l = prj.mapLayer(lid)
            if l:
                l.reload()
                l.triggerRepaint()
    elif k == 'ABRIR':
        open_any(ctx, ref['path'])
    elif k == 'UNIR':
        ext = os.path.splitext(ref['path'])[1].lower()
        ensure(ext in ('.dxf', '.dwg', '.gpkg'), 'Solo se pueden unir dibujos.')
        if ext == '.gpkg':
            from ..core.document import CadDocument
            items = []
            with CadDocument.reading(ref['path']) as other:
                for e in other.entities(visible_only=False):
                    a = {kk: v for kk, v in e.a.items() if kk not in ('uid', 'orden')}
                    a['_key'] = e.key
                    items.append((e.kind, e.geom, a))
                other_layers = list(other.cad_layers())
            for l in other_layers:
                ctx.doc.ensure_layer(l['nombre'], l['color'])
            ctx.doc.begin('UNIR')
            try:
                ctx.add_many(items)
            finally:
                ctx.doc.end()
        else:
            ctx.doc.begin('UNIR')
            try:
                import_dxf(ctx, ref['path'] if ext == '.dxf' else convert_dwg(ref['path'], 'DXF'))
            finally:
                ctx.doc.end()
        for lid in ref.get('capas', []):
            if prj.mapLayer(lid):
                prj.removeMapLayer(lid)
        x.pop(name)
        ctx.doc.set_meta('xrefs', x)
        ctx.msg('Referencia "%s" unida al dibujo.' % name)


@command('ADCENTER', ['ADC', 'DESIGNCENTER', 'DC', 'CENTRODISEÑO'], status=PARTIAL, es='CENTRODISEÑO',
         note='Trae capas, bloques, estilos de texto y tipos de línea de otro dibujo .gpkg.')
def ADCENTER(ctx):
    path, _ = _dlg().getOpenFileName(ctx.dialog_parent(), 'Dibujo de origen', ctx.engine.plugin.default_folder(),
                                     'Dibujo QPlans-CAD (*.gpkg)')
    if not path:
        return
    from ..core.document import CadDocument
    with CadDocument.reading(path) as other:     # se lee todo antes de preguntar: el archivo no queda abierto
        other_layers = list(other.cad_layers())
        other_meta = {key: dict(other.meta.get(key) or {}) for key in ('bloques', 'estilos_texto', 'tipos_linea')}
    k = yield GetKeyword('¿Qué desea traer?', options=['Capas', 'Bloques', 'Estilos de texto', 'Tipos de línea', 'Todo'], default='Todo')
    k = str(k)
    n = 0
    if k in ('CAPAS', 'TODO'):
        for l in other_layers:
            if not ctx.doc.cad_layer(l['nombre']):
                caps = list(ctx.doc.cad_layers()) + [dict(l)]
                ctx.doc.set_meta('capas', caps)
                n += 1
    for key, cond in (('bloques', 'BLOQUES'), ('estilos_texto', 'ESTILOS DE TEXTO'), ('tipos_linea', 'TIPOS DE LÍNEA')):
        if k in (cond, 'TODO'):
            cur = dict(ctx.doc.meta.get(key) or {})
            for name, v in other_meta[key].items():
                if name not in cur:
                    cur[name] = v
                    n += 1
            ctx.doc.set_meta(key, cur)
    ctx.doc.dirty_style = True
    ctx.msg('%d definiciones copiadas de %s.' % (n, os.path.basename(path)))


@command('GEOGRAPHICLOCATION', ['GEO', 'UBICACIONGEOGRAFICA', 'GEOMAP'], status=QGIS, undo=False, es='UBICACIÓNGEOGRÁFICA',
         note='El dibujo ya está georreferenciado por su SRC. Este comando cambia el SRC del dibujo o añade un mapa base OpenStreetMap.')
def GEOGRAPHICLOCATION(ctx):
    ctx.msg('SRC del dibujo: %s (%s)' % (ctx.doc.crs.authid(), ctx.doc.crs.description()))
    k = yield GetKeyword('Indique una opción', options=['Mapa base', 'Cambiar SRC', 'Salir'], default='Mapa base')
    if str(k) == 'MAPA BASE':
        add_basemap()
        ctx.msg('Mapa base OpenStreetMap añadido. Requiere conexión a Internet.')
    elif str(k) == 'CAMBIAR SRC':
        from qgis.gui import QgsProjectionSelectionDialog
        from ..compat import exec_dialog, accepted
        dlg = QgsProjectionSelectionDialog(ctx.dialog_parent())
        dlg.setCrs(ctx.doc.crs)
        ok, crs = accepted(exec_dialog(dlg)), dlg.crs()
        dlg.deleteLater()
        if ok:
            for lyr in ctx.doc.layers.values():
                lyr.setCrs(crs)
            ctx.doc.set_meta('crs', crs.authid())
            ctx.msg('SRC asignado (sin reproyectar coordenadas): %s' % crs.authid())


def add_basemap():
    prj = QgsProject.instance()
    for l in prj.mapLayers().values():
        if 'tile.openstreetmap.org' in l.source():
            return l
    uri = 'type=xyz&url=https://tile.openstreetmap.org/%7Bz%7D/%7Bx%7D/%7By%7D.png&zmax=19&zmin=0'
    lyr = QgsRasterLayer(uri, 'OpenStreetMap', 'wms')
    if lyr.isValid():
        prj.addMapLayer(lyr, False)
        prj.layerTreeRoot().addLayer(lyr)
    return lyr


@command('PDFIMPORT', ['IMPORTARPDF'], status=PARTIAL, es='IMPORTARPDF',
         note='Si el PDF es vectorial y GDAL lo lee como vector se importa su geometría; si no, se adjunta como imagen.')
def PDFIMPORT(ctx):
    path, _ = _dlg().getOpenFileName(ctx.dialog_parent(), 'PDF', ctx.engine.plugin.default_folder(), 'PDF (*.pdf)')
    if not path:
        return
    lyr = QgsVectorLayer(path, 'pdf', 'ogr')
    if lyr.isValid() and lyr.featureCount() > 0:
        n = import_vector(ctx, path)
        ctx.msg('%d objetos importados del PDF.' % n)
    else:
        yield from attach_file(ctx, path)


@command('MARKUPIMPORT', ['IMPORTARMARCAS', 'MARKUP', 'MARKUPASSIST'], status=INFO, undo=False, es='IMPORTARMARCAS',
         note='Adjunte el PDF o la imagen con marcas (ATTACH) y dibuje encima en una capa "Revisiones".')
def MARKUPIMPORT(ctx):
    ctx.msg('En AutoCAD importa marcas de revisión hechas sobre un PDF. En QPlans-CAD: ATTACH para adjuntar el PDF '
            'como imagen, LAYER para crear la capa "Revisiones" y REVCLOUD para señalar los cambios.')


@command('DATAEXTRACTION', ['EXTRACCIONDATOS', 'DX', 'EATTEXT'], status=PARTIAL, undo=False, es='EXTRACCIÓNDATOS',
         note='Exporta a CSV las propiedades de los objetos (tipo, capa, longitud, área, texto, bloque y atributos).')
def DATAEXTRACTION(ctx):
    ents = yield from ctx.select('Designe objetos (Intro = todo el dibujo)')
    if not ents:
        ents = list(ctx.doc.entities())
    path, _ = _dlg().getSaveFileName(ctx.dialog_parent(), 'Extracción de datos', ctx.engine.plugin.default_folder(), 'CSV (*.csv)')
    if not path:
        return
    import csv
    from ._util import poly_from_closed
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(['tipo', 'capa', 'color', 'longitud', 'area', 'x', 'y', 'texto', 'bloque', 'atributo', 'uid'])
        for e in ents:
            c = e.geom.centroid().asPoint() if not e.geom.isEmpty() else QgsPointXY(0, 0)
            g = poly_from_closed(e) if e.key == 'lin' else (e.geom if e.key == 'pol' else None)
            area = g.area() if g is not None and not g.isEmpty() else ''
            w.writerow([E.KIND_NAMES.get(e.kind, e.kind), e.a['capa'], e.a['color'],
                        round(e.geom.length(), 6) if e.key != 'pto' else '', round(area, 6) if area != '' else '',
                        round(c.x(), 6), round(c.y(), 6), e.a.get('texto') or '', e.a.get('bloque') or '',
                        e.d.get('tag', '') if e.kind == 'ATTRIB' else '', e.uid])
    ctx.msg('%d filas escritas en %s' % (len(ents), path))


@command('HYPERLINK', ['HIPERVINCULO', 'HIPERVÍNCULO'], es='HIPERVÍNCULO', note='Ctrl+K. Abrir con Ctrl+clic o con el comando HYPERLINKOPEN.')
def HYPERLINK(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    url = yield GetString('Dirección URL o ruta de archivo', default=ents[0].a.get('url') or '', spaces=True)
    for e in ents:
        ctx.update(e, None, url=url or '')


@command('HYPERLINKOPEN', ['ABRIRHIPERVINCULO'], undo=False, es='ABRIRHIPERVÍNCULO')
def HYPERLINKOPEN(ctx):
    r = yield from ctx.entity('Designe objeto con hipervínculo', filt=lambda e: bool(e.a.get('url')))
    if r:
        from qgis.PyQt.QtGui import QDesktopServices
        from qgis.PyQt.QtCore import QUrl
        u = r[0].a['url']
        QDesktopServices.openUrl(QUrl.fromLocalFile(u) if os.path.exists(u) else QUrl(u))
