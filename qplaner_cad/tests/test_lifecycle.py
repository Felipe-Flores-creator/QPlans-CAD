"""Prueba de ciclo de vida: que cada herramienta termine bien su trabajo.

- Nada del modo CAD queda en pantalla al salir de él ni cuando el cursor sale del lienzo.
- La selección no queda "pegada" en la posición vieja tras deshacer o mover.
- Las transacciones de deshacer siempre se cierran (aunque falle algo) y no acumulan copias.
- Deshacer dentro de un comando nunca deshace el comando anterior.

Ejecutar con: python-qgis.bat tests/test_lifecycle.py  (QT_QPA_PLATFORM=offscreen)
"""
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from qgis.testing import start_app
app = start_app()
from qgis.testing.mocked import get_iface
from qgis.core import QgsCoordinateReferenceSystem
from qgis.PyQt.QtCore import QEvent
from qplaner_cad.core import entities as E

iface = get_iface()
fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m)
    if not c:
        fails += 1


import qplaner_cad
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
tool = plugin.tool
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'ciclo.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()


def type_(*xs):
    for x in xs:
        eng.input_text(x)


# ---- transacción siempre cerrada
type_('LINEA', '0,0', '10,0', '')
check(doc._tx is None and doc._tx_depth == 0, 'LINEA cierra su transacción')
n_undo = len(doc.undo_stack)
try:
    with doc.transaction('FALLA'):
        doc.add('LINE', __import__('qplaner_cad.core.entities', fromlist=['x']).geom_from_points([(0, 5), (1, 5)]))
        raise RuntimeError('falla simulada')
except RuntimeError:
    pass
check(doc._tx is None and doc._tx_depth == 0, 'una transacción con error se cierra igual')
check(len(doc.undo_stack) == n_undo + 1, 'lo hecho antes del error se puede deshacer')

# ---- cambios repetidos de la misma clave en una transacción: una sola operación, deshacer correcto
before = dict(doc.meta.get('grupos') or {})
with doc.transaction('META'):
    for i in range(20):
        g = dict(doc.meta.get('grupos') or {})
        g['g%d' % i] = {'id': 'x%d' % i}
        doc.set_meta('grupos', g)
tx = doc.undo_stack[-1]
check(len([o for o in tx['ops'] if o[0] == 'meta']) == 1, 'una sola operación meta por clave (%d)' % len(tx['ops']))
doc.undo()
check((doc.meta.get('grupos') or {}) == before, 'deshacer devuelve la clave a su valor original')
doc.redo()
check(len(doc.meta.get('grupos') or {}) == len(before) + 20, 'rehacer deja el valor final')

# ---- selección releída tras deshacer: no quedan pinzamientos pegados
type_('LINEA', '100,100', '110,100', '')
ent = [e for e in doc.entities() if abs(e.geom.boundingBox().xMinimum() - 100) < 1e-6][0]
eng.set_selection([ent])
check(len(tool.grips) > 0, 'la línea designada muestra pinzamientos')
eng.set_selection([])
type_('DESPLAZA')
eng.input_selection([ent], 'pick')
type_('', '100,100', '150,100')
eng.set_selection([doc.get(ent.key, ent.uid)])
type_('U')
check(all(abs(g['pt'][0] - 150) > 1e-6 for g in tool.grips), 'ningún pinzamiento quedó en la posición deshecha')
eng.set_selection([doc.get(ent.key, ent.uid)])
type_('REHACER')
sel = eng.selection
check(sel and abs(sel[0].geom.boundingBox().xMinimum() - 150) < 1e-6,
      'tras rehacer, la selección sigue al objeto (no queda pegada en la posición vieja)')
check(tool.grips and all(abs(g['pt'][0] - 100) > 1e-6 for g in tool.grips), 'pinzamientos en la posición nueva')
eng.set_selection([])
type_('U', 'U')      # deshace el desplazamiento y la línea
check(not eng.selection and not tool.grips, 'deshacer la creación quita la selección y los pinzamientos')

# ---- deshacer dentro de un comando no deshace el comando anterior
type_('LINEA', '0,50', '10,50', '')
n = doc.count()
type_('DESFASE', '1')
eng.input_text('D')         # opción Deshacer sin haber hecho nada en el comando
eng.cancel()
check(doc.count() == n, 'Deshacer dentro de DESFASE no borra la línea del comando anterior')

# ---- cambiar de dibujo durante un comando en marcha
doc2 = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'otro.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.set_current(doc)
type_('DIBUJOS', '2')
check(eng.doc is doc2 and eng.gen is None, 'DIBUJOS cambia de dibujo y termina')
check(doc._tx is None and doc._tx_depth == 0 and doc2._tx is None and doc2._tx_depth == 0,
      'ninguna transacción quedó abierta en los dos dibujos')
plugin.set_current(doc)

# ---- el cursor sale del lienzo: no queda la mira ni la marca
ov = tool.overlay
ov.cursor = (1, 1)
ov.snap = ((1, 1), 'END')
ov.aperture = ((1, 1), 1.0)
tool.dyn.show()
import qplaner_cad.engine.maptool as _MT
from qgis.PyQt.QtCore import QPoint
_real_cursor = _MT.QCursor


class _FakeCursor:
    at = QPoint(0, 0)

    @classmethod
    def pos(cls):
        return cls.at


_MT.QCursor = _FakeCursor
vp = plugin.canvas.viewport()
try:
    # aviso de salida con el ratón todavía sobre el mapa (globo de ayuda, etc.): la mira se mantiene
    _FakeCursor.at = vp.mapToGlobal(QPoint(vp.width() // 2, vp.height() // 2))
    tool.eventFilter(vp, QEvent(QEvent.Type.Leave))
    check(ov.cursor is not None, 'un aviso de salida falso no borra la mira')
    # el ratón salió de verdad
    _FakeCursor.at = vp.mapToGlobal(QPoint(vp.width() + 50, vp.height() + 50))
    tool.eventFilter(vp, QEvent(QEvent.Type.Leave))
finally:
    _MT.QCursor = _real_cursor
check(ov.cursor is None and ov.snap is None and ov.aperture is None and tool.dyn.isHidden(),
      'al salir del lienzo se borran mira, marca de referencia y entrada dinámica')

# ---- salir del modo CAD: nada queda dibujado
type_('LINEA', '0,0', '5,5', '')
eng.set_selection(list(doc.entities())[:1])
check(ov.grips, 'hay pinzamientos antes de cerrar')
plugin.close_cad()
check(not tool.grid.isVisible() and not ov.isVisible(), 'cerrar QPlaner-CAD oculta rejilla, icono SCP y mira')
check(not ov.grips and tool.rb_sel.numberOfVertices() == 0, 'cerrar QPlaner-CAD quita pinzamientos y contornos')
eng.set_selection(list(doc.entities())[:1])
check(not ov.grips, 'con otra herramienta de QGIS la selección no dibuja pinzamientos')
plugin.activate()
check(ov.isVisible() and ov.grips, 'al volver al modo CAD reaparecen la mira y la selección')

# ---- menús contextuales liberados
from qgis.PyQt.QtWidgets import QMenu
before = len(plugin.canvas.findChildren(QMenu))
import qplaner_cad.engine.maptool as MT
orig = QMenu.exec
QMenu.exec = lambda self, *a: None
try:
    class _Ev:
        def globalPosition(self):
            from qgis.PyQt.QtCore import QPointF
            return QPointF(0, 0)
    for _ in range(5):
        tool._context_menu(_Ev())
finally:
    QMenu.exec = orig
app.processEvents()
from qgis.PyQt.QtCore import QCoreApplication, QEvent as _E
QCoreApplication.sendPostedEvents(None, _E.Type.DeferredDelete)
check(len(plugin.canvas.findChildren(QMenu)) == before, 'los menús contextuales se liberan')

# ---- con objetos aislados, lo nuevo que se dibuja se ve
type_('LINEA', '0,0', '1,0', '')
first = [e for e in doc.entities()][:1]
eng.set_selection(first)
type_('AISLAROBJETOS')
type_('LINEA', '0,5', '1,5', '')
visibles = list(doc.entities())
check(any(abs(e.geom.boundingBox().yMinimum() - 5) < 1e-9 for e in visibles),
      'con AISLAROBJETOS, la línea nueva queda visible')
type_('DESAISLAROBJETOS')

# ---- GRUPOEDIT cancelado no deja PICKSTYLE en 0
doc.set_var('PICKSTYLE', 1)
type_('LINEA', '0,9', '1,9', '')
eng.set_selection([e for e in doc.entities()][-1:])
type_('GRUPO', 'G1')
g_ent = [e for e in doc.entities() if e.a.get('grupo')]
if g_ent:
    type_('GROUPEDIT')
    eng.input_entity_at(tuple(E.point_of(g_ent[0].geom)) if g_ent[0].key == 'pto' else
                        E.geom_lines(g_ent[0].geom)[0][0])
    type_('E')
    eng.cancel()
check(int(doc.var('PICKSTYLE', 1)) == 1, 'cancelar GRUPOEDIT restaura PICKSTYLE (%s)' % doc.var('PICKSTYLE'))

# ---- los diálogos cerrados se destruyen
from qplaner_cad.ui.dialogs import Base, UnitsDialog
from qgis.PyQt.QtWidgets import QDialog
orig_exec = QDialog.exec
QDialog.exec = lambda self, *a: 0
try:
    n0 = len(iface.mainWindow().findChildren(QDialog))
    for _ in range(5):
        UnitsDialog(iface.mainWindow(), dict(doc.meta.get('vars') or {})).run()
        QCoreApplication.sendPostedEvents(None, _E.Type.DeferredDelete)
finally:
    QDialog.exec = orig_exec
n1 = len(iface.mainWindow().findChildren(QDialog))
check(n1 - n0 <= 1, 'abrir 5 diálogos deja como máximo 1 vivo (%d)' % (n1 - n0))

plugin.unload()
print('FALLOS: %d' % fails)
sys.exit(1 if fails else 0)
