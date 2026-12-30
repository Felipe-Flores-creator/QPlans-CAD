"""Designar solo el número de una cota y cambiarle tamaño, lugar, giro y color sin tocar líneas ni flechas
(lección 41). Ejecutar con: python-qgis.bat tests/test_dimnumber.py  (QT_QPA_PLATFORM=offscreen)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_smoke.py'), encoding='utf-8').read().split('# geometría de base')[0])
from qgis.PyQt.QtCore import QEvent, QPoint, Qt
from qgis.PyQt.QtGui import QKeyEvent
from qgis.core import QgsPointXY, QgsRectangle
from qgis.gui import QgsMapMouseEvent
from qplans_cad.core import entities as E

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
# sin pantalla el lienzo sigue midiendo 98 x 28 píxeles: se simula uno de 900 x 600, a 0.1 m por píxel
UPP = 0.1
canvas.mapUnitsPerPixel = lambda: UPP
tool.toCanvasCoordinates = lambda p: QPoint(round((p.x() + 15) / UPP), round((40 - p.y()) / UPP))
tool.toMapCoordinates = lambda q: QgsPointXY(q.x() * UPP - 15, 40 - q.y() * UPP)
LEFT, NO, SHIFT = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier


def ev(kind, x, y, mod=NO):
    q = tool.toCanvasCoordinates(QgsPointXY(x, y))
    return QgsMapMouseEvent(canvas, kind, QPoint(q.x(), q.y()), LEFT, LEFT, mod)


def click(x, y, mod=NO):
    tool.canvasMoveEvent(ev(QEvent.Type.MouseMove, x, y, mod))
    tool.canvasPressEvent(ev(QEvent.Type.MouseButtonPress, x, y, mod))
    tool.canvasReleaseEvent(ev(QEvent.Type.MouseButtonRelease, x, y, mod))


def esc():
    plugin.handle_canvas_key(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, NO))


def kind(k):
    return [e for e in doc.entities() if e.kind == k]


def num():
    return kind('DIMTEXT')[0]


def center():
    b = E.text_box(num())
    return (b[0][0] + b[2][0]) / 2, (b[0][1] + b[2][1]) / 2


def rest():
    """Líneas y flechas de la cota: no deben cambiar."""
    return sorted(e.geom.asWkt(6) for e in kind('DIM') + kind('DIMARROW'))


def sel():
    return sorted(e.kind for e in eng.selection)


def grip(k):
    return next(g['pt'] for g in tool.grips if g['kind'] == k)


def near(a, b, tol=0.1):
    return abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < tol


ALL = ['DIM', 'DIMARROW', 'DIMARROW', 'DIMTEXT']
canvas.setExtent(QgsRectangle(-10, -20, 70, 45))
t('RECTANG', '0,0', '60,40')
t('DIMLINEAR', '0,0', '60,0', '30,-8')
print('unidades por píxel: %.3f' % canvas.mapUnitsPerPixel())
lines0, h0 = rest(), num().a['altura']

# ---- designar por partes
click(*center())
check(sel() == ['DIMTEXT'], 'clic en el número designa solo el número %s' % sel())
check(sorted(g['kind'] for g in tool.grips) == ['t', 'th', 'tr'], 'con pinzamientos para mover, agrandar y girar')
click(10, -8)
check(sel() == ALL, 'clic en la línea designa la cota entera %s' % sel())
check(not {'th', 'tr'} & {g['kind'] for g in tool.grips}, 'la cota entera conserva sus pinzamientos de siempre')
click(*center())
check(sel() == ['DIMTEXT'], 'con la cota entera designada, clic en el número lo deja solo')
click(*center(), mod=SHIFT)
check(not eng.selection, 'Mayús + clic lo quita')
tool.canvasMoveEvent(ev(QEvent.Type.MouseMove, *center()))
box = tool.rb_hover.asGeometry().boundingBox()
check(0 < box.width() < 20, 'bajo el cursor se resalta solo el número (%.1f)' % box.width())

# ---- tamaño con el pinzamiento
click(*center())
p0, g = E.point_of(num().geom), grip('th')
click(*g)
check(tool.hot is not None and tool.hot['kind'] == 'th', 'el cuadrito de la esquina queda activo')
click(p0[0] + (g[0] - p0[0]) * 2, p0[1] + (g[1] - p0[1]) * 2)
h1 = num().a['altura']
check(abs(h1 / h0 - 2) < 0.1, 'número al doble (%.3f -> %.3f)' % (h0, h1))
check(rest() == lines0 and num().a['texto'] == '60.00', 'líneas, flechas y medida iguales')
check(sel() == ['DIMTEXT'], 'el número sigue designado para seguir ajustando')
t('U')
check(num().a['altura'] == h0 and rest() == lines0, 'un solo deshacer lo devuelve')
esc()

# ---- tamaño exacto en Propiedades
panel = plugin.properties_dock if hasattr(plugin, 'properties_dock') else None
if panel is None:
    from qplans_cad.ui.docks import PropertiesPanel
    panel = next(v for v in vars(plugin).values() if isinstance(v, PropertiesPanel))


def prop(label, value=None):
    panel.refresh()
    r = next(r for r in range(panel.t.rowCount()) if panel.t.item(r, 0).text() == label)
    if value is not None:
        panel.t.item(r, 1).setText(value)
    return r


click(*center())
prop('Altura texto', '1.2')
check(num().a['altura'] == 1.2 and rest() == lines0 and sel() == ['DIMTEXT'], 'Propiedades: altura 1.2 solo en el número')
esc()
click(10, -8)
panel.refresh()
check(panel.t.item(prop('Altura texto'), 1).text() == '1.2', 'con la cota entera se ve la altura de su número')
prop('Altura texto', '1.5')
check(num().a['altura'] == 1.5 and sel() == ALL, 'y se cambia; la cota sigue designada')
esc()

# ---- se conserva al regenerar la cota
r = kind('PLINE')[0]
from qplans_cad.commands.grips import grips_for
eng.set_selection([r])
i = next(i for i, g in enumerate(tool.grips) if near(g['pt'], (60, 0)))
tool.hot = tool.grips[i]
tool.grip_mode = 0
tool._apply_grip((50.0, 0.0))
check(num().a['texto'] == '50.00' and num().a['altura'] == 1.5, 'al estirar el objeto mide 50 y conserva la altura 1.5')
t('U')
esc()

# ---- comandos con solo el número
lines0 = rest()
click(*center())
t('SCALE', '30,-8', '2')
check(abs(num().a['altura'] - 3.0) < 1e-9 and rest() == lines0, 'ESCALA agranda solo el número')
t('U')
esc()
click(*center())
before = E.point_of(num().geom)
t('MOVE', '0,0', '10,3')
check(near(E.point_of(num().geom), (before[0] + 10, before[1] + 3), 1e-6) and rest() == lines0, 'DESPLAZA mueve solo el número')
check(bool(kind('DIM')[0].d.get('assoc')), 'y la cota sigue asociada')
t('U')
esc()
click(*center())
t('ROTATE', '30,-8', '30')
check(abs(num().a['rotacion'] - 30) < 1e-6 and rest() == lines0, 'GIRA gira solo el número')
t('U')
esc()
click(*center())
doc.begin('COLOR')
doc.update(num(), None, color='#ff0000')
doc.end()
eng._revalidate_selection()
prop('Altura texto', '2')
check(num().a['color'] == '#ff0000' and all(e.a['color'] != '#ff0000' for e in kind('DIM')), 'el número conserva su color propio')
esc()
click(*center())
t('COPY', '0,0', '0,-6', '')
check(len(kind('DIM')) == 2 and len(kind('DIMTEXT')) == 2, 'COPIA con solo el número copia la cota entera')
t('U')
esc()
click(*center())
t('ERASE')
check(not kind('DIM') and not kind('DIMTEXT') and not kind('DIMARROW'), 'BORRA no deja piezas sueltas')
t('U')
check(len(kind('DIM')) == 1 and len(kind('DIMTEXT')) == 1, 'y deshacer la devuelve completa')

# ---- tamaño de las flechas
def arrows():
    return [max(G.dist(p, q) for l in E.geom_lines(e.geom) for p in l for q in l) for e in kind('DIMARROW')]


def head():
    return next(e for e in kind('DIM') if e.d.get('tipo'))


def drag_arrow(size):
    """Clic en el cuadrito de la primera flecha y otro a esa distancia de la punta."""
    g = next(g for g in tool.grips if g['kind'] == 'ta')
    tip, ang = D.arrow_tips(head().d)[g['idx']]
    click(*g['pt'])
    ok = tool.hot is not None and tool.hot['kind'] == 'ta'
    click(*G.polar(tip, ang + math.pi, size))
    return ok


import math
from qplans_cad.commands import dims as D
from qplans_cad.core import geom as G
esc()
plugin.settings.set('OSMODE_ON', True)          # el snap no debe estorbar al arrastrar
click(10, -8)
n0 = (num().geom.asWkt(6), num().a['altura'], num().a['texto'])
a0 = arrows()
check(sum(g['kind'] == 'ta' for g in tool.grips) == 2, 'cada flecha tiene su cuadrito')
check(drag_arrow(5.0), 'el cuadrito de la flecha queda activo')
check(all(abs(x - 5.0) < 0.2 for x in arrows()) and len(arrows()) == 2, 'las dos flechas crecen: %s -> %s' % (a0, arrows()))
check((num().geom.asWkt(6), num().a['altura'], num().a['texto']) == n0, 'el número y la medida no cambian')
check(sel() == ALL, 'la cota sigue designada %s' % sel())
drag_arrow(1.0)
check(all(abs(x - 1.0) < 0.2 for x in arrows()), 'y se achican %s' % arrows())
t('U')
check(all(abs(x - 5.0) < 0.2 for x in arrows()), 'un solo deshacer')
esc()
click(10, -8)
click(*next(g['pt'] for g in tool.grips if g['kind'] == 'ta'))
plugin._grip_text('3')
check(abs(head().d['st']['asz'] - 3) < 1e-6, 'tamaño escrito: 3')
panel.refresh()
check(panel.t.item(prop('Tamaño flechas'), 1).text() == '3', 'Propiedades muestra el tamaño')
prop('Tamaño flechas', '2,2')
check(abs(head().d['st']['asz'] - 2.2) < 1e-6 and sel() == ALL, 'y lo cambia')
prop('Tamaño flechas', '-1')
check(abs(head().d['st']['asz'] - 2.2) < 1e-6, 'un valor no válido no hace nada')
esc()
eng.set_selection([kind('PLINE')[0]])
i = next(i for i, g in enumerate(tool.grips) if near(g['pt'], (60, 0)))
tool.hot = tool.grips[i]
tool.grip_mode = 0
tool._apply_grip((50.0, 0.0))
check(num().a['texto'] == '50.00' and abs(head().d['st']['asz'] - 2.2) < 1e-6, 'se conserva al estirar el objeto')
t('U')
plugin.settings.set('OSMODE_ON', False)
for name, cmds in (('radio', [('CIRCLE', '20,20', '15'), ('DIMRADIUS', '35,20', '30,30')]),
                   ('diámetro', [('CIRCLE', '20,20', '15'), ('DIMDIAMETER', '35,20', '30,30')]),
                   ('ángulo', [('L', '0,0', '30,0', ''), ('L', '0,0', '0,30', ''), ('DIMANGULAR', '15,0', '0,15', '12,12')])):
    esc()
    t('ERASE', 'T', '')
    for c in cmds:
        t(*c)
    h = head()
    tips = D.arrow_tips(h.d)
    pts = [p for e in kind('DIMARROW') for l in E.geom_lines(e.geom) for p in l]
    check(len(tips) == len(kind('DIMARROW')) and all(any(G.dist(q, p) < 1e-6 for q in pts) for p, _a in tips), 'cota de %s: puntas bien ubicadas' % name)
    eng.input_selection([h], 'pick')
    check(drag_arrow(4.0) and all(abs(x - 4.0) < 0.2 for x in arrows()), 'cota de %s: flechas a 4 %s' % (name, arrows()))
esc()
t('ERASE', 'T', '')
doc.set_var('DIMTSZ', 1.0)
t('DIMLINEAR', '0,0', '60,0', '30,-8')
eng.input_selection([head()], 'pick')
drag_arrow(2.5)
check(abs(head().d['st']['tsz'] - 2.5) < 0.1, 'con trazos oblicuos cambia el trazo')
doc.set_var('DIMTSZ', 0.0)

# ---- otras cotas
esc()
t('ERASE', 'T', '')
t('CIRCLE', '20,20', '15')
t('DIMRADIUS', '35,20', '30,30')
rad0 = rest()
click(*center())
prop('Altura texto', '1')
check(num().a['altura'] == 1.0 and rest() == rad0 and num().a['texto'].startswith('R'), 'cota de radio: igual')
esc()
t('ERASE', 'T', '')
t('TOLERANCE', '', '0.05', 'A', '10,10')
click(*center())
check(len(eng.selection) > 1, 'un cuadro de tolerancia se sigue designando entero')
print('fallas: %d' % fails)
sys.stdout.flush()
os._exit(1 if fails else 0)
