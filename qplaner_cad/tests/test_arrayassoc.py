"""Matrices asociativas.

Ejecutar con: python-qgis.bat tests/test_arrayassoc.py  (QT_QPA_PLATFORM=offscreen)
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

iface = get_iface()
fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m)
    if not c:
        fails += 1


import qplaner_cad
from qplaner_cad.core import entities as E
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'mat.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
errors = []
eng.message.connect(lambda m: errors.append(m) if m.startswith('Error') or 'Traceback' in m else None)


def t(*xs):
    for x in xs:
        eng.input_text(x)


def circles(region=None):
    out = []
    for e in doc.entities(visible_only=False):
        if e.kind == 'CIRCLE':
            c = tuple(e.d['c'])
            if region is None or (region[0] <= c[0] <= region[2] and region[1] <= c[1] <= region[3]):
                out.append(e)
    return out


def centers(region=None):
    return sorted((round(e.d['c'][0], 6), round(e.d['c'][1], 6)) for e in circles(region))


def circle_at(x, y):
    return next((e for e in circles() if abs(e.d['c'][0] - x) < 1e-6 and abs(e.d['c'][1] - y) < 1e-6), None)


def set_radius(e, r):
    d = dict(e.d)
    d['r'] = r
    doc.begin('PROP')
    doc.update(e, E.curve_geom('CIRCLE', d), datos=d)
    doc.end()


def mats():
    return doc.meta.get('matrices') or {}


A = (-5, -5, 30, 30)

# ---- rectangular
t('CIRCULO', '0,0', '1')
eng.set_selection([circle_at(0, 0)])
t('MATRIZRECT', 'COL', '3', '5', 'F', '2', '5', 'SAL')
check(len(circles(A)) == 6, 'matriz de 3 × 2')
inst = circle_at(0, 0).a['inst']
check(inst in mats(), 'la matriz guarda su definición')

set_radius(circle_at(0, 0), 2.0)
check(all(abs(e.d['r'] - 2.0) < 1e-9 for e in circles(A)) and len(circles(A)) == 6, 'editar el origen cambia todas las copias')
t('U')
check(all(abs(e.d['r'] - 1.0) < 1e-9 for e in circles(A)), 'un deshacer devuelve todo')

doc.begin('COLOR')
doc.update(circle_at(0, 0), None, color='1')
doc.end()
check(all(e.a['color'] == '1' for e in circles(A)), 'el color del origen pasa a las copias')

# girar la matriz entera y luego editarla: no vuelve a su lugar
eng.set_selection(doc.by_attr('inst', inst))
t('GIRA', '0,0', '90')
check(centers(A) == [] or circle_at(-5, 0) is not None, 'girada 90°')
eng.cancel()
t('EDITARMATRIZ')
eng.input_entity_at((-1.0, 0.0))
t('4', '2', '5', '5')
check(circle_at(0, 15) is not None and circle_at(15, 0) is None and len(doc.by_attr('inst', inst)) == 8,
      'EDITARMATRIZ después de girar respeta el giro (4 columnas hacia +Y)')

# mover entera y editar el origen
eng.set_selection(doc.by_attr('inst', inst))
t('DESPLAZA', '0,0', '100,0')
set_radius(circle_at(100, 0), 3.0)
check(circle_at(100, 15) is not None and abs(circle_at(100, 15).d['r'] - 3.0) < 1e-9 and circle_at(0, 15) is None,
      'mover la matriz y editar su origen: las copias quedan en el lugar nuevo')

# copiar la matriz entera: otra matriz independiente
eng.set_selection(doc.by_attr('inst', inst))
t('COPIA', '0,0', '0,100', '')
inst2 = circle_at(100, 100).a['inst']
check(inst2 != inst and inst2 in mats(), 'la copia es otra matriz con su definición')
set_radius(circle_at(100, 100), 0.5)
check(abs(circle_at(100, 115).d['r'] - 0.5) < 1e-9 and abs(circle_at(100, 15).d['r'] - 3.0) < 1e-9,
      'editar el origen de la copia no toca la original')

# ---- polar
t('CIRCULO', '250,0', '1')
eng.set_selection([circle_at(250, 0)])
t('MATRIZPOLAR', '240,0', '4', '360', 'S')
P = (225, -15, 255, 15)
check(len(circles(P)) == 4 and circle_at(240, 10) is not None, 'polar de 4 alrededor de (240,0)')
pinst = circle_at(250, 0).a['inst']
eng.set_selection(doc.by_attr('inst', pinst))
t('DESPLAZA', '0,0', '0,100')
t('EDITARMATRIZ')
eng.input_entity_at((251.0, 100.0))
t('8', '360')
check(len(doc.by_attr('inst', pinst)) == 8 and circle_at(240, 110) is not None and circle_at(240, 10) is None,
      'polar movida y editada: gira alrededor del centro nuevo')

# ---- trayectoria
t('PLINE', '0,-50', '100,-50', '')
path = next(e for e in doc.entities(visible_only=False) if e.kind in ('PLINE', 'LINE') and abs(E.entity_segs(e)[0][1][1] + 50) < 1e-9)
t('CIRCULO', '0,-60', '1')
eng.set_selection([circle_at(0, -60)])
t('MATRIZTRAYECTORIA')
eng.input_entity_at((50.0, -50.0))
t('D', '5', 'N')
T = (-5, -55, 300, -45)
check(centers(T) == [(0, -50), (25, -50), (50, -50), (75, -50), (100, -50)], 'trayectoria Dividir 5 sobre 100 m')
d = dict(path.d)
d['v'] = [[0, -50, 0], [200, -50, 0]]
doc.begin('PINZ')
doc.update(path, E.curve_geom('PLINE', d), datos=d)
doc.end()
check(centers(T) == [(0, -50), (50, -50), (100, -50), (150, -50), (200, -50)], 'alargar la curva reparte los 5 de nuevo')
eng.set_selection([doc.get(path.key, path.uid)])
t('DESPLAZA', '0,0', '10,0')
check(centers((5, -55, 300, -45)) == [(10, -50), (60, -50), (110, -50), (160, -50), (210, -50)],
      'mover la curva arrastra la matriz')
t('EDITARMATRIZ')
eng.input_entity_at((110.0, -49.0))
t('M', '40', 'N')
check(len(circles((5, -55, 300, -45))) == 6, 'EDITARMATRIZ en trayectoria: Medir cada 40 m = 6 elementos')

# ---- ARRAYASSOCIATIVITY 0
doc.set_var('ARRAYASSOCIATIVITY', 0)
t('CIRCULO', '500,0', '1')
eng.set_selection([circle_at(500, 0)])
t('MATRIZRECT', 'COL', '2', '5', 'F', '1', '5', 'SAL')
check(circle_at(505, 0) is not None and not circle_at(505, 0).a.get('inst'), 'ARRAYASSOCIATIVITY 0: copias independientes')
doc.set_var('ARRAYASSOCIATIVITY', 1)

check(not errors, 'sin errores: %s' % errors[:3])
plugin.unload()
print('\n%s' % ('TODO OK' if not fails else '%d FALLOS' % fails))
sys.exit(1 if fails else 0)
