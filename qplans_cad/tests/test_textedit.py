"""Tomar y editar textos con el ratón, salir de la pantalla completa con Esc y sombreados de ladrillo y piedra
(lecciones 38 y 39). Ejecutar con: python-qgis.bat tests/test_textedit.py  (QT_QPA_PLATFORM=offscreen)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_smoke.py'), encoding='utf-8').read().split('# geometría de base')[0])
from qgis.PyQt.QtCore import QEvent, QPoint, Qt
from qgis.PyQt.QtGui import QKeyEvent
from qgis.core import QgsPointXY, QgsRectangle
from qgis.gui import QgsMapMouseEvent
from qplans_cad.core import entities as E
from qplans_cad.ui import dialogs as D
from qplans_cad.ui.lessons import LESSONS

fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m, flush=True)
    if not c:
        fails += 1


tool, canvas = plugin.tool, plugin.canvas
plugin.settings.set('OSMODE_ON', False)
plugin.settings.set('POLARMODE', False)
canvas.resize(900, 600)
LEFT, NO = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


def ev(kind, x, y):
    q = tool.toCanvasCoordinates(QgsPointXY(x, y))
    return QgsMapMouseEvent(canvas, kind, QPoint(q.x(), q.y()), LEFT, LEFT, NO)


def click(x, y):
    tool.canvasPressEvent(ev(QEvent.Type.MouseButtonPress, x, y))
    tool.canvasReleaseEvent(ev(QEvent.Type.MouseButtonRelease, x, y))


def dbl(x, y):
    click(x, y)
    tool.canvasDoubleClickEvent(ev(QEvent.Type.MouseButtonDblClick, x, y))
    tool.canvasReleaseEvent(ev(QEvent.Type.MouseButtonRelease, x, y))


def esc():
    plugin.handle_canvas_key(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, NO))


def texts():
    return [e for e in doc.entities() if e.kind in E.TEXT_KINDS]


def center(e):
    b = E.text_box(e)
    return (b[0][0] + b[2][0]) / 2, (b[0][1] + b[2][1]) / 2


opened = []


def answer(new, h=None, rot=None):
    def run(self):
        opened.append(self.ed.text())
        self.ed.setText(new)
        if h is not None:
            self.h.setValue(h)
        if rot is not None:
            self.rot.setValue(rot)
        return True
    D.TextLineDialog.run = run


canvas.setExtent(QgsRectangle(-5, -10, 55, 30))

# ---- el texto se toma desde cualquier parte de sus letras
t('TEXT', '0,0', '2.123456', '0', 'Dormitorio principal', '')
e = texts()[0]
cx, cy = center(e)
check(cx > 5, 'el centro del texto está lejos de su punto de inserción (%.1f m)' % cx)
click(cx, cy)
check([x.uid for x in eng.selection] == [e.uid] and len(tool.grips) == 3, 'un clic sobre las letras lo designa, con 3 pinzamientos')
esc()
check(not eng.selection, 'Esc lo suelta')

answer('Cocina')
dbl(cx, cy)
e = texts()[0]
check(opened == ['Dormitorio principal'], 'el doble clic abre el cuadro con el texto actual %s' % opened)
check(e.a['texto'] == 'Cocina' and e.a['altura'] == 2.123456 and eng.gen is None,
      'cambia solo el contenido y vuelve a «Comando:» (%s, %s)' % (e.a['texto'], e.a['altura']))
answer('Baño', 3.0, 90.0)
dbl(*center(e))
e = texts()[0]
check((e.a['texto'], e.a['altura'], e.a['rotacion']) == ('Baño', 3.0, 90.0), 'se vuelve a editar: contenido, altura y rotación')
click(*center(e))
check(len(eng.selection) == 1, 'girado también se toma desde sus letras')
answer('Sala')
t('TEXTEDIT')
check(texts()[0].a['texto'] == 'Sala' and eng.gen is None, 'con el texto designado, EDITTEXTO lo edita directamente')
answer('  ')
dbl(*center(texts()[0]))
check(texts()[0].a['texto'] == 'Sala', 'vacío no lo borra')
old = center(texts()[0])
t('MOVE', 'T', '', '0,0', '30,0')
eng.set_selection([])
click(*old)
esc()
check(not eng.selection, 'movido: ya no se toma en el sitio anterior')
click(old[0] + 30, old[1])
check(len(eng.selection) == 1, 'movido: se toma en el sitio nuevo')
esc()
t('U')
click(*old)
check(len(eng.selection) == 1, 'deshacer: vuelve a tomarse en el sitio original')
esc()
t('ERASE', 'T', '')
click(*old)
esc()
check(not texts() and not eng.selection, 'borrado: no queda nada que tomar')

# ---- mientras se escribe un TEXTO, el clic lo termina
t('TEXT', '0,0', '2', '0')
plugin.cmdline.edit.setText('Patio')
click(30, 20)
check(eng.gen is None and [x.a['texto'] for x in texts()] == ['Patio'], 'un clic guarda lo escrito y termina el TEXTO')
esc()

# ---- guion: el contenido nuevo va en la línea siguiente
eng.run_script('TEXTEDIT 0,0 Patio de luz\n\n')
for _ in range(300):
    app.processEvents()
check(texts()[0].a['texto'] == 'Patio de luz', 'TEXTEDIT funciona en un guion sin abrir cuadros')

# ---- texto dentro de una matriz
t('ARRAYRECT', 'T', '', 'COL', '2', '25', 'F', '1', '5', 'SAL')
check(len(texts()) == 2, 'matriz de dos textos')
src = min(texts(), key=lambda x: center(x)[0])
answer('Terraza')
dbl(*center(src))
check('Terraza' in [x.a['texto'] for x in texts()], 'un texto en una matriz se edita (antes: «No es una tabla»)')
esc()

# ---- Esc y la pantalla completa
plugin.toggle_cad_fullscreen()
eng.set_selection(texts()[:1])
esc()
check(plugin.cad_fullscreen() and not eng.selection, 'Esc con algo designado: primero lo suelta')
t('L')
esc()
check(plugin.cad_fullscreen() and eng.gen is None, 'Esc con un comando en curso: primero lo cancela')
esc()
check(not plugin.cad_fullscreen() and not iface.mainWindow().isFullScreen(), 'Esc sin nada en curso: vuelve a la vista normal')
check(not plugin.esc_shortcut.isEnabled(), 'fuera de la pantalla completa, Esc queda libre para QGIS')
plugin.toggle_cad_fullscreen()
check(plugin.esc_shortcut.isEnabled(), 'en pantalla completa, Esc funciona también desde las paletas')
plugin.esc_shortcut.activated.emit()
check(not plugin.cad_fullscreen(), 'el atajo también sale')
plugin.toggle_clean_screen()
esc()
check(plugin._clean is None, 'Esc también sale de la pantalla limpia')

# ---- lecciones 38 y 39, al pie de la letra
tut = plugin.tutorial_dock


def prepare(n):
    tut.go(next(i for i, L in enumerate(LESSONS) if L['title'].startswith('%d. ' % n)))
    before = {x.uid for x in doc.entities()}
    tut._prepare()
    for _ in range(2000):
        app.processEvents()
        if not eng.script and eng.gen is None:
            break
    return [x for x in doc.entities() if x.uid not in before]


new = prepare(38)
tx = next(x for x in new if x.kind == 'TEXT')
answer('Cocina', 1.2)
dbl(*center(tx))
tx = doc.get('pto', tx.uid)
check((tx.a['texto'], tx.a['altura']) == ('Cocina', 1.2), 'lección 38: doble clic corrige el texto')
click(*center(tx))
check(len(tool.grips) == 3, 'lección 38: tres pinzamientos')
p = E.point_of(tx.geom)
click(*p)
click(p[0] + 2, p[1] + 1)
q = E.point_of(doc.get('pto', tx.uid).geom)
check(abs(q[0] - p[0] - 2) < 0.1 and abs(q[1] - p[1] - 1) < 0.1, 'lección 38: el pinzamiento lo traslada')
esc()
new = prepare(39)
boxes = sorted((x.geom.boundingBox() for x in new), key=lambda b: b.xMinimum())
for name, b in zip(('LADRILLO', 'PEDREGOSO'), boxes):
    t('SOMBREA', 'P', name)
    click(b.center().x(), b.center().y())
    t('')
check([x.a['patron'] for x in doc.entities() if x.kind == 'HATCH'] == ['LADRILLO', 'PEDREGOSO'], 'lección 39: ladrillo y piedra')
check(not [m for m in msgs if m.startswith('Error en')], 'sin errores de comandos')
if len(sys.argv) > 1:                # imagen de muestra de la lección 39
    from qgis.core import QgsMapRendererParallelJob, QgsMapSettings
    from qgis.PyQt.QtCore import QSize
    from qgis.PyQt.QtGui import QColor
    ms = QgsMapSettings()
    ms.setLayers(list(doc.layers.values()))
    ms.setDestinationCrs(doc.crs)
    r = QgsRectangle(boxes[0])
    r.combineExtentWith(boxes[1])
    r.grow(0.2)
    ms.setExtent(r)
    ms.setOutputSize(QSize(1400, 500))
    ms.setBackgroundColor(QColor('#212830'))
    job = QgsMapRendererParallelJob(ms)
    job.start()
    job.waitForFinished()
    job.renderedImage().save(sys.argv[1])
print('fallas: %d' % fails)
sys.stdout.flush()
os._exit(1 if fails else 0)
