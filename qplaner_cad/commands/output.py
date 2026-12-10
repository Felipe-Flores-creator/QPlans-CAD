"""Salida: TRAZAR, CONFIGPAG, PUBLICAR, EXPORTARPDF, presentaciones y ventanas gráficas.

Las presentaciones de AutoCAD equivalen a las composiciones de impresión de
QGIS: una hoja con uno o varios elementos de mapa (ventanas gráficas), un
cajetín y la escala fijada.
"""
import datetime
import os

from qgis.core import (QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemMap, QgsLayoutItemPage, QgsLayoutItemScaleBar,
                       QgsLayoutItemShape, QgsLayoutPoint, QgsLayoutSize, QgsPrintLayout, QgsProject, QgsRectangle,
                       QgsUnitTypes, QgsPointXY)

from . import command, alias, FULL, PARTIAL, INFO, QGIS
from ._util import is_kw, ensure
from ..engine.requests import GetPoint, GetCorner, GetKeyword, GetString

PAPERS = {'A4': (297, 210), 'A3': (420, 297), 'A2': (594, 420), 'A1': (841, 594), 'A0': (1189, 841),
          'Carta': (279.4, 215.9), 'Oficio': (330.2, 215.9), 'Tabloide': (431.8, 279.4)}

DEFAULT_PAGE = {'papel': 'A3', 'orient': 'Horizontal', 'escala': 'Ajustar', 'area': 'Extensión', 'margen': 10.0,
                'mono': False, 'grosores': True, 'cajetin': True, 'sello': False, 'dpi': 300, 'r': None}


def page_settings(doc):
    p = dict(DEFAULT_PAGE)
    p.update(doc.meta.get('pagina') or {})
    return p


def Qgis_mm():
    from qgis.core import Qgis
    return Qgis.LayoutUnit.Millimeters


def _scale_den(s):
    try:
        a, b = str(s).split(':')
        k = float(b) / float(a)
        return k if k > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def plot_area(ctx, st):
    a = st['area']
    if a == 'Ventana' and st.get('r'):
        return QgsRectangle(*st['r'])
    if a == 'Pantalla':
        return QgsRectangle(ctx.canvas.extent())
    if a == 'Límites':
        return QgsRectangle(QgsPointXY(*ctx.var('LIMMIN')), QgsPointXY(*ctx.var('LIMMAX')))
    ext = ctx.doc.extent()
    if ext is None or ext.isNull():
        return QgsRectangle(ctx.canvas.extent())
    return ext


def sync_annotation_scale(ctx, st):
    """Trazado a escala fija: la escala de anotación pasa a ser la del trazado, así los textos y cotas
    anotativos salen con su tamaño de papel."""
    from ..core import anno as A
    den = _scale_den(st.get('escala'))
    if not den or abs((A.scale_factor(ctx.var('CANNOSCALE', '1:1')) or 0) - den) < 1e-9:
        return
    if not A.has_annotative(ctx.doc):
        return
    text, _k, n = A.set_scale(ctx.doc, A.scale_text(den))
    ctx.msg('Escala de anotación ajustada a %s, la del trazado: %d objeto(s) anotativo(s) reajustado(s).' % (text, n))


def build_layout(ctx, st, name=None, rect=None):
    """Crea (o reemplaza) una composición de QGIS con la configuración de página."""
    sync_annotation_scale(ctx, st)
    prj = QgsProject.instance()
    mgr = prj.layoutManager()
    name = name or 'QPlaner - %s' % ctx.doc.name
    old = mgr.layoutByName(name)
    if old:
        mgr.removeLayout(old)
    lay = QgsPrintLayout(prj)
    lay.initializeDefaults()
    lay.setName(name)
    w, h = PAPERS.get(st['papel'], PAPERS['A3'])
    if st['orient'] == 'Vertical':
        w, h = min(w, h), max(w, h)
    else:
        w, h = max(w, h), min(w, h)
    page = lay.pageCollection().page(0)
    page.setPageSize(QgsLayoutSize(w, h, Qgis_mm()))
    m = float(st['margen'])
    tb_h = 30.0 if st['cajetin'] else 0.0
    mp = QgsLayoutItemMap(lay)
    mp.attemptMove(QgsLayoutPoint(m, m, Qgis_mm()))
    mp.attemptResize(QgsLayoutSize(w - 2 * m, h - 2 * m - tb_h, Qgis_mm()))
    mp.setFrameEnabled(True)
    mp.setLayers([ctx.doc.layers[k] for k in ('pto', 'lin', 'pol')] +
                 [l for l in prj.layerTreeRoot().checkedLayers() if l not in ctx.doc.layers.values()])
    mp.setKeepLayerSet(False)
    lay.addLayoutItem(mp)
    r = rect or plot_area(ctx, st)
    mp.zoomToExtent(r)
    den = _scale_den(st['escala'])
    if den:
        # las unidades del dibujo se consideran metros si el SRC es proyectado (1:50 = 1 m -> 20 mm)
        mp.setScale(den)
        mp.setExtent(_centered(mp, r))
    if st['cajetin']:
        _title_block(ctx, lay, m, h - m - tb_h, w - 2 * m, tb_h, mp)
    if st.get('sello'):
        lb = QgsLayoutItemLabel(lay)
        lb.setText('%s  -  %s  -  %s' % (ctx.doc.path, datetime.datetime.now().strftime('%d/%m/%Y %H:%M'),
                                       os.environ.get('USERNAME', '')))
        lb.attemptMove(QgsLayoutPoint(m, h - 4, Qgis_mm()))
        lb.attemptResize(QgsLayoutSize(w - 2 * m, 4, Qgis_mm()))
        lay.addLayoutItem(lb)
    mgr.addLayout(lay)
    return lay, mp


def _centered(mp, r):
    e = mp.extent()
    c = r.center()
    return QgsRectangle(c.x() - e.width() / 2, c.y() - e.height() / 2, c.x() + e.width() / 2, c.y() + e.height() / 2)


def _title_block(ctx, lay, x, y, w, h, mp):
    mp.setId('mapa')
    box = QgsLayoutItemShape(lay)
    box.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    box.attemptMove(QgsLayoutPoint(x, y, Qgis_mm()))
    box.attemptResize(QgsLayoutSize(w, h, Qgis_mm()))
    lay.addLayoutItem(box)
    props = ctx.doc.meta.get('props') or {}
    cols = [('PROYECTO', props.get('titulo') or ctx.doc.name, 0.40), ('AUTOR', props.get('autor', ''), 0.20),
            ('FECHA', datetime.date.today().strftime('%d/%m/%Y'), 0.15),
            ('ESCALA', "[% '1:' || format_number(map_get(item_variables('mapa'), 'map_scale'), 0) %]", 0.15),
            ('LÁMINA', props.get('lamina', '1/1'), 0.10)]
    cx = x
    for title, val, frac in cols:
        cw = w * frac
        lb = QgsLayoutItemLabel(lay)
        lb.setText('%s\n%s' % (title, val))
        lb.attemptMove(QgsLayoutPoint(cx + 2, y + 2, Qgis_mm()))
        lb.attemptResize(QgsLayoutSize(cw - 4, h - 4, Qgis_mm()))
        lay.addLayoutItem(lb)
        if cx > x:
            sep = QgsLayoutItemShape(lay)
            sep.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
            sep.attemptMove(QgsLayoutPoint(cx, y, Qgis_mm()))
            sep.attemptResize(QgsLayoutSize(0.01, h, Qgis_mm()))
            lay.addLayoutItem(sep)
        cx += cw


def export_layout(ctx, lay, path, st):
    doc = ctx.doc
    restore = None
    if st.get('mono'):
        restore = int(doc.var('PLOTMONO', 0))
        doc.set_var('PLOTMONO', 1)
        doc.dirty_style = True
        doc.refresh()
    lw_restore = None
    if not st.get('grosores', True):
        lw_restore = int(doc.var('LWDISPLAY', 1))
        doc.set_var('LWDISPLAY', 0)
        doc.dirty_style = True
        doc.refresh()
    try:
        ex = QgsLayoutExporter(lay)
        ext = os.path.splitext(path)[1].lower()
        if ext == '.pdf':
            s = QgsLayoutExporter.PdfExportSettings()
            s.dpi = int(st.get('dpi', 300))
            res = ex.exportToPdf(path, s)
        elif ext == '.svg':
            res = ex.exportToSvg(path, QgsLayoutExporter.SvgExportSettings())
        else:
            s = QgsLayoutExporter.ImageExportSettings()
            s.dpi = int(st.get('dpi', 300))
            res = ex.exportToImage(path, s)
    finally:
        if restore is not None:
            doc.set_var('PLOTMONO', restore)
            doc.dirty_style = True
            doc.refresh()
        if lw_restore is not None:
            doc.set_var('LWDISPLAY', lw_restore)
            doc.dirty_style = True
            doc.refresh()
    ok = res == QgsLayoutExporter.ExportResult.Success
    ctx.msg(('Trazado creado: %s' % path) if ok else ('No se pudo trazar (código %s).' % res))
    return ok


def quick_export(ctx, path):
    st = page_settings(ctx.doc)
    st['area'] = 'Pantalla'
    st['cajetin'] = False
    lay, _ = build_layout(ctx, st, 'QPlaner - exportación')
    try:
        export_layout(ctx, lay, path, st)
    finally:
        QgsProject.instance().layoutManager().removeLayout(lay)


@command('PLOT', ['PRINT', 'TRAZAR', 'IMPRIMIR', 'PLOTTERMANAGER'], undo=False, es='TRAZAR',
         note='Papel, orientación, área (Extensión, Pantalla, Ventana, Límites), escala, monocromo (estilo de trazado '
              'monochrome.ctb), grosores, cajetín y sello. Salida PDF, PNG, SVG o composición de QGIS para imprimir.')
def PLOT(ctx):
    from ..ui.dialogs import PlotDialog
    st = page_settings(ctx.doc)
    dlg = PlotDialog(ctx.dialog_parent(), st, list(PAPERS))
    if not dlg.run():
        return
    st = dlg.values()
    if st['area'] == 'Ventana':
        a = yield GetPoint('Precise primera esquina del área de trazado')
        b = yield GetCorner('Precise esquina opuesta', base=a)
        st['r'] = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
    ctx.doc.set_meta('pagina', st)
    lay, _ = build_layout(ctx, st)
    if dlg.destination == 'composicion':
        ctx.iface.openLayoutDesigner(lay)
        ctx.msg('Composición "%s" abierta: imprima con Composición > Imprimir (Ctrl+P).' % lay.name())
        return
    from qgis.PyQt.QtWidgets import QFileDialog
    ext = {'pdf': 'PDF (*.pdf)', 'png': 'Imagen PNG (*.png)', 'svg': 'SVG (*.svg)'}[dlg.destination]
    path, _ = QFileDialog.getSaveFileName(ctx.dialog_parent(), 'Guardar trazado',
                                          os.path.splitext(ctx.doc.path)[0] + '.' + dlg.destination, ext)
    if path:
        export_layout(ctx, lay, path, st)


@command('PAGESETUP', ['CONFIGPAG', 'PAGESETUPMANAGER'], undo=True, es='CONFIGPAG', note='Guarda la configuración de página usada por TRAZAR.')
def PAGESETUP(ctx):
    from ..ui.dialogs import PlotDialog
    dlg = PlotDialog(ctx.dialog_parent(), page_settings(ctx.doc), list(PAPERS), setup_only=True)
    if dlg.run():
        ctx.doc.set_meta('pagina', dlg.values())


@command('EXPORTPDF', ['EXPORTARPDF'], undo=False, es='EXPORTARPDF')
def EXPORTPDF(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getSaveFileName(ctx.dialog_parent(), 'Exportar a PDF', os.path.splitext(ctx.doc.path)[0] + '.pdf',
                                          'PDF (*.pdf)')
    if path:
        st = page_settings(ctx.doc)
        lay, _ = build_layout(ctx, st)
        export_layout(ctx, lay, path, st)


@command('PREVIEW', ['PRELIMINAR', 'PRE'], undo=False, es='PRELIMINAR', note='Abre la composición en el diseñador de QGIS.')
def PREVIEW(ctx):
    lay, _ = build_layout(ctx, page_settings(ctx.doc))
    ctx.iface.openLayoutDesigner(lay)


@command('PUBLISH', ['PUBLICAR', 'BATCHPLOT'], undo=False, es='PUBLICAR',
         note='Un PDF de varias hojas: una por cada vista guardada (VIEW) o por cada composición del proyecto.')
def PUBLISH(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    vistas = ctx.doc.meta.get('vistas') or {}
    k = yield GetKeyword('Hojas que desea publicar', options=['Vistas', 'Composiciones'],
                         default='Vistas' if vistas else 'Composiciones')
    path, _ = QFileDialog.getSaveFileName(ctx.dialog_parent(), 'Publicar', os.path.splitext(ctx.doc.path)[0] + '_hojas.pdf',
                                          'PDF (*.pdf)')
    if not path:
        return
    st = page_settings(ctx.doc)
    temp = []      # hojas creadas solo para publicar: se quitan del proyecto al terminar
    if str(k) == 'VISTAS':
        ensure(vistas, 'No hay vistas guardadas: créelas con VIEW > Guardar.')
        mgr = QgsProject.instance().layoutManager()
        for n, v in vistas.items():
            name = 'QPlaner - %s' % n
            if mgr.layoutByName(name) is None:
                temp.append(name)
        lays = [build_layout(ctx, st, 'QPlaner - %s' % n, QgsRectangle(*v['r']))[0] for n, v in vistas.items()]
    else:
        lays = list(QgsProject.instance().layoutManager().printLayouts())
    ensure(lays, 'No hay hojas que publicar.')
    s = QgsLayoutExporter.PdfExportSettings()
    s.dpi = int(st.get('dpi', 300))
    try:
        res, err = _multi_pdf(lays, path, s)
    finally:
        mgr = QgsProject.instance().layoutManager()
        for name in temp:
            lay = mgr.layoutByName(name)
            if lay is not None:
                mgr.removeLayout(lay)
    ctx.msg('Publicadas %d hojas en %s' % (len(lays), path) if res else 'Error al publicar: %s' % err)


def _multi_pdf(lays, path, s):
    # exportar cada hoja a un PDF y unirlos si pypdf está disponible; si no, PDF separados
    base = os.path.splitext(path)[0]
    parts = []
    for i, lay in enumerate(lays):
        p = '%s_%02d.pdf' % (base, i + 1)
        if QgsLayoutExporter(lay).exportToPdf(p, s) == QgsLayoutExporter.ExportResult.Success:
            parts.append(p)
    try:
        from pypdf import PdfWriter
        w = PdfWriter()
        for p in parts:
            w.append(p)
        with open(path, 'wb') as f:
            w.write(f)
        for p in parts:
            os.remove(p)
        return True, ''
    except Exception:
        return bool(parts), 'se crearon PDF separados (%s_NN.pdf)' % base


@command('PLOTSTAMP', ['SELLOTRAZADO'], undo=False, es='SELLOTRAZADO', note='Activa o desactiva el sello (archivo, fecha, usuario) en los trazados.')
def PLOTSTAMP(ctx):
    st = page_settings(ctx.doc)
    k = yield GetKeyword('Sello de trazado', options=['ACT', 'DES'], default='DES' if st.get('sello') else 'ACT')
    st['sello'] = str(k) == 'ACT'
    ctx.doc.set_meta('pagina', st)


@command('PLOTMONO', ['MONOCROMO', 'STYLESMANAGER', 'CONVERTCTB', 'CONVERTPSTYLES'], status=PARTIAL, undo=False, es='MONOCROMO',
         note='Equivale al estilo de trazado monochrome.ctb: todo en negro. Los .ctb/.stb no se leen.')
def PLOTMONO(ctx):
    v = 0 if int(ctx.var('PLOTMONO', 0)) else 1
    ctx.set_var('PLOTMONO', v)
    ctx.doc.dirty_style = True
    ctx.msg('Vista de trazado monocromo %s.' % ('activada' if v else 'desactivada'))


@command('LAYOUT', ['PRESENTACION', 'PRESENTACIÓN', 'LO', 'LAYOUTWIZARD'], status=QGIS, undo=False, es='PRESENTACIÓN',
         note='Las presentaciones son composiciones de QGIS: Nueva, Lista, Abrir, Eliminar.')
def LAYOUT(ctx):
    mgr = QgsProject.instance().layoutManager()
    names = [l.name() for l in mgr.printLayouts()]
    ctx.msg('Composiciones: %s' % (', '.join(names) or '(ninguna)'))
    k = yield GetKeyword('Indique opción de presentación', options=['Nueva', 'Abrir', 'Eliminar', 'Administrador'], default='Nueva')
    k = str(k)
    if k == 'NUEVA':
        name = yield GetString('Nombre de la presentación', default='Presentación%d' % (len(names) + 1), spaces=True)
        lay, _ = build_layout(ctx, page_settings(ctx.doc), name)
        ctx.iface.openLayoutDesigner(lay)
    elif k == 'ABRIR':
        name = yield GetString('Nombre', default=names[0] if names else '', spaces=True)
        lay = mgr.layoutByName(name)
        if lay:
            ctx.iface.openLayoutDesigner(lay)
    elif k == 'ELIMINAR':
        name = yield GetString('Nombre', spaces=True)
        lay = mgr.layoutByName(name)
        if lay:
            mgr.removeLayout(lay)
    else:
        ctx.iface.showLayoutManager()


@command('MVIEW', ['VMULT', 'MV', 'VPORTSLAYOUT'], status=QGIS, undo=False, es='VMULT',
         note='En una composición de QGIS: Añadir elemento > Mapa crea otra ventana gráfica; su escala se fija en sus propiedades.')
def MVIEW(ctx):
    mgr = QgsProject.instance().layoutManager()
    lays = mgr.printLayouts()
    if not lays:
        lay, _ = build_layout(ctx, page_settings(ctx.doc))
    else:
        lay = lays[0]
    a = yield GetPoint('Precise primera esquina del área del modelo que mostrará la nueva ventana')
    b = yield GetCorner('Precise esquina opuesta', base=a)
    mp = QgsLayoutItemMap(lay)
    mp.attemptMove(QgsLayoutPoint(20, 20, Qgis_mm()))
    mp.attemptResize(QgsLayoutSize(100, 70, Qgis_mm()))
    mp.setFrameEnabled(True)
    lay.addLayoutItem(mp)
    mp.zoomToExtent(QgsRectangle(QgsPointXY(*a), QgsPointXY(*b)))
    ctx.iface.openLayoutDesigner(lay)
    ctx.msg('Ventana gráfica añadida a "%s": muévala y ajuste su escala en el diseñador.' % lay.name())


@command('SHEETSET', ['CONJUNTOPLANOS', 'SSM', 'SHEETSETMANAGER'], status=QGIS, undo=False, es='CONJUNTOPLANOS',
         note='El administrador de composiciones de QGIS reúne todas las hojas del proyecto; PUBLISH las exporta juntas.')
def SHEETSET(ctx):
    ctx.iface.showLayoutManager()


@command('VPSCALE', ['ESCALAVENTANA'], status=QGIS, undo=False, es='ESCALAVENTANA',
         note='La escala de una ventana gráfica se ve y se cambia en las propiedades del elemento de mapa.')
def VPSCALE(ctx):
    st = page_settings(ctx.doc)
    ctx.msg('Escala de trazado configurada: %s. En la composición: propiedades del elemento Mapa > Escala.' % st['escala'])


@command('MODEL', ['MODELO'], status=QGIS, undo=False, es='MODELO', note='El espacio modelo es la vista de mapa de QGIS.')
def MODEL(ctx):
    ctx.iface.mainWindow().activateWindow()
    ctx.msg('Espacio modelo: la vista de mapa principal de QGIS.')
