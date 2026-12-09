# Diagnóstico: qué obliga a la ventana de QGIS a ser más ancha que la pantalla.
# Uso: en QGIS, Complementos > Consola de Python, y escriba:
#   exec(open(r'C:\Users\Felipe Flores\Documents\Repositorio Git_hub\QCAD-City\diagnostico_ancho_qgis.py', encoding='utf-8').read())
from qgis.PyQt.QtWidgets import QDockWidget, QToolBar
from qgis.utils import iface

mw = iface.mainWindow()
scr = mw.screen().availableGeometry()
print('Pantalla disponible: %d px de ancho' % scr.width())
print('Ancho mínimo que exige QGIS: %d px' % mw.minimumSizeHint().width())
print('Barra de estado: %d px' % mw.statusBar().minimumSizeHint().width())
for w in mw.statusBar().findChildren(object):
    if hasattr(w, 'isVisible') and hasattr(w, 'minimumSizeHint') and w.parent() is mw.statusBar() and w.isVisible():
        if w.minimumSizeHint().width() > 120:
            print('   - en la barra de estado: %s (%s) %d px' % (w.objectName() or '?', type(w).__name__,
                                                               w.minimumSizeHint().width()))
area_name = {1: 'izquierda', 2: 'derecha', 4: 'arriba', 8: 'abajo'}
for d in mw.findChildren(QDockWidget):
    if d.isVisible() and not d.isFloating():
        a = area_name.get(int(mw.dockWidgetArea(d).value if hasattr(mw.dockWidgetArea(d), 'value') else mw.dockWidgetArea(d)), '?')
        print('Panel %-10s %4d px mín. (ancho actual %d)  %s' % (a, d.minimumSizeHint().width(), d.width(), d.windowTitle()))
for t in mw.findChildren(QToolBar):
    if t.isVisible() and t.minimumSizeHint().width() > 300:
        print('Barra de herramientas %4d px mín.  %s' % (t.minimumSizeHint().width(), t.windowTitle()))
print('Copie este resultado y péguelo en el chat.')
