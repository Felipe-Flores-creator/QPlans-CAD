"""Prueba de humo: arranca cada comando registrado con entradas típicas y busca errores.
Ejecutar con: python-qgis.bat tests/test_smoke.py  (QT_QPA_PLATFORM=offscreen)
"""
import os, sys, tempfile, traceback
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from qgis.testing import start_app
app = start_app()
from qgis.testing.mocked import get_iface
from qgis.core import QgsCoordinateReferenceSystem
from qgis.PyQt import QtWidgets


def _hook(t, v, tb):
    traceback.print_exception(t, v, tb, file=sys.stdout)
sys.excepthook = _hook

# nada de ventanas modales en la prueba
QtWidgets.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ('', ''))
QtWidgets.QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ''))
QtWidgets.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ('', ''))
QtWidgets.QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: '')
QtWidgets.QMessageBox.question = staticmethod(lambda *a, **k: QtWidgets.QMessageBox.StandardButton.No)
QtWidgets.QMessageBox.information = staticmethod(lambda *a, **k: QtWidgets.QMessageBox.StandardButton.Ok)
QtWidgets.QMessageBox.warning = staticmethod(lambda *a, **k: QtWidgets.QMessageBox.StandardButton.Ok)
QtWidgets.QInputDialog.getText = staticmethod(lambda *a, **k: ('', False))
QtWidgets.QInputDialog.getItem = staticmethod(lambda *a, **k: ('', False))
QtWidgets.QInputDialog.getInt = staticmethod(lambda *a, **k: (0, False))
QtWidgets.QInputDialog.getDouble = staticmethod(lambda *a, **k: (0.0, False))
QtWidgets.QColorDialog.getColor = staticmethod(lambda *a, **k: __import__('qgis.PyQt.QtGui', fromlist=['x']).QColor())
QtWidgets.QDialog.exec = lambda self: 0
QtWidgets.QMenu.exec = lambda self, *a: None
import webbrowser
webbrowser.open = lambda *a, **k: True
from qgis.PyQt.QtGui import QDesktopServices
QDesktopServices.openUrl = staticmethod(lambda *a: True)

import qplaner_cad
iface = get_iface()
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
msgs = []
eng.message.connect(msgs.append)
tmp = tempfile.mkdtemp()
doc = plugin.new_document(os.path.join(tmp, 'smoke.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()


def t(*xs):
    for x in xs:
        plugin.cmdline._submit(x)


# geometría de base para que los comandos tengan con qué trabajar
t('L', '0,0', '100,0', '100,60', '0,60', 'CE')
t('C', '50,30', '10')
t('A', '120,0', '140,20', '160,0')
t('PL', '200,0', '250,0', 'A', '250,50', 'L', '200,50', '')
t('TEXT', '0,80', '5', '0', 'Hola mundo')
t('POINT', '300,300')
print('entidades base:', doc.count(), flush=True)
base_count = doc.count()

# respuestas genéricas para cada tipo de petición
from qplaner_cad.engine.requests import Kw
bad = {}
SKIP = {'QUIT', 'CLOSE', 'CLOSEALL', 'NEW', 'OPEN', 'GRIPEDIT', 'DELAY', 'SCRIPT', 'RSCRIPT', 'APPLOAD', 'VLISP', 'RECOVER',
        'ACTPLAY', 'REINIT', 'TOGGLE_CLEAN'}
names = sorted(eng.commands)
for i, name in enumerate(names):
    if name in SKIP:
        continue
    start = len(msgs)
    try:
        eng.set_selection([])
        eng.run_command(name)
        steps = 0
        while eng.gen is not None and steps < 12:
            req = eng.req
            steps += 1
            if req is None:
                break
            k = req.kind
            if k == 'select':
                ents = [e for e in doc.entities()][:3]
                eng.input_selection(ents, 'pick')
                if eng.req is req:
                    eng.input_text('')
            elif k == 'entity':
                cands = list(doc.entities())
                if cands:
                    eng.input_entity_at(__import__('qplaner_cad.core.entities', fromlist=['x']).point_of(cands[0].geom)
                                        if cands[0].key == 'pto' else (50.0, 0.0))
                else:
                    eng.input_text('')
                if eng.req is req:
                    eng.input_text('')
            elif k in ('point', 'corner'):
                eng.input_point((10.0 + steps * 7, 5.0 + steps * 3))
            elif k in ('dist', 'number'):
                eng.input_text('5' if req.default is None else '')
            elif k == 'angle':
                eng.input_text('30')
            elif k == 'string':
                eng.input_text('ABC' if req.default is None else '')
            elif k == 'keyword':
                eng.input_text('')
                if eng.req is req and req.options:
                    eng.input_text(req.options[0])
            else:
                eng.input_text('')
        if eng.gen is not None:
            eng.cancel()
    except Exception:
        bad[name] = traceback.format_exc().strip().splitlines()[-1]
        try:
            eng.cancel()
        except Exception:
            pass
    errs = [m for m in msgs[start:] if m.startswith('Error en')]
    if errs:
        bad[name] = errs[0]
    if eng.doc is None:
        plugin.set_current(doc) if doc in plugin.documents else None
        if eng.doc is None:
            print('el dibujo se cerró en', name)
            break
print('comandos probados:', len(names) - len(SKIP))
print('con error:', len(bad))
for k, v in sorted(bad.items()):
    print('  %-18s %s' % (k, v[:200]))
plugin.unload()
