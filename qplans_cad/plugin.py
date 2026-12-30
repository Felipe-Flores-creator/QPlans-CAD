"""QPlans-CAD: complemento principal.

Une la herramienta de mapa, la línea de comandos, la cinta, las paletas, la
barra de estado, las teclas de función y la lista de dibujos abiertos.
"""
import os

from qgis.PyQt.QtCore import QEvent, QObject, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QIcon, QKeySequence
from qgis.PyQt.QtWidgets import QDockWidget, QLabel, QMenu, QToolBar, QToolButton, QWidget
from qgis.core import (Qgis, QgsCoordinateReferenceSystem, QgsGeometry, QgsMessageLog, QgsProject, QgsRectangle,
                       QgsPointXY)
from qgis.gui import QgsRubberBand

from .compat import QAction, QShortcut
from .commands import COMMANDS, build_alias_map, load_all
from .commands.grips import MODES as GRIP_MODES
from .core import geom as G
from .core.document import CadDocument
from .core.settings import Settings
from .engine.engine import CommandEngine
from .core.log import ignorado

HERE = os.path.dirname(os.path.abspath(__file__))

# botones de la barra de estado: (texto, variable, tecla, descripción)
STATUS_TOGGLES = [
    ('REJILLA', 'GRIDMODE', 'F7', 'Rejilla'), ('FORZC', 'SNAPMODE', 'F9', 'Forzcursor (resolución)'),
    ('ORTO', 'ORTHOMODE', 'F8', 'Modo Orto (Mayús lo invierte mientras se mantiene)'),
    ('POLAR', 'POLARMODE', 'F10', 'Rastreo polar'), ('ISODIB', 'ISODRAFT', '', 'Dibujo isométrico (F5 cambia el plano)'),
    ('RASTREO', 'OTRACK', 'F11', 'Rastreo de referencia a objetos'), ('REFENT', 'OSMODE_ON', 'F3', 'Referencia a objetos'),
    ('DIN', 'DYNMODE', 'F12', 'Entrada dinámica'), ('GLN', 'LWDISPLAY', '', 'Mostrar grosor de línea'),
]
# con poco ancho se conservan a la vista en este orden; los demás pasan al menú «»
STATUS_ORDER = ['OSMODE_ON', 'ORTHOMODE', 'POLARMODE', 'OTRACK', 'DYNMODE']

FKEYS = {
    Qt.Key.Key_F1: ('cmd', 'HELP'), Qt.Key.Key_F2: ('history', None), Qt.Key.Key_F3: ('toggle', 'OSMODE_ON'),
    Qt.Key.Key_F4: ('msg', 'F4 (referencia 3D) no se aplica: QPlans-CAD dibuja en planta (2D).'),
    Qt.Key.Key_F5: ('isoplane', None), Qt.Key.Key_F6: ('msg', 'F6 (SCP dinámico) no se aplica en 2D; use SCP (UCS).'),
    Qt.Key.Key_F7: ('toggle', 'GRIDMODE'), Qt.Key.Key_F8: ('toggle', 'ORTHOMODE'), Qt.Key.Key_F9: ('toggle', 'SNAPMODE'),
    Qt.Key.Key_F10: ('toggle', 'POLARMODE'), Qt.Key.Key_F11: ('toggle', 'OTRACK'), Qt.Key.Key_F12: ('toggle', 'DYNMODE'),
}

CTRL = {
    Qt.Key.Key_Z: 'U', Qt.Key.Key_Y: 'REDO', Qt.Key.Key_C: 'COPYCLIP', Qt.Key.Key_X: 'CUTCLIP', Qt.Key.Key_V: 'PASTECLIP',
    Qt.Key.Key_A: 'SELECTALL', Qt.Key.Key_S: 'QSAVE', Qt.Key.Key_O: 'OPEN', Qt.Key.Key_N: 'NEW', Qt.Key.Key_P: 'PLOT',
    Qt.Key.Key_1: 'PROPERTIES', Qt.Key.Key_2: 'ADCENTER', Qt.Key.Key_3: 'TOOLPALETTES', Qt.Key.Key_8: 'QUICKCALC',
    Qt.Key.Key_K: 'HYPERLINK',
}
CTRL_SHIFT = {Qt.Key.Key_C: 'COPYBASE', Qt.Key.Key_V: 'PASTEBLOCK', Qt.Key.Key_S: 'SAVEAS',
              Qt.Key.Key_F: 'CADFULLSCREEN'}
CTRL_TOGGLE = {Qt.Key.Key_L: 'ORTHOMODE', Qt.Key.Key_F: 'OSMODE_ON', Qt.Key.Key_G: 'GRIDMODE', Qt.Key.Key_B: 'SNAPMODE',
               Qt.Key.Key_U: 'POLARMODE', Qt.Key.Key_W: 'SELECTIONCYCLING'}

TOGGLE_NAMES = {'GRIDMODE': 'Rejilla', 'ORTHOMODE': 'Orto', 'SNAPMODE': 'Forzcursor', 'POLARMODE': 'Polar',
                'OSMODE_ON': 'Refent', 'OTRACK': 'Rastreo', 'DYNMODE': 'Entrada dinámica', 'ISODRAFT': 'Isométrico',
                'SELECTIONCYCLING': 'Ciclo de selección', 'LWDISPLAY': 'Grosor de línea'}


class _KeyFilter(QObject):
    """Hace que QGIS no se quede con las teclas que AutoCAD usa (F1-F12, Ctrl+Z, Supr, letras...)
    mientras la herramienta CAD está activa."""

    def __init__(self, plugin):
        super().__init__()
        self.plugin = plugin

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.ShortcutOverride and self.plugin.active():
            k = ev.key()
            mods = ev.modifiers()
            ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
            if k in FKEYS or k in (Qt.Key.Key_Escape, Qt.Key.Key_Delete, Qt.Key.Key_Return, Qt.Key.Key_Enter,
                                   Qt.Key.Key_Space, Qt.Key.Key_Backspace):
                ev.accept()
                return True
            if ctrl and (k in CTRL or k in CTRL_TOGGLE or k in (Qt.Key.Key_9, Qt.Key.Key_0, Qt.Key.Key_E, Qt.Key.Key_Tab)):
                ev.accept()
                return True
            if not ctrl and not (mods & Qt.KeyboardModifier.AltModifier) and ev.text() and ev.text().isprintable():
                ev.accept()
                return True
        return False


class _WindowWatch(QObject):
    """Sigue el estado de la ventana de QGIS: recuerda si estaba maximizada antes de la pantalla completa (la de
    QPlans-CAD o la propia de QGIS) y deshace el espacio de trabajo CAD si la ventana sale por otro camino."""

    def __init__(self, plugin):
        super().__init__()
        self.plugin = plugin

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Type.WindowStateChange:
            old = ev.oldState()
            if obj.isFullScreen() and not (old & Qt.WindowState.WindowFullScreen):
                self.plugin._win_max = bool(old & Qt.WindowState.WindowMaximized)
            QTimer.singleShot(0, self.plugin.window_state_changed)
        elif t == QEvent.Type.Close:
            # QGIS guarda al cerrar qué barras y paneles se ven: que no recuerde los que ocultó QPlans-CAD
            self.plugin.exit_cad_fullscreen()
        return False


class QPlansCadPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.settings = Settings()
        self.engine = CommandEngine(self, iface, self.settings)
        load_all()
        self.engine.commands = dict(COMMANDS)
        self.engine.aliases = build_alias_map(self.settings.get('LANG_ALIASES'), self.settings.user_aliases())
        self.documents = []
        self.grip_modes = list(GRIP_MODES)
        self.tool = None
        self.views = []
        self.actions = []
        self.docks = {}
        self._compare_rbs = []
        self._prev_canvas_color = None
        self._applied_color = None
        self._clean = None
        self._focus = None          # barras, paneles y menú de QGIS ocultos por la pantalla completa CAD
        self._win_max = True        # ¿estaba maximizada la ventana antes de la pantalla completa?
        self.winwatch = None
        self._cad_open = False      # QPlans-CAD a la vista, aunque se esté usando otra herramienta de QGIS
        self._locator = None        # (buscador de QGIS, ancho mínimo original) mientras se le permite encogerse
        self.autosave = QTimer()
        self.autosave.timeout.connect(self._autosave)

    # ================================================================== ciclo de vida
    @property
    def canvas(self):
        return self.iface.mapCanvas()

    def initGui(self):  # noqa: N802
        from .engine.maptool import CadMapTool
        from .ui.commandline import CommandLine
        from .ui.docks import BlocksPalette, HelpPanel, LayerManager, PropertiesPanel, QuickCalc, Tutorial
        from .ui.profile import ProfilePanel
        from .ui.ribbon import Ribbon
        mw = self.iface.mainWindow()
        icon = QIcon(os.path.join(HERE, 'icon.png'))
        self.action = QAction(icon, 'QPlans-CAD (modo CAD)', mw)
        self.action.setCheckable(True)
        self.action.setToolTip('Activa el modo CAD: mira, línea de comandos, referencias a objetos y cinta de AutoCAD')
        self.action.triggered.connect(self.toggle_active)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu('&QPlans-CAD', self.action)
        for text, cmd in (('Nuevo dibujo...', 'NEW'), ('Abrir dibujo (.gpkg, .dxf, .dwg)...', 'OPEN'),
                          ('Tutorial para usuarios de AutoCAD', 'TUTORIAL'), ('Ayuda y buscador de comandos (F1)', 'HELP'),
                          ('Guía de AutoCAD en PDF', 'PDFGUIDE'), ('Acerca de QPlans-CAD', 'ABOUT')):
            a = QAction(text, mw)
            a.triggered.connect(lambda _=False, c=cmd: self._menu_cmd(c))
            self.iface.addPluginToMenu('&QPlans-CAD', a)
            self.actions.append(a)
        self.cmdline = CommandLine(self, self.engine, mw)
        self.ribbon = Ribbon(self, self.engine, mw)
        self.layers_dock = LayerManager(self, mw)
        self.props_dock = PropertiesPanel(self, mw)
        self.help_dock = HelpPanel(self, mw)
        self.blocks_dock = BlocksPalette(self, mw)
        self.calc_dock = QuickCalc(self, mw)
        self.tutorial_dock = Tutorial(self, mw)
        self.profile_dock = ProfilePanel(self, mw)
        self.docks = {'cmd': self.cmdline, 'ribbon': self.ribbon, 'layers': self.layers_dock, 'props': self.props_dock,
                      'help': self.help_dock, 'blocks': self.blocks_dock, 'calc': self.calc_dock,
                      'tutorial': self.tutorial_dock, 'profile': self.profile_dock}
        self.iface.addDockWidget(Qt.DockWidgetArea.TopDockWidgetArea, self.ribbon)
        self.iface.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.cmdline)
        for d in (self.layers_dock, self.props_dock, self.help_dock, self.blocks_dock, self.calc_dock, self.tutorial_dock,
                  self.profile_dock):
            self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, d)
            d.hide()
        self.ribbon.hide()
        self.cmdline.hide()
        self._build_status_bar()
        self.tool = CadMapTool(self.canvas, self.engine, self)
        self.tool.setAction(self.action)
        self.keyfilter = _KeyFilter(self)
        self.canvas.installEventFilter(self.keyfilter)
        # Esc también sale de la pantalla completa con el foco en una paleta o con otra herramienta de QGIS
        self.esc_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), mw)
        self.esc_shortcut.setEnabled(False)
        self.esc_shortcut.activated.connect(self.escape)
        self.esc_shortcut.activatedAmbiguously.connect(self.escape)
        self.cmdline.edit.installEventFilter(self.keyfilter)
        self.winwatch = _WindowWatch(self)
        mw.installEventFilter(self.winwatch)
        # señales
        self.engine.selectionChanged.connect(self._selection_changed)
        self.engine.commandEnded.connect(lambda *_: self.refresh_ui())
        self.engine.commandStarted.connect(lambda *_: self._clear_compare())
        self.engine.docChanged.connect(lambda *_: self.refresh_ui())
        self.settings.changed.connect(self._setting_changed)
        self.canvas.mapToolSet.connect(self._tool_changed)
        self.canvas.canvasColorChanged.connect(self._color_changed)
        QgsProject.instance().readProject.connect(self._project_read)
        QgsProject.instance().cleared.connect(self._project_cleared)
        self._project_read()
        self.apply_settings()
        self.iface.initializationCompleted.connect(self._qgis_ready)
        self.message('QPlans-CAD listo. Active el modo CAD con el botón de la barra de herramientas y escriba un comando '
                     '(NUEVO, ABRE, L, C...). F1 = ayuda.')

    def unload(self):
        try:
            if self.engine.gen is not None:
                self.engine.cancel()
            for d in list(self.documents):
                d.flush_activity()
            self.autosave.stop()
            self._clear_compare()
            self.exit_cad_fullscreen()
            if self._clean is not None:
                self.toggle_clean_screen()
            self.iface.mainWindow().removeEventFilter(self.winwatch)
            self.winwatch = None
            if self.canvas.mapTool() is self.tool:
                self.canvas.unsetMapTool(self.tool)
            self._release_locator()
            self.canvas.removeEventFilter(self.keyfilter)
            self.esc_shortcut.setEnabled(False)
            self.esc_shortcut.deleteLater()
            try:
                self.iface.initializationCompleted.disconnect(self._qgis_ready)
                self.canvas.mapToolSet.disconnect(self._tool_changed)
                self.canvas.canvasColorChanged.disconnect(self._color_changed)
                QgsProject.instance().readProject.disconnect(self._project_read)
                QgsProject.instance().cleared.disconnect(self._project_cleared)
            except (TypeError, RuntimeError):
                pass
            if self.tool is not None:
                self.tool.remove_items()
            self._restore_canvas_color()
            for d in self.docks.values():
                self.iface.removeDockWidget(d)
                d.deleteLater()
            sb = self.iface.mainWindow().statusBar()
            sb.removeWidget(self.status_widget)
            self.status_widget.deleteLater()
            self.iface.removeToolBarIcon(self.action)
            self.iface.removePluginMenu('&QPlans-CAD', self.action)
            for a in self.actions:
                self.iface.removePluginMenu('&QPlans-CAD', a)
        except Exception as e:  # el cierre nunca debe impedir descargar el complemento
            QgsMessageLog.logMessage('Error al descargar: %s' % e, 'QPlans-CAD', Qgis.MessageLevel.Warning)

    # ================================================================== modo CAD
    def active(self):
        return self.tool is not None and self.canvas.mapTool() is self.tool

    def toggle_active(self, checked=False):
        if self.active():
            self._cad_open = False
            self.canvas.unsetMapTool(self.tool)
            self.action.setChecked(False)
        else:
            self.activate()

    # ================================================================== ventana de QGIS
    def _qgis_ready(self):
        """QGIS terminó de abrir. Si la cinta quedó a la vista en la sesión anterior, QGIS la vuelve a mostrar pero sin
        el modo CAD: se activa para que funcionen el fondo, la mira y las teclas."""
        if self.tool is None:
            return
        if (self.ribbon.isVisible() or self.cmdline.isVisible()) and not self.active():
            self.activate()
        self._relax_locator()
        QTimer.singleShot(0, self._fit_window)

    def _relax_locator(self):
        """La barra de estado fija el ancho mínimo de la ventana, y el buscador de QGIS (Ctrl+K) pide él solo un tercio
        de una pantalla chica. Si no cabe todo, se le permite encogerse; al descargar el complemento se le devuelve."""
        mw = self.iface.mainWindow()
        w = mw.findChild(QWidget, 'LocatorWidget')
        if w is None or self._locator is not None or mw.screen() is None:
            return
        # 250: lo que crece el cuadro de coordenadas de QGIS con coordenadas proyectadas largas
        if mw.minimumSizeHint().width() + 250 > mw.screen().availableGeometry().width() and w.minimumWidth() > 100:
            self._locator = (w, w.minimumWidth())
            w.setMinimumWidth(100)

    def _release_locator(self):
        if self._locator is not None:
            w, n = self._locator
            self._locator = None
            try:
                w.setMinimumWidth(n)
            except RuntimeError:
                pass

    def _fit_window(self):
        """Si la ventana quedó más grande que la pantalla, sus botones y el borde derecho no se ven: se maximiza."""
        mw = self.iface.mainWindow()
        if self.winwatch is None or not mw.isVisible() or mw.isFullScreen() or mw.isMaximized() or mw.isMinimized():
            return
        room = mw.screen().availableGeometry()
        if mw.width() > room.width() or mw.height() > room.height():
            mw.showMaximized()

    def close_cad(self):
        """Cierra QPlans-CAD (la ✕ de la cinta): cancela el comando, oculta cinta, línea de comandos, barra de
        estado y paletas, y devuelve QGIS a su herramienta de desplazamiento. Los dibujos quedan abiertos y
        guardados; el botón QPlans-CAD lo vuelve a abrir tal como estaba."""
        if self.engine.gen is not None:
            self.engine.cancel()
        self.exit_cad_fullscreen()
        if self.active():
            self.canvas.unsetMapTool(self.tool)
            try:
                self.iface.actionPan().trigger()
            except Exception:
                ignorado('plugin.close_cad')
        self._cad_open = False
        self.action.setChecked(False)
        for d in self.docks.values():
            d.hide()
        self.status_widget.hide()
        self._sync_escape()
        self._restore_canvas_color()

    def activate(self):
        if self.settings.get('RIBBON'):
            self.ribbon.show()
        if self.settings.get('COMMANDLINE'):
            self.cmdline.show()
        self.status_widget.show()
        self._relax_locator()
        self._cad_open = True
        self._apply_canvas_color()
        self.canvas.setMapTool(self.tool)
        self.canvas.setFocus()
        self.action.setChecked(True)
        self._sync_escape()
        if not self.documents:
            self.message('No hay dibujos abiertos: escriba NUEVO para crear uno o ABRE para abrir un .gpkg o .dxf.')

    def _tool_changed(self, new, old=None):
        on = new is self.tool
        self.action.setChecked(on)
        if not on:
            if self.engine.gen is not None:
                self.engine.cancel()
            if not self._cad_open:          # con la cinta a la vista, usar la mano o el zoom de QGIS no aclara el fondo
                self._restore_canvas_color()
        self._sync_escape()

    def _menu_cmd(self, cmd):
        if not self.active():
            self.activate()
        self.engine.run_command(cmd)

    def background_color(self):
        if self.settings.get('BACKGROUND_UI') == 'cad':
            doc = self.engine.doc
            return (doc.var('BACKGROUND') if doc else None) or '#212830'
        return self.canvas.canvasColor().name()

    def _apply_canvas_color(self):
        if not self._cad_open:
            return
        if self.settings.get('BACKGROUND_UI') != 'cad':
            self._restore_canvas_color()
            return
        if self._prev_canvas_color is None:
            self._prev_canvas_color = self.canvas.canvasColor()
        color = QColor(self.background_color())
        self._applied_color = color.name()
        self.canvas.setCanvasColor(color)
        self.canvas.refresh()

    def _color_changed(self):
        QTimer.singleShot(0, self._project_background)      # cuando QGIS termine de abrir o crear el proyecto

    def _project_background(self):
        """QGIS pone el fondo propio de cada proyecto al abrirlo: se guarda para devolverlo y se repone el elegido."""
        if self.tool is not None and self._cad_open and self.settings.get('BACKGROUND_UI') == 'cad':
            now = self.canvas.canvasColor().name()
            if now != QColor(self.background_color()).name():
                if now != self._applied_color:      # lo puso QGIS, no QPlans-CAD
                    self._prev_canvas_color = self.canvas.canvasColor()
                self._apply_canvas_color()

    def _restore_canvas_color(self):
        if self._prev_canvas_color is not None:
            self.canvas.setCanvasColor(self._prev_canvas_color)
            self._prev_canvas_color = None
            self.canvas.refresh()

    # ================================================================== barra de estado
    def _build_status_bar(self):
        from .ui.statusstrip import StatusStrip
        w = StatusStrip()
        self.coords = QLabel('0.0000, 0.0000')
        self.coords.setToolTip('Coordenadas del cursor en el SCP actual')
        w.add(self.coords, 90)      # QGIS ya muestra coordenadas: es lo primero que cede
        model = QLabel(' MODELO ')
        model.setToolTip('Espacio modelo. Las presentaciones se hacen con PRESENTACION (composiciones de QGIS).')
        w.add(model, 80)
        self.toggle_btns = {}
        for text, var, key, desc in STATUS_TOGGLES:
            b = QToolButton()
            b.setText(text)
            b.setCheckable(True)
            b.setAutoRaise(True)
            b.setToolTip('%s%s' % (desc, ' (%s)' % key if key else ''))
            b.clicked.connect(lambda checked, v=var: self.toggle(v))
            if var == 'OSMODE_ON':
                b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                b.customContextMenuRequested.connect(self._osnap_status_menu)
            if var == 'POLARMODE':
                b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                b.customContextMenuRequested.connect(self._polar_status_menu)
            w.add(b, STATUS_ORDER.index(var) if var in STATUS_ORDER else 20)
            self.toggle_btns[var] = b
            if var == 'OSMODE_ON':
                # tolerancia del snap, visible y editable con un clic
                t = QToolButton()
                t.setAutoRaise(True)
                t.setToolTip('Tolerancia del snap (referencia a objetos). Clic para cambiarla.')
                t.clicked.connect(lambda _=False: self._snaptol_menu())
                w.add(t, 12)
                self.snaptol_btn = t
        s = QToolButton()
        s.setAutoRaise(True)
        s.setToolTip('Forma del área para seleccionar con el ratón: rectángulo, lazo, polígono o círculo. '
                     'Clic para cambiarla.')
        s.clicked.connect(lambda _=False: self._selshape_menu())
        w.add(s, 14)
        self.selshape_btn = s
        u = QToolButton()
        u.setAutoRaise(True)
        u.setToolTip('Unidad de longitud para mostrar y escribir medidas. Clic para cambiarla.')
        u.clicked.connect(lambda _=False: self._lenunit_menu())
        w.add(u, 13)
        self.lenunit_btn = u
        a = QToolButton()
        a.setAutoRaise(True)
        a.setToolTip('Escala de anotación (CANNOSCALE): los textos y cotas anotativos se ajustan a ella. '
                     'Clic para cambiarla o activar Anotativo.')
        a.clicked.connect(lambda _=False: self._annoscale_menu())
        w.add(a, 11)
        self.annoscale_btn = a
        self.iso_lbl = QLabel('')
        self.iso_lbl.setStyleSheet('color:#e0a030; font-weight:bold;')
        w.add(self.iso_lbl, 9)
        self.rec_lbl = QLabel('')
        self.rec_lbl.setStyleSheet('color:#e04040; font-weight:bold;')
        w.add(self.rec_lbl, 9)
        w.setStyleSheet('QToolButton { padding: 0 3px; font-size: 8pt; } QToolButton:checked { background:#2f6fb5; '
                        'color:white; border-radius:2px; }')
        self.status_widget = w
        self.iface.mainWindow().statusBar().addPermanentWidget(w)
        w.hide()

    def _osnap_status_menu(self, pos):
        from .core.settings import OSNAP_BITS
        m = QMenu()
        mode = int(self.settings.get('OSMODE') or 0)
        for code, bit, name in OSNAP_BITS:
            a = m.addAction(name)
            a.setCheckable(True)
            a.setChecked(bool(mode & bit))
            a.triggered.connect(lambda on, b=bit: self.settings.set('OSMODE', (int(self.settings.get('OSMODE') or 0) | b) if on
                                                                     else (int(self.settings.get('OSMODE') or 0) & ~b)))
        m.addSeparator()
        m.addAction('Tolerancia del snap...').triggered.connect(lambda: self.engine.run_command('SNAPTOL'))
        m.addAction('Parámetros de referencia a objetos...').triggered.connect(lambda: self.engine.run_command('DSETTINGS'))
        m.exec(self.toggle_btns['OSMODE_ON'].mapToGlobal(pos))

    def _snaptol_menu(self):
        from .core import units
        st = self.settings
        m = QMenu()
        mode = str(st.get('SNAPTOLMODE') or 'px')
        on = m.addAction('Snap activado (F3)')
        on.setCheckable(True)
        on.setChecked(bool(st.get('OSMODE_ON')))
        on.triggered.connect(lambda v: st.set('OSMODE_ON', bool(v)))
        m.addSeparator()
        m.addSection('En píxeles de pantalla')
        for px in (5, 10, 15, 20, 30, 50):
            a = m.addAction('%d px' % px)
            a.setCheckable(True)
            a.setChecked(mode == 'px' and int(st.get('APERTURE') or 10) == px)
            a.triggered.connect(lambda _=False, px=px: (st.set('APERTURE', px), st.set('SNAPTOLMODE', 'px'),
                                                        st.set('OSMODE_ON', True)))
        m.addSection('Como distancia real')
        doc = self.engine.doc
        for d in (0.05, 0.1, 0.25, 0.5, 1.0, 5.0):
            a = m.addAction(units.fmt_len(d, doc))
            a.setCheckable(True)
            a.setChecked(mode == 'dist' and abs(float(st.get('SNAPTOLDIST') or 0) - d) < 1e-9)
            a.triggered.connect(lambda _=False, d=d: (st.set('SNAPTOLDIST', d), st.set('SNAPTOLMODE', 'dist'),
                                                      st.set('OSMODE_ON', True)))
        m.addSeparator()
        m.addAction('Otra tolerancia...').triggered.connect(lambda: self.engine.run_command('SNAPTOL'))
        ap = m.addAction('Mostrar círculo de alcance')
        ap.setCheckable(True)
        ap.setChecked(bool(st.get('APBOX')))
        ap.triggered.connect(lambda v: st.set('APBOX', bool(v)))
        m.addAction('Tipos de referencia (extremo, medio, centro...)...').triggered.connect(
            lambda: self.engine.run_command('DSETTINGS'))
        m.exec(self.snaptol_btn.mapToGlobal(self.snaptol_btn.rect().topLeft()))
        self._sync_status()

    def fill_shape_menu(self, m):
        """Formas del área de selección, con la actual marcada."""
        from .engine import selection as SEL
        cur = self.settings.get('SELSHAPE')
        for code, name, how in SEL.SHAPES:
            a = m.addAction(name)
            a.setCheckable(True)
            a.setChecked(code == cur)
            a.setToolTip(how)
            a.triggered.connect(lambda _=False, c=code: self.set_selection_shape(c))

    def set_selection_shape(self, code):
        from .engine import selection as SEL
        self.settings.set('SELSHAPE', code)
        self.message(SEL.shape_message(code))

    def _selshape_menu(self):
        m = QMenu()
        self.fill_shape_menu(m)
        m.exec(self.selshape_btn.mapToGlobal(self.selshape_btn.rect().topLeft()))

    def _lenunit_menu(self):
        from .core import units
        doc = self.engine.doc
        if doc is None:
            return
        m = QMenu()
        cur = units.code(doc)
        for c in units.ORDER:
            a = m.addAction('%s (%s)' % (units.UNITS[c][2], c))
            a.setCheckable(True)
            a.setChecked(c == cur)
            a.triggered.connect(lambda _=False, c=c: self.engine.run_command('LENUNIT ' + c))
        m.exec(self.lenunit_btn.mapToGlobal(self.lenunit_btn.rect().topLeft()))

    def _annoscale_menu(self):
        from .core import anno as A
        doc = self.engine.doc
        if doc is None:
            return
        m = QMenu()
        cur = A.scale_factor(doc.var('CANNOSCALE', '1:1'))
        for s in doc.meta.get('escalas') or []:
            f = A.scale_factor(s)
            if f is None:
                continue
            act = m.addAction(s)
            act.setCheckable(True)
            act.setChecked(cur is not None and abs(f - cur) < 1e-9)
            act.triggered.connect(lambda _=False, s=s: self.engine.run_command('CANNOSCALE ' + s))
        m.addSeparator()
        on = bool(int(doc.var('ANNOTATIVE', 0)))
        act = m.addAction('Crear objetos anotativos')
        act.setCheckable(True)
        act.setChecked(on)
        act.triggered.connect(lambda _=False: self.engine.run_command('ANNOTATIVE ' + ('NO' if on else 'SI')))
        m.addAction('Editar lista de escalas...').triggered.connect(lambda _=False: self.engine.run_command('SCALELISTEDIT'))
        m.exec(self.annoscale_btn.mapToGlobal(self.annoscale_btn.rect().topLeft()))

    def _polar_status_menu(self, pos):
        m = QMenu()
        cur = float(self.settings.get('POLARANG') or 15.0)
        for a in (90, 45, 30, 22.5, 18, 15, 10, 5):
            act = m.addAction('%s°' % G.fmt(a, 1))
            act.setCheckable(True)
            act.setChecked(abs(a - cur) < 1e-9)
            act.triggered.connect(lambda _=False, a=a: (self.settings.set('POLARANG', float(a)), self.settings.set('POLARMODE', True)))
        m.addSeparator()
        m.addAction('Parámetros de rastreo...').triggered.connect(lambda: self.engine.run_command('DSETTINGS'))
        m.exec(self.toggle_btns['POLARMODE'].mapToGlobal(pos))

    def _sync_status(self):
        if getattr(self, 'snaptol_btn', None) is not None:
            from .commands.settingscmds import snap_tol_text
            self.snaptol_btn.setText('±' + snap_tol_text(self.settings, self.engine.doc))
        if getattr(self, 'lenunit_btn', None) is not None:
            from .core import units
            self.lenunit_btn.setText(units.abbr(self.engine.doc) if self.engine.doc else 'm')
        if getattr(self, 'selshape_btn', None) is not None:
            from .engine import selection as SEL
            self.selshape_btn.setText('SEL: %s' % SEL.SHAPE_NAMES.get(self.settings.get('SELSHAPE'), 'Rectángulo'))
        if getattr(self, 'annoscale_btn', None) is not None:
            doc = self.engine.doc
            sc = str(doc.var('CANNOSCALE', '1:1')) if doc else '1:1'
            on = bool(doc and int(doc.var('ANNOTATIVE', 0)))
            self.annoscale_btn.setText(('▲ ' if on else '') + sc)
        for var, b in self.toggle_btns.items():
            if var == 'LWDISPLAY':
                doc = self.engine.doc
                b.setChecked(bool(int(doc.var('LWDISPLAY', 1))) if doc else False)
            else:
                b.setChecked(bool(self.settings.get(var)))
        self.status_widget.refit()

    def toggle(self, var):
        if var == 'LWDISPLAY':
            doc = self.engine.doc
            if doc is None:
                return
            v = 0 if int(doc.var('LWDISPLAY', 1)) else 1
            doc.set_var('LWDISPLAY', v)
            doc.dirty_style = True
            doc.refresh()
        else:
            v = self.settings.toggle(var)
            if var == 'ORTHOMODE' and v and self.settings.get('POLARMODE'):
                self.settings.set('POLARMODE', False)
            elif var == 'POLARMODE' and v and self.settings.get('ORTHOMODE'):
                self.settings.set('ORTHOMODE', False)
        self.message('<%s %s>' % (TOGGLE_NAMES.get(var, var), 'activado' if v else 'desactivado'))
        self._sync_status()
        self.canvas.setFocus()

    def show_coords(self, p):
        if p is None:
            return
        q = self.engine.ucs.to_ucs(p)
        prec = int(self.engine.doc.var('LUPREC', 4)) if self.engine.doc else 4
        self.coords.setText('%s, %s' % (G.fmt(q[0], prec), G.fmt(q[1], prec)))

    def set_isolation_flag(self, on):
        self.iso_lbl.setText(' AISLADO ' if on else '')
        self.status_widget.refit()
        self.iso_lbl.setToolTip('Hay objetos aislados u ocultos: DESAISLAROBJETOS para mostrar todo.' if on else '')

    def set_recording_flag(self, on):
        self.rec_lbl.setText(' ● GRABANDO ' if on else '')
        self.status_widget.refit()

    # ================================================================== teclado
    def handle_global_key(self, e):
        k = e.key()
        mods = e.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        if k in FKEYS and not ctrl:
            kind, arg = FKEYS[k]
            if kind == 'cmd':
                self.engine.run_command(arg) if self.engine.gen is None else self.show_help(self.engine.cmd_name)
            elif kind == 'history':
                self.show_history()
            elif kind == 'toggle':
                self.toggle(arg)
            elif kind == 'isoplane':
                self._cycle_isoplane()
            else:
                self.message(arg)
            return True
        if not ctrl:
            return False
        if shift and k in CTRL_SHIFT:
            self._ctrl_cmd(CTRL_SHIFT[k])
            return True
        if k in CTRL_TOGGLE:
            self.toggle(CTRL_TOGGLE[k])
            return True
        if k == Qt.Key.Key_E:
            self._cycle_isoplane()
            return True
        if k == Qt.Key.Key_9:
            self.settings.set('COMMANDLINE', not self.settings.get('COMMANDLINE'))
            return True
        if k == Qt.Key.Key_0:
            self.toggle_clean_screen()
            return True
        if k == Qt.Key.Key_Tab:
            if len(self.documents) > 1:
                i = self.documents.index(self.engine.doc) if self.engine.doc in self.documents else -1
                self.set_current(self.documents[(i + 1) % len(self.documents)])
            return True
        if k in CTRL:
            self._ctrl_cmd(CTRL[k])
            return True
        return False

    def _ctrl_cmd(self, name):
        # como en AutoCAD: un atajo Ctrl durante un comando cancela primero el comando
        if self.engine.gen is not None:
            self.engine.cancel()
        self.engine.run_command(name)

    def _cycle_isoplane(self):
        p = (int(self.settings.get('ISOPLANE') or 0) + 1) % 3
        self.settings.set('ISOPLANE', p)
        self.message('<Isoplano %s>' % ['Izquierdo', 'Superior', 'Derecho'][p])

    def handle_canvas_key(self, e):
        if self.handle_global_key(e):
            return True
        k = e.key()
        tool = self.tool
        txt = self.cmdline.edit.text()
        if k == Qt.Key.Key_Escape:
            self.escape()
            return True
        if k == Qt.Key.Key_Delete and self.engine.gen is None:
            if self.engine.selection:
                self.engine.run_command('ERASE')
            return True
        if tool.hot is not None and self.engine.gen is None:
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
                if not txt.strip():
                    tool.cycle_grip_mode()
                else:
                    self._grip_text(txt.strip())
                    self.cmdline.edit.clear()
                return True
        return self.cmdline.feed_key(e)

    def escape(self):
        """Esc: cancela lo que esté en curso (lo escrito, el pinzamiento, la ventana, el comando o la selección).
        Si no hay nada que cancelar, sale de la pantalla completa (la de QPlans-CAD, la de QGIS o las dos) y de la
        pantalla limpia, y deja la ventana como estaba."""
        tool, eng = self.tool, self.engine
        typed = bool(self.cmdline.edit.text().strip())
        self.cmdline.edit.clear()
        if tool.hot is not None:
            tool.cancel_grip()
            return
        if tool.win_first is not None:
            tool.clear_temp()
            return
        busy = typed or eng.gen is not None or bool(eng.script) or bool(eng.selection)
        eng.cancel()
        tool.clear_temp()
        if busy:
            return
        if self._focus is not None:
            self.exit_cad_fullscreen()
            return
        if self._clean is not None:
            self.toggle_clean_screen()
        if self._cad_in_fullscreen():
            self._set_fullscreen(False)

    def _cad_in_fullscreen(self):
        """QGIS a pantalla completa con QPlans-CAD a la vista. Con QPlans-CAD cerrado, Esc es solo de QGIS."""
        return self.iface.mainWindow().isFullScreen() and (self.active() or self.ribbon.isVisible())

    def _sync_escape(self):
        self.esc_shortcut.setEnabled(self._focus is not None or self._clean is not None or self._cad_in_fullscreen())

    def finish_typing(self):
        """Termina el TEXTO en curso guardando la línea que se estaba escribiendo."""
        txt = self.cmdline.edit.text()
        self.cmdline.edit.clear()
        for s in ([txt] if txt.strip() else []) + ['']:
            if getattr(self.engine.req, 'click_ends', False):
                self.engine.input_text(s)

    def _grip_text(self, t):
        from .engine import inputparse as IP
        tool = self.tool
        u = t.upper()
        if u in ('C', 'COPIAR', 'COPY'):
            tool.grip_copy = not tool.grip_copy
            self.message('** %s ** (Varias copias %s)' % (self.grip_modes[tool.grip_mode], 'sí' if tool.grip_copy else 'no'))
            return
        if u in ('X', 'SALIR', 'EXIT'):
            tool.cancel_grip()
            return
        for i, m in enumerate(self.grip_modes):
            if u in (m, m[:2]):
                tool.grip_mode = i
                self.message('** %s **' % m)
                return
        base = tool.hot['pt']
        mode = self.grip_modes[tool.grip_mode]
        if mode in ('GIRAR', 'ESCALA'):
            v = IP.parse_number(t, self.engine._param_names())
            if v is not None:
                import math
                p = G.polar(base, math.radians(v) + self.engine.ucs.angle, 1.0) if mode == 'GIRAR' else (base[0] + v, base[1])
                tool._apply_grip(p)
                return
        if tool.sizing_arrows():
            v = IP.parse_number(t, self.engine._param_names())
            if v is None or v <= 0:
                self.message('Escriba un tamaño mayor que cero.')
                return
            from .commands.dims import arrow_tips
            tip, ang = arrow_tips(tool.hot['ent'].d)[tool.hot['idx']]
            tool._apply_grip(G.polar(tip, ang, v))
            return
        p = IP.parse_point(t, base, self.engine.ucs, self.engine.cursor, self.engine._param_names())
        if p is None:
            self.message('Punto no válido.')
            return
        tool._apply_grip(p)

    # ================================================================== mensajes y paletas
    def message(self, text):
        self.engine.message.emit(text)

    def show_history(self):
        self.cmdline.show()
        self.cmdline.toggle_history()

    def _show_dock(self, d):
        d.show()
        d.raise_()
        if hasattr(d, 'refresh'):
            d.refresh()

    def show_layer_manager(self):
        self._show_dock(self.layers_dock)

    def show_properties(self):
        self._show_dock(self.props_dock)

    def show_help(self, word=''):
        self.help_dock.show_topic(word or '')

    def show_blocks_palette(self):
        self._show_dock(self.blocks_dock)

    def show_quickcalc(self):
        self._show_dock(self.calc_dock)

    def show_tutorial(self):
        self._show_dock(self.tutorial_dock)

    def update_status_marks(self):
        """Anillos de estado de mantención en la planta (ver MARCASESTADO)."""
        if self.tool is None:
            return
        from .commands.profile import status_marks
        try:
            marks = status_marks(self.engine.doc)
        except Exception as e:      # una ficha dañada no debe impedir dibujar
            QgsMessageLog.logMessage('Marcas de estado: %s' % e, 'QPlans-CAD', Qgis.MessageLevel.Warning)
            marks = []
        ov = self.tool.overlay
        if marks or ov.status:
            ov.status = marks
            ov.update()

    def show_object_profile(self, inst):
        self.profile_dock.set_object(inst)
        self._show_dock(self.profile_dock)

    def last_command_for_help(self):
        return self.engine.last_cmd

    def toggle_clean_screen(self):
        if self._clean is None:
            docks = [d for d in self.docks.values() if d.isVisible() and d is not self.cmdline]
            # 'window': la pantalla limpia puso la ventana a pantalla completa y le toca devolverla
            self._clean = {'docks': docks, 'window': not self.iface.mainWindow().isFullScreen()}
            for d in docks:
                d.hide()
            self._set_fullscreen(True)
            self.message('<Pantalla limpia activada> (Esc o Ctrl+0 para volver)')
        else:
            window = self._clean['window']
            self._restore_clean()
            if window and self._focus is None:
                self._set_fullscreen(False)
            self.message('<Pantalla limpia desactivada>')
        self._sync_escape()

    def _restore_clean(self):
        st, self._clean = self._clean, None
        for d in (st['docks'] if st else []):
            d.show()

    # ================================================================== pantalla completa CAD
    def _set_fullscreen(self, on):
        """Pone o quita la pantalla completa de la ventana de QGIS y, al quitarla, la deja como estaba.
        Se usa la acción de QGIS (Ver › Alternar modo de pantalla completa) porque QGIS lleva su propia cuenta del
        modo: con showFullScreen() o showNormal() a secas quedaría desfasada y su opción no respondería. Si ya venía
        desfasada, el primer disparo solo la pone al día y el segundo hace el cambio."""
        mw = self.iface.mainWindow()
        if mw.isFullScreen() == on:
            return
        maximized = mw.isMaximized() if on else self._win_max
        act = mw.findChild(QAction, 'mActionToggleFullScreen')
        for _ in range(2 if act is not None else 0):
            act.trigger()
            if mw.isFullScreen() == on:
                break
        if on:
            if not mw.isFullScreen():
                mw.showFullScreen()
        elif mw.isFullScreen() or mw.isMaximized() != maximized:
            if maximized:
                mw.showMaximized()
            else:
                mw.showNormal()
            QTimer.singleShot(0, self._fit_window)
        self._win_max = maximized

    def window_state_changed(self):
        """La ventana cambió de estado, quizá desde el menú o el atajo de QGIS."""
        if self.winwatch is None:
            return
        if self._focus is not None and not self.iface.mainWindow().isFullScreen():
            self.exit_cad_fullscreen()
        self._sync_escape()

    def cad_fullscreen(self):
        return self._focus is not None

    def toggle_cad_fullscreen(self):
        if self._focus is None:
            self.enter_cad_fullscreen()
        else:
            self.exit_cad_fullscreen()

    def enter_cad_fullscreen(self):
        """Espacio de trabajo CAD a pantalla completa: oculta menús, barras de herramientas y paneles de QGIS y
        deja solo el lienzo con la cinta, la línea de comandos, la barra de estado y las paletas de QPlans-CAD.
        Se recuerda exactamente qué se ocultó para devolverlo tal cual al salir."""
        if self._focus is not None:
            return
        if not self.active():
            self.activate()
        mw = self.iface.mainWindow()
        own = set(self.docks.values())
        bars = [t for t in mw.findChildren(QToolBar) if t.parent() is mw and t.isVisible()]
        docks = [d for d in mw.findChildren(QDockWidget) if d.parent() is mw and d not in own and d.isVisible()]
        focus = {'bars': bars, 'docks': docks, 'menu': mw.menuBar().isVisible()}
        for w in bars + docks:
            w.hide()
        mw.menuBar().hide()
        self._set_fullscreen(True)
        self._focus = focus
        if self.settings.get('RIBBON'):
            self.ribbon.show()
        self.ribbon.set_fullscreen_state(True)
        self._sync_escape()
        self.canvas.setFocus()
        self.message('<Pantalla completa CAD> Menús y paneles de QGIS ocultos. Pulse Esc para volver (también '
                     'Ctrl+Mayús+F o el botón ⛶ de la cinta).')

    def exit_cad_fullscreen(self):
        """Devuelve menús, barras, paneles y paletas, y saca la ventana de la pantalla completa aunque QGIS ya lo
        estuviera al entrar: al volver, la ventana queda como antes de cualquier pantalla completa."""
        st = self._focus
        if st is None:
            return
        self._focus = None
        mw = self.iface.mainWindow()
        try:
            self._restore_clean()
            self._set_fullscreen(False)
            mw.menuBar().setVisible(st['menu'])
            for w in st['bars'] + st['docks']:
                try:
                    w.show()
                except RuntimeError:        # un complemento descargado borró su panel mientras tanto
                    pass
        except RuntimeError:
            ignorado('plugin.exit_cad_fullscreen')
        if hasattr(self, 'ribbon'):
            self.ribbon.set_fullscreen_state(False)
        self._sync_escape()
        self.message('<Pantalla completa CAD desactivada>')

    def refresh_ui(self):
        if not hasattr(self, 'ribbon'):
            return
        self.ribbon.refresh_props()
        for d in (self.layers_dock, self.props_dock, self.blocks_dock):
            if d.isVisible():
                d.refresh()
        if self.profile_dock.isVisible():
            self.profile_dock.schedule_refresh()
        self.update_status_marks()
        self._sync_status()

    def _selection_changed(self):
        if self.props_dock.isVisible():
            self.props_dock.refresh()

    # ================================================================== ajustes
    def _setting_changed(self, name):
        if name in ('LANG_ALIASES', 'ALIASES'):
            self.reload_aliases()
        self.apply_settings()

    def apply_settings(self):
        if not hasattr(self, 'ribbon'):
            return
        if self.active():
            self.ribbon.setVisible(bool(self.settings.get('RIBBON')))
            self.cmdline.setVisible(bool(self.settings.get('COMMANDLINE')))
            self.status_widget.setVisible(bool(self.settings.get('STATUSBAR', True)))
        self._apply_canvas_color()
        minutes = int(self.settings.get('SAVETIME') or 0)
        if minutes > 0:
            self.autosave.start(minutes * 60000)
        else:
            self.autosave.stop()
        if self.tool is not None:
            self.tool._sync_items()
            self.tool.overlay.update()
            self.tool.grid.update()
        self._sync_status()

    def reload_aliases(self):
        self.engine.aliases = build_alias_map(self.settings.get('LANG_ALIASES'), self.settings.user_aliases())
        if hasattr(self, 'cmdline'):
            self.cmdline.rebuild_completer()

    def reload_commands(self):
        self.engine.commands = dict(COMMANDS)
        self.reload_aliases()
        if hasattr(self, 'ribbon'):
            self.ribbon.build()

    def ucs_changed(self):
        if self.tool is not None:
            self.tool._sync_items()
            self.tool.overlay.update()
            self.tool.grid.update()

    # ================================================================== vistas
    def push_view(self):
        self.views.append(QgsRectangle(self.canvas.extent()))
        del self.views[:-10]

    def pop_view(self):
        if not self.views:
            self.message('No hay vista previa guardada.')
            return
        self.canvas.setExtent(self.views.pop())
        self.canvas.refresh()

    def zoom_extents(self):
        doc = self.engine.doc
        r = doc.extent() if doc else QgsRectangle()
        if r.isNull() or r.isEmpty():
            if doc:
                lo, hi = doc.var('LIMMIN', [0, 0]), doc.var('LIMMAX', [420, 297])
                r = QgsRectangle(lo[0], lo[1], hi[0], hi[1])
            else:
                return
        if r.width() == 0 or r.height() == 0:
            r.grow(max(r.width(), r.height(), 1.0) * 0.5)
        r.scale(1.05)
        self.push_view()
        self.canvas.setExtent(r)
        self.canvas.refresh()

    def zoom_to_rect(self, x0, y0, x1, y1, entities=False):
        r = QgsRectangle(x0, y0, x1, y1)
        if entities and self.engine.doc is not None:
            e = self.engine.doc.extent()
            if not e.isNull() and not e.isEmpty():
                r = QgsRectangle(e)
                r.scale(1.2)
        self.push_view()
        self.canvas.setExtent(r)
        self.canvas.refresh()

    def add_bookmark(self):
        act = self.iface.mainWindow().findChild(QAction, 'mActionNewBookmark')
        if act:
            act.trigger()
        else:
            self.message('Use Ver > Nuevo marcador espacial de QGIS (Ctrl+B).')

    def new_map_view(self):
        try:
            n = len(self.iface.mapCanvases())
        except TypeError:
            n = 1
        self.iface.createNewMapCanvas('Ventana %d' % (n + 1))

    def open_map_themes(self):
        d = self.iface.mainWindow().findChild(QDockWidget, 'Layers')
        if d:
            d.show()
            d.raise_()

    def open_3d_view(self):
        act = self.iface.mainWindow().findChild(QAction, 'mActionNew3DMapCanvas')
        if act:
            act.trigger()
        else:
            self.message('La vista 3D de QGIS no está disponible en esta instalación (Ver > Nueva vista de mapa 3D).')

    def flash_geometry(self, g):
        if self.tool is not None:
            self.tool.flash(g)

    def show_compare(self, added, removed):
        self._clear_compare()
        for ents, color in ((added, '#30c050'), (removed, '#e04040')):
            if not ents:
                continue
            rb = QgsRubberBand(self.canvas, Qgis.GeometryType.Line)
            rb.setColor(QColor(color))
            rb.setWidth(3)
            from .core import entities as E
            parts = []
            for e in ents[:5000]:
                g = e if isinstance(e, QgsGeometry) else E.outline_geom(e)
                parts.extend(E.geom_lines(g))
            if parts:
                rb.setToGeometry(QgsGeometry.fromMultiPolylineXY([[QgsPointXY(*p) for p in l] for l in parts if len(l) > 1]), None)
            self._compare_rbs.append(rb)
        self.message('Comparación en pantalla: verde = solo en este dibujo, rojo = solo en el otro. '
                     'Desaparece al ejecutar otro comando.')

    def _clear_compare(self):
        for rb in self._compare_rbs:
            rb.reset()
            self.canvas.scene().removeItem(rb)
        self._compare_rbs = []

    # ================================================================== dibujos
    def default_folder(self):
        f = self.settings.get('DEFAULT_FOLDER')
        if f and os.path.isdir(f):
            return f
        home = QgsProject.instance().homePath()
        if home and os.path.isdir(home):
            return home
        f = os.path.join(os.path.expanduser('~'), 'Documents', 'QPlans-CAD')
        os.makedirs(f, exist_ok=True)
        return f

    def ensure_document(self):
        if self.engine.doc is not None:
            return self.engine.doc
        if self.documents:
            self.set_current(self.documents[0])
        else:
            self.new_drawing_dialog()
        return self.engine.doc

    def new_drawing_dialog(self):
        from .ui.dialogs import NewDrawingDialog
        crs = QgsProject.instance().crs()
        if not crs.isValid() or crs.isGeographic():
            crs = QgsCoordinateReferenceSystem('EPSG:3857')
        dlg = NewDrawingDialog(self.iface.mainWindow(), self.default_folder(), crs)
        if not dlg.run():
            return None
        path, crs, tpl = dlg.values()
        if not path:
            return None
        if crs.isGeographic():
            self.message('Aviso: el SRC elegido usa grados; para dibujar en metros elija un SRC proyectado.')
        return self.new_document(path, crs, tpl or self.settings.get('TEMPLATE') or None)

    def new_document(self, path, crs, template=None):
        if not path.lower().endswith('.gpkg'):
            path += '.gpkg'
        for d in list(self.documents):
            if os.path.normcase(d.path) == os.path.normcase(path):
                self.close_document(d, ask=False)
        tdoc = None
        if template and os.path.exists(template):
            try:
                tdoc = CadDocument.open(template)
            except Exception as e:
                self.message('No se pudo leer la plantilla: %s' % e)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        doc = CadDocument.create(path, crs, tdoc)
        if QgsProject.instance().count() == 0 or not QgsProject.instance().crs().isValid():
            QgsProject.instance().setCrs(crs)
        self._attach(doc)
        lo, hi = doc.var('LIMMIN', [0, 0]), doc.var('LIMMAX', [420, 297])
        self.zoom_to_rect(lo[0], lo[1], hi[0], hi[1])
        self.message('Dibujo nuevo: %s' % path)
        return doc

    def open_document(self, path):
        for d in self.documents:
            if os.path.normcase(d.path) == os.path.normcase(path):
                self.set_current(d)
                return d
        try:
            doc = CadDocument.open(path)
        except Exception as e:
            self.message('No se pudo abrir %s: %s' % (path, e))
            return None
        self._attach(doc)
        self.zoom_extents()
        self.message('Dibujo abierto: %s (%d objetos)' % (path, doc.count()))
        return doc

    def _attach(self, doc):
        doc.add_to_project()
        if doc not in self.documents:
            self.documents.append(doc)
        doc.metaChanged.connect(lambda key, d=doc: self._meta_changed(d, key))
        self.set_current(doc)

    def _meta_changed(self, doc, key):
        if doc is not self.engine.doc:
            return
        if key in ('capas', 'capa_actual', 'tipos_linea', 'vars'):
            if key != 'vars' or self.engine.gen is None:
                self.ribbon.refresh_props()
            if key in ('capas', 'capa_actual') and self.layers_dock.isVisible():
                self.layers_dock.refresh()
        if key == 'vars':
            self._sync_status()
        if key == 'bloques' and self.blocks_dock.isVisible():
            self.blocks_dock.refresh()
        if key in ('perfiles', 'inserciones') and self.profile_dock.isVisible():
            self.profile_dock.schedule_refresh()
        if key == 'perfiles':
            self.update_status_marks()
        if key == 'vars' and self.settings.get('BACKGROUND_UI') == 'cad':
            self._apply_canvas_color()

    def set_current(self, doc):
        if doc is self.engine.doc:
            return
        self.engine.set_doc(doc)
        if doc is not None:
            if doc.group is not None:
                self.iface.layerTreeView().setCurrentLayer(doc.layers.get('lin'))
            self.message('Dibujo actual: %s' % doc.name)
            self._apply_canvas_color()
        # el aviso AISLADO es de cada dibujo: no debe quedar encendido al pasar a otro
        self.set_isolation_flag(bool(doc is not None and (doc.isolated is not None or doc.hidden)))
        self.refresh_ui()

    def save_document(self, doc):
        """Las entidades se escriben en el GeoPackage al instante; guardar registra el historial y las propiedades."""
        import datetime
        doc.flush_activity()
        props = dict(doc.meta.get('props') or {})
        props['guardado'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        doc.set_meta('props', props, undo=False)
        if QgsProject.instance().fileName():
            QgsProject.instance().write()

    def close_document(self, doc, ask=True):
        if doc is None:
            return
        if self.engine.doc is doc and self.engine.gen is not None:
            self.engine.cancel()
        self.save_document(doc)
        try:
            doc.metaChanged.disconnect()
        except (TypeError, RuntimeError):
            pass
        doc.remove_from_project()
        if doc in self.documents:
            self.documents.remove(doc)
        if self.engine.doc is doc:
            self.engine.set_doc(None)
            if self.documents:
                self.set_current(self.documents[-1])
        self.refresh_ui()
        self.message('Dibujo cerrado: %s (los cambios ya estaban guardados en el archivo).' % doc.name)

    def _autosave(self):
        for d in self.documents:
            d.flush_activity()

    # ================================================================== proyecto QGIS
    def _project_read(self, *a):
        """Al abrir un proyecto QGIS que contiene dibujos de QPlans-CAD, se vuelven a conectar."""
        root = QgsProject.instance().layerTreeRoot()
        paths = []
        for grp in root.findGroups(True) if hasattr(root, 'findGroups') else []:
            p = grp.customProperty('qplaner/doc')
            if p and p not in paths:
                paths.append(p)
        for lyr in QgsProject.instance().mapLayers().values():
            p = lyr.customProperty('qplaner/doc')
            if p and p not in paths:
                paths.append(p)
        for p in paths:
            if os.path.exists(p) and not any(os.path.normcase(d.path) == os.path.normcase(p) for d in self.documents):
                try:
                    doc = CadDocument.open(p)
                    self._attach(doc)
                except Exception as e:
                    QgsMessageLog.logMessage('No se pudo reconectar %s: %s' % (p, e), 'QPlans-CAD', Qgis.MessageLevel.Warning)

    def _project_cleared(self):
        if self.engine.gen is not None:
            self.engine.cancel()
        for d in self.documents:
            try:
                d.flush_activity()
            except Exception:
                ignorado('plugin._project_cleared')
        self.documents = []
        self.engine.set_doc(None)
        self.refresh_ui()
