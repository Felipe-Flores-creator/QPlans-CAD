"""Salida: TRAZAR, CONFIGPAG, PUBLICAR, EXPORTARPDF, presentaciones y ventanas gráficas.

Las presentaciones de AutoCAD equivalen a las composiciones de impresión de
QGIS: una hoja con uno o varios elementos de mapa (ventanas gráficas), un
cajetín y la escala fijada.
"""
import datetime
import math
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
                'mono': False, 'grosores': True, 'cajetin': True, 'sello': False, 'dpi': 300, 'r': None,
                'norte': True, 'grafica': True, 'leyenda': True}
PANEL_W = 52.0       # columna derecha con el norte, la escala gráfica y la simbología (mm)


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
    name = name or 'QPlans - %s' % ctx.doc.name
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
    side = PANEL_W if any(st.get(k) for k in ('norte', 'grafica', 'leyenda')) else 0.0
    mp = QgsLayoutItemMap(lay)
    mp.attemptMove(QgsLayoutPoint(m, m, Qgis_mm()))
    mp.attemptResize(QgsLayoutSize(w - 2 * m - side, h - 2 * m - tb_h, Qgis_mm()))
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
        e = mp.extent()
        if r.width() > e.width() * 1.001 or r.height() > e.height() * 1.001:
            ctx.msg('El dibujo no cabe entero en la lámina %s a %s: use un papel más grande, otra escala o quite la '
                    'columna de norte y simbología.' % (st['papel'], st['escala']))
    if side:
        _side_panel(ctx, lay, w - m - side, m, side, h - 2 * m - tb_h, mp, st)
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


def _label(lay, text, x, y, w, h, size=7.0, bold=False, align=None):
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtGui import QColor
    from qgis.core import Qgis, QgsTextFormat
    lb = QgsLayoutItemLabel(lay)
    lb.setText(text)
    f = QgsTextFormat()
    font = f.font()
    font.setFamily('Arial')
    font.setBold(bold)
    f.setFont(font)
    f.setSize(size)
    f.setSizeUnit(Qgis.RenderUnit.Points)
    f.setColor(QColor('#000000'))
    lb.setTextFormat(f)
    lb.setMarginX(0)
    lb.setMarginY(0)
    lb.setHAlign(align or Qt.AlignmentFlag.AlignLeft)
    lb.setVAlign(Qt.AlignmentFlag.AlignVCenter)
    lb.attemptMove(QgsLayoutPoint(x, y, Qgis_mm()))
    lb.attemptResize(QgsLayoutSize(w, h, Qgis_mm()))
    lay.addLayoutItem(lb)
    return lb


def nice_step(target):
    """Medida redonda (1, 2 o 5 × 10ⁿ) más cercana por debajo de target."""
    n = 10.0 ** math.floor(math.log10(target))
    return next(k * n for k in (5, 2, 1) if k * n <= target * (1 + 1e-9))


def legend_rows(doc, rect):
    """Capas con dibujo dentro del área: [(descripción, capa, tipo de línea, con relleno)]. Los textos, cotas y
    cuadros se explican solos y no van."""
    from ..core import entities as E
    from .layertemplate import describe
    skip = {'DIM', 'DIMARROW', 'LEADER', 'MLEADER', 'TABLE', 'WIPEOUT', 'POINT'}
    found = {}
    for e in doc.entities(rect=rect):
        if e.kind in skip or e.kind in E.TEXT_KINDS:
            continue
        lt = e.a.get('tipo_linea')
        rec = found.setdefault(e.a['capa'], [{}, False])
        rec[0][lt] = rec[0].get(lt, 0) + 1
        rec[1] = rec[1] or e.kind in ('HATCH', 'SOLID', 'GRADIENT')
    out = []
    for l in doc.cad_layers():
        rec = found.get(l['nombre'])
        if not rec or not l.get('trazar', True) or (l['nombre'] == '0' and not (l.get('descripcion') or '').strip()):
            continue
        lt = max(sorted(rec[0], key=str), key=rec[0].get)
        out.append((describe(l), l, l.get('tipo_linea') if lt in (None, '', 'PorCapa', 'PorBloque') else lt, rec[1]))
    return sorted(out, key=lambda t: t[0].lower())


def _sample(lay, x, y, w, h, layer, ltype, filled, mono, lw=True):
    """Muestra de una capa: rectángulo relleno o línea con su color, trazo y grosor de impresión."""
    from qgis.PyQt.QtCore import QPointF
    from qgis.PyQt.QtGui import QPolygonF
    from qgis.core import QgsFillSymbol, QgsLayoutItemPolyline, QgsLineSymbol
    col = '#000000' if mono or str(layer.get('color')).lower() == '#ffffff' else layer.get('color') or '#000000'
    width = str(max(float(layer.get('grosor') or 0.25), 0.05) if lw else 0.1)
    if filled:
        it = QgsLayoutItemShape(lay)
        it.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
        r, g, b = (int(col[i:i + 2], 16) for i in (1, 3, 5))
        it.setSymbol(QgsFillSymbol.createSimple({'color': '%d,%d,%d,150' % (r, g, b), 'outline_color': col,
                                                 'outline_width': width}))
        it.attemptMove(QgsLayoutPoint(x, y + h * 0.18, Qgis_mm()))
        it.attemptResize(QgsLayoutSize(w, h * 0.64, Qgis_mm()))
    else:
        t = str(ltype or '').upper()
        style = 'dash dot' if 'CENTER' in t or 'DASHDOT' in t else 'dot' if t.startswith('DOT') else \
            'solid' if t in ('', 'CONTINUOUS') else 'dash'
        it = QgsLayoutItemPolyline(QPolygonF([QPointF(x, y + h / 2), QPointF(x + w, y + h / 2)]), lay)
        it.setSymbol(QgsLineSymbol.createSimple({'line_color': col, 'line_width': width, 'line_style': style,
                                                 'capstyle': 'flat'}))
    lay.addLayoutItem(it)
    return it


def _side_panel(ctx, lay, x, y, w, h, mp, st):
    """Columna derecha de la lámina: norte, escala gráfica y simbología."""
    from qgis.PyQt.QtCore import Qt
    from qgis.core import Qgis, QgsLayoutItemPicture
    box = QgsLayoutItemShape(lay)
    box.setShapeType(QgsLayoutItemShape.Shape.Rectangle)
    box.attemptMove(QgsLayoutPoint(x, y, Qgis_mm()))
    box.attemptResize(QgsLayoutSize(w, h, Qgis_mm()))
    lay.addLayoutItem(box)
    mid, pad, top = Qt.AlignmentFlag.AlignHCenter, 4.0, y + 4.0
    if st.get('norte'):
        pic = QgsLayoutItemPicture(lay)
        pic.setId('norte')
        pic.setPicturePath(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'norte.svg'))
        pic.setLinkedMap(mp)                       # gira con el mapa
        pic.setNorthMode(QgsLayoutItemPicture.NorthMode.GridNorth)
        pic.attemptMove(QgsLayoutPoint(x + w / 2 - 10, top, Qgis_mm()))
        pic.attemptResize(QgsLayoutSize(20, 26, Qgis_mm()))
        lay.addLayoutItem(pic)
        top += 30
    if st.get('grafica'):
        den = mp.scale()
        _label(lay, 'ESCALA GRÁFICA', x + pad, top, w - 2 * pad, 4, 6.5, True, mid)
        room = (w - 2 * pad - 8) * den / 1000.0           # metros que caben a lo ancho de la columna
        step = nice_step(room / 2)
        bar = QgsLayoutItemScaleBar(lay)
        bar.setId('escala_grafica')
        bar.setLinkedMap(mp)
        bar.setStyle('Single Box')
        bar.setUnits(Qgis.DistanceUnit.Meters)
        bar.setMapUnitsPerScaleBarUnit(1.0)
        bar.setUnitLabel('m')
        bar.setNumberOfSegmentsLeft(0)
        bar.setNumberOfSegments(max(2, min(int(room / step + 1e-6), 4)))
        bar.setUnitsPerSegment(step)
        bar.setHeight(1.8)
        f = bar.textFormat()
        f.setSize(6)
        f.setSizeUnit(Qgis.RenderUnit.Points)
        bar.setTextFormat(f)
        lay.addLayoutItem(bar)
        bar.update()
        bw = bar.minimumSize().width() or w - 2 * pad
        bar.attemptMove(QgsLayoutPoint(x + max((w - bw) / 2, 1), top + 4.5, Qgis_mm()))
        top += 18
    if st.get('leyenda'):
        rows = legend_rows(ctx.doc, mp.extent())
        if rows:
            _label(lay, 'SIMBOLOGÍA', x + pad, top, w - 2 * pad, 4, 6.5, True, mid)
            top += 6
            room = y + h - 3 - top
            rh = max(min(5.5, room / len(rows)), 3.4)
            n = max(int(room / rh + 1e-6), 0)
            if n < len(rows):
                ctx.msg('La simbología no cupo entera: faltan %s.' % ', '.join(r[0] for r in rows[n:]))
            for text, layer, lt, filled in rows[:n]:
                _sample(lay, x + pad, top, 10, rh, layer, lt, filled, bool(st.get('mono')), st.get('grosores', True))
                _label(lay, text, x + pad + 13, top, w - 2 * pad - 13, rh, 6.5 if rh > 4 else 5.5)
                top += rh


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
    st.update(cajetin=False, norte=False, grafica=False, leyenda=False)
    lay, _ = build_layout(ctx, st, 'QPlans - exportación')
    try:
        export_layout(ctx, lay, path, st)
    finally:
        QgsProject.instance().layoutManager().removeLayout(lay)


@command('PLOT', ['PRINT', 'TRAZAR', 'IMPRIMIR', 'PLOTTERMANAGER'], undo=False, es='TRAZAR',
         note='Papel, orientación, área (Extensión, Pantalla, Ventana, Límites), escala, monocromo (estilo de trazado '
              'monochrome.ctb), grosores, cajetín, norte, escala gráfica, simbología y sello. Salida PDF, PNG, SVG o composición de QGIS para imprimir.')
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
            name = 'QPlans - %s' % n
            if mgr.layoutByName(name) is None:
                temp.append(name)
        lays = [build_layout(ctx, st, 'QPlans - %s' % n, QgsRectangle(*v['r']))[0] for n, v in vistas.items()]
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
