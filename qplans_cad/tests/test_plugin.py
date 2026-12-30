"""Prueba de integración: carga el complemento completo con un iface simulado.
Ejecutar con: python-qgis.bat tests/test_plugin.py  (QT_QPA_PLATFORM=offscreen)
"""
import os, sys, tempfile, traceback, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from qgis.testing import start_app
app = start_app()
from qgis.testing.mocked import get_iface
from qgis.core import QgsCoordinateReferenceSystem, QgsProject
from qgis.PyQt.QtWidgets import QMainWindow

iface = get_iface()
fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m)
    if not c:
        fails += 1


import qplans_cad
def _hook(t, v, tb):
    traceback.print_exception(t, v, tb, file=sys.stdout)
    sys.stdout.flush()
sys.excepthook = _hook
plugin = qplans_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
msgs = []
eng.message.connect(msgs.append)
check(len(eng.commands) > 500, 'comandos registrados: %d' % len(eng.commands))
plugin.activate()
check(plugin.ribbon.close_btn.text() == '✕', 'la cinta tiene la ✕ para cerrar')
plugin.ribbon.close_btn.click()
check(not plugin.active() and plugin.ribbon.isHidden() and plugin.cmdline.isHidden() and plugin.status_widget.isHidden(),
      '✕ cierra QPlans-CAD (cinta, línea de comandos y barra de estado)')
plugin.activate()
check(plugin.active() and not plugin.ribbon.isHidden(), 'el botón QPlans-CAD lo vuelve a abrir')
# ---- fondo: sigue a QPlans-CAD, no a la herramienta en uso
from qgis.PyQt.QtGui import QColor as _QC
from qgis.gui import QgsMapToolPan as _Pan
from qgis.PyQt.QtWidgets import QApplication as _QA
_cv = plugin.canvas
_bg = lambda: _cv.canvasColor().name()
plugin.close_cad()
_cv.setCanvasColor(_QC('#ffffff'))
plugin.ribbon.show(); iface.mainWindow().show()
plugin._qgis_ready()
check(plugin.active() and _bg() == '#212830', 'QGIS abre con la cinta a la vista: modo CAD y fondo oscuro')
_pan = _Pan(_cv); _cv.setMapTool(_pan)
check(not plugin.active() and _bg() == '#212830', 'con la mano de QGIS el fondo sigue oscuro')
plugin.settings.set('BACKGROUND_UI', 'qgis')
check(_bg() == '#ffffff', 'elegir el fondo de QGIS lo devuelve al momento')
plugin.settings.set('BACKGROUND_UI', 'cad')
check(_bg() == '#212830', 'y elegir oscuro lo pone al momento')
_cv.setCanvasColor(_QC('#ffeedd')); _QA.processEvents()
check(_bg() == '#212830', 'al abrir otro proyecto se repone el fondo oscuro')
plugin.close_cad()
check(_bg() == '#ffeedd', 'al cerrar QPlans-CAD vuelve el fondo de ese proyecto')
plugin.activate()
# ---- botones de la barra de estado: nunca ensanchan la ventana
_st = plugin.status_widget
_ref = plugin.toggle_btns['OSMODE_ON']
check(_st.minimumSizeHint().width() < 160, 'la barra de estado pide poco: %d' % _st.minimumSizeHint().width())
_st.setParent(None); _st.show()
_st.resize(_st.sizeHint()); _QA.processEvents()
check(not _st.hidden_items and _st.more.isHidden(), 'con espacio se ven todos los botones')
_st.resize(220, 24); _QA.processEvents()
check(not _ref.isHidden() and not _st.more.isHidden() and plugin.coords.isHidden(), 'sin espacio: REFENT a la vista y el resto en »')
check(all(w.isHidden() or w.geometry().right() <= 220 for w, _p in _st.items), 'nada se corta')
iface.mainWindow().statusBar().addPermanentWidget(_st)
iface.mainWindow().hide()
# ---- pantalla completa CAD: oculta barras, paneles y menús de QGIS y los devuelve tal cual
from qgis.PyQt.QtWidgets import QDockWidget, QToolBar
_mw = iface.mainWindow()
_tb = QToolBar('Barra QGIS de prueba', _mw); _mw.addToolBar(_tb)
_dk = QDockWidget('Capas (prueba)', _mw); _mw.addDockWidget(__import__('qgis.PyQt.QtCore', fromlist=['Qt']).Qt.DockWidgetArea.LeftDockWidgetArea, _dk)
_mw.show(); _tb.show(); _dk.show()
check(plugin.ribbon.full_btn.text() == '⛶' and not plugin.ribbon.full_btn.isChecked(), 'la cinta tiene el botón ⛶')
plugin.ribbon.full_btn.click()
check(plugin.cad_fullscreen() and _tb.isHidden() and _dk.isHidden() and _mw.menuBar().isHidden() and _mw.isFullScreen()
      and plugin.ribbon.full_btn.isChecked() and not plugin.ribbon.isHidden() and not plugin.cmdline.isHidden(),
      'pantalla completa CAD: oculta QGIS y deja la cinta y la línea de comandos')
plugin.ribbon.full_btn.click()
check(not plugin.cad_fullscreen() and not _tb.isHidden() and not _dk.isHidden() and not _mw.isFullScreen()
      and not plugin.ribbon.full_btn.isChecked(), 'al salir vuelven las barras y paneles de QGIS')
eng.run_command('PANTALLACOMPLETA')
check(plugin.cad_fullscreen(), 'comando PANTALLACOMPLETA')
plugin.ribbon.close_btn.click()
check(not plugin.cad_fullscreen() and not _tb.isHidden() and not _dk.isHidden(), 'la ✕ también sale de la pantalla completa')
# ---- Esc devuelve la ventana como estaba, también desde la pantalla completa propia de QGIS
from qgis.PyQt.QtWidgets import QApplication
from qplans_cad.compat import QAction as _QAction
class _FS:                              # imita QgisApp::toggleFullScreen, con su cuenta interna del modo
    on = was_max = False
    def toggle(self, *_):
        if self.on:
            _mw.showMaximized() if self.was_max else _mw.showNormal()
            self.was_max = False
        else:
            self.was_max = _mw.isMaximized()
            _mw.showFullScreen()
        self.on = not self.on
_fs = _FS()
_act = _QAction('Alternar modo de pantalla completa', _mw); _act.setObjectName('mActionToggleFullScreen')
_act.triggered.connect(_fs.toggle)
_do = {'cad': plugin.toggle_cad_fullscreen, 'qgis': _act.trigger, 'limpia': plugin.toggle_clean_screen, 'esc': plugin.escape}
def _estado():
    return (_mw.isFullScreen(), _mw.isMaximized(), _mw.menuBar().isHidden(), _tb.isHidden(), _dk.isHidden(),
            plugin.ribbon.isHidden(), plugin.cad_fullscreen(), plugin._clean is None, _fs.on)
for _max in (True, False):
    _mw.showMaximized() if _max else _mw.showNormal()
    plugin.activate(); QApplication.processEvents()
    for _seq in ('cad esc', 'qgis esc', 'qgis cad esc', 'qgis cad cad', 'cad limpia esc', 'limpia cad esc', 'limpia limpia',
                 'qgis limpia esc', 'cad qgis', 'qgis cad esc qgis esc qgis qgis'):
        _ini = _estado()
        for _p in _seq.split():
            _do[_p](); QApplication.processEvents()
        check(_estado() == _ini and not _ini[0], 'pantalla completa «%s»: la ventana %s vuelve igual' % (
            _seq, 'maximizada' if _max else 'normal'))
_fs.on = True                           # la cuenta de QGIS, desfasada
plugin.toggle_cad_fullscreen(); QApplication.processEvents()
check(_mw.isFullScreen() and plugin.cad_fullscreen(), 'entra aunque la cuenta de QGIS esté desfasada')
plugin.escape(); QApplication.processEvents()
check(not _mw.isFullScreen() and not _fs.on, 'y al salir la deja al día')
_act.trigger(); QApplication.processEvents()
check(plugin.esc_shortcut.isEnabled(), 'pantalla completa de QGIS: Esc funciona también desde las paletas')
plugin.ribbon.close_btn.click()
check(_mw.isFullScreen() and not plugin.esc_shortcut.isEnabled(), 'con QPlans-CAD cerrado, Esc queda libre para QGIS')
_act.trigger(); _act.setObjectName('')
_mw.removeToolBar(_tb); _mw.removeDockWidget(_dk); _mw.hide()
plugin.activate()
check(plugin.ribbon.tabs.count() == 14, 'pestañas de la cinta: %d' % plugin.ribbon.tabs.count())
print('   pestañas:', [plugin.ribbon.tabs.tabText(i) for i in range(plugin.ribbon.tabs.count())])
check(plugin.cmdline.model.rowCount() > 800, 'sugerencias de autocompletar: %d' % plugin.cmdline.model.rowCount())

tmp = tempfile.mkdtemp()
path = os.path.join(tmp, 'prueba.gpkg')
print('creando dibujo', flush=True)
doc = plugin.new_document(path, QgsCoordinateReferenceSystem('EPSG:32719'))
check(eng.doc is doc, 'dibujo nuevo es el actual')
plugin.activate()
check(plugin.active(), 'modo CAD activo')

# ---- cinta: claves válidas, iconos, adaptación al ancho, menú de la guía
from qplans_cad.ui import ribbon as RB
rb = plugin.ribbon
keys = set()
for _t, panels in RB.RIBBON:
    for spec in panels:
        keys.update(RB._flat(spec['large'] + spec['small']))
missing = sorted(k for k in keys if not rb.cmds.exists(k))
check(len(missing) <= 3, 'botones de la cinta sin comando: %s' % missing)
check(all(not rb.cmds.icon(k).isNull() for k in keys if rb.cmds.exists(k)), 'todos los botones tienen icono')
check(rb.minimumSizeHint().width() < 100, 'la cinta no impone ancho mínimo (%d px)' % rb.minimumSizeHint().width())
pg = rb.pages[0]
wide, _ = pg.plan(10000)
narrow, _ = pg.plan(300)
check(all(m == RB.LARGE for m in wide) and all(m == RB.COLLAPSED for m in narrow), 'paneles: grande con espacio, plegados sin él')
mid, _ = pg.plan(sum(p.width_for(RB.LARGE) for p in pg.panels) // 2)
check(mid[0] <= mid[-1], 'se pliegan primero los paneles de la derecha: %s' % mid)
gm = rb._guide_menu(None)
n_guide = sum(len(a.menu().actions()) if a.menu() else 1 for a in gm.actions())
check(gm.actions() and n_guide > 50, 'menú con la guía completa (%d secciones)' % len(gm.actions()))
pn = pg.panels[0]
m = __import__('qgis.PyQt.QtWidgets', fromlist=['QMenu']).QMenu()
pn._fill_all(m)
check(len(m.actions()) >= 10, 'panel plegado Dibujo lista sus herramientas (%d)' % len(m.actions()))
from qplans_cad.core import howto as HT
check('Cómo se usa' in rb.cmds.tooltip('LINE') and 'Haga clic' in rb.cmds.tooltip('LINE'), 'tooltip con pasos de uso')
sin_pasos = [k for k in eng.commands if not HT.howto(k, eng.commands[k], rb.cmds.entry_of.get(k))[1]]
check(not sin_pasos, 'todos los comandos tienen pasos de uso: %s' % sin_pasos[:5])
check(all(k in eng.commands or k.split('>')[0] in eng.commands for k in HT.HOWTO), 'guías de uso de comandos existentes')
rb.cmds.run('CIRCLE>2P')
check(eng.cmd_name == 'CIRCLE', 'botón dividido Círculo > 2 puntos inicia CIRCULO')
eng.cancel()
rb.toggle_minimized(); h_min = rb.height(); rb.toggle_minimized()
check(h_min < rb.height(), 'minimizar la cinta')
# tirador inferior: arrastrar hacia arriba recoge, hacia abajo despliega; al soltar se ajusta
from qgis.PyQt.QtCore import QPointF, QEvent
from qgis.PyQt.QtGui import QMouseEvent


def drag_grip(dy):
    g = rb.grip
    p0 = QPointF(10, 4)
    gp0 = QPointF(g.mapToGlobal(p0.toPoint()))
    mk = lambda typ, gp, btns: QMouseEvent(typ, p0, gp, Qt.MouseButton.LeftButton, btns, Qt.KeyboardModifier.NoModifier)
    g.mousePressEvent(mk(QEvent.Type.MouseButtonPress, gp0, Qt.MouseButton.LeftButton))
    mid = QPointF(gp0.x(), gp0.y() + dy / 2)
    g.mouseMoveEvent(mk(QEvent.Type.MouseMove, mid, Qt.MouseButton.LeftButton))
    h_mid = rb.height()
    end = QPointF(gp0.x(), gp0.y() + dy)
    g.mouseMoveEvent(mk(QEvent.Type.MouseMove, end, Qt.MouseButton.LeftButton))
    g.mouseReleaseEvent(mk(QEvent.Type.MouseButtonRelease, end, Qt.MouseButton.NoButton))
    return h_mid


from qgis.PyQt.QtCore import Qt
h_full = rb.height()
h_mid = drag_grip(-80)
check(rb.minimized and rb.height() < h_mid < h_full, 'arrastrar el tirador hacia arriba recoge la cinta (sigue al ratón)')
drag_grip(+80)
check(not rb.minimized and rb.height() == h_full, 'arrastrarlo hacia abajo la despliega')
drag_grip(-20)
check(not rb.minimized and rb.height() == h_full, 'un arrastre corto vuelve a quedar abierta')


def type_(*xs):
    for x in xs:
        plugin.cmdline._submit(x)


type_('L', '0,0', '@100,0', '@0,50', '')
lines = [e for e in doc.entities() if e.kind == 'LINE']
check(len(lines) == 2, 'LINEA con coordenadas relativas crea 2 líneas (%d)' % len(lines))
type_('C', '50,25', '10')
circ = [e for e in doc.entities() if e.kind == 'CIRCLE']
check(len(circ) == 1 and abs(circ[0].d['r'] - 10) < 1e-9, 'CIRCULO centro-radio')
type_('')  # repetir último (CIRCLE)
check(eng.cmd_name == 'CIRCLE', 'Intro repite el último comando')
plugin.cmdline._escape()
check(eng.gen is None, 'Esc cancela')
# designar un objeto escribiendo un punto sobre él o U (último), como en los guiones de AutoCAD
msgs.clear()
type_('RECTANG', '200,0', '204,3')
type_('AREA', 'O', '200,0')
check(any('Área = 12' in m for m in msgs), 'AREA > Objeto designado con un punto escrito: %s' % msgs[-2:])
type_('LINE', '200,10', '210,10', '')
n_pt = len([e for e in doc.entities() if e.kind == 'POINT'])
type_('DIVIDE', 'U', '5')
check(len([e for e in doc.entities() if e.kind == 'POINT']) - n_pt == 4, 'DIVIDE con U (último objeto)')
msgs.clear()
type_('RECTANG', '205,0', '207,3')
type_('AREA', 'A', 'O', '200,0', '200,10', '205,0', '', '')
check(eng.gen is None and any('Área total = 18' in m for m in msgs),
      'AREA modo Añadir: varios objetos seguidos (la línea abierta no suma) y termina con Intro')
# paleta Propiedades con varios objetos: área y longitud totales
eng.set_selection([e for e in doc.entities() if e.kind == 'PLINE' and e.geom.boundingBox().xMinimum() >= 199])
plugin.props_dock.refresh()
_t = plugin.props_dock.t
_rows = {_t.item(i, 0).text(): _t.item(i, 1).text() for i in range(_t.rowCount()) if _t.item(i, 1)}
check(_rows.get('Área total (2 cerrados)') == '18 m²', 'Propiedades suma el área de varios objetos: %s' % _rows)
eng.set_selection([])
# etiqueta de superficie (CAMPO) que se actualiza sola, y cuadro de superficies
type_('CAMPO', 'AREA', '205,0', '206,1.5', 'S: ', '')
fld = [e for e in doc.entities() if e.kind == 'FIELD'][-1]
check(fld.a['texto'] == 'S: 6 m²', 'CAMPO de área con unidad: %s' % fld.a['texto'])
r2 = [e for e in doc.entities() if e.kind == 'PLINE' and abs(e.geom.boundingBox().xMinimum() - 205) < 1e-9][0]
eng.set_selection([r2])
type_('ESCALA', '205,0', '2')
fld = doc.get('pto', fld.uid)
check(fld.a['texto'] == 'S: 24 m²', 'el CAMPO se actualiza solo al escalar el recinto: %s' % fld.a['texto'])
type_('U')
check(doc.get('pto', fld.uid).a['texto'] == 'S: 6 m²', 'U deshace recinto y etiqueta juntos')
msgs.clear()
type_('CUADROSUPERFICIES', '', 'V', '199,-1', '208,4', '', '', '210,4')
check(any('TOTAL: 2 recintos, 18 m²' in m for m in msgs), 'CUADROSUPERFICIES: %s' % [m for m in msgs if 'TOTAL' in m])
check(any(e.kind == 'TEXT' and e.a.get('texto') == '18' for e in doc.entities()), 'la tabla tiene la fila TOTAL = 18')
type_('UNDO', '6')                   # deshace todo lo de esta sección: el resto de la prueba no lo ve
check(not [e for e in doc.entities() if e.geom.boundingBox().xMinimum() >= 199], 'deshacer deja el dibujo como estaba')

# tutorial: lecciones con ejercicio que se dibuja en una zona libre
from qplans_cad.ui.lessons import LESSONS
tut = plugin.tutorial_dock
check(len(LESSONS) == 45 and tut.pick.count() == 52, 'tutorial: 45 lecciones en 7 capítulos')
n23 = next(i for i, L in enumerate(LESSONS) if L['cmd'] == 'AREATABLE')
before = {e.uid for e in doc.entities()}
ext = doc.extent()
tut.go(n23)
tut._prepare()
for _ in range(3000):
    app.processEvents()
    if not eng.script and eng.gen is None:
        break
new = [e for e in doc.entities() if e.uid not in before]
check(len(new) == 6 and min(e.geom.boundingBox().xMinimum() for e in new) > ext.xMaximum(),
      'Preparar ejercicio dibuja la práctica a la derecha de lo existente (%d objetos)' % len(new))
type_('UNDO', '6')
tut.go(0)

# referencias a objetos con la herramienta de mapa
tool = plugin.tool
plugin.settings.set('OSMODE_ON', True)
plugin.settings.set('OSMODE', 1 | 2 | 4)
type_('L')
p, code = tool.compute((99.6, 0.3))
check(code == 'END' and abs(p[0] - 100) < 1e-9 and abs(p[1]) < 1e-9, 'referencia FIN: %s %s' % (code, p))
p, code = tool.compute((50.2, 0.2))
check(code == 'MID', 'referencia MED: %s' % code)
eng.input_point((0, 0))
plugin.settings.set('OSMODE_ON', False)
plugin.settings.set('ORTHOMODE', True)
p, code = tool.compute((30, 4))
check(abs(p[1]) < 1e-9 and abs(p[0] - 30) < 1e-9, 'ORTO fuerza horizontal: %s' % (p,))
tool._update_motion((30, 4))
check(tool.rb_prev.numberOfVertices() >= 2, 'vista previa elástica dibujada')
plugin.settings.set('ORTHOMODE', False)
plugin.settings.set('POLARMODE', True)
p, code = tool.compute((30, 30.5))
check(abs(math.degrees(math.atan2(p[1], p[0])) - 45) < 1e-6, 'POLAR ajusta a 45°: %s' % (p,))
plugin.cmdline._escape()
plugin.cmdline._escape()

# selección por ventana y pinzamientos
from qplans_cad.engine import selection as SEL
ents = SEL.window_select(doc, (-5, -5), (105, 10), False)
check(any(e.kind == 'LINE' for e in ents), 'ventana selecciona la línea inferior (%d)' % len(ents))
eng.set_selection([e for e in doc.entities() if e.kind == 'LINE'][:1])
check(len(tool.grips) == 3, 'pinzamientos de una línea: %d' % len(tool.grips))
g = [x for x in tool.grips if x['kind'] == 'v' and x['idx'] == 1][0]
tool.hot = g
tool.grip_mode = 0
tool._apply_grip((120.0, 0.0))
l0 = doc.get(g['ent'].key, g['ent'].uid)
check(abs(l0.geom.length() - 120) < 1e-6, 'pinzamiento ESTIRAR alarga a 120 (%s)' % l0.geom.length())
type_('U')
l0 = doc.get(g['ent'].key, g['ent'].uid)
check(abs(l0.geom.length() - 100) < 1e-6, 'H (deshacer) revierte el pinzamiento')

# teclas de función
from qgis.PyQt.QtGui import QKeyEvent
from qgis.PyQt.QtCore import QEvent, Qt
before = plugin.settings.get('GRIDMODE')
plugin.handle_canvas_key(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F7, Qt.KeyboardModifier.NoModifier))
check(plugin.settings.get('GRIDMODE') != before, 'F7 cambia la rejilla')
for ch in 'REC':
    plugin.handle_canvas_key(QKeyEvent(QEvent.Type.KeyPress, getattr(Qt.Key, 'Key_' + ch), Qt.KeyboardModifier.NoModifier, ch))
plugin.handle_canvas_key(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, ' '))
check(eng.cmd_name == 'RECTANG', 'escribir REC + Espacio sobre el lienzo inicia RECTANG (%s)' % eng.cmd_name)
type_('200,0', '@40,30')
check(any(e.d.get('closed') for e in doc.entities() if e.kind == 'PLINE'), 'RECTANG crea polilínea cerrada')
plugin.handle_canvas_key(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier))
check(not any(e.kind == 'PLINE' for e in doc.entities()), 'Ctrl+Z deshace el rectángulo')

# opciones clicables en la petición
type_('C')
check('<a href="opt:' in plugin.cmdline.prompt.text(), 'opciones de CIRCULO clicables')
plugin.cmdline._option_clicked('opt:2P')
check('2P' in eng.req.prompt or 'diámetro' in eng.req.prompt.lower() or 'primer' in eng.req.prompt.lower(),
      'clic en opción 2P: "%s"' % eng.req.prompt)
plugin.cmdline._escape()

# paneles
plugin.show_layer_manager()
check(plugin.layers_dock.t.rowCount() >= 1, 'administrador de capas lista capas')
plugin.layers_dock._new()
check(doc.cad_layer('Capa1') is not None, 'capa nueva desde el administrador')
eng.set_selection([e for e in doc.entities() if e.kind == 'CIRCLE'])
plugin.show_properties()
rows = {plugin.props_dock.t.item(r, 0).text(): plugin.props_dock.t.item(r, 1) for r in range(plugin.props_dock.t.rowCount())}
check('Radio' in rows, 'propiedades muestran Radio')
rows['Radio'].setText('15')
c = [e for e in doc.entities() if e.kind == 'CIRCLE'][0]
check(abs(c.d['r'] - 15) < 1e-9, 'editar Radio en Propiedades cambia el círculo')
plugin.show_help('EMPALME')
check(plugin.help_dock.lst.count() > 0, 'ayuda encuentra "EMPALME" (%d)' % plugin.help_dock.lst.count())
print('   primer resultado:', plugin.help_dock.lst.item(0).text())
plugin.show_quickcalc()
plugin.calc_dock.expr.setText('2*(3+4)')
plugin.calc_dock._calc()
check(abs(plugin.calc_dock.last - 14) < 1e-9, 'calculadora rápida')
plugin.show_tutorial()

# diálogos: se construyen sin errores
from qplans_cad.ui import dialogs as D
from qplans_cad.engine.engine import CommandContext
ctx = CommandContext(eng, 'TEST')
parent = None
built = 0
for mk in [lambda: D.PointStyleDialog(parent, 0, 0), lambda: D.HatchDialog(parent, {'patron': 'ANSI31', 'escala': 1, 'angulo': 0}),
           lambda: D.HatchDialog(parent, {}, True), lambda: D.ArrayDialog(parent), lambda: D.MTextDialog(parent, 'x', 2.5),
           lambda: D.TextStyleDialog(parent, doc.meta['estilos_texto'], 'Standard'), lambda: D.FindDialog(parent, ctx),
           lambda: D.SpellDialog(parent, ctx), lambda: D.TableDialog(parent), lambda: D.TableEditDialog(parent, [['a', 'b'], ['1', '2']]),
           lambda: D.ListEditDialog(parent, 't', ['1:1'], 'Escalas'), lambda: D.DimStyleDialog(parent, {'DIMTXT': 2.5}),
           lambda: D.LineweightDialog(parent, -1.0, True), lambda: D.LinetypeDialog(parent, doc.meta['tipos_linea'], 'PorCapa', 1, 1),
           lambda: D.LayWalkDialog(parent, ctx), lambda: D.GroupManagerDialog(parent, ctx), lambda: D.InsertDialog(parent, ctx),
           lambda: D.AttDefDialog(parent, 2.5), lambda: D.QSelectDialog(parent, ctx), lambda: D.SysvarDialog(parent, ctx),
           lambda: D.PropsDialog(parent, doc.meta['props'], doc), lambda: D.UnitsDialog(parent, {}),
           lambda: D.NewDrawingDialog(parent, tmp, doc.crs), lambda: D.PlotDialog(parent, __import__('qplans_cad.commands.output', fromlist=['x']).page_settings(doc), ['A4', 'A3']),
           lambda: D.DraftingDialog(parent, plugin.settings), lambda: D.OptionsDialog(parent, plugin.settings, doc),
           lambda: D.AliasDialog(parent, {'CC': 'CIRCLE'}, list(eng.commands))]:
    try:
        print('dlg', built, flush=True)
        d = mk()
        built += 1
        if isinstance(d, D.LayWalkDialog):
            d.keep.setChecked(False)
        d.deleteLater()
    except Exception:
        traceback.print_exc()
check(built == 27, 'cuadros de diálogo construidos: %d/27' % built)
from qplans_cad.ui.colors import ColorDialog
ColorDialog(None, 'PorCapa')

# cerrar y volver a abrir
plugin.close_document(doc)
check(eng.doc is None and not plugin.documents, 'CERRAR deja sin dibujo')
d2 = plugin.open_document(path)
check(d2 is not None and any(e.kind == 'CIRCLE' for e in d2.entities()), 'ABRE recupera el dibujo guardado')
plugin.unload()
print('mensajes (últimos):', msgs[-5:])
errs = [m for m in msgs if m.startswith('Error')]
check(not errs, 'sin errores de comandos: %s' % errs[:3])
print('FALLOS:', fails)
