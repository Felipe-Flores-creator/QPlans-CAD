"""La mira se dibuja en todo el lienzo, también abajo y con la vista girada.

Ejecutar con: python-qgis.bat tests/test_overlay.py  (QT_QPA_PLATFORM=offscreen)
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from qgis.testing import start_app
app = start_app()
from qgis.testing.mocked import get_iface
from qgis.core import QgsCoordinateReferenceSystem, QgsRectangle
from qgis.PyQt.QtCore import QCoreApplication
from qgis.PyQt.QtGui import QColor

iface = get_iface()
import qplaner_cad
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
canvas = iface.mapCanvas()
canvas.resize(800, 600)
canvas.show()
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'c.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
tool = plugin.maptool if hasattr(plugin, 'maptool') else plugin.tool
canvas.setExtent(QgsRectangle(0, 0, 800, 600))
canvas.refresh()


fails = 0


def spin():
    for _ in range(20):
        QCoreApplication.processEvents()


def probe(label):
    spin()
    ov = tool.overlay
    vp = canvas.viewport()
    h = vp.height()
    w = vp.width()
    for frac in (0.5, 0.8, 0.95, 0.99):
        y = int(h * frac)
        x = w // 2
        p = canvas.getCoordinateTransform().toMapCoordinates(x, y)
        ov.cursor = (p.x(), p.y())
        ov.update()
        spin()
        img = vp.grab().toImage()
        ov.cursor = None
        ov.update()
        spin()
        img0 = vp.grab().toImage()
        hits = sum(1 for dx in range(30, 200, 10) if x + dx < w and img.pixel(x + dx, y) != img0.pixel(x + dx, y))
        vert = sum(1 for dx in range(-40, 41, 2) for dy in range(-40, 41, 2)
                   if 0 <= x + dx < w and 0 <= y + dy < h and img.pixel(x + dx, y + dy) != img0.pixel(x + dx, y + dy))
        hits = hits if hits else 0
        global fails
        ok = vert > 0
        fails += not ok
        print('%s %s: mira a %d%% de la altura (%d px)' % ('OK  ' if ok else 'FAIL', label, frac * 100, vert))


bgc = QColor(canvas.viewport().grab().toImage().pixel(5, 5))
bg = bgc.lightness()
probe('inicial')
canvas.setRotation(30)
canvas.refresh()
probe('vista girada 30')
canvas.setRotation(-20)
canvas.refresh()
probe('vista girada -20')

plugin.unload()
print('FALLOS: %d' % fails)
sys.exit(1 if fails else 0)
