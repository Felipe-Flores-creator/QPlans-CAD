"""Sombreados asociativos (HPASSOC = 1).

Ejecutar con: python-qgis.bat tests/test_hatchassoc.py  (QT_QPA_PLATFORM=offscreen)
"""
import json
import math
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from qgis.testing import start_app
app = start_app()
from qgis.testing.mocked import get_iface
from qgis.core import QgsCoordinateReferenceSystem, QgsGeometry, QgsPointXY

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
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'somb.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
errors = []
eng.message.connect(lambda m: errors.append(m) if m.startswith('Error') or 'Traceback' in m else None)


def t(*xs):
    for x in xs:
        eng.input_text(x)


def kind(k):
    return [e for e in doc.entities(visible_only=False) if e.kind == k]


def hatch_at(x, y):
    p = QgsGeometry.fromPointXY(QgsPointXY(x, y))
    return next((h for h in kind('HATCH') if h.geom.contains(p)), None)


def set_pline(ent, verts):
    d = {'v': [[x, y, 0.0] for x, y in verts], 'closed': True}
    doc.begin('PINZ')
    doc.update(ent, E.curve_geom('PLINE', d), datos=d)
    doc.end()


# ---- punto interno dentro de un rectángulo
t('RECTANG', '0,0', '10,10')
rect = kind('PLINE')[0]
t('SOMBREA', '5,5', '')
h = hatch_at(5, 5)
check(h is not None and abs(h.geom.area() - 100) < 1e-6, 'sombreado de 100 m²')
check(h.d.get('hassoc', {}).get('modo') == 'pto' and rect.uid in h.d['hassoc']['uids'], 'asociado al rectángulo')

set_pline(rect, [(0, 0), (20, 0), (20, 10), (0, 10)])
h = hatch_at(5, 5)
check(abs(h.geom.area() - 200) < 1e-6, 'estirar el rectángulo agranda el sombreado: 200 m²')
check(len(kind('HATCH')) == 1, 'no se duplicó')
t('U')
check(abs(hatch_at(5, 5).geom.area() - 100) < 1e-6, 'un deshacer devuelve contorno y sombreado')

# mover contorno y sombreado juntos
eng.set_selection([kind('PLINE')[0], hatch_at(5, 5)])
t('DESPLAZA', '0,0', '0,30')
h = hatch_at(5, 35)
check(h is not None and abs(h.geom.area() - 100) < 1e-6 and h.d.get('hassoc'), 'mover ambos: sigue asociado')
check(abs(h.d['hassoc']['pt'][1] - 35) < 1e-9, 'el punto interno se movió con él')

# copiar ambos: la copia sigue a SU rectángulo
eng.set_selection([kind('PLINE')[0], hatch_at(5, 35)])
t('COPIA', '0,0', '30,0', '')
r2 = next(e for e in kind('PLINE') if e.geom.boundingBox().xMinimum() > 25)
h2 = hatch_at(35, 35)
check(h2 is not None and h2.d.get('hassoc') and r2.uid in h2.d['hassoc']['uids'], 'la copia se engancha a su propio contorno')
check(kind('PLINE')[0].uid not in h2.d['hassoc']['uids'] or len(h2.d['hassoc']['uids']) == 1, 'y no al original')
set_pline(r2, [(30, 30), (45, 30), (45, 40), (30, 40)])
check(abs(hatch_at(35, 35).geom.area() - 150) < 1e-6 and abs(hatch_at(5, 35).geom.area() - 100) < 1e-6,
      'estirar la copia solo cambia el sombreado copiado')

# mover el sombreado solo: se disocia
eng.set_selection([hatch_at(35, 35)])
t('DESPLAZA', '0,0', '0,50')
hm = hatch_at(35, 85)
check(hm is not None and not hm.d.get('hassoc'), 'mover el sombreado solo lo disocia')

# ---- por objetos: un círculo
t('CIRCULO', '100,0', '5')
circ = kind('CIRCLE')[0]
t('SOMBREA', 'S')
eng.input_selection([circ], 'pick')
t('', '')
hc = hatch_at(100, 0)
check(hc is not None and hc.d.get('hassoc', {}).get('modo') == 'obj', 'sombreado por objetos asociado')
d = dict(circ.d)
d['r'] = 8.0
doc.begin('PROP')
doc.update(circ, E.curve_geom('CIRCLE', d), datos=d)
doc.end()
check(abs(hatch_at(100, 0).geom.area() - math.pi * 64) < 0.5, 'radio 8: el sombreado crece')
eng.set_selection([kind('CIRCLE')[0]])
t('BORRA')
hc = hatch_at(100, 0)
check(hc is not None and not hc.d.get('hassoc'), 'contorno borrado: el sombreado queda, disociado')

# ---- contorno de 4 líneas: abrirlo disocia
for a, b in (('200,0', '210,0'), ('210,0', '210,10'), ('210,10', '200,10'), ('200,10', '200,0')):
    t('LINEA', a, b, '')
t('SOMBREA', '205,5', '')
check(hatch_at(205, 5) is not None and len(hatch_at(205, 5).d['hassoc']['uids']) == 4, 'cuatro líneas de borde')
right = next(e for e in kind('LINE') if abs(E.entity_segs(e)[0][1][0] - 210) < 1e-9 and abs(E.entity_segs(e)[0][2][0] - 210) < 1e-9)
eng.set_selection([right])
t('DESPLAZA', '0,0', '5,0')
# mover la línea derecha deja el contorno abierto: se disocia y conserva su forma
h4 = hatch_at(205, 5)
check(h4 is not None and not h4.d.get('hassoc') and abs(h4.geom.area() - 100) < 1e-6, 'contorno abierto: disociado, sin cambios')

# ---- HPASSOC 0
t('HPASSOC', '0')
t('RECTANG', '300,0', '310,10')
t('SOMBREA', '305,5', '')
check(not hatch_at(305, 5).d.get('hassoc'), 'HPASSOC 0: sombreado independiente')
t('HPASSOC', '1')

check(not errors, 'sin errores: %s' % errors[:3])
plugin.unload()
print('\n%s' % ('TODO OK' if not fails else '%d FALLOS' % fails))
sys.exit(1 if fails else 0)
