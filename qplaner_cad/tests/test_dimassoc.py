"""Cotas asociativas (DIMASSOC = 2).

Ejecutar con: python-qgis.bat tests/test_dimassoc.py  (QT_QPA_PLATFORM=offscreen)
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
from qplaner_cad.commands import COMMANDS, FULL
from qplaner_cad.core import entities as E
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'cotas.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
errors = []
eng.message.connect(lambda m: errors.append(m) if m.startswith('Error') or 'Traceback' in m else None)


def t(*xs):
    for x in xs:
        eng.input_text(x)


def dims():
    return [e for e in doc.entities(visible_only=False) if e.kind == 'DIM' and e.d.get('tipo')]


def dim_by_type(tipo):
    return [e for e in dims() if e.d['tipo'] == tipo]


def kind(k):
    return [e for e in doc.entities(visible_only=False) if e.kind == k]


def near(a, b, tol=1e-6):
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


check(COMMANDS['DIMASSOC'].status == FULL and COMMANDS['DIMDISASSOCIATE'].status == FULL, 'comandos de asociación reales')

# ---- cota lineal sobre una línea
t('LINEA', '0,0', '10,0', '')
line = kind('LINE')[0]
t('ACOLINEAL', '0,0', '10,0', '5,5')
d = dim_by_type('lin')[0]
check(set(d.d.get('assoc', {})) == {'p1', 'p2'}, 'la cota quedó asociada a los dos extremos')
check(abs(d.d['val'] - 10.0) < 1e-9, 'mide 10')

# alargar la línea (como un pinzamiento: una operación)
doc.begin('PINZ')
doc.update(line, E.geom_from_points([(0, 0), (14, 0)]))
doc.end()
d = dim_by_type('lin')[0]
check(abs(d.d['val'] - 14.0) < 1e-9, 'la cota sigue a la línea: 14')
check(abs(d.d['pd'][1] - 5.0) < 1e-9, 'la línea de cota conserva su separación')
check(len(dims()) == 1, 'no se duplicó la cota')
t('U')
d = dim_by_type('lin')[0]
check(abs(d.d['val'] - 10.0) < 1e-9 and near(E.entity_segs(kind('LINE')[0])[0][2], (10, 0)),
      'un solo deshacer devuelve línea y cota')

# mover la línea: la cota va con ella
line = kind('LINE')[0]
eng.set_selection([line])
t('DESPLAZA', '0,0', '0,20')
d = dim_by_type('lin')[0]
check(near(d.d['p1'], (0, 20)) and near(d.d['p2'], (10, 20)), 'mover la línea mueve la cota')
check(abs(d.d['pd'][1] - 25.0) < 1e-9, 'y su línea de cota')

# girar: la cota alineada gira; la lineal (horizontal) mide la proyección
t('ACOALINEADA', '0,20', '10,20', '5,22')
ali = dim_by_type('ali')[0]
check(set(ali.d.get('assoc', {})) == {'p1', 'p2'}, 'alineada asociada')
eng.set_selection([kind('LINE')[0]])
t('GIRA', '0,20', '90')
ali = dim_by_type('ali')[0]
check(abs(ali.d['val'] - 10.0) < 1e-6 and near(ali.d['p2'], (0, 30)), 'la alineada gira con la línea y sigue midiendo 10')
lin = dim_by_type('lin')[0]
check(abs(lin.d['val']) < 1e-6, 'la lineal horizontal mide la proyección (0)')
t('U')

# mover la cota sola: se disocia
d = dim_by_type('lin')[0]
eng.set_selection([e for e in doc.by_attr('inst', d.a['inst'])])
t('DESPLAZA', '0,0', '0,3')
d = dim_by_type('lin')[0]
check(not d.d.get('assoc'), 'mover la cota sola la disocia (como AutoCAD)')

# reasociar
t('REASOCIARCOTA')
eng.input_entity_at(tuple(d.d['pd']))
t('0,20', '10,20')
d = dim_by_type('lin')[0]
check(set(d.d.get('assoc', {})) == {'p1', 'p2'}, 'REASOCIARCOTA la vuelve a asociar')

# borrar la línea: la cota queda, sin asociación
eng.set_selection([kind('LINE')[0]])
t('BORRA')
check(len(dim_by_type('lin')) == 1 and not dim_by_type('lin')[0].d.get('assoc'), 'objeto borrado: la cota queda suelta')
t('U')
check(dim_by_type('lin')[0].d.get('assoc'), 'deshacer el borrado recupera la asociación')

# ---- radio: sigue al círculo
t('CIRCULO', '50,50', '5')
circ = kind('CIRCLE')[0]
t('ACORADIO')
eng.input_entity_at((55.0, 50.0))
t('58,50')
rd = dim_by_type('rad')[0]
check(rd.d.get('assoc', {}).get('obj'), 'cota de radio asociada al círculo')
eng.set_selection([circ])
t('ESCALA', '50,50', '2')
rd = dim_by_type('rad')[0]
check(abs(rd.d['r'] - 10.0) < 1e-6 and abs(rd.d['val'] - 10.0) < 1e-6, 'escalar el círculo actualiza el radio: R10')

# DISOCIARCOTA
eng.set_selection(doc.by_attr('inst', rd.a['inst']))
t('DISOCIARCOTA')
check(not dim_by_type('rad')[0].d.get('assoc'), 'DISOCIARCOTA la suelta')

# ---- DIMASSOC 0: cotas independientes
t('DIMASSOC', '0')
t('LINEA', '100,0', '110,0', '')
t('ACOLINEAL', '100,0', '110,0', '105,4')
new = [e for e in dim_by_type('lin') if near(e.d['p1'], (100, 0))][0]
check(not new.d.get('assoc'), 'DIMASSOC 0: sin asociación')
t('DIMASSOC', '2')

check(not errors, 'sin errores: %s' % errors[:3])
plugin.unload()
print('\n%s' % ('TODO OK' if not fails else '%d FALLOS' % fails))
sys.exit(1 if fails else 0)
