"""SUAVIZAR: esquinas de polilínea convertidas en curvas tangentes editables.

Ejecutar con: python-qgis.bat tests/test_smooth.py  (QT_QPA_PLATFORM=offscreen)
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
from qplaner_cad.commands import smooth as S
from qplaner_cad.commands.grips import grips_for
from qplaner_cad.core import geom as G
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'suav.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
errors = []
eng.message.connect(lambda m: errors.append(m) if m.startswith('Error') or 'Traceback' in m else None)


def t(*xs):
    for x in xs:
        eng.input_text(x)


def plines():
    return [e for e in doc.entities(visible_only=False) if e.kind == 'PLINE']


def fresh(e):
    return doc.get(e.key, e.uid)


def tangent_ok(d, j):
    return S.fillet_at(d['v'], bool(d.get('closed')), j) is not None


# ---- esquina en L, radio escrito
t('PLINE', '0,0', '10,0', '10,10', '')
pl = plines()[0]
t('SUAVIZAR', '10,0', 'R', '3', '')
d = fresh(pl).d
check(len(d['v']) == 4 and abs(d['v'][1][0] - 7) < 1e-9 and abs(d['v'][2][1] - 3) < 1e-9,
      'radio 3: la esquina se reemplaza por los puntos de tangencia (7,0) y (10,3)')
check(abs(abs(d['v'][1][2]) - math.tan(math.pi / 8)) < 1e-9, 'el tramo nuevo es un cuarto de círculo')
check(S.fillet_segments(d) == [1], 'se reconoce como curva suavizada')
L0 = fresh(pl).geom.length()
check(abs(L0 - (7 + 7 + math.pi * 3 / 2)) < 1e-3, 'largo = 7 + 7 + arco (%s)' % round(L0, 4))

# ---- pinzamiento central de la curva
gr = [g for g in grips_for(doc, fresh(pl)) if g[1] == 'sr']
check(len(gr) == 1, 'la curva tiene su pinzamiento de curvatura')
mid = gr[0][0]
# arrastrar hacia afuera de la esquina abre la curva
p_out = G.add((10, 0), G.mul(G.norm(G.sub(mid, (10, 0))), G.dist(mid, (10, 0)) * 2))
doc.begin('PINZ')
from qplaner_cad.engine.engine import CommandContext
ctx = CommandContext(eng, 'GRIPEDIT')
S.grip_apply(ctx, fresh(pl), 1, p_out)
doc.end()
r_new = S.fillet_at(fresh(pl).d['v'], False, 1)[4]
check(abs(r_new - 6) < 1e-6, 'arrastrar el doble de lejos de la esquina: radio 6 (%s)' % round(r_new, 6))
check(tangent_ok(fresh(pl).d, 1), 'sigue tangente a los dos lados')
t('U')
check(abs(S.fillet_at(fresh(pl).d['v'], False, 1)[4] - 3) < 1e-6, 'deshacer devuelve el radio 3')

# ---- SUAVIZAR otra vez sobre la curva: nuevo radio, y 0 = esquina viva
t('SUAVIZAR', '%r,%r' % mid, 'R', '5', '')
check(abs(S.fillet_at(fresh(pl).d['v'], False, 1)[4] - 5) < 1e-6 and len(fresh(pl).d['v']) == 4,
      'SUAVIZAR sobre la curva cambia el radio a 5 sin agregar vértices')
mid = [g for g in grips_for(doc, fresh(pl)) if g[1] == 'sr'][0][0]
t('SUAVIZAR', '%r,%r' % mid, 'R', '0', '')
d = fresh(pl).d
check(len(d['v']) == 3 and abs(d['v'][1][0] - 10) < 1e-9 and abs(d['v'][1][1]) < 1e-9 and not d['v'][1][2],
      'radio 0: vuelve la esquina viva original (10,0)')

# ---- radio mayor que los lados: se limita
t('SUAVIZAR', '10,0', 'R', '50', '')
r_lim = S.fillet_at(fresh(pl).d['v'], False, 1)[4]
check(9.98 < r_lim < 10, 'radio 50 en lados de 10 m: se limita a casi 10 (%s)' % round(r_lim, 3))
check(S.fillet_segments(fresh(pl).d) == [1], 'y la curva máxima sigue siendo editable')
t('U')

# ---- arrastrar (clic) da la curvatura
X = (10, 0)
bis = G.norm(G.add((-1, 0), (0, 1)))
s = math.sin(math.pi / 4)
r_want = 2.0
m = r_want * (1 - s) / s
p = G.add(X, G.mul(bis, m))
t('SUAVIZAR', '10,0', '%r,%r' % p, '')
check(abs(S.fillet_at(fresh(pl).d['v'], False, 1)[4] - 2.0) < 1e-6, 'clic sobre la bisectriz: la curva pasa por ahí (radio 2)')

# ---- dos líneas sueltas que se tocan
t('LINEA', '100,0', '110,0', '')
t('LINEA', '110,0', '110,10', '')
n_before = len(plines())
t('SUAVIZAR', '110,0', 'R', '2', '')
lines_left = [e for e in doc.entities(visible_only=False) if e.kind == 'LINE' and e.geom.boundingBox().xMinimum() >= 99]
new = [e for e in plines() if e.geom.boundingBox().xMinimum() >= 99]
check(len(new) == 1 and not lines_left and len(plines()) == n_before + 1, 'dos líneas se unen en una polilínea')
check(new and S.fillet_segments(new[0].d) == [1], 'y su esquina queda suavizada')

# ---- polilínea cerrada: Todos
t('RECTANG', '200,0', '210,6')
rc = [e for e in plines() if e.geom.boundingBox().xMinimum() >= 199][0]
t('SUAVIZAR', 'T')
eng.input_entity_at((205.0, 0.0))
t('1.5', '')
d = fresh(rc).d
check(len(d['v']) == 8 and len(S.fillet_segments(d)) == 4, 'Todos: las 4 esquinas del rectángulo quedan curvas')
check(abs(fresh(rc).geom.length() - (32 - 8 * 1.5 + 2 * math.pi * 1.5)) < 1e-2, 'perímetro del rectángulo redondeado correcto')
# editar una curva de la cerrada, incluida la que cruza el inicio
for j in S.fillet_segments(d):
    assert S.fillet_at(d['v'], True, j)
check(True, 'las 4 curvas (también la que cruza el primer vértice) se pueden editar')
t('U')
check(len(fresh(rc).d['v']) == 4, 'deshacer devuelve el rectángulo')

# ---- arco cualquiera (no tangente) no se toma como curva suavizada
d_arc = {'v': [[0, 0, 0.0], [10, 0, 0.5], [12, 5, 0.0], [12, 10, 0.0]], 'closed': False}
check(S.fillet_segments(d_arc) == [], 'un arco no tangente no se confunde con una curva suavizada')

check('SMOOTHVERTEX' in plugin.ribbon.cmds.__dict__.get('known', eng.commands) or 'SMOOTHVERTEX' in eng.commands,
      'comando registrado')
check(not errors, 'sin errores: %s' % errors[:3])
plugin.unload()
print('\n%s' % ('TODO OK' if not fails else '%d FALLOS' % fails))
sys.exit(1 if fails else 0)
