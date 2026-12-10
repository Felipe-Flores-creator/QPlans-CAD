"""Elementos dibujados sobre el lienzo: rejilla, mira, icono SCP, marcas de
referencia, pinzamientos, líneas de rastreo y entrada dinámica."""
import math

from qgis.PyQt.QtCore import QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QColor, QFont, QPen, QBrush, QPolygonF
from qgis.PyQt.QtWidgets import QLabel
from qgis.core import QgsPointXY, QgsRectangle
from qgis.gui import QgsMapCanvasItem

from ..core import geom as G


class _FullItem(QgsMapCanvasItem):
    """Elemento que ocupa todo el lienzo y dibuja en coordenadas de mapa."""

    def __init__(self, canvas, z):
        super().__init__(canvas)
        self.canvas = canvas
        self.setZValue(z)

    def sync(self):
        # boundingRect depende del tamaño del lienzo: sin avisar del cambio, al agrandarse el lienzo (se
        # oculta la línea de comandos, se minimiza la cinta...) la franja nueva no se repintaba y quedaban
        # restos de la mira o de la marca de referencia
        self.prepareGeometryChange()
        self.setRect(self.canvas.extent())
        self.update()

    def px(self, p):
        q = self.toCanvasCoordinates(QgsPointXY(p[0], p[1]))
        return QPointF(q.x() - self.pos().x(), q.y() - self.pos().y())

    def boundingRect(self):
        # Debe cubrir siempre TODA la zona visible del mapa. Antes partía de la posición del elemento (la esquina
        # del encuadre del mapa): con la vista girada (PLANTA, SCP, vistas guardadas) o tras cambiar el tamaño
        # del lienzo esa esquina no coincide con la de la pantalla, y la mira se cortaba en la parte de abajo.
        vp = self.canvas.viewport()
        w, h = max(vp.width(), self.canvas.width()), max(vp.height(), self.canvas.height())
        p = self.pos()
        return QRectF(-p.x() - 2, -p.y() - 2, w + 4, h + 4)


class GridItem(_FullItem):
    def __init__(self, canvas, engine):
        super().__init__(canvas, -5)
        self.engine = engine
        self.visible_on = False

    def paint(self, painter, option=None, widget=None):
        if not self.visible_on:
            return
        painter.setClipRect(self.boundingRect())
        st = self.engine.settings
        dx = float(st.get('GRIDUNIT_X') or 10.0)
        dy = float(st.get('GRIDUNIT_Y') or dx)
        major = max(int(st.get('GRIDMAJOR') or 5), 1)
        ext = self.canvas.extent()
        mupp = self.canvas.mapUnitsPerPixel() or 1.0
        # rejilla adaptativa: nunca más densa que 8 píxeles
        while dx / mupp < 8:
            dx *= major
            dy *= major
        bg = QColor(self.engine.plugin.background_color())
        light = bg.lightness() > 128
        minor_c = QColor(0, 0, 0, 25) if light else QColor(255, 255, 255, 22)
        major_c = QColor(0, 0, 0, 55) if light else QColor(255, 255, 255, 50)
        o = self.engine.ucs.origin
        ang = self.engine.ucs.angle
        if bool(st.get('ISODRAFT')):
            self._iso(painter, ext, dx, minor_c, major_c, major)
            return
        # se dibuja en el SCP: se recorren las líneas en coordenadas del SCP
        corners = [self.engine.ucs.to_ucs((x, y)) for x, y in ((ext.xMinimum(), ext.yMinimum()), (ext.xMaximum(), ext.yMinimum()),
                                                               (ext.xMaximum(), ext.yMaximum()), (ext.xMinimum(), ext.yMaximum()))]
        x0, x1 = min(c[0] for c in corners), max(c[0] for c in corners)
        y0, y1 = min(c[1] for c in corners), max(c[1] for c in corners)
        if int(st.get('GRIDDISPLAY', 1)) == 0 and self.engine.doc:
            lo, hi = self.engine.doc.var('LIMMIN'), self.engine.doc.var('LIMMAX')
            x0, y0, x1, y1 = max(x0, lo[0]), max(y0, lo[1]), min(x1, hi[0]), min(y1, hi[1])
        if (x1 - x0) / dx > 2000 or (y1 - y0) / dy > 2000:
            return
        i0, i1 = math.floor(x0 / dx), math.ceil(x1 / dx)
        j0, j1 = math.floor(y0 / dy), math.ceil(y1 / dy)
        W = self.engine.ucs.to_world
        for i in range(i0, i1 + 1):
            painter.setPen(QPen(major_c if i % major == 0 else minor_c, 1))
            painter.drawLine(self.px(W((i * dx, y0))), self.px(W((i * dx, y1))))
        for j in range(j0, j1 + 1):
            painter.setPen(QPen(major_c if j % major == 0 else minor_c, 1))
            painter.drawLine(self.px(W((x0, j * dy))), self.px(W((x1, j * dy))))
        # ejes del SCP
        painter.setPen(QPen(QColor(200, 60, 60, 110), 1))
        painter.drawLine(self.px(W((x0, 0))), self.px(W((x1, 0))))
        painter.setPen(QPen(QColor(60, 200, 60, 110), 1))
        painter.drawLine(self.px(W((0, y0))), self.px(W((0, y1))))

    def _iso(self, painter, ext, d, minor_c, major_c, major):
        cx, cy = ext.center().x(), ext.center().y()
        R = max(ext.width(), ext.height())
        n = int(R / d) + 2
        if n > 1500:
            return
        for ang in (math.radians(30), math.radians(150), math.radians(90)):
            u = (math.cos(ang), math.sin(ang))
            nrm = (-u[1], u[0])
            step = d * (math.cos(math.radians(30)) if ang != math.radians(90) else math.cos(math.radians(30)))
            base = G.dot((cx, cy), nrm)
            k0 = math.floor((base - R) / step)
            for k in range(k0, k0 + 2 * n + 2):
                off = k * step
                c = G.mul(nrm, off)
                a = G.add(c, G.mul(u, -R * 2 + G.dot((cx, cy), u)))
                b = G.add(c, G.mul(u, R * 2 + G.dot((cx, cy), u)))
                painter.setPen(QPen(major_c if k % major == 0 else minor_c, 1))
                painter.drawLine(self.px(a), self.px(b))


class OverlayItem(_FullItem):
    """Mira, cuadro de selección, icono del SCP, marca de referencia, pinzamientos y rastreo."""

    def __init__(self, canvas, engine):
        super().__init__(canvas, 1000)
        self.engine = engine
        self.cursor = None          # punto de mapa
        self.pickbox = True
        self.crosshair = True
        self.snap = None            # (punto, código)
        self.track = []             # [(p0, p1)] líneas de rastreo
        self.grips = []             # [(punto, caliente)]
        self.acquired = []          # puntos adquiridos para rastreo
        self.aperture = None        # (punto, radio en unidades del mapa): alcance de la referencia a objetos
        self.dims = []              # [(a, b, texto)] cotas dinámicas de la vista previa
        self.labels = []            # [(punto, texto)] rótulos dinámicos (áreas)
        self.status = []            # [(centro, radio, nivel)] estado de mantención de postes y árboles

    def paint(self, painter, option=None, widget=None):
        # nada se pinta fuera del área que la escena sabe repintar (si no, quedan rastros de la mira)
        painter.setClipRect(self.boundingRect())
        st = self.engine.settings
        fg = QColor(st.get('CROSSHAIRCOLOR') or '#ffffff')
        bg = QColor(self.engine.plugin.background_color())
        if bg.lightness() > 128 and fg.lightness() > 200:
            fg = QColor('#000000')
        size = self.canvas.size()
        if self.status:
            self._status_rings(painter)
        # icono del SCP
        if st.get('UCSICON'):
            self._ucs_icon(painter, fg)
        # rastreo
        if self.track:
            pen = QPen(QColor(80, 200, 80, 220), 1, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            for a, b in self.track:
                pa, pb = self.px(a), self.px(b)
                d = pb - pa
                L = math.hypot(d.x(), d.y()) or 1.0
                ext = QPointF(d.x() / L * 4000, d.y() / L * 4000)
                painter.drawLine(pa, pb + ext)
        for a in self.acquired:
            q = self.px(a)
            painter.setPen(QPen(QColor(80, 200, 80), 1))
            painter.drawLine(QPointF(q.x() - 4, q.y()), QPointF(q.x() + 4, q.y()))
            painter.drawLine(QPointF(q.x(), q.y() - 4), QPointF(q.x(), q.y() + 4))
        # pinzamientos
        gs = int(st.get('GRIPSIZE') or 5)
        for g, hot in self.grips[:2000]:
            q = self.px(g)
            painter.setPen(QPen(QColor(255, 255, 255) if not hot else QColor(255, 255, 255), 1))
            painter.setBrush(QBrush(QColor(220, 40, 40) if hot else QColor(40, 110, 230)))
            painter.drawRect(QRectF(q.x() - gs, q.y() - gs, 2 * gs, 2 * gs))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # alcance del snap (tolerancia de referencia a objetos)
        if self.aperture is not None:
            c, r = self.aperture
            q = self.px(c)
            mupp = self.canvas.mapUnitsPerPixel() or 1.0
            rp = r / mupp
            if 2 <= rp <= 2000:
                painter.setPen(QPen(QColor(255, 200, 0, 150), 1, Qt.PenStyle.DotLine))
                painter.drawEllipse(q, rp, rp)
        # cotas dinámicas
        if self.dims or self.labels:
            self._dyn_dims(painter)
        # marca de referencia a objetos
        if self.snap:
            self._snap_marker(painter, self.px(self.snap[0]), self.snap[1])
        # mira
        if self.cursor is not None and self.crosshair:
            q = self.px(self.cursor)
            pct = max(1, min(100, int(st.get('CURSORSIZE') or 100)))
            painter.setPen(QPen(fg, 1))
            if pct >= 100:
                hx, hy = size.width() + size.height(), size.width() + size.height()
            else:
                hx = hy = max(size.width(), size.height()) * pct / 200.0
            ang = self.engine.ucs.angle - math.radians(self.canvas.rotation())
            if bool(st.get('ISODRAFT')):
                plane = int(st.get('ISOPLANE') or 0)
                axes = [(150, 90), (30, 150), (30, 90)][plane]
                dirs = [math.radians(a) for a in axes]
            else:
                dirs = [ang, ang + math.pi / 2]
            pb = int(st.get('PICKBOX') or 6) if self.pickbox else 0
            for a in dirs:
                ux, uy = math.cos(a), -math.sin(a)
                L = max(hx, hy)
                painter.drawLine(QPointF(q.x() + ux * pb, q.y() + uy * pb), QPointF(q.x() + ux * L, q.y() + uy * L))
                painter.drawLine(QPointF(q.x() - ux * pb, q.y() - uy * pb), QPointF(q.x() - ux * L, q.y() - uy * L))
            if pb:
                painter.drawRect(QRectF(q.x() - pb, q.y() - pb, 2 * pb, 2 * pb))

    def _dyn_dims(self, painter):
        """Cotas alineadas junto a cada tramo de la vista previa, como la entrada de cotas de AutoCAD."""
        f = QFont()
        f.setPointSize(9)
        painter.setFont(f)
        fm = painter.fontMetrics()
        line_c = QColor(120, 170, 230, 230)
        box_bg = QColor(40, 44, 52, 225)
        txt_c = QColor(235, 235, 235)
        off = 18.0
        for a, b, text in self.dims[:40]:
            pa, pb = self.px(a), self.px(b)
            dx, dy = pb.x() - pa.x(), pb.y() - pa.y()
            L = math.hypot(dx, dy)
            if L < 30:
                continue
            ux, uy = dx / L, dy / L
            nx, ny = uy, -ux                     # normal a la izquierda en pantalla
            if ny > 0 or (abs(ny) < 1e-9 and nx < 0):
                nx, ny = -nx, -ny                # la cota siempre arriba
            qa = QPointF(pa.x() + nx * off, pa.y() + ny * off)
            qb = QPointF(pb.x() + nx * off, pb.y() + ny * off)
            painter.setPen(QPen(line_c, 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(pa.x() + nx * 3, pa.y() + ny * 3), QPointF(qa.x() + nx * 4, qa.y() + ny * 4))
            painter.drawLine(QPointF(pb.x() + nx * 3, pb.y() + ny * 3), QPointF(qb.x() + nx * 4, qb.y() + ny * 4))
            painter.setPen(QPen(line_c, 1))
            painter.drawLine(qa, qb)
            for q, s in ((qa, 1), (qb, -1)):
                tip = QPointF(q.x(), q.y())
                painter.setBrush(QBrush(line_c))
                painter.drawPolygon(QPolygonF([tip, QPointF(q.x() + s * (ux * 7 + nx * 2.5), q.y() + s * (uy * 7 + ny * 2.5)),
                                               QPointF(q.x() + s * (ux * 7 - nx * 2.5), q.y() + s * (uy * 7 - ny * 2.5))]))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            ang = math.degrees(math.atan2(dy, dx))
            if ang > 90 or ang < -90:
                ang += 180
            mid = QPointF((qa.x() + qb.x()) / 2, (qa.y() + qb.y()) / 2)
            self._text_box(painter, fm, mid, ang, text, box_bg, txt_c, line_c)
        for pt, text in self.labels[:10]:
            self._text_box(painter, fm, self.px(pt), 0, text, box_bg, txt_c, QColor(230, 190, 90))

    @staticmethod
    def _text_box(painter, fm, center, ang, text, bg, fg, border):
        w = fm.horizontalAdvance(text) + 10
        h = fm.height() + 4
        painter.save()
        painter.translate(center)
        painter.rotate(ang)
        r = QRectF(-w / 2, -h / 2, w, h)
        painter.setPen(QPen(border, 1))
        painter.setBrush(QBrush(bg))
        painter.drawRect(r)
        painter.setPen(QPen(fg, 1))
        painter.drawText(r, int(Qt.AlignmentFlag.AlignCenter), text)
        painter.restore()

    def _ucs_icon(self, painter, fg):
        u = self.engine.ucs
        st = self.engine.settings
        o = u.origin
        size = self.canvas.size()
        p = self.px(o)
        inside = 30 <= p.x() <= size.width() - 30 and 30 <= p.y() <= size.height() - 30
        if not (st.get('UCSICONORIGIN') and inside):
            p = QPointF(30, size.height() - 30)
        a = u.angle - math.radians(self.canvas.rotation())
        L = 36
        xa = QPointF(p.x() + math.cos(a) * L, p.y() - math.sin(a) * L)
        ya = QPointF(p.x() - math.sin(a) * L, p.y() - math.cos(a) * L)
        painter.setPen(QPen(QColor(220, 70, 70), 2))
        painter.drawLine(p, xa)
        painter.setPen(QPen(QColor(70, 200, 70), 2))
        painter.drawLine(p, ya)
        painter.setPen(QPen(fg, 1))
        f = QFont()
        f.setPointSize(8)
        painter.setFont(f)
        painter.drawText(xa + QPointF(3, 4), 'X')
        painter.drawText(ya + QPointF(-3, -4), 'Y')
        if u.is_world():
            painter.drawRect(QRectF(p.x() - 4, p.y() - 4, 8, 8))

    def _snap_marker(self, painter, q, code):
        s = int(self.engine.settings.get('APERTURE') or 10) * 0.7 + 2
        painter.setPen(QPen(QColor(255, 200, 0), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        x, y = q.x(), q.y()
        if code == 'END':
            painter.drawRect(QRectF(x - s, y - s, 2 * s, 2 * s))
        elif code == 'MID':
            painter.drawPolygon(QPolygonF([QPointF(x, y - s), QPointF(x + s, y + s), QPointF(x - s, y + s)]))
        elif code in ('CEN', 'GCE'):
            painter.drawEllipse(QPointF(x, y), s, s)
            if code == 'GCE':
                painter.drawLine(QPointF(x - s / 2, y), QPointF(x + s / 2, y))
                painter.drawLine(QPointF(x, y - s / 2), QPointF(x, y + s / 2))
        elif code == 'NOD':
            painter.drawEllipse(QPointF(x, y), s, s)
            painter.drawLine(QPointF(x - s, y - s), QPointF(x + s, y + s))
            painter.drawLine(QPointF(x - s, y + s), QPointF(x + s, y - s))
        elif code == 'QUA':
            painter.drawPolygon(QPolygonF([QPointF(x, y - s), QPointF(x + s, y), QPointF(x, y + s), QPointF(x - s, y)]))
        elif code in ('INT', 'APP'):
            painter.drawLine(QPointF(x - s, y - s), QPointF(x + s, y + s))
            painter.drawLine(QPointF(x - s, y + s), QPointF(x + s, y - s))
            if code == 'APP':
                painter.drawRect(QRectF(x - s, y - s, 2 * s, 2 * s))
        elif code == 'INS':
            painter.drawPolyline(QPolygonF([QPointF(x - s, y - s), QPointF(x, y - s), QPointF(x, y), QPointF(x + s, y),
                                            QPointF(x + s, y + s), QPointF(x - s, y + s), QPointF(x - s, y - s)]))
        elif code == 'PER':
            painter.drawPolyline(QPolygonF([QPointF(x - s, y - s), QPointF(x - s, y + s), QPointF(x + s, y + s)]))
            painter.drawPolyline(QPolygonF([QPointF(x - s, y), QPointF(x, y), QPointF(x, y + s)]))
        elif code == 'TAN':
            painter.drawEllipse(QPointF(x, y), s, s)
            painter.drawLine(QPointF(x - s, y - s), QPointF(x + s, y - s))
        elif code == 'NEA':
            painter.drawPolygon(QPolygonF([QPointF(x - s, y - s), QPointF(x + s, y - s), QPointF(x - s, y + s),
                                           QPointF(x + s, y + s)]))
        elif code == 'EXT':
            painter.drawText(QPointF(x + 4, y - 4), '...')
            painter.drawEllipse(QPointF(x, y), 2, 2)
        else:
            painter.drawEllipse(QPointF(x, y), 3, 3)
        from .snapping import NAMES
        f = QFont()
        f.setPointSize(8)
        painter.setFont(f)
        painter.setPen(QPen(QColor(255, 200, 0), 1))
        painter.drawText(QPointF(x + s + 6, y + s + 12), NAMES.get(code, code))


STATUS_COLORS = {1: QColor(255, 216, 74), 2: QColor(255, 174, 66), 3: QColor(255, 82, 82)}


def _status_rings_impl(item, painter):
    """Anillo de color alrededor de cada objeto con algo anotado en su perfil (PERFILOBJETO)."""
    mupp = item.canvas.mapUnitsPerPixel() or 1.0
    vis = item.canvas.extent()
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for c, r, lv in item.status[:5000]:
        if not vis.contains(QgsPointXY(c[0], c[1])):
            continue
        q = item.px(c)
        rp = max(r / mupp, 7.0)
        col = STATUS_COLORS.get(lv, STATUS_COLORS[2])
        painter.setPen(QPen(col, 2.4 if lv >= 2 else 1.6, Qt.PenStyle.SolidLine if lv >= 2 else Qt.PenStyle.DashLine))
        painter.drawEllipse(q, rp, rp)
        if lv >= 3:
            d = rp * 0.5
            painter.drawLine(QPointF(q.x() + rp * 0.7 - d, q.y() - rp * 0.7 - d),
                             QPointF(q.x() + rp * 0.7 + d, q.y() - rp * 0.7 + d))


OverlayItem._status_rings = _status_rings_impl


class DynInput(QLabel):
    """Entrada dinámica: muestra la petición y los valores junto al cursor."""

    def __init__(self, canvas):
        super().__init__(canvas.viewport())
        self.setStyleSheet('QLabel { background: rgba(40,44,52,220); color: #e6e6e6; border: 1px solid #6a7a90;'
                           ' padding: 2px 5px; font-size: 9pt; }')
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()

    def show_at(self, pos, text):
        if not text:
            self.hide()
            return
        self.setText(text)
        self.adjustSize()
        self.move(int(pos.x()) + 22, int(pos.y()) + 22)
        self.show()
        self.raise_()
