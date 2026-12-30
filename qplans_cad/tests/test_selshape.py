"""Áreas de selección con el ratón: rectángulo, lazo, polígono y círculo, con y sin comando, y la lección 40.

Ejecutar con: python-qgis.bat tests/test_selshape.py  (QT_QPA_PLATFORM=offscreen)
"""
import math
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from qgis.testing import start_app
app = start_app()
from qgis.testing.mocked import get_iface
from qgis.core import QgsCoordinateReferenceSystem, QgsPointXY
from qgis.gui import QgsMapMouseEvent
from qgis.PyQt.QtCore import QEvent, QPoint, Qt
from qgis.PyQt.QtGui import QKeyEvent
from qgis.PyQt.QtWidgets import QMenu

fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m, flush=True)
    if not c:
        fails += 1


def stop(t_, v, tb):
    traceback.print_exception(t_, v, tb, file=sys.stdout)
    sys.stdout.flush()
    os._exit(1)


sys.excepthook = stop
import qplans_cad
from qplans_cad.engine import selection as SEL
from qplans_cad.ui.lessons import LESSONS
plugin = qplans_cad.classFactory(get_iface())
plugin.initGui()
eng = plugin.engine
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'sel.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
tool, canvas, st = plugin.tool, plugin.canvas, plugin.settings
st.set('OSMODE_ON', False)
# sin pantalla el lienzo mide unos pocos píxeles: se simula uno de 800 px, 13 m de ancho, para el ratón
view = [-3.0, -3.0, 13.0 / 800]


def to_px(p):
    return QPoint(round((p.x() - view[0]) / view[2]), round(800 - (p.y() - view[1]) / view[2]))


tool.toCanvasCoordinates = to_px
tool.toMapCoordinates = lambda q: QgsPointXY(view[0] + q.x() * view[2], view[1] + (800 - q.y()) * view[2])
canvas.mapUnitsPerPixel = lambda: view[2]
LEFT, RIGHT, NOB = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton, Qt.MouseButton.NoButton
NO, SHIFT = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier


def t(*xs):
    for x in xs:
        eng.input_text(x)


def ev(kind, p, b=LEFT, mod=NO):
    q = tool.toCanvasCoordinates(QgsPointXY(*p))
    return QgsMapMouseEvent(canvas, kind, QPoint(q.x(), q.y()), b, b, mod)


def press(p, b=LEFT, mod=NO):
    tool.canvasPressEvent(ev(QEvent.Type.MouseButtonPress, p, b, mod))


def release(p, mod=NO):
    tool.canvasReleaseEvent(ev(QEvent.Type.MouseButtonRelease, p, LEFT, mod))


def move(p):
    tool.canvasMoveEvent(ev(QEvent.Type.MouseMove, p, NOB))


def click(*pts, mod=NO):
    for p in pts:
        move(p)
        press(p, LEFT, mod)
        release(p, mod)


def drag(*pts, mod=NO):
    """Arrastre pasando por los puntos, con posiciones intermedias como las da un ratón."""
    press(pts[0], LEFT, mod)
    for a, b in zip(pts, pts[1:]):
        for i in range(1, 11):
            move((a[0] + (b[0] - a[0]) * i / 10, a[1] + (b[1] - a[1]) * i / 10))
    release(pts[-1], mod)


def key(k):
    plugin.handle_canvas_key(QKeyEvent(QEvent.Type.KeyPress, k, NO))


def sel(ents=None):
    """Centros de los círculos seleccionados, y 'casa' por el rectángulo."""
    return sorted('casa' if e.kind != 'CIRCLE' else '%g,%g' % tuple(e.d['c']) for e in (eng.selection if ents is None else ents))


TREES = sorted(['0,0', '0,3', '0,6', '3,0', '6,0'])
t('RECTANG', '3,3', '8,7')
for c in TREES:
    t('CIRCLE', c, '0.5')
L_SHAPE = [(-1.5, -1.5), (7.5, -1.5), (7.5, 1.2), (1.5, 1.5), (1.2, 7.5), (-1.5, 7.5)]

# ---- rectángulo: sigue igual
st.set('SELSHAPE', 'RECT')
click((-1.5, -1.5), (1, 7))
check(sel() == ['0,0', '0,3', '0,6'], 'rectángulo de dos clics %s' % sel())
eng.set_selection([])
drag((4, 1), (2, -1))
check(sel() == ['3,0'], 'rectángulo arrastrado %s' % sel())
eng.set_selection([])

# ---- polígono
t('FORMASELECCION', 'P')
check(st.get('SELSHAPE') == 'POLIGONO' and plugin.selshape_btn.text() == 'SEL: Polígono', 'FORMASELECCION y botón SEL')
for name, end in (('Intro', lambda: key(Qt.Key.Key_Return)), ('clic derecho', lambda: press((0, 8), RIGHT)),
                  ('clic en el primer punto', lambda: click(L_SHAPE[0])),
                  ('doble clic', lambda: tool.canvasDoubleClickEvent(ev(QEvent.Type.MouseButtonDblClick, L_SHAPE[-1])))):
    last = eng.last_cmd
    click(*L_SHAPE)
    check(tool.polygon_open(), 'el polígono sigue abierto')
    end()
    check(sel() == TREES and not tool.polygon_open() and eng.gen is None, 'polígono cerrado con %s: árboles sin la casa %s' % (name, sel()))
    eng.set_selection([])
click(*L_SHAPE[:3])
key(Qt.Key.Key_Escape)
check(not tool.polygon_open() and not eng.selection, 'Esc cancela el polígono')
click(*L_SHAPE[:2])
key(Qt.Key.Key_Return)
check(not tool.polygon_open() and not eng.selection and eng.gen is None, 'con dos puntos no selecciona ni lanza comandos')
click((4, 2), (2, 2), (2, 4), (4, 4))
key(Qt.Key.Key_Return)
check(sel() == ['casa'], 'polígono hacia la izquierda: toma lo que toca %s' % sel())
eng.set_selection([])
click((2, 2), (4, 2), (4, 4), (2, 4))
key(Qt.Key.Key_Return)
check(sel() == [], 'polígono hacia la derecha: no toma lo que solo toca')

# ---- lazo
st.set('SELSHAPE', 'LAZO')
drag(*(L_SHAPE + [L_SHAPE[0]]))
check(sel() == TREES, 'lazo a mano alzada %s' % sel())
drag((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -0.9), mod=SHIFT)
check(sel() == [c for c in TREES if c != '0,0'], 'lazo con Mayús quita %s' % sel())
eng.set_selection([])
drag((4, 2), (2, 2), (2, 4), (4, 4), (4, 2.2))
check(sel() == ['casa'], 'lazo hacia la izquierda: toma lo que toca %s' % sel())
eng.set_selection([])
drag((-1, -1), (2, 1), (4, 1), (4, -1), (2, -1), (-1, 1), (-1, -0.8))
check('3,0' in sel(), 'un lazo que se cruza a sí mismo también sirve %s' % sel())
eng.set_selection([])
check(abs(SEL.area_geom([(0, 0), (4, 4), (4, 0), (0, 4)]).area() - 8) < 1e-9, 'área de un contorno en ocho')
star = [(math.cos(math.pi / 2 + i * 4 * math.pi / 5), math.sin(math.pi / 2 + i * 4 * math.pi / 5)) for i in range(5)]
check(SEL.area_geom(star).contains(QgsPointXY(0, 0)), 'el centro de una estrella queda dentro')
check(SEL.polygon_select(doc, [(0, 0), (1, 0), (2, 0)], False) == [], 'contorno sin área: nada, sin error')

# ---- círculo
st.set('SELSHAPE', 'CIRCULO')
click((-0.8, 3), (0.8, 3))
check(sel() == ['0,3'], 'círculo de dos clics %s' % sel())
eng.set_selection([])
drag((5.5, 5), (9.5, 5))
check(sel() == ['casa'], 'círculo arrastrado %s' % sel())
eng.set_selection([])
drag((2, 2), (-0.1, 2))
check('casa' in sel() and '0,3' in sel(), 'círculo hacia la izquierda: toma lo que toca %s' % sel())
eng.set_selection([])

# ---- dentro de un comando: se cambia de forma escribiendo y se suman áreas
t('SELECT', 'LAZO')
check(eng.gen is not None and st.get('SELSHAPE') == 'LAZO', 'LAZO en «Designe objetos»')
drag((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -0.9))
t('POLIGONO')
click((2, -1), (4, -1), (4, 1), (2, 1))
key(Qt.Key.Key_Return)
check(eng.gen is not None, 'Intro cierra el polígono, no el comando')
click((5, -1), (7, -1), (7, 1), (5, 1))
press((5, 1), RIGHT)
check(eng.gen is not None, 'clic derecho cierra el polígono, no el comando')
key(Qt.Key.Key_Return)
check(eng.gen is None and sel() == ['0,0', '3,0', '6,0'], 'tres áreas sumadas %s' % sel())
eng.set_selection([])

m = QMenu()
plugin.fill_shape_menu(m)
check([a.text() for a in m.actions() if a.isChecked()] == ['Polígono'] and len(m.actions()) == 4, 'menú de formas')
m.actions()[0].trigger()
check(st.get('SELSHAPE') == 'RECT', 'elegir en el menú')

# ---- lección 40, tal como está escrita
i = next(i for i, L in enumerate(LESSONS) if L['title'].startswith('40. '))
x1 = LESSONS[i]['prep']['box'][2]
y0 = LESSONS[i]['prep']['box'][1]
oy = math.floor(doc.extent().yMinimum() - y0)
n = doc.count()
plugin.tutorial_dock.go(i)
plugin.tutorial_dock._prepare()
for _ in range(3000):
    app.processEvents()
    if not eng.script and eng.gen is None:
        break
ox = plugin.tutorial_dock._reserved[id(doc)] - x1
check(doc.count() == n + 6, 'el ejercicio se dibuja')
t('FORMASELECCION', 'P')
view[:2] = [ox - 3, oy - 3]
click(*[(x + ox, y + oy) for x, y in ((-1.5, -1.5), (7.5, -1.5), (7, 1.2), (1.7, 1.7), (1.2, 7.5), (-1.5, 7.5))])
key(Qt.Key.Key_Return)
check(len(eng.selection) == 5 and all(e.kind == 'CIRCLE' for e in eng.selection), 'lección 40: cinco árboles, sin la casa')
st.set('SELSHAPE', 'RECT')
print('FALLOS: %d' % fails)
sys.stdout.flush()
os._exit(1 if fails else 0)
