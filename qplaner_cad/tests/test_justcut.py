"""RECORTE JUSTO y registro de inserciones de bloque al transformar.

Ejecutar con: python-qgis.bat tests/test_justcut.py  (QT_QPA_PLATFORM=offscreen)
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
from qgis.core import QgsCoordinateReferenceSystem

iface = get_iface()
fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m)
    if not c:
        fails += 1


import qplaner_cad
from qplaner_cad.core import geom as G
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'corte.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
errors = []
eng.message.connect(lambda m: errors.append(m) if m.startswith('Error') else None)


def t(*xs):
    for x in xs:
        eng.input_text(x)


def clear():
    eng.cancel()
    ents = list(doc.entities(visible_only=False))
    if ents:
        doc.delete(ents)
    doc.set_meta('urbanos', {}, undo=False)
    doc.set_meta('inserciones', {}, undo=False)
    doc.undo_stack = []


def houses():
    return sorted([r for r in (doc.meta.get('urbanos') or {}).values() if r['tipo'] == 'HOUSE'],
                  key=lambda r: (round(r['v'][0][0], 6), round(r['v'][0][1], 6)))


def width(r):
    return G.dist(tuple(r['v'][0][:2]), tuple(r['v'][1][:2]))


check('JUSTCUT' in eng.commands and eng.resolve('RECORTEJUSTO') == 'JUSTCUT', 'RECORTEJUSTO existe')

# ---- casa cortada por la mitad, perpendicular a la fachada: dos casas de 5 x 10
clear()
t('CASA', 'R', '0,0', '10,0', '')                    # fachada 10 m, fondo 10 m por defecto
check(len(houses()) == 1, 'una casa dibujada')
t('RECORTEJUSTO', '5,-2', '5,12', '')
hs = houses()
check(len(hs) == 2, 'quedan dos casas (%d)' % len(hs))
if len(hs) == 2:
    check(all(abs(width(r) - 5) < 1e-6 and abs(abs(r['P']['fondo']) - 10) < 1e-6 for r in hs),
          'cada casa mide 5 x 10 (%s)' % [(round(width(r), 3), r['P']['fondo']) for r in hs])
check(not errors, 'sin errores: %s' % errors)
t('U')
check(len(houses()) == 1, 'deshacer devuelve la casa entera')

# ---- corte paralelo a la fachada: dos casas de 10 x 4 y 10 x 6
clear()
t('CASA', 'R', '0,0', '10,0', '')
fondo = houses()[0]['P']['fondo']
y = 4.0 if fondo > 0 else -4.0
t('RECORTEJUSTO', '-1,%s' % y, '11,%s' % y, '')
hs = houses()
fs = sorted(round(abs(r['P']['fondo']), 6) for r in hs)
check(len(hs) == 2 and fs == [4.0, 6.0] and all(abs(width(r) - 10) < 1e-6 for r in hs),
      'corte paralelo a la fachada: fondos %s' % fs)

# ---- corte oblicuo: quedan dos casas de planta libre con el área total
clear()
t('CASA', 'R', '0,0', '10,0', '')
t('RECORTEJUSTO', '-1,-1', '11,%s' % (11 if fondo > 0 else -11), '')
urb = list((doc.meta.get('urbanos') or {}).values())
plans = [r for r in urb if r['tipo'] == 'HOUSE' and r.get('forma') == 'planta']
area = sum(abs(G.polygon_area([tuple(v[:2]) for v in r['v']])) for r in plans)
check(len(urb) == 2 and len(plans) == 2 and abs(area - 100) < 1e-6,
      'corte oblicuo: dos casas de planta libre que suman 100 m² (%d, %.3f)' % (len(plans), area))

# ---- rectángulo (polilínea cerrada) y círculo
clear()
t('RECTANG', '0,0', '10,4')
t('CIRCULO', '20,2', '2')
t('RECORTEJUSTO', '3,-1', '3,5', '')
t('RECORTEJUSTO', '20,-1', '20,5', '')
rects = [e for e in doc.entities() if e.kind == 'PLINE' and e.d.get('closed')]
areas = sorted(round(abs(G.polygon_area(G.segs_points(__import__('qplaner_cad.core.entities', fromlist=['x']).entity_segs(e)))), 3)
               for e in rects)
check(len(rects) == 4, 'rectángulo y círculo quedan en cuatro figuras cerradas (%d)' % len(rects))
check(12.0 in areas and 28.0 in areas, 'el rectángulo queda en 3x4 y 7x4 (%s)' % areas)

# ---- línea abierta
clear()
t('LINEA', '0,0', '10,0', '')
t('RECORTEJUSTO', '4,-1', '4,1', '')
lens = sorted(round(e.geom.length(), 6) for e in doc.entities())
check(lens == [4.0, 6.0], 'la línea queda en dos trozos (%s)' % lens)

# ---- muro: dos muros con el mismo espesor
clear()
t('MURO', '0,0', '10,0', '')
esp = [r['P']['esp'] for r in (doc.meta.get('urbanos') or {}).values()]
t('RECORTEJUSTO', '3,-1', '3,1', '')
recs = list((doc.meta.get('urbanos') or {}).values())
check(len(recs) == 2 and all(r['P']['esp'] == esp[0] for r in recs), 'el muro queda en dos muros con el mismo espesor')

# ---- sombreado
clear()
t('RECTANG', '0,0', '10,10')
rect = [e for e in doc.entities() if e.kind == 'PLINE'][0]
from qgis.core import QgsGeometry, QgsPointXY
doc.add('HATCH', QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]]]),
        _key='pol', patron='SOLID')
t('RECORTEJUSTO', '5,-1', '5,11', '')
fills = [e for e in doc.entities() if e.kind == 'HATCH']
check(len(fills) == 2 and all(abs(e.geom.area() - 50) < 1e-6 for e in fills), 'el sombreado queda en dos de 50 m²')

# ---- bloques: el registro de inserción sigue al bloque al moverlo y al copiarlo
clear()
t('ARBOL', '0,0', '')
ins = doc.meta.get('inserciones') or {}
check(len(ins) == 1, 'árbol insertado')
inst = next(iter(ins))
tree = [e for e in doc.entities() if e.a.get('inst') == inst]
eng.set_selection(tree)
t('DESPLAZA', '0,0', '10,5')
p = (doc.meta.get('inserciones') or {})[inst]['p']
check(abs(p[0] - 10) < 1e-9 and abs(p[1] - 5) < 1e-9, 'DESPLAZA actualiza el punto de inserción (%s)' % (p,))
eng.set_selection([e for e in doc.entities() if e.a.get('inst') == inst])
t('COPIA', '10,5', '20,5', '')
ins = doc.meta.get('inserciones') or {}
check(len(ins) == 2 and any(abs(v['p'][0] - 20) < 1e-9 for v in ins.values()), 'la copia tiene su propio registro')
eng.set_selection([e for e in doc.entities() if e.a.get('inst') == inst])
t('GIRA', '10,5', '90')
rot = (doc.meta.get('inserciones') or {})[inst].get('rot', 0)
check(abs(rot - math.pi / 2) < 1e-9, 'GIRA actualiza el giro de la inserción (%.4f)' % rot)
check(not errors, 'sin errores: %s' % errors)

plugin.unload()
print('FALLOS: %d' % fails)
sys.exit(1 if fails else 0)
