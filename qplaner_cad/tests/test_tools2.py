"""Segunda revisión de herramientas: cotas en cadena, booleanas, portapapeles, otros dibujos, registros huérfanos.

Ejecutar con: python-qgis.bat tests/test_tools2.py  (QT_QPA_PLATFORM=offscreen)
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
from qplaner_cad.core import geom as G
from qplaner_cad.core.document import CadDocument
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
tmp = tempfile.mkdtemp()
doc = plugin.new_document(os.path.join(tmp, 'h2.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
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
    for k in ('urbanos', 'inserciones'):
        doc.set_meta(k, {}, undo=False)
    doc.undo_stack = []


def dims():
    return {e.a['inst'] for e in doc.entities() if e.kind == 'DIM'}


# ---- by_attr encuentra las piezas de una cota
clear()
t('ACOLINEAL', '0,0', '10,0', '5,3')
d1 = next(iter(dims()))
check(len(doc.by_attr('inst', d1)) >= 3, 'by_attr devuelve las piezas de la cota')

# ---- ACOCONTINUA: Deshacer quita la última cota de la cadena
t('ACOCONTINUA', '20,0', '30,0', 'D')
check(len(dims()) == 2, 'Deshacer en ACOCONTINUA deja 2 cotas (%d)' % len(dims()))
t('40,0', '')
check(len(dims()) == 3, 'se sigue la cadena después de deshacer (%d)' % len(dims()))

# ---- cota de referencia borrada: no se continúa desde una cota que ya no existe
clear()
t('ACOLINEAL', '0,0', '10,0', '5,3')
t('U')
check(not dims(), 'la cota se deshizo')
t('ACOCONTINUA')
check(eng.req is not None and eng.req.kind == 'entity', 'ACOCONTINUA pide una cota en vez de usar la borrada')
eng.cancel()

# ---- INTERSEC sin superposición: no borra los objetos
clear()
t('RECTANG', '0,0', '10,10')
t('RECTANG', '20,0', '30,10')
before = doc.count()
eng.set_selection(list(doc.entities()))
t('INTERSEC')
check(doc.count() == before, 'INTERSEC vacío conserva los objetos (%d de %d)' % (doc.count(), before))

# ---- DIFERENCIA no borra objetos abiertos que no participan
clear()
t('RECTANG', '0,0', '10,10')
t('RECTANG', '2,2', '4,4')
t('LINEA', '50,50', '60,60', '')
recs = [e for e in doc.entities() if e.kind != 'LINE']
line = [e for e in doc.entities() if e.kind == 'LINE']
big = max(recs, key=lambda e: e.geom.boundingBox().width())
small = min(recs, key=lambda e: e.geom.boundingBox().width())
eng.set_selection([big])
t('DIFERENCIA')
eng.input_selection([small] + line, 'pick')
t('')
check(any(e.kind == 'LINE' for e in doc.entities()), 'la línea abierta designada en DIFERENCIA no se borra')
reg = [e for e in doc.entities() if e.kind in ('REGION', 'SOLID3D')]
check(len(reg) == 1 and abs(reg[0].geom.area() - 96) < 1e-6, 'la diferencia mide 96 m²')

# ---- portapapeles: una casa pegada sigue siendo casa
clear()
t('CASA', 'R', '0,0', '10,0', '')
inst = next(iter(doc.meta.get('urbanos') or {}))
eng.set_selection(doc.by_attr('inst', inst))
t('COPIARPP')
t('PEGARPP', '50,0')
urb = doc.meta.get('urbanos') or {}
check(len(urb) == 2, 'la casa pegada tiene su registro (%d)' % len(urb))
new = [v for k, v in urb.items() if k != inst]
check(bool(new) and abs(min(v[0] for v in new[0]['v']) - (50 + min(v[0] for v in urb[inst]['v']))) < 1e-6,
      'el registro pegado quedó en el punto de inserción')

# ---- CORTARPP + PEGARPP en el mismo lugar conserva el registro
eng.set_selection(doc.by_attr('inst', inst))
t('CORTARPP')
t('PEGARORIG')
check(len(doc.meta.get('urbanos') or {}) >= 2 and sum(1 for k in (doc.meta.get('urbanos') or {}) if doc.by_attr('inst', k)) == 2,
      'cortar y pegar deja dos casas con registro')

# ---- leer otro dibujo no lo modifica
other_path = os.path.join(tmp, 'otro.gpkg')
o = CadDocument.create(other_path, QgsCoordinateReferenceSystem('EPSG:32719'))
o.close()
del o
mt = os.path.getmtime(other_path)
size = os.path.getsize(other_path)
with CadDocument.reading(other_path) as r:
    n = r.count()
check(os.path.getmtime(other_path) == mt and os.path.getsize(other_path) == size, 'leer otro dibujo no lo escribe')

# ---- registros huérfanos se limpian al abrir
clear()
t('CASA', 'R', '0,0', '10,0', '')
urb = dict(doc.meta.get('urbanos') or {})
urb['fantasma'] = dict(next(iter(urb.values())))
doc.set_meta('urbanos', urb, undo=False)
doc2 = CadDocument.open(doc.path)
check(set(doc2.meta.get('urbanos') or {}) == set(urb) - {'fantasma'}, 'al abrir se quitan los registros sin objeto')
doc2.close()

# ---- RCANGULAR en una polilínea no mueve los demás vértices
clear()
doc.set_meta('urbanos', {}, undo=False)
t('PL', '0,0', '10,0', '10,10', '')
pl = [e for e in doc.entities() if e.kind == 'PLINE'][0]
t('LINEA', '0,-5', '10,-5', '')
eng.cancel()
t('RCANGULAR')
eng.input_entity_at((5, -5))
eng.input_entity_at((10, 9))
t('60')
pl2 = doc.get('lin', pl.uid)
v = pl2.d['v']
check(abs(v[0][0]) < 1e-9 and abs(v[0][1]) < 1e-9, 'el primer vértice de la polilínea no se movió (%s)' % (v[0][:2],))
check(abs(v[1][0] - 10) < 1e-9 and abs(v[1][1]) < 1e-9, 'el vértice de giro no se movió (%s)' % (v[1][:2],))
ang = G.angle_of(tuple(v[1][:2]), tuple(v[2][:2]))
check(abs(abs(ang) - __import__('math').radians(60)) < 1e-6 or abs(abs(ang) - __import__('math').radians(120)) < 1e-6,
      'el tramo quedó a 60° (%.3f°)' % __import__('math').degrees(ang))

# tramo dibujado al revés: el giro es alrededor de su extremo final (antes se invertían sus vértices)
clear()
t('PL', '10,10', '10,0', '0,0', '')
pl = [e for e in doc.entities() if e.kind == 'PLINE'][0]
t('LINEA', '0,-5', '10,-5', '')
eng.cancel()
t('RCANGULAR')
eng.input_entity_at((5, -5))
eng.input_entity_at((10, 9))
t('60')
v = doc.get('lin', pl.uid).d['v']
check(abs(v[1][0] - 10) < 1e-9 and abs(v[1][1]) < 1e-9 and abs(v[2][0]) < 1e-9 and abs(v[2][1]) < 1e-9,
      'tramo invertido: los vértices 2 y 3 no se mueven (%s)' % ([x[:2] for x in v],))
check(abs(G.dist(tuple(v[0][:2]), (10, 0)) - 10) < 1e-6, 'tramo invertido: conserva su largo')

# ---- RECORTEJUSTO con el zoom alejado no corta lo que queda más allá del final de la línea
from qgis.core import QgsRectangle
import math
clear()
t('LINEA', '0,0', '0,10', '')
plugin.canvas.setExtent(QgsRectangle(-50000, -50000, 50000, 50000))
check(eng.ctx is None or True, 'zoom alejado (tolerancia %.1f)' % (plugin.canvas.mapUnitsPerPixel() * 6))
t('RECORTEJUSTO', '-5,5', '-1,5', '')
check(sum(1 for e in doc.entities() if e.kind == 'LINE') == 1, 'un corte que termina 1 m antes no corta la línea')
plugin.canvas.setExtent(QgsRectangle(-20, -20, 40, 40))

# ---- RECORTEJUSTO que solo toca la esquina inicial de un contorno cerrado no lo corta
clear()
t('PL', '0,0', '10,0', '10,10', '0,10', 'C')
t('RECORTEJUSTO', '-5,-5', '0,0', '')
ents = list(doc.entities())
check(len(ents) == 1 and ents[0].d.get('closed'), 'tocar la esquina no parte el contorno (%s)' % [e.kind for e in ents])

# ---- RCLINEAL sobre un objeto fijado: no queda una restricción guardada
clear()
doc.set_meta('parametros', {}, undo=False)
t('LINEA', '0,0', '10,0', '')
eng.cancel()
t('RGFIJA')
eng.input_entity_at((5, 0))
errors.clear()
t('RCLINEAL', 'A')
eng.input_entity_at((5, 0))
eng.cancel()
check(not (doc.meta.get('parametros') or {}), 'RCLINEAL sobre objeto fijado no guarda la restricción (%s)' % doc.meta.get('parametros'))
errors.clear()

# ---- PARÁMETROS › Editar: un parámetro sobre objeto fijado no impide aplicar los demás
clear()
doc.set_meta('parametros', {}, undo=False)
t('LINEA', '0,0', '10,0', '')
t('LINEA', '0,5', '10,5', '')
eng.cancel()
t('RCLINEAL', 'A')
eng.input_entity_at((5, 0))
t('10')
t('RCLINEAL', 'A')
eng.input_entity_at((5, 5))
t('10')
t('RGFIJA')
eng.input_entity_at((5, 0))
t('PARAMETROS', 'E', 'd2', '7', '')
eng.cancel()
lb = [e for e in doc.entities() if e.kind == 'LINE' and abs(e.geom.boundingBox().yMinimum() - 5) < 1e-9]
check(bool(lb) and abs(lb[0].geom.length() - 7) < 1e-6,
      'd2 se aplica aunque d1 esté sobre un objeto fijado (%.3f)' % (lb[0].geom.length() if lb else -1))
errors.clear()

# ---- ESPACIOACOTACIÓN: sin huecos y sin mover cotas angulares
clear()
t('CIRCULO', '50,50', '5')
t('ACOLINEAL', '0,0', '10,0', '5,3')
base_inst = next(iter(dims()))
t('ACORADIO')
eng.input_entity_at((55, 50))
t('60,55')
t('ACOLINEAL', '0,20', '10,20', '5,23')
t('DAN', '')
t('100,0', '110,0', '100,10', '108,8')
by_kind = {}
for e in doc.entities():
    if e.kind == 'DIM' and e.d.get('tipo'):
        by_kind.setdefault(e.d['tipo'], []).append(e)
ang_before = by_kind['ang'][0].d['pd']
lin2 = [e for e in by_kind['lin'] if e.a['inst'] != base_inst][0]
eng.cancel()
t('ESPACIOACOTACION')
eng.input_entity_at((5, 3))
eng.input_selection([by_kind['rad'][0], lin2, by_kind['ang'][0]], 'pick')
t('')
t('4')
heads = {e.a['inst']: e for e in doc.entities() if e.kind == 'DIM' and e.d.get('tipo')}
lin2n = heads.get(lin2.a['inst'])
check(lin2n is not None and abs(lin2n.d['pd'][1] - 7) < 1e-6,
      'la cota lineal queda a un paso de la base, sin hueco (y=%s)' % (lin2n.d['pd'][1] if lin2n else None))
angn = heads.get(by_kind['ang'][0].a['inst'])
check(angn is not None and angn.d['pd'] == ang_before, 'la cota angular no se mueve')

check(not errors, 'sin errores: %s' % errors)
plugin.unload()
print('FALLOS: %d' % fails)
sys.exit(1 if fails else 0)
