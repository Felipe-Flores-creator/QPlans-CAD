"""Cuadros de diálogo de QPlans-CAD, con los mismos nombres y apartados que en AutoCAD."""
import copy
import json
import math
import re

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                                 QFileDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                                 QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QRadioButton,
                                 QSpinBox, QTabWidget, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget)

from ..compat import exec_dialog, accepted
from ..core import entities as E
from ..core import geom as G
from ..core.log import ignorado

OK_CANCEL = QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel


class Base(QDialog):
    # diálogos ya cerrados que todavía no se destruyen: el comando que abrió el último puede seguir leyendo sus
    # valores después de run(); se destruye cuando se cierra el siguiente. Antes ninguno se destruía y cada
    # apertura dejaba un diálogo completo vivo como hijo de la ventana de QGIS.
    _finished = []

    def __init__(self, parent, title, help_cmd=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.lay = QVBoxLayout(self)
        self.help_cmd = help_cmd

    def buttons(self, extra=None):
        bb = QDialogButtonBox(OK_CANCEL)
        bb.accepted.connect(self.on_ok)
        bb.rejected.connect(self.reject)
        if extra:
            for text, fn in extra:
                b = bb.addButton(text, QDialogButtonBox.ButtonRole.ActionRole)
                b.clicked.connect(fn)
        self.lay.addWidget(bb)
        return bb

    def on_ok(self):
        self.accept()

    def run(self):
        try:
            return accepted(exec_dialog(self))
        finally:
            for d in Base._finished:
                if d is not self:
                    try:
                        d.deleteLater()
                    except RuntimeError:
                        pass
            Base._finished = [self]


def dspin(v, lo=-1e9, hi=1e9, dec=4, step=1.0):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSingleStep(step)
    s.setValue(float(v or 0))
    return s


def ispin(v, lo=0, hi=100000):
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(int(v or 0))
    return s


def combo(items, current=None):
    c = QComboBox()
    for it in items:
        if isinstance(it, tuple):
            c.addItem(it[1], it[0])
        else:
            c.addItem(str(it), it)
    if current is not None:
        i = c.findData(current)
        if i >= 0:
            c.setCurrentIndex(i)
        else:
            c.setEditText(str(current))
    return c


# ====================================================================== dibujo
class PointStyleDialog(Base):
    MODES = [(0, '. Punto'), (1, '(ninguno)'), (2, '+ Cruz'), (3, 'x Aspa'), (4, "' Trazo"), (32, '○ Círculo'),
             (33, '○ Círculo con punto'), (34, '⊕ Círculo con cruz'), (35, '⊗ Círculo con aspa'), (64, '□ Cuadrado'),
             (66, '⊞ Cuadrado con cruz'), (67, '⊠ Cuadrado con aspa'), (96, '◫ Círculo y cuadrado')]

    def __init__(self, parent, mode, size):
        super().__init__(parent, 'Estilo de punto')
        f = QFormLayout()
        self.cb = combo(self.MODES, mode)
        self.sz = dspin(size, 0, 1e6)
        self.rel = QRadioButton('Tamaño relativo a la pantalla (%)')
        self.abs_ = QRadioButton('Tamaño en unidades absolutas')
        (self.rel if size <= 0 else self.abs_).setChecked(True)
        if size < 0:
            self.sz.setValue(-size)
        f.addRow('Estilo (PDMODE):', self.cb)
        f.addRow('Tamaño (PDSIZE):', self.sz)
        f.addRow(self.rel)
        f.addRow(self.abs_)
        self.lay.addLayout(f)
        self.buttons()

    def on_ok(self):
        self.mode = self.cb.currentData()
        v = self.sz.value()
        self.size = -v if self.rel.isChecked() and v else (v if self.abs_.isChecked() else 0.0)
        self.accept()


def _pattern_icons(cb):
    """Miniatura de cada material (césped, baldosa, madera, adoquines...) en la lista de patrones."""
    try:
        from qgis.PyQt.QtSvg import QSvgRenderer
        from qgis.PyQt.QtGui import QPixmap, QPainter, QIcon, QColor
        from qgis.PyQt.QtCore import QByteArray, QRectF, QSize
        from ..core import patterns as P
        cb.setIconSize(QSize(32, 32))
        for i in range(cb.count()):
            name = cb.itemData(i)
            if name not in P.DESIGNS:
                continue
            r = QSvgRenderer(QByteArray(P.preview_svg(name, '#303030', 0.6).encode()))
            sz = r.defaultSize()
            pm = QPixmap(32, 32)
            pm.fill(QColor('#f4f4f4'))
            pt = QPainter(pm)
            tw = 32.0 * min(1.0, 0.5 / max(P.tile(name)[0], 1e-6))      # ~50 cm por miniatura
            th = tw * sz.height() / max(sz.width(), 1)
            y = 0.0
            while y < 32:
                x = 0.0
                while x < 32:
                    r.render(pt, QRectF(x, y, tw, th))
                    x += tw
                y += th
            pt.end()
            cb.setItemIcon(i, QIcon(pm))
    except Exception:
        ignorado('ui.dialogs._pattern_icons')


class HatchDialog(Base):
    def __init__(self, parent, st, gradient=False):
        super().__init__(parent, 'Sombreado y degradado')
        from ..core.styling import HATCH_PATTERNS
        f = QFormLayout()
        self.gradient = gradient
        pats = [(k, v[0]) for k, v in HATCH_PATTERNS.items()]
        if gradient:
            pats = [('GR_LINEAR', 'Lineal'), ('GR_CYLIN', 'Cilíndrico'), ('GR_SPHER', 'Esférico'), ('GR_CURVED', 'Curvado')]
        self.pat = combo(pats, st.get('patron'))
        if not gradient:
            _pattern_icons(self.pat)
        self.esc = dspin(st.get('escala', 1.0), 0.0001, 1e6)
        self.ang = dspin(st.get('angulo', 0.0), -360, 360, 2)
        self.sep = QCheckBox('Crear sombreados independientes')
        f.addRow('Patrón:' if not gradient else 'Tipo:', self.pat)
        if not gradient:
            f.addRow('Escala:', self.esc)
        f.addRow('Ángulo:', self.ang)
        f.addRow(self.sep)
        self.lay.addLayout(f)
        note = QLabel('Contornos: punto interno (detecta islas) o seleccionar objetos.\n'
                      'El sombreado es asociativo: sigue a su contorno al moverlo, estirarlo o editarlo '
                      '(HPASSOC = 0 lo desactiva).')
        note.setWordWrap(True)
        self.lay.addWidget(note)
        self.buttons()

    def values(self):
        return {'patron': self.pat.currentData(), 'escala': self.esc.value(), 'angulo': self.ang.value()}

    @property
    def separate(self):
        return self.sep.isChecked()


class ArrayDialog(Base):
    def __init__(self, parent):
        super().__init__(parent, 'Matriz (clásica)')
        self.tabs = QTabWidget()
        w1 = QWidget()
        f1 = QFormLayout(w1)
        self.rows = ispin(4, 1)
        self.cols = ispin(4, 1)
        self.dy = dspin(10)
        self.dx = dspin(10)
        self.ang = dspin(0, -360, 360, 2)
        f1.addRow('Filas:', self.rows)
        f1.addRow('Columnas:', self.cols)
        f1.addRow('Distancia entre filas:', self.dy)
        f1.addRow('Distancia entre columnas:', self.dx)
        f1.addRow('Ángulo de la matriz:', self.ang)
        w2 = QWidget()
        f2 = QFormLayout(w2)
        self.cx = dspin(0)
        self.cy = dspin(0)
        self.n = ispin(6, 2)
        self.fill = dspin(360, -360, 360, 2)
        f2.addRow('Centro X:', self.cx)
        f2.addRow('Centro Y:', self.cy)
        f2.addRow('Número total de elementos:', self.n)
        f2.addRow('Ángulo a rellenar:', self.fill)
        self.tabs.addTab(w1, 'Matriz rectangular')
        self.tabs.addTab(w2, 'Matriz polar')
        self.lay.addWidget(self.tabs)
        self.buttons()

    def values(self):
        return {'tipo': 'rect' if self.tabs.currentIndex() == 0 else 'polar', 'rows': self.rows.value(),
                'cols': self.cols.value(), 'dx': self.dx.value(), 'dy': self.dy.value(), 'ang': self.ang.value(),
                'cx': self.cx.value(), 'cy': self.cy.value(), 'n': self.n.value(), 'fill': self.fill.value()}


# ====================================================================== texto
class MTextDialog(Base):
    SYMBOLS = [('Grados °', '°'), ('Más/menos ±', '±'), ('Diámetro Ø', 'Ø'), ('Casi igual ≈', '≈'), ('Ángulo ∠', '∠'),
               ('Línea de eje ℄', '℄'), ('Delta Δ', 'Δ'), ('Distinto ≠', '≠'), ('Ohmio Ω', 'Ω'), ('Al cuadrado ²', '²'),
               ('Al cubo ³', '³'), ('Espacio no separable', ' ')]

    def __init__(self, parent, text, h):
        super().__init__(parent, 'Editor de texto de líneas múltiples')
        row = QHBoxLayout()
        row.addWidget(QLabel('Altura:'))
        self.h = dspin(h, 0.0001, 1e6)
        row.addWidget(self.h)
        self.sym = QComboBox()
        self.sym.addItem('@ Símbolo...')
        for name, ch in self.SYMBOLS:
            self.sym.addItem(name, ch)
        self.sym.activated.connect(self._insert)
        row.addWidget(self.sym)
        up = QPushButton('AA')
        up.setToolTip('Mayúsculas')
        up.clicked.connect(lambda: self._case(str.upper))
        lo = QPushButton('aa')
        lo.setToolTip('Minúsculas')
        lo.clicked.connect(lambda: self._case(str.lower))
        row.addWidget(up)
        row.addWidget(lo)
        row.addStretch()
        self.lay.addLayout(row)
        self.ed = QPlainTextEdit(text or '')
        self.ed.setMinimumSize(480, 180)
        self.lay.addWidget(self.ed)
        self.lay.addWidget(QLabel('Intro = línea nueva. Códigos admitidos: %%c (Ø), %%d (°), %%p (±).'))
        self.buttons()
        self.ed.setFocus()

    def _insert(self, i):
        if i > 0:
            self.ed.insertPlainText(self.sym.itemData(i))
        self.sym.setCurrentIndex(0)

    def _case(self, f):
        c = self.ed.textCursor()
        if c.hasSelection():
            c.insertText(f(c.selectedText()))
        else:
            self.ed.setPlainText(f(self.ed.toPlainText()))

    def text(self):
        return self.ed.toPlainText()

    def text_height(self):
        return self.h.value()


class TextLineDialog(Base):
    """Edición de un texto de una línea: el contenido actual aparece escrito y seleccionado."""

    def __init__(self, parent, title, text, height=None, rot=0.0):
        super().__init__(parent, 'Editar texto')
        f = QFormLayout()
        self.ed = QLineEdit(text or '')
        self.ed.setMinimumWidth(360)
        f.addRow(title + ':', self.ed)
        if height is not None:
            self.h = dspin(height, 0.0001, 1e6)
            self.rot = dspin(rot, -360.0, 360.0)
            f.addRow('Altura:', self.h)
            f.addRow('Rotación (°):', self.rot)
        self.lay.addLayout(f)
        self.buttons()
        self.ed.setFocus()
        self.ed.selectAll()

    def text(self):
        return self.ed.text()


class TextStyleDialog(Base):
    def __init__(self, parent, styles, current):
        super().__init__(parent, 'Estilo de texto')
        self.styles = copy.deepcopy(styles) or {'Standard': {'fuente': 'Arial', 'altura': 0.0, 'ancho': 1.0, 'oblicuo': 0.0}}
        self.current = current if current in self.styles else next(iter(self.styles))
        h = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(QLabel('Estilos:'))
        self.lst = QListWidget()
        self.lst.addItems(sorted(self.styles))
        self.lst.currentTextChanged.connect(self._load)
        left.addWidget(self.lst)
        bnew = QPushButton('Nuevo...')
        bnew.clicked.connect(self._new)
        bdel = QPushButton('Suprimir')
        bdel.clicked.connect(self._del)
        bcur = QPushButton('Definir actual')
        bcur.clicked.connect(self._cur)
        for b in (bcur, bnew, bdel):
            left.addWidget(b)
        h.addLayout(left)
        from qgis.PyQt.QtWidgets import QFontComboBox
        f = QFormLayout()
        self.font = QFontComboBox()
        self.alt = dspin(0, 0, 1e6)
        self.ancho = dspin(1, 0.01, 100)
        self.obl = dspin(0, -85, 85, 2)
        self.anot = QCheckBox('Anotativo (usa CANNOSCALE al crear)')
        f.addRow('Nombre de fuente:', self.font)
        f.addRow('Altura (0 = se pregunta):', self.alt)
        f.addRow('Factor de anchura:', self.ancho)
        f.addRow('Ángulo oblicuo:', self.obl)
        f.addRow(self.anot)
        self.prev = QLabel('AaBbCc 123')
        self.prev.setMinimumHeight(50)
        f.addRow('Vista preliminar:', self.prev)
        h.addLayout(f)
        self.lay.addLayout(h)
        for w in (self.font, ):
            w.currentFontChanged.connect(self._save)
        for w in (self.alt, self.ancho, self.obl):
            w.valueChanged.connect(self._save)
        self.anot.toggled.connect(self._save)
        self.lbl = QLabel()
        self.lay.addWidget(self.lbl)
        self.buttons()
        items = self.lst.findItems(self.current, Qt.MatchFlag.MatchExactly)
        if items:
            self.lst.setCurrentItem(items[0])
        self._upd()

    def _load(self, name):
        st = self.styles.get(name)
        if not st:
            return
        self._loading = True
        self.font.setCurrentFont(QFont(st.get('fuente', 'Arial')))
        self.alt.setValue(st.get('altura', 0.0))
        self.ancho.setValue(st.get('ancho', 1.0))
        self.obl.setValue(st.get('oblicuo', 0.0))
        self.anot.setChecked(bool(st.get('anotativo')))
        self._loading = False
        self._prev()

    def _save(self, *a):
        if getattr(self, '_loading', False):
            return
        it = self.lst.currentItem()
        if not it:
            return
        self.styles[it.text()] = {'fuente': self.font.currentFont().family(), 'altura': self.alt.value(),
                                  'ancho': self.ancho.value(), 'oblicuo': self.obl.value(), 'anotativo': self.anot.isChecked()}
        self._prev()

    def _prev(self):
        f = QFont(self.font.currentFont())
        f.setPointSize(18)
        f.setStretch(int(max(1, min(4000, self.ancho.value() * 100))))
        f.setItalic(abs(self.obl.value()) > 1)
        self.prev.setFont(f)

    def _new(self):
        from qgis.PyQt.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, 'Nuevo estilo de texto', 'Nombre del estilo:', text='Estilo%d' % (len(self.styles) + 1))
        if ok and name and name not in self.styles:
            it = self.lst.currentItem()
            self.styles[name] = dict(self.styles.get(it.text() if it else 'Standard') or {})
            self.lst.addItem(name)
            self.lst.setCurrentRow(self.lst.count() - 1)

    def _del(self):
        it = self.lst.currentItem()
        if it and it.text() not in ('Standard', self.current):
            self.styles.pop(it.text(), None)
            self.lst.takeItem(self.lst.row(it))

    def _cur(self):
        it = self.lst.currentItem()
        if it:
            self.current = it.text()
            self._upd()

    def _upd(self):
        self.lbl.setText('Estilo de texto actual: %s' % self.current)


class FindDialog(Base):
    def __init__(self, parent, ctx):
        super().__init__(parent, 'Buscar y reemplazar')
        self.ctx = ctx
        f = QFormLayout()
        self.find = QLineEdit()
        self.repl = QLineEdit()
        self.case = QCheckBox('Coincidir mayúsculas y minúsculas')
        self.whole = QCheckBox('Buscar solo palabras completas')
        self.sel = QCheckBox('Solo en la selección actual')
        f.addRow('Texto que se busca:', self.find)
        f.addRow('Reemplazar con:', self.repl)
        for w in (self.case, self.whole, self.sel):
            f.addRow(w)
        self.lay.addLayout(f)
        self.res = QListWidget()
        self.res.itemDoubleClicked.connect(self._zoom)
        self.lay.addWidget(self.res)
        row = QHBoxLayout()
        for text, fn in (('Buscar', self._search), ('Reemplazar todo', self._replace_all), ('Cerrar', self.accept)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        self.lay.addLayout(row)
        self.hits = []

    def _rx(self):
        t = re.escape(self.find.text())
        if self.whole.isChecked():
            t = r'\b%s\b' % t
        return re.compile(t, 0 if self.case.isChecked() else re.IGNORECASE)

    def _pool(self):
        if self.sel.isChecked():
            return [e for e in self.ctx.engine.selection if e.kind in E.TEXT_KINDS]
        return [e for e in self.ctx.doc.entities(keys=('pto',)) if e.kind in E.TEXT_KINDS]

    def _search(self):
        self.res.clear()
        self.hits = []
        if not self.find.text():
            return
        rx = self._rx()
        for e in self._pool():
            if rx.search(e.a.get('texto') or ''):
                self.hits.append(e)
                self.res.addItem('%s: %s' % (E.KIND_NAMES.get(e.kind, e.kind), (e.a['texto'] or '').replace('\n', ' ')[:80]))
        self.res.addItem('— %d coincidencias —' % len(self.hits))

    def _replace_all(self):
        self._search()
        rx = self._rx()
        doc = self.ctx.doc
        with doc.transaction('BUSCAR'):
            for e in self.hits:
                doc.update(e, None, texto=rx.sub(self.repl.text(), e.a['texto']))
        self.ctx.msg('%d textos cambiados.' % len(self.hits))
        self._search()

    def _zoom(self, it):
        i = self.res.row(it)
        if i < len(self.hits):
            bb = E.outline_geom(self.hits[i]).boundingBox()
            bb.scale(4)
            self.ctx.canvas.setExtent(bb)
            self.ctx.canvas.refresh()
            self.ctx.engine.set_selection([self.hits[i]])


class SpellDialog(Base):
    COMMON = set('''a al algo ante antes aquí así aun aún bajo bien cada como con contra cual cuando de del desde donde dos
    durante e el él ella en entre era es esa ese eso esta este esto fue ha hacia han hasta hay la las le lo los más me mi muy
    nivel no nos o otra otro para pero planta plano poco por porque que qué se según ser si sí sin sobre su sus también tan
    te tiene todo todos tras un una uno unos y ya muro muros puerta ventana baño cocina dormitorio living comedor estar
    acceso escalera losa viga pilar columna fundación cota nivel eje norte sur este oeste terreno techo cubierta piso
    detalle corte elevación fachada escala lámina proyecto arquitectura estructura instalaciones eléctrica sanitaria
    hormigón acero madera ladrillo tabique pavimento terraza patio jardín estacionamiento bodega closet pasillo hall
    sala oficina área superficie metros m m2 cm mm km n° nº npt nps ver nota notas general generales tipo'''.split())

    def __init__(self, parent, ctx):
        super().__init__(parent, 'Revisión ortográfica')
        self.ctx = ctx
        words = {}
        for e in ctx.doc.entities(keys=('pto',)):
            if e.kind in E.TEXT_KINDS:
                for w in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{3,}", e.a.get('texto') or ''):
                    lw = w.lower()
                    if lw not in self.COMMON and not w.isupper():
                        words.setdefault(lw, []).append(e)
        self.lay.addWidget(QLabel('Palabras no reconocidas por el vocabulario básico (revíselas):'))
        self.lst = QListWidget()
        for w in sorted(words):
            self.lst.addItem('%s  (%d)' % (w, len(words[w])))
        self.lay.addWidget(self.lst)
        self.lay.addWidget(QLabel('Para corregir: BUSCAR (FIND) con la palabra y su reemplazo.'))
        b = QPushButton('Cerrar')
        b.clicked.connect(self.accept)
        self.lay.addWidget(b)


# ====================================================================== tablas
class TableDialog(Base):
    def __init__(self, parent):
        super().__init__(parent, 'Insertar tabla')
        f = QFormLayout()
        self.cols = ispin(5, 1, 100)
        self.rows = ispin(4, 1, 1000)
        self.cw = dspin(30, 0.01, 1e6)
        self.rh = dspin(8, 0.01, 1e6)
        self.h = dspin(3, 0.01, 1e6)
        self.title = QLineEdit('Título')
        self.header = QCheckBox('Fila de encabezado')
        self.header.setChecked(True)
        self.csv = QLineEdit()
        bcsv = QPushButton('Desde CSV...')
        bcsv.clicked.connect(self._csv)
        f.addRow('Columnas:', self.cols)
        f.addRow('Filas de datos:', self.rows)
        f.addRow('Anchura de columna:', self.cw)
        f.addRow('Altura de fila:', self.rh)
        f.addRow('Altura de texto:', self.h)
        f.addRow('Título (vacío = sin título):', self.title)
        f.addRow(self.header)
        row = QHBoxLayout()
        row.addWidget(self.csv)
        row.addWidget(bcsv)
        f.addRow('Vínculo de datos:', row)
        self.lay.addLayout(f)
        self.buttons()

    def _csv(self):
        p, _ = QFileDialog.getOpenFileName(self, 'Datos CSV', '', 'CSV (*.csv)')
        if p:
            self.csv.setText(p)

    def values(self):
        return {'cols': self.cols.value(), 'rows': self.rows.value(), 'cw': self.cw.value(), 'rh': self.rh.value(),
                'h': self.h.value(), 'title': self.title.text().strip(), 'header': self.header.isChecked(),
                'csv': self.csv.text().strip()}


class TableEditDialog(Base):
    def __init__(self, parent, cells):
        super().__init__(parent, 'Editar tabla')
        nr = len(cells)
        nc = max(len(r) for r in cells) if cells else 1
        self.t = QTableWidget(nr, nc)
        self.t.setHorizontalHeaderLabels([chr(65 + i) for i in range(nc)])
        for i, r in enumerate(cells):
            for j, v in enumerate(r):
                self.t.setItem(i, j, QTableWidgetItem(str(v)))
        self.t.setMinimumSize(560, 300)
        self.lay.addWidget(self.t)
        row = QHBoxLayout()
        for text, fn in (('+ Fila', lambda: self.t.insertRow(self.t.rowCount())),
                         ('- Fila', lambda: self.t.removeRow(self.t.currentRow())),
                         ('+ Columna', self._addcol), ('- Columna', lambda: self.t.removeColumn(self.t.currentColumn()))):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        self.lay.addLayout(row)
        self.lay.addWidget(QLabel('Fórmulas: =A2*B2, =SUM(B2:B6), =AVERAGE(C2:C5), =COUNT(A2:A9)'))
        self.buttons()

    def _addcol(self):
        n = self.t.columnCount()
        self.t.insertColumn(n)
        self.t.setHorizontalHeaderItem(n, QTableWidgetItem(chr(65 + n)))

    def cells(self):
        out = []
        for i in range(self.t.rowCount()):
            out.append([(self.t.item(i, j).text() if self.t.item(i, j) else '') for j in range(self.t.columnCount())])
        return out


class ListEditDialog(Base):
    def __init__(self, parent, title, items, hint=''):
        super().__init__(parent, title)
        self.ed = QPlainTextEdit('\n'.join(items))
        self.lay.addWidget(QLabel(hint + ' (una por línea)'))
        self.lay.addWidget(self.ed)
        self.buttons()

    def items(self):
        return [x.strip() for x in self.ed.toPlainText().splitlines() if x.strip()]


# ====================================================================== cotas
class DimStyleDialog(Base):
    def __init__(self, parent, vals):
        super().__init__(parent, 'Administrador de estilos de cota')
        self.w = {}
        tabs = QTabWidget()
        spec = [('Líneas', [('DIMEXO', 'Desfase desde el origen', 'd'), ('DIMEXE', 'Extensión más allá de la línea de cota', 'd'),
                            ('DIMDLI', 'Intervalo de línea base', 'd')]),
                ('Símbolos y flechas', [('DIMASZ', 'Tamaño de flecha', 'd'), ('DIMTSZ', 'Tamaño de trazo oblicuo (0 = flechas)', 'd'),
                                        ('DIMCEN', 'Marca de centro', 'd')]),
                ('Texto', [('DIMTXT', 'Altura del texto', 'd'), ('DIMGAP', 'Desfase desde la línea de cota', 'd'),
                           ('DIMTFILL', 'Fondo que tapa lo de atrás (1 = sí, 0 = no)', 'i')]),
                ('Ajustar', [('DIMSCALE', 'Escala global', 'd'),
                             ('DIMFIT', 'Sacar el número si no cabe (1 = sí, 0 = no)', 'i')]),
                ('Unidades principales', [('DIMDEC', 'Precisión (decimales)', 'i'), ('DIMPOST', 'Sufijo (o <> m)', 's'),
                                          ('DIMLFAC', 'Factor de escala lineal', 'd')])]
        for tab, fields in spec:
            w = QWidget()
            f = QFormLayout(w)
            for key, label, t in fields:
                v = vals.get(key)
                if t == 'd':
                    ed = dspin(v, 0, 1e6)
                elif t == 'i':
                    ed = ispin(v, 0, 8)
                else:
                    ed = QLineEdit(str(v or ''))
                self.w[key] = ed
                f.addRow(label + ' (%s):' % key, ed)
            tabs.addTab(w, tab)
        self.lay.addWidget(tabs)
        self.lay.addWidget(QLabel('Consejo: para planos a escala 1:50 con texto de 2,5 mm, DIMSCALE = 50.'))
        self.buttons()

    def values(self):
        out = {}
        for k, w in self.w.items():
            out[k] = w.value() if hasattr(w, 'value') else w.text()
        return out


# ====================================================================== capas y propiedades
class LineweightDialog(Base):
    WEIGHTS = [-1.0, 0.0, 0.05, 0.09, 0.13, 0.15, 0.18, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.53, 0.6, 0.7, 0.8, 0.9,
               1.0, 1.06, 1.2, 1.4, 1.58, 2.0, 2.11]

    def __init__(self, parent, w, display):
        super().__init__(parent, 'Parámetros de grosor de línea')
        f = QFormLayout()
        self.cb = combo([(x, 'PorCapa' if x < 0 else ('Por defecto' if x == 0 else '%.2f mm' % x)) for x in self.WEIGHTS], w)
        self.disp = QCheckBox('Mostrar grosor de línea (LWDISPLAY)')
        self.disp.setChecked(display)
        f.addRow('Grosor actual:', self.cb)
        f.addRow(self.disp)
        self.lay.addLayout(f)
        self.buttons()

    def on_ok(self):
        self.weight = self.cb.currentData()
        self.display = self.disp.isChecked()
        self.accept()


class LinetypeDialog(Base):
    def __init__(self, parent, types, current, lts, celts):
        super().__init__(parent, 'Administrador de tipos de línea')
        self.types = copy.deepcopy(types)
        self.t = QTableWidget(0, 3)
        self.t.setHorizontalHeaderLabels(['Tipo de línea', 'Aspecto', 'Patrón (trazo, hueco...)'])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.lay.addWidget(self.t)
        self._fill()
        row = QHBoxLayout()
        b = QPushButton('Cargar / nuevo...')
        b.clicked.connect(self._new)
        row.addWidget(b)
        b2 = QPushButton('Suprimir')
        b2.clicked.connect(self._del)
        row.addWidget(b2)
        b3 = QPushButton('Actual')
        b3.clicked.connect(self._cur)
        row.addWidget(b3)
        self.lay.addLayout(row)
        f = QFormLayout()
        self.cur = combo(['PorCapa', 'PorBloque'] + sorted(self.types), current)
        self.lts = dspin(lts, 0.0001, 1e6)
        self.celts = dspin(celts, 0.0001, 1e6)
        f.addRow('Tipo de línea actual:', self.cur)
        f.addRow('Factor de escala global (LTSCALE):', self.lts)
        f.addRow('Escala de objeto actual (CELTSCALE):', self.celts)
        self.lay.addLayout(f)
        self.buttons()

    def _fill(self):
        self.t.setRowCount(0)
        for name, (desc, pat) in sorted(self.types.items()):
            r = self.t.rowCount()
            self.t.insertRow(r)
            self.t.setItem(r, 0, QTableWidgetItem(name))
            self.t.setItem(r, 1, QTableWidgetItem(desc))
            self.t.setItem(r, 2, QTableWidgetItem(', '.join(G.fmt(x, 3) for x in pat)))

    def _new(self):
        from qgis.PyQt.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, 'Tipo de línea', 'Nombre:')
        if not ok or not name:
            return
        pat, ok = QInputDialog.getText(self, 'Tipo de línea', 'Patrón en unidades (trazo, hueco, trazo, hueco...):', text='6, 3')
        if ok:
            try:
                vals = [abs(float(x)) for x in pat.replace(';', ',').split(',') if x.strip()]
            except ValueError:
                return
            self.types[name] = [name, vals]
            self._fill()
            self.cur.addItem(name, name)

    def _del(self):
        r = self.t.currentRow()
        if r >= 0:
            n = self.t.item(r, 0).text()
            if n != 'Continuous':
                self.types.pop(n, None)
                self._fill()

    def _cur(self):
        r = self.t.currentRow()
        if r >= 0:
            i = self.cur.findData(self.t.item(r, 0).text())
            if i >= 0:
                self.cur.setCurrentIndex(i)

    def on_ok(self):
        self.current = self.cur.currentData()
        self.ltscale = self.lts.value()
        self.celtscale = self.celts.value()
        self.accept()


class LayWalkDialog(Base):
    def __init__(self, parent, ctx):
        super().__init__(parent, 'Recorrido de capas')
        self.ctx = ctx
        self.prev = {l['nombre']: l['activada'] for l in ctx.doc.cad_layers()}
        self.lst = QListWidget()
        self.lst.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        for l in ctx.doc.cad_layers():
            self.lst.addItem(l['nombre'])
        self.lst.itemSelectionChanged.connect(self._show)
        self.lay.addWidget(QLabel('Seleccione capas para ver solo su contenido:'))
        self.lay.addWidget(self.lst)
        self.keep = QCheckBox('Restaurar al salir')
        self.keep.setChecked(True)
        self.lay.addWidget(self.keep)
        b = QPushButton('Cerrar')
        b.clicked.connect(self.accept)
        self.lay.addWidget(b)

    def _show(self):
        names = {i.text() for i in self.lst.selectedItems()}
        caps = copy.deepcopy(self.ctx.doc.cad_layers())
        for l in caps:
            l['activada'] = l['nombre'] in names
        self.ctx.doc.set_meta('capas', caps, undo=False)
        self.ctx.doc.dirty_style = True
        self.ctx.doc.refresh()

    def done(self, r):
        if self.keep.isChecked():
            caps = copy.deepcopy(self.ctx.doc.cad_layers())
            for l in caps:
                l['activada'] = self.prev.get(l['nombre'], True)
            self.ctx.doc.set_meta('capas', caps, undo=False)
            self.ctx.doc.dirty_style = True
            self.ctx.doc.refresh()
        super().done(r)


class GroupManagerDialog(Base):
    def __init__(self, parent, ctx):
        super().__init__(parent, 'Agrupación de objetos')
        self.ctx = ctx
        self.lst = QListWidget()
        self.lay.addWidget(self.lst)
        self._fill()
        row = QHBoxLayout()
        for text, fn in (('Resaltar', self._hl), ('Desagrupar', self._ungroup), ('Cambiar nombre', self._ren)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        self.lay.addLayout(row)
        self.lay.addWidget(QLabel('Para crear grupos use GROUP (G).'))
        b = QPushButton('Cerrar')
        b.clicked.connect(self.accept)
        self.lay.addWidget(b)

    def _fill(self):
        self.lst.clear()
        for n, v in sorted((self.ctx.doc.meta.get('grupos') or {}).items()):
            it = QListWidgetItem('%s  %s' % (n, v.get('descripcion', '')))
            it.setData(Qt.ItemDataRole.UserRole, n)
            self.lst.addItem(it)

    def _gid(self):
        it = self.lst.currentItem()
        if not it:
            return None, None
        n = it.data(Qt.ItemDataRole.UserRole)
        return n, (self.ctx.doc.meta.get('grupos') or {}).get(n, {}).get('id')

    def _hl(self):
        n, gid = self._gid()
        if gid:
            self.ctx.engine.set_selection([e for e in self.ctx.doc.by_attr('grupo', gid, visible_only=True)])

    def _ungroup(self):
        n, gid = self._gid()
        if not gid:
            return
        doc = self.ctx.doc
        with doc.transaction('DESAGRUPAR'):
            for e in [e for e in doc.by_attr('grupo', gid)]:
                doc.update(e, None, grupo='')
            g = dict(doc.meta.get('grupos') or {})
            g.pop(n, None)
            doc.set_meta('grupos', g)
        self._fill()

    def _ren(self):
        from qgis.PyQt.QtWidgets import QInputDialog
        n, gid = self._gid()
        if not gid:
            return
        new, ok = QInputDialog.getText(self, 'Cambiar nombre', 'Nombre nuevo:', text=n)
        if ok and new:
            g = dict(self.ctx.doc.meta.get('grupos') or {})
            g[new] = g.pop(n)
            self.ctx.doc.set_meta('grupos', g)
            self._fill()


# ====================================================================== bloques
class InsertDialog(Base):
    def __init__(self, parent, ctx):
        super().__init__(parent, 'Insertar bloque')
        self.ctx = ctx
        self.file = None
        self.lst = QListWidget()
        self.lst.addItems(sorted(ctx.doc.meta.get('bloques') or {}))
        if self.lst.count():
            self.lst.setCurrentRow(0)
        self.lst.itemDoubleClicked.connect(lambda *_: self.on_ok())
        self.lay.addWidget(QLabel('Bloques del dibujo actual:'))
        self.lay.addWidget(self.lst)
        bfile = QPushButton('Examinar otro dibujo (.gpkg, .dxf)...')
        bfile.clicked.connect(self._browse)
        self.lay.addWidget(bfile)
        g = QGridLayout()
        self.sx = dspin(1, -1e6, 1e6)
        self.sy = dspin(1, -1e6, 1e6)
        self.rot = dspin(0, -360, 360, 2)
        self.ask_s = QCheckBox('Precisar escala en pantalla')
        self.ask_r = QCheckBox('Precisar rotación en pantalla')
        self.expl = QCheckBox('Descomponer')
        g.addWidget(QLabel('Escala X:'), 0, 0)
        g.addWidget(self.sx, 0, 1)
        g.addWidget(QLabel('Escala Y:'), 1, 0)
        g.addWidget(self.sy, 1, 1)
        g.addWidget(QLabel('Rotación:'), 2, 0)
        g.addWidget(self.rot, 2, 1)
        g.addWidget(self.ask_s, 3, 0, 1, 2)
        g.addWidget(self.ask_r, 4, 0, 1, 2)
        g.addWidget(self.expl, 5, 0, 1, 2)
        self.lay.addLayout(g)
        self.buttons()

    def _browse(self):
        p, _ = QFileDialog.getOpenFileName(self, 'Insertar dibujo como bloque', '', 'Dibujos (*.gpkg *.dxf)')
        if p:
            self.file = p
            self.on_ok()

    def on_ok(self):
        if self.file is None:
            it = self.lst.currentItem()
            if not it:
                return
            self.block = it.text()
        else:
            self.block = None
        self.options = {'sx': self.sx.value(), 'sy': self.sy.value(), 'rot': self.rot.value(), 'explode': self.expl.isChecked(),
                        'ask_scale': self.ask_s.isChecked(), 'ask_rot': self.ask_r.isChecked()}
        self.accept()


class AttDefDialog(Base):
    def __init__(self, parent, h):
        super().__init__(parent, 'Definición de atributos')
        f = QFormLayout()
        self.tag = QLineEdit('ETIQUETA')
        self.prompt = QLineEdit('Valor')
        self.default = QLineEdit('')
        self.const = QCheckBox('Constante')
        self.h = dspin(h, 0.0001, 1e6)
        self.just = combo([('BL', 'Izquierda'), ('BC', 'Centro'), ('BR', 'Derecha'), ('MC', 'Medio centro')], 'BL')
        f.addRow('Etiqueta:', self.tag)
        f.addRow('Mensaje:', self.prompt)
        f.addRow('Por defecto:', self.default)
        f.addRow(self.const)
        f.addRow('Altura de texto:', self.h)
        f.addRow('Justificación:', self.just)
        self.lay.addLayout(f)
        self.buttons()

    def values(self):
        return {'tag': self.tag.text().strip().upper().replace(' ', '_') or 'ETIQUETA', 'prompt': self.prompt.text(),
                'default': self.default.text(), 'const': self.const.isChecked(), 'h': self.h.value(),
                'just': self.just.currentData()}


# ====================================================================== consultas
class QSelectDialog(Base):
    PROPS = [('capa', 'Capa'), ('color', 'Color'), ('tipo_linea', 'Tipo de línea'), ('grosor', 'Grosor'),
             ('texto', 'Contenido de texto'), ('altura', 'Altura de texto'), ('bloque', 'Nombre de bloque'),
             ('patron', 'Patrón de sombreado'), ('estilo', 'Estilo de texto'), ('longitud', 'Longitud'), ('area', 'Área'),
             ('radio', 'Radio')]

    def __init__(self, parent, ctx):
        super().__init__(parent, 'Selección rápida')
        self.ctx = ctx
        f = QFormLayout()
        self.where = combo([('all', 'Todo el dibujo'), ('sel', 'Selección actual')], 'sel' if ctx.engine.selection else 'all')
        kinds = sorted({e.kind for e in ctx.doc.entities()})
        self.kind = combo([('*', 'Múltiple (todos)')] + [(k, E.KIND_NAMES.get(k, k)) for k in kinds])
        self.prop = combo(self.PROPS)
        self.op = combo([('=', '= Igual a'), ('<>', '<> Distinto de'), ('>', '> Mayor que'), ('<', '< Menor que'),
                         ('*', '* Comodín (texto)'), ('todo', 'Seleccionar todo')])
        self.val = QComboBox()
        self.val.setEditable(True)
        self.prop.currentIndexChanged.connect(self._values)
        self.mode = combo([('in', 'Incluir en nuevo conjunto'), ('out', 'Excluir de nuevo conjunto')])
        self.add = QCheckBox('Añadir al conjunto de selección actual')
        f.addRow('Aplicar a:', self.where)
        f.addRow('Tipo de objeto:', self.kind)
        f.addRow('Propiedades:', self.prop)
        f.addRow('Operador:', self.op)
        f.addRow('Valor:', self.val)
        f.addRow('Cómo aplicar:', self.mode)
        f.addRow(self.add)
        self.lay.addLayout(f)
        self._values()
        self.buttons()

    def _values(self):
        p = self.prop.currentData()
        self.val.clear()
        if p in ('capa',):
            self.val.addItems([l['nombre'] for l in self.ctx.doc.cad_layers()])
        elif p == 'bloque':
            self.val.addItems(sorted(self.ctx.doc.meta.get('bloques') or {}))

    def _val(self, e, p):
        if p == 'longitud':
            return e.geom.length()
        if p == 'area':
            return e.geom.area()
        if p == 'radio':
            return e.d.get('r')
        return e.a.get(p)

    def on_ok(self):
        import fnmatch
        pool = list(self.ctx.engine.selection) if self.where.currentData() == 'sel' else list(self.ctx.doc.entities())
        k = self.kind.currentData()
        p = self.prop.currentData()
        op = self.op.currentData()
        target = self.val.currentText()
        hits = []
        for e in pool:
            if k != '*' and e.kind != k:
                continue
            v = self._val(e, p)
            ok = True
            if op != 'todo':
                try:
                    if isinstance(v, (int, float)):
                        tv = float(target)
                        ok = {'=': abs(v - tv) < 1e-9, '<>': abs(v - tv) >= 1e-9, '>': v > tv, '<': v < tv, '*': False}[op]
                    else:
                        sv = str(v or '')
                        ok = {'=': sv.lower() == target.lower(), '<>': sv.lower() != target.lower(), '>': sv > target,
                              '<': sv < target, '*': fnmatch.fnmatch(sv.lower(), target.lower())}[op]
                except (ValueError, TypeError):
                    ok = False
            if ok:
                hits.append(e)
        if self.mode.currentData() == 'out':
            ids = {e.uid for e in hits}
            hits = [e for e in pool if e.uid not in ids]
        if self.add.isChecked():
            cur = {e.uid: e for e in self.ctx.engine.selection}
            for e in hits:
                cur[e.uid] = e
            hits = list(cur.values())
        self.result = hits
        self.accept()


class SysvarDialog(Base):
    def __init__(self, parent, ctx):
        super().__init__(parent, 'Variables de sistema')
        self.ctx = ctx
        allv = dict(ctx.settings.all_vars())
        self.docv = dict(ctx.doc.meta.get('vars', {})) if ctx.doc else {}
        allv.update(self.docv)
        self.t = QTableWidget(len(allv), 3)
        self.t.setHorizontalHeaderLabels(['Variable', 'Valor', 'Ámbito'])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for i, k in enumerate(sorted(allv)):
            it = QTableWidgetItem(k)
            it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.t.setItem(i, 0, it)
            self.t.setItem(i, 1, QTableWidgetItem(json.dumps(allv[k]) if isinstance(allv[k], list) else str(allv[k])))
            sc = QTableWidgetItem('Dibujo' if k in self.docv else 'Programa')
            sc.setFlags(sc.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.t.setItem(i, 2, sc)
        self.t.setMinimumSize(520, 420)
        self.lay.addWidget(self.t)
        self.orig = {k: str(self.t.item(i, 1).text()) for i, k in enumerate(sorted(allv))}
        self.buttons()

    def on_ok(self):
        from ..commands.inquiry import _coerce
        for i in range(self.t.rowCount()):
            k = self.t.item(i, 0).text()
            v = self.t.item(i, 1).text()
            if v == self.orig.get(k):
                continue
            if k in self.docv:
                cur = self.docv[k]
                nv = json.loads(v) if isinstance(cur, list) else _coerce(cur, v)
                if nv is not None:
                    self.ctx.doc.set_var(k, nv)
                    self.ctx.doc.dirty_style = True
            else:
                cur = self.ctx.settings.get(k)
                nv = _coerce(cur, v)
                if nv is not None:
                    self.ctx.settings.set(k, nv)
        self.ctx.engine.plugin.apply_settings()
        if self.ctx.doc:
            self.ctx.doc.refresh()
        self.accept()


# ====================================================================== archivos
class PropsDialog(Base):
    def __init__(self, parent, props, doc):
        super().__init__(parent, 'Propiedades del dibujo')
        self.props = props
        tabs = QTabWidget()
        w = QWidget()
        f = QFormLayout(w)
        self.w = {}
        for k, label in (('titulo', 'Título'), ('asunto', 'Asunto'), ('autor', 'Autor'), ('palabras', 'Palabras clave'),
                         ('lamina', 'Lámina'), ('comentarios', 'Comentarios')):
            ed = QLineEdit(str(props.get(k, '')))
            self.w[k] = ed
            f.addRow(label + ':', ed)
        tabs.addTab(w, 'Resumen')
        st = QWidget()
        fs = QFormLayout(st)
        fs.addRow('Archivo:', QLabel(doc.path))
        fs.addRow('Creado:', QLabel(str(props.get('creado', ''))))
        fs.addRow('Guardado:', QLabel(str(props.get('guardado', ''))))
        fs.addRow('Objetos:', QLabel(str(doc.count())))
        fs.addRow('SRC:', QLabel(doc.crs.authid()))
        tabs.addTab(st, 'Estadísticas')
        self.lay.addWidget(tabs)
        self.buttons()

    def values(self):
        out = dict(self.props)
        for k, ed in self.w.items():
            out[k] = ed.text()
        return out


class UnitsDialog(Base):
    def __init__(self, parent, vals):
        super().__init__(parent, 'Unidades del dibujo')
        f = QFormLayout()
        self.lun = combo([(1, 'Científicas'), (2, 'Decimales'), (3, 'Pies y pulgadas (ingeniería)'), (4, 'Pies y pulgadas (arquitectura)'),
                          (5, 'Fraccionarias')], int(vals.get('LUNITS') or 2))
        self.lpr = combo([(i, '0.' + '0' * i if i else '0') for i in range(9)], int(vals.get('LUPREC') or 4))
        self.aun = combo([(0, 'Grados decimales'), (1, 'Grados/minutos/segundos'), (2, 'Grados centesimales'), (3, 'Radianes'),
                          (4, 'Unidades topográficas')], int(vals.get('AUNITS') or 0))
        self.apr = combo([(i, '0.' + '0' * i if i else '0') for i in range(9)], int(vals.get('AUPREC') or 0))
        self.dir = QCheckBox('Sentido horario')
        self.dir.setChecked(bool(int(vals.get('ANGDIR') or 0)))
        self.base = dspin(vals.get('ANGBASE') or 0.0, -360, 360, 2)
        self.ins = combo([(0, 'Sin unidad'), (1, 'Pulgadas'), (2, 'Pies'), (4, 'Milímetros'), (5, 'Centímetros'), (6, 'Metros'),
                          (7, 'Kilómetros')], int(vals.get('INSUNITS') or 6))
        from ..core import units
        self.lenu = combo([(c, '%s (%s)' % (units.UNITS[c][2], c)) for c in units.ORDER], vals.get('LENUNIT') or 'm')
        f.addRow('Longitud - unidad (mostrar y escribir):', self.lenu)
        f.addRow('Longitud - tipo:', self.lun)
        f.addRow('Longitud - precisión:', self.lpr)
        f.addRow('Ángulo - tipo:', self.aun)
        f.addRow('Ángulo - precisión:', self.apr)
        f.addRow(self.dir)
        f.addRow('Dirección de 0° (Este = 0):', self.base)
        f.addRow('Unidades de inserción:', self.ins)
        self.lay.addLayout(f)
        n = QLabel('Nota: QPlans-CAD muestra las longitudes en formato decimal; el tipo se guarda para exportar.')
        n.setWordWrap(True)
        self.lay.addWidget(n)
        self.buttons()

    def values(self):
        return {'LUNITS': self.lun.currentData(), 'LUPREC': self.lpr.currentData(), 'AUNITS': self.aun.currentData(),
                'AUPREC': self.apr.currentData(), 'ANGDIR': int(self.dir.isChecked()), 'ANGBASE': self.base.value(),
                'INSUNITS': self.ins.currentData(), 'LENUNIT': self.lenu.currentData()}


class NewDrawingDialog(Base):
    def __init__(self, parent, folder, crs):
        super().__init__(parent, 'Nuevo dibujo')
        from qgis.gui import QgsProjectionSelectionWidget
        f = QFormLayout()
        self.path = QLineEdit()
        b = QPushButton('...')
        b.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.path)
        row.addWidget(b)
        import os
        i = 1
        while os.path.exists(os.path.join(folder, 'Dibujo%d.gpkg' % i)):
            i += 1
        self.path.setText(os.path.join(folder, 'Dibujo%d.gpkg' % i))
        f.addRow('Archivo (.gpkg):', row)
        self.crs = QgsProjectionSelectionWidget()
        self.crs.setCrs(crs)
        f.addRow('Sistema de referencia:', self.crs)
        self.tpl = QLineEdit()
        bt = QPushButton('Plantilla...')
        bt.clicked.connect(self._tpl)
        row2 = QHBoxLayout()
        row2.addWidget(self.tpl)
        row2.addWidget(bt)
        f.addRow('Plantilla (opcional):', row2)
        self.lay.addLayout(f)
        n = QLabel('Para dibujos sin ubicación use un SRC proyectado en metros (por ejemplo su UTM local): '
                   '1 unidad = 1 metro. Una plantilla es cualquier otro dibujo .gpkg: se copian sus capas, estilos y bloques.')
        n.setWordWrap(True)
        self.lay.addWidget(n)
        self.buttons()

    def _browse(self):
        p, _ = QFileDialog.getSaveFileName(self, 'Nuevo dibujo', self.path.text(), 'Dibujo QPlans-CAD (*.gpkg)')
        if p:
            self.path.setText(p if p.lower().endswith('.gpkg') else p + '.gpkg')

    def _tpl(self):
        p, _ = QFileDialog.getOpenFileName(self, 'Plantilla', '', 'Dibujo QPlans-CAD (*.gpkg)')
        if p:
            self.tpl.setText(p)

    def values(self):
        return self.path.text().strip(), self.crs.crs(), self.tpl.text().strip()


# ====================================================================== salida
class PlotDialog(Base):
    def __init__(self, parent, st, papers, setup_only=False):
        super().__init__(parent, 'Configurar página' if setup_only else 'Trazar - Modelo')
        self.st = dict(st)
        g = QGridLayout()
        self.paper = combo(papers, st['papel'])
        self.orient = combo(['Horizontal', 'Vertical'], st['orient'])
        self.area = combo(['Extensión', 'Pantalla', 'Ventana', 'Límites'], st['area'])
        self.scale = QComboBox()
        self.scale.setEditable(True)
        self.scale.addItems(['Ajustar', '1:1', '1:2', '1:5', '1:10', '1:20', '1:25', '1:50', '1:75', '1:100', '1:200', '1:250',
                             '1:500', '1:1000', '1:2000', '1:5000'])
        self.scale.setEditText(str(st['escala']))
        self.margin = dspin(st['margen'], 0, 100, 1)
        self.mono = QCheckBox('Estilo de trazado monochrome.ctb (todo en negro)')
        self.mono.setChecked(bool(st['mono']))
        self.lw = QCheckBox('Trazar grosores de línea')
        self.lw.setChecked(bool(st['grosores']))
        self.tb = QCheckBox('Cajetín (título, autor, fecha, escala)')
        self.tb.setChecked(bool(st['cajetin']))
        self.north = QCheckBox('Norte')
        self.north.setChecked(bool(st.get('norte', True)))
        self.bar = QCheckBox('Escala gráfica')
        self.bar.setChecked(bool(st.get('grafica', True)))
        self.legend = QCheckBox('Simbología (capas que aparecen en la lámina)')
        self.legend.setChecked(bool(st.get('leyenda', True)))
        self.stamp = QCheckBox('Sello de trazado')
        self.stamp.setChecked(bool(st.get('sello')))
        self.dpi = ispin(st.get('dpi', 300), 72, 1200)
        rows = [('Tamaño de papel:', self.paper), ('Orientación:', self.orient), ('Área de trazado:', self.area),
                ('Escala (unidades de dibujo = m):', self.scale), ('Margen (mm):', self.margin), ('Resolución (ppp):', self.dpi)]
        for i, (lbl, w) in enumerate(rows):
            g.addWidget(QLabel(lbl), i, 0)
            g.addWidget(w, i, 1)
        for j, w in enumerate((self.mono, self.lw, self.tb, self.north, self.bar, self.legend, self.stamp)):
            g.addWidget(w, len(rows) + j, 0, 1, 2)
        self.lay.addLayout(g)
        self.destination = 'pdf'
        if not setup_only:
            row = QHBoxLayout()
            row.addWidget(QLabel('Impresora/trazador:'))
            self.dest = combo([('pdf', 'DWG To PDF (archivo PDF)'), ('png', 'PublishToWeb PNG'), ('svg', 'SVG'),
                               ('composicion', 'Composición de QGIS (imprimir en impresora)')], 'pdf')
            row.addWidget(self.dest)
            self.lay.addLayout(row)
        self.buttons()

    def values(self):
        st = dict(self.st)
        st.update({'papel': self.paper.currentData(), 'orient': self.orient.currentData(), 'area': self.area.currentData(),
                   'escala': self.scale.currentText(), 'margen': self.margin.value(), 'mono': self.mono.isChecked(),
                   'grosores': self.lw.isChecked(), 'cajetin': self.tb.isChecked(), 'sello': self.stamp.isChecked(),
                   'norte': self.north.isChecked(), 'grafica': self.bar.isChecked(), 'leyenda': self.legend.isChecked(),
                   'dpi': self.dpi.value()})
        return st

    def on_ok(self):
        if hasattr(self, 'dest'):
            self.destination = self.dest.currentData()
        self.accept()


# ====================================================================== ajustes
class DraftingDialog(Base):
    def __init__(self, parent, settings):
        super().__init__(parent, 'Parámetros de dibujo')
        from ..core.settings import OSNAP_BITS
        self.s = settings
        tabs = QTabWidget()
        # Resolución y rejilla
        w = QWidget()
        f = QFormLayout(w)
        self.snapon = QCheckBox('Forzcursor activado (F9)')
        self.snapon.setChecked(bool(settings.get('SNAPMODE')))
        self.sx = dspin(settings.get('SNAPUNIT_X'), 0.0001, 1e6)
        self.sy = dspin(settings.get('SNAPUNIT_Y'), 0.0001, 1e6)
        self.gridon = QCheckBox('Rejilla activada (F7)')
        self.gridon.setChecked(bool(settings.get('GRIDMODE')))
        self.gx = dspin(settings.get('GRIDUNIT_X'), 0.0001, 1e6)
        self.gy = dspin(settings.get('GRIDUNIT_Y'), 0.0001, 1e6)
        self.gmaj = ispin(settings.get('GRIDMAJOR'), 1, 100)
        self.iso = QCheckBox('Forzcursor isométrico')
        self.iso.setChecked(bool(settings.get('ISODRAFT')))
        self.stype = combo([(0, 'Forzcursor de rejilla'), (1, 'Forzcursor polar')], int(settings.get('SNAPTYPE') or 0))
        self.pdist = dspin(settings.get('POLARDIST'), 0, 1e6)
        for lbl, wd in (('', self.snapon), ('Intervalo X:', self.sx), ('Intervalo Y:', self.sy), ('Tipo:', self.stype),
                        ('Distancia polar:', self.pdist), ('', self.gridon), ('Separación X de rejilla:', self.gx),
                        ('Separación Y de rejilla:', self.gy), ('Línea mayor cada:', self.gmaj), ('', self.iso)):
            f.addRow(lbl, wd)
        tabs.addTab(w, 'Resolución y rejilla')
        # Rastreo polar
        w = QWidget()
        f = QFormLayout(w)
        self.polon = QCheckBox('Rastreo polar activado (F10)')
        self.polon.setChecked(bool(settings.get('POLARMODE')))
        self.pang = combo([90.0, 45.0, 30.0, 22.5, 18.0, 15.0, 10.0, 5.0], float(settings.get('POLARANG')))
        self.pang.setEditable(True)
        self.padd = QLineEdit(str(settings.get('POLARADDANG') or ''))
        self.otrack = QCheckBox('Rastreo de referencia a objetos (F11)')
        self.otrack.setChecked(bool(settings.get('OTRACK')))
        f.addRow(self.polon)
        f.addRow('Ángulo incremental:', self.pang)
        f.addRow('Ángulos adicionales (separados por comas):', self.padd)
        f.addRow(self.otrack)
        tabs.addTab(w, 'Rastreo polar')
        # Referencia a objetos
        w = QWidget()
        g = QGridLayout(w)
        self.oson = QCheckBox('Referencia a objetos activada (F3)')
        self.oson.setChecked(bool(settings.get('OSMODE_ON')))
        g.addWidget(self.oson, 0, 0, 1, 2)
        self.boxes = {}
        m = int(settings.get('OSMODE') or 0)
        for i, (code, bit, name) in enumerate(OSNAP_BITS):
            cb = QCheckBox('%s (%s)' % (name, code))
            cb.setChecked(bool(m & bit))
            self.boxes[bit] = cb
            g.addWidget(cb, 1 + i // 2, i % 2)
        ball = QPushButton('Seleccionar todo')
        ball.clicked.connect(lambda: [b.setChecked(True) for b in self.boxes.values()])
        bnone = QPushButton('Borrar todo')
        bnone.clicked.connect(lambda: [b.setChecked(False) for b in self.boxes.values()])
        g.addWidget(ball, 10, 0)
        g.addWidget(bnone, 10, 1)
        tabs.addTab(w, 'Referencia a objetos')
        # Entrada dinámica
        w = QWidget()
        f = QFormLayout(w)
        self.dyn = QCheckBox('Activar entrada dinámica (F12)')
        self.dyn.setChecked(bool(settings.get('DYNMODE')))
        f.addRow(self.dyn)
        f.addRow(QLabel('Muestra junto al cursor la petición del comando, la distancia y el ángulo.\n'
                        'Escriba los valores: van a la línea de comandos.'))
        tabs.addTab(w, 'Entrada dinámica')
        # Ciclo de selección
        w = QWidget()
        f = QFormLayout(w)
        self.cyc = QCheckBox('Permitir ciclo de selección (Ctrl+W)')
        self.cyc.setChecked(bool(settings.get('SELECTIONCYCLING')))
        f.addRow(self.cyc)
        tabs.addTab(w, 'Ciclo de selección')
        self.lay.addWidget(tabs)
        self.buttons()

    def on_ok(self):
        s = self.s
        s.set('SNAPMODE', self.snapon.isChecked())
        s.set('SNAPUNIT_X', self.sx.value())
        s.set('SNAPUNIT_Y', self.sy.value())
        s.set('SNAPTYPE', self.stype.currentData())
        s.set('POLARDIST', self.pdist.value())
        s.set('GRIDMODE', self.gridon.isChecked())
        s.set('GRIDUNIT_X', self.gx.value())
        s.set('GRIDUNIT_Y', self.gy.value())
        s.set('GRIDMAJOR', self.gmaj.value())
        s.set('ISODRAFT', self.iso.isChecked())
        s.set('POLARMODE', self.polon.isChecked())
        try:
            s.set('POLARANG', float(self.pang.currentText()))
        except ValueError:
            pass
        s.set('POLARADDANG', self.padd.text())
        s.set('OTRACK', self.otrack.isChecked())
        s.set('OSMODE_ON', self.oson.isChecked())
        s.set('OSMODE', sum(b for b, cb in self.boxes.items() if cb.isChecked()))
        s.set('DYNMODE', self.dyn.isChecked())
        s.set('SELECTIONCYCLING', self.cyc.isChecked())
        self.accept()


class OptionsDialog(Base):
    def __init__(self, parent, settings, doc):
        super().__init__(parent, 'Opciones')
        self.s = settings
        self.doc = doc
        tabs = QTabWidget()
        self.w = {}

        def page(title, rows):
            w = QWidget()
            f = QFormLayout(w)
            for key, label, kind, extra in rows:
                v = settings.get(key)
                if kind == 'b':
                    ed = QCheckBox(label)
                    ed.setChecked(bool(v))
                    f.addRow(ed)
                else:
                    if kind == 'i':
                        ed = ispin(v, extra[0], extra[1])
                    elif kind == 'c':
                        ed = combo(extra, v)
                    else:
                        ed = QLineEdit(str(v or ''))
                    f.addRow(label + ':', ed)
                self.w[key] = (kind, ed)
            tabs.addTab(w, title)
        page('Archivos', [('DEFAULT_FOLDER', 'Carpeta de dibujos', 's', None), ('TEMPLATE', 'Plantilla por defecto (QNEW)', 's', None),
                          ('ODA_PATH', 'Ruta de ODA File Converter (DWG)', 's', None)])
        page('Visualización', [('CROSSHAIRCOLOR', 'Color de la mira (#rrggbb)', 's', None),
                               ('BACKGROUND_UI', 'Fondo del espacio modelo', 'c', [('cad', 'Oscuro (como AutoCAD)'), ('qgis', 'Fondo del proyecto QGIS')]),
                               ('CURSORSIZE', 'Tamaño de la mira (%)', 'i', (1, 100)), ('UCSICON', 'Mostrar icono SCP', 'b', None),
                               ('TOOLTIPS', 'Mostrar información de herramientas', 'b', None),
                               ('RIBBON', 'Mostrar cinta de opciones', 'b', None), ('COMMANDLINE', 'Mostrar línea de comandos', 'b', None)])
        page('Abrir y guardar', [('SAVETIME', 'Guardado automático (minutos)', 'i', (0, 600)),
                                 ('FILEDIA', 'Usar cuadros de diálogo de archivos (FILEDIA)', 'i', (0, 1))])
        page('Preferencias de usuario', [('DBLCLKEDIT', 'Edición con doble clic', 'b', None),
                                         ('LANG_ALIASES', 'Alias de comandos', 'c', [('ambos', 'Inglés y español (inglés si coinciden)'),
                                                                                     ('ingles', 'Inglés (acad.pgp)'),
                                                                                     ('espanol', 'Español (AutoCAD en español)')]),
                                         ('AUTOCOMPLETE', 'Autocompletar en la línea de comandos', 'b', None),
                                         ('INPUTSEARCHOPTIONS', 'Buscar también en la ayuda al escribir', 'b', None)])
        page('Dibujo', [('APERTURE', 'Tamaño de la apertura de referencias (px)', 'i', (1, 50)),
                        ('OTRACK', 'Rastreo de referencias', 'b', None)])
        page('Selección', [('PICKBOX', 'Tamaño del cuadro de selección (px)', 'i', (1, 50)),
                           ('GRIPSIZE', 'Tamaño de pinzamientos (px)', 'i', (1, 20)), ('GRIPS', 'Mostrar pinzamientos', 'i', (0, 1)),
                           ('PICKFIRST', 'Designación nombre/verbo (PICKFIRST)', 'b', None),
                           ('SELECTIONPREVIEW', 'Vista previa de selección (0 = no)', 'i', (0, 3))])
        self.lay.addWidget(tabs)
        self.buttons()

    def on_ok(self):
        for key, (kind, ed) in self.w.items():
            if kind == 'b':
                v = ed.isChecked()
            elif kind == 'i':
                v = ed.value()
            elif kind == 'c':
                v = ed.currentData()
            else:
                v = ed.text().strip()
            if v != self.s.get(key):
                self.s.set(key, v)
        if self.s.get('ODA_PATH'):
            from qgis.core import QgsSettings
            QgsSettings().setValue('qplans_cad/oda_path', self.s.get('ODA_PATH'))
        self.accept()


class AliasDialog(Base):
    def __init__(self, parent, aliases, commands):
        super().__init__(parent, 'Editar alias de comandos')
        self.t = QTableWidget(0, 2)
        self.t.setHorizontalHeaderLabels(['Alias', 'Comando'])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for a, c in sorted(aliases.items()):
            self._add(a, c)
        self.lay.addWidget(self.t)
        row = QHBoxLayout()
        b1 = QPushButton('Añadir')
        b1.clicked.connect(lambda: self._add('', ''))
        b2 = QPushButton('Eliminar')
        b2.clicked.connect(lambda: self.t.removeRow(self.t.currentRow()))
        row.addWidget(b1)
        row.addWidget(b2)
        self.lay.addLayout(row)
        self.commands = set(commands)
        self.lay.addWidget(QLabel('Ejemplo: alias  CC  ->  comando  CIRCLE'))
        self.buttons()

    def _add(self, a, c):
        r = self.t.rowCount()
        self.t.insertRow(r)
        self.t.setItem(r, 0, QTableWidgetItem(a))
        self.t.setItem(r, 1, QTableWidgetItem(c))

    def aliases(self):
        out = {}
        for r in range(self.t.rowCount()):
            a = (self.t.item(r, 0).text() if self.t.item(r, 0) else '').strip().upper()
            c = (self.t.item(r, 1).text() if self.t.item(r, 1) else '').strip().upper()
            if a and c in self.commands:
                out[a] = c
        return out
