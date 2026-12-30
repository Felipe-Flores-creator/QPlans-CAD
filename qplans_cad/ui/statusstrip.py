"""Botones de QPlans-CAD en la barra de estado de QGIS, sin ensanchar la ventana.

Una QMainWindow no puede ser más angosta que su barra de estado: si los botones exigieran su ancho completo, la ventana
se saldría de la pantalla. Esta tira pide poco espacio, muestra los botones que caben y deja el resto en el menú «».
"""
from qgis.PyQt.QtCore import QEvent, QSize, Qt
from qgis.PyQt.QtWidgets import QLabel, QMenu, QSizePolicy, QToolButton, QWidget

GAP = 1


class StatusStrip(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = []             # (widget, prioridad): los de número más bajo son los últimos en ocultarse
        self.hidden_items = []
        self._full = 0
        self.more = QToolButton(self)
        self.more.setText('»')
        self.more.setAutoRaise(True)
        self.more.setToolTip('Más botones de QPlans-CAD que no caben en la barra')
        self.more.clicked.connect(lambda _=False: self._menu())
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

    def add(self, w, priority):
        w.setParent(self)
        self.items.append((w, priority))
        w.installEventFilter(self)

    def eventFilter(self, obj, ev):
        # cambió el texto de un botón («±0.5», «1:50», AISLADO): puede necesitar más o menos ancho
        if ev.type() in (QEvent.Type.LayoutRequest, QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self.refit()
        return False

    def refit(self):
        if self._wanted() != self._full:
            self.updateGeometry()
        self._fit()

    @staticmethod
    def _width(w):
        return 0 if isinstance(w, QLabel) and not w.text() else w.sizeHint().width()

    def _wanted(self):
        self._full = sum(n + GAP for n in (self._width(w) for w, _p in self.items) if n)
        return self._full

    def sizeHint(self):
        return QSize(self._wanted(), max([w.sizeHint().height() for w, _p in self.items] + [16]))

    def minimumSizeHint(self):
        first = min(self.items, key=lambda t: t[1])[0] if self.items else self.more
        return QSize(self._width(first) + self.more.sizeHint().width() + 2 * GAP, 16)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._fit()

    def showEvent(self, ev):
        super().showEvent(ev)
        self._fit()

    def _fit(self):
        room, keep = self.width(), {w for w, _p in self.items if self._width(w)}
        self.hidden_items = []
        if self._wanted() > room:
            room -= self.more.sizeHint().width() + GAP
            keep = set()
            for w, _p in sorted(self.items, key=lambda t: t[1]):
                n = self._width(w)
                if not n:
                    continue
                if n + GAP > room:
                    room = -1           # respeta la prioridad: no se cuela uno más chico
                    self.hidden_items.append(w)
                else:
                    room -= n + GAP
                    keep.add(w)
        x, h = 0, self.height()
        for w, _p in self.items:
            if w in keep:
                w.setGeometry(x, 0, self._width(w), h)
                x += self._width(w) + GAP
            w.setVisible(w in keep)
        self.more.setGeometry(x, 0, self.more.sizeHint().width(), h)
        self.more.setVisible(bool(self.hidden_items))

    def _menu(self):
        m = QMenu(self)
        for w, _p in self.items:
            if w not in self.hidden_items or not isinstance(w, QToolButton):
                continue
            a = m.addAction('%s   %s' % (w.text(), w.toolTip().split('.')[0]))
            a.setCheckable(w.isCheckable())
            a.setChecked(w.isChecked())
            a.triggered.connect(lambda _=False, b=w: b.click())
        m.exec(self.more.mapToGlobal(self.more.rect().topLeft()))
        m.deleteLater()
