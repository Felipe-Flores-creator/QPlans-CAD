"""Pruebas del núcleo (sin interfaz). Ejecutar con python-qgis:
    python-qgis.bat tests/test_core.py
"""
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))

from qgis.testing import start_app  # noqa: E402

app = start_app()

from qgis.core import QgsCoordinateReferenceSystem, QgsGeometry, QgsPointXY  # noqa: E402
from qplaner_cad.core import geom as G, entities as E  # noqa: E402
from qplaner_cad.core.document import CadDocument  # noqa: E402

fails = 0


def check(cond, msg):
    global fails
    print(('OK   ' if cond else 'FAIL ') + msg)
    if not cond:
        fails += 1


# ---- geometría
a = G.bulge_to_arc((1, 0), (-1, 0), 1.0)  # semicírculo antihorario por arriba
check(G.same(a[1], (0, 0), 1e-9) and abs(a[2] - 1) < 1e-9, 'bulge=1 -> centro (0,0) r=1')
check(G.same(G.seg_mid(a), (0, 1), 1e-9), 'punto medio del semicírculo en (0,1)')
a = G.bulge_to_arc((1, 0), (-1, 0), -1.0)
check(G.same(G.seg_mid(a), (0, -1), 1e-9), 'bulge=-1 pasa por (0,-1)')
arc = G.arc_3p((1, 0), (0, 1), (-1, 0))
check(arc and abs(arc[4] - math.pi) < 1e-9, 'arco 3 puntos barrido 180')
segs = G.pline_segs([(0, 0, 0), (10, 0, 1), (10, 10, 0)])
v, closed = G.segs_to_verts(segs)
check(abs(v[1][2] - 1) < 1e-9 and not closed, 'ida y vuelta vértices/bulges')
pts = G.seg_intersections(('L', (0, -5), (0, 5)), ('A', (0, 0), 2, 0, G.TAU))
check(len(pts) == 2, 'línea-círculo: 2 intersecciones')
M = G.Affine.mirror((0, 0), (0, 1))
check(G.same(M.apply((3, 4)), (-3, 4)), 'simetría respecto al eje Y')
M = G.Affine.rotate(math.pi / 2, (1, 1))
check(G.same(M.apply((2, 1)), (1, 2)), 'giro 90 alrededor de (1,1)')
d = E.transform_data('ARC', {'c': [0, 0], 'r': 1, 'a0': 0, 'sw': math.pi / 2}, G.Affine.mirror((0, 0), (0, 1)))
check(abs(d['a0'] - math.pi / 2) < 1e-9 and abs(d['sw'] - math.pi / 2) < 1e-9, 'arco reflejado conserva barrido')

# ---- documento
tmp = tempfile.mkdtemp()
path = os.path.join(tmp, 'prueba.gpkg')
doc = CadDocument.create(path, QgsCoordinateReferenceSystem('EPSG:32719'))
check(doc.cad_layer('0') is not None, 'capa 0 creada')
doc.begin('LINEA')
e1 = doc.add('LINE', E.geom_from_points([(0, 0), (10, 0)]))
dd = {'c': [5, 5], 'r': 3}
e2 = doc.add('CIRCLE', E.curve_geom('CIRCLE', dd), datos=dd)
e3 = doc.add('TEXT', QgsGeometry.fromPointXY(QgsPointXY(1, 1)), texto='Hola', altura=2.5)
doc.end()
check(doc.count() == 3, 'tres entidades guardadas')
doc2 = CadDocument.open(path)
check(doc2.count() == 3 and doc2.cad_layer('0'), 'reabrir dibujo')
doc.begin('MOVE')
g, ch = E.transform_entity(e2, G.Affine.translate(10, 0))
doc.update(e2, g, **ch)
doc.end()
check(abs(doc.get('lin', e2.uid).d['c'][0] - 15) < 1e-9, 'círculo desplazado')
doc.undo()
check(abs(doc.get('lin', e2.uid).d['c'][0] - 5) < 1e-9, 'deshacer desplazamiento')
doc.undo()
check(doc.count() == 0, 'deshacer creación')
doc.redo()
check(doc.count() == 3, 'rehacer creación')
doc.begin('CAPA')
doc.ensure_layer('Muros', '#ff0000')
doc.update_layer('Muros', activada=False)
doc.end()
from qplaner_cad.core import styling  # noqa: E402
styling.apply(doc)
check(doc.layers['lin'].renderer() is not None, 'simbología aplicada')
from qgis.core import QgsExpression, QgsExpressionContext, QgsExpressionContextUtils  # noqa: E402
for name, ex in (('color', styling.color_expr(doc)), ('dash', styling.dash_expr(doc)), ('width', styling.width_expr(doc)),
                 ('vis', styling.visibility_expr(doc))):
    exp = QgsExpression(ex)
    check(not exp.hasParserError(), 'expresión %s válida %s' % (name, exp.parserErrorString()))
    ctx = QgsExpressionContext()
    f = next(doc.layers['lin'].getFeatures())
    ctx.setFeature(f)
    ctx.setFields(f.fields())
    val = exp.evaluate(ctx)
    check(not exp.hasEvalError(), 'evaluación %s = %r %s' % (name, val, exp.evalErrorString()))
print('\nFallos:', fails)
sys.exit(1 if fails else 0)
