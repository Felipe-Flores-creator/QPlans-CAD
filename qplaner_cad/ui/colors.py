"""Selector de color al estilo AutoCAD: Índice (ACI), PorCapa/PorBloque y color verdadero."""
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (QColorDialog, QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                                 QPushButton, QVBoxLayout, QWidget)

from ..compat import exec_dialog, accepted
from ..core.colors import aci_hex, parse_color, describe  # noqa: F401  (parse_color se reexporta)


class ColorDialog(QDialog):
    def __init__(self, parent, current):
        super().__init__(parent)
        self.setWindowTitle('Seleccionar color')
        self.value = current
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel('Índice de color de AutoCAD (ACI):'))
        grid = QGridLayout()
        grid.setSpacing(1)
        for i in range(10, 250):
            col = (i - 10) // 10
            row = (i - 10) % 10
            grid.addWidget(self._swatch(i), row, col)
        w = QWidget()
        w.setLayout(grid)
        lay.addWidget(w)
        basic = QHBoxLayout()
        for i in list(range(1, 10)) + list(range(250, 256)):
            basic.addWidget(self._swatch(i, 18))
        lay.addLayout(basic)
        row = QHBoxLayout()
        for label, val in (('PorCapa', 'PorCapa'), ('PorBloque', 'PorBloque')):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, v=val: self._set(v))
            row.addWidget(b)
        tc = QPushButton('Color verdadero...')
        tc.clicked.connect(self._true_color)
        row.addWidget(tc)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel('Color:'))
        self.edit = QLineEdit(describe(current))
        self.edit.setToolTip('Número ACI (1-255), nombre (rojo, azul...), PorCapa, PorBloque, #rrggbb o r,g,b')
        row2.addWidget(self.edit)
        lay.addLayout(row2)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _swatch(self, i, size=12):
        b = QPushButton()
        b.setFixedSize(size, size)
        b.setToolTip('Color %d' % i)
        b.setStyleSheet('QPushButton { background: %s; border: 1px solid #333; }' % aci_hex(i))
        b.clicked.connect(lambda _=False, i=i: self._set(aci_hex(i), str(i)))
        return b

    def _set(self, v, label=None):
        self.value = v
        self.edit.setText(label or describe(v))

    def _true_color(self):
        c = QColorDialog.getColor(QColor(self.value if str(self.value).startswith('#') else '#ffffff'), self)
        if c.isValid():
            self._set(c.name())

    def _ok(self):
        v = parse_color(self.edit.text())
        if v is None:
            self.edit.setStyleSheet('background: #a33;')
            return
        self.value = v
        self.accept()


def pick_color(parent, current='PorCapa'):
    d = ColorDialog(parent, current)
    try:
        return d.value if accepted(exec_dialog(d)) else None
    finally:
        d.deleteLater()       # 255 botones de muestra por cada apertura quedaban vivos en la ventana de QGIS
