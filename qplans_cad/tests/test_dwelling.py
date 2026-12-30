"""Vivienda y Estructura: encuentros de muros, puertas y ventanas, recintos, escaleras, pilares, losas, ejes y símbolos.

Ejecutar con: python-qgis.bat tests/test_dwelling.py  (QT_QPA_PLATFORM=offscreen)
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
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsGeometry, QgsPointXY

iface = get_iface()
fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m)
    if not c:
        fails += 1


import qplans_cad
from qplans_cad.core import geom as G
from qplans_cad.core import entities as E
from qplans_cad.core.document import CadDocument
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)
plugin = qplans_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
tmp = tempfile.mkdtemp()
doc = plugin.new_document(os.path.join(tmp, 'viv.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
from qplans_cad.commands import urban as U, walls as W, structure as S, dwelling as V, dwelling_symbols as DS, _plan as X
from qplans_cad.commands import COMMANDS
log, errors = [], []
eng.message.connect(log.append)
eng.message.connect(lambda m: errors.append(m) if 'Error' in m else None)
# los ganchos con error no interrumpen la operación: van al registro de QGIS, y aquí cuentan como falla
QgsApplication.messageLog().messageReceived.connect(
    lambda *a: errors.append(str(a[0])) if 'Al cerrar' in str(a[0]) else None)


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
    doc.redo_stack = []
    eng.set_selection([])


def recs(tipo=None):
    live = doc.used_insts()
    return {i: r for i, r in U.records(doc).items() if i in live and (tipo is None or r['tipo'] == tipo)}


def one(tipo):
    r = recs(tipo)
    assert len(r) == 1, (tipo, len(r))
    return next(iter(r.items()))


def parts(inst, kind=None):
    return [e for e in doc.by_attr('inst', inst) if kind is None or e.kind == kind]


def area(tipo):
    """Superficie rellena de los elementos de ese tipo."""
    return sum(e.geom.area() for i in recs(tipo) for e in parts(i, 'HATCH'))


def lines(tipo):
    g = [e.geom for i in recs(tipo) for e in parts(i, 'PLINE')]
    return QgsGeometry.unaryUnion(g) if g else QgsGeometry()


def on_line(tipo, p):
    return lines(tipo).distance(QgsGeometry.fromPointXY(QgsPointXY(*p))) < 1e-6


def near(a, b, tol=1e-6):
    return abs(a - b) <= tol


def snapshot():
    return sorted((e.uid, e.kind, e.geom.asWkt(6), e.a.get('texto') or '') for e in doc.entities(visible_only=False))


def select(*insts):
    eng.set_selection([e for i in insts for e in parts(i)])


# ---- la simbología usa expresiones válidas (la justificación de los textos se ignoraba)
from qgis.core import QgsExpression
lab = doc.layers['pto'].labeling().settings()             # hay que conservarlo mientras se usan sus propiedades
dd = lab.dataDefinedProperties()
bad = [k for k in dd.propertyKeys() if dd.property(k).expressionString() and QgsExpression(dd.property(k).expressionString()).hasParserError()]
check(not bad, 'expresiones de los textos sin errores %s' % bad)

# ---- encuentros
t('WALL', '0,0', '5,0', '')
i1, r1 = one('WALL')
alone = parts(i1, 'PLINE')
check(len(alone) == 1 and alone[0].d['closed'] and near(area('WALL'), 0.75), 'un muro solo sigue siendo un contorno cerrado')
t('WALL', '5,0', '5,4', '')
check(near(area('WALL'), 0.75 + 0.6, 1e-4), 'esquina en L: sin hueco ni traslapo (%.5f)' % area('WALL'))
check(on_line('WALL', (5.075, -0.075)) and not on_line('WALL', (5.0, 0.075 - 0.05)), 'esquina exterior en punta, sin línea por dentro')
t('WALL', '2,0', '2,3', '')
check(not on_line('WALL', (2.0, 0.075)) and on_line('WALL', (1.5, 0.075)), 'encuentro en T abierto')
check(near(area('WALL'), 1.35 + 0.15 * 2.925, 1e-4), 'T: cada zona se rellena una sola vez (%.5f)' % area('WALL'))
t('WALL', '1,2', '3,2', '')
check(not on_line('WALL', (2.0, 2.075)), 'cruce de muros abierto')
before = snapshot()
t('WALL', '10,10', '12,10', '')
check([s for s in snapshot() if s in before] == before, 'dibujar lejos no toca los muros existentes')
t('U')
t('U')
check(on_line('WALL', (2.075, 2.0)), 'deshacer el muro cierra el cruce')
t('WALLJOIN', '0')
check(on_line('WALL', (2.0, 0.075)) or on_line('WALL', (2.0, 0.0)), 'UNIRMUROS 0: cada muro con su contorno')
t('WALLJOIN', '1')
check(not on_line('WALL', (2.0, 0.075)), 'UNIRMUROS 1: vuelve a limpiar')

# ---- muros ya dibujados en ángulo, curvos y cerrados
clear()
t('WALL', '0,0', '4,0', '')
t('WALL', '4,0', '6,3', '')
check(len(lines('WALL').asGeometryCollection()) > 0 and near(area('WALL'), 0.15 * (4 + math.hypot(2, 3)), 2e-3),
      'esquina en ángulo cerrada (%.5f)' % area('WALL'))
clear()
t('WALL', '0,0', '4,0', '4,3', '0,3', 'C')
i1, r1 = one('WALL')
check(len(parts(i1, 'PLINE')) == 2, 'muro cerrado: contorno exterior e interior')

# ---- jerarquía: pilar > hormigón > muro > tabique
clear()
t('WALL', '0,0', '6,0', '')
t('PARTITION', '3,0', '3,3', '')
check(near(max(v[1] for i in recs('PARTITION') for e in parts(i, 'PLINE') for v in e.d['v']), 3.0) and
      near(min(v[1] for i in recs('PARTITION') for e in parts(i, 'PLINE') for v in e.d['v']), 0.075), 'el tabique llega a la cara del muro')
t('RCWALL', '0,-2', '0,2', '')
check(near(min(v[0] for i in recs('WALL') for e in parts(i, 'PLINE') for v in e.d['v']), 0.1), 'el muro llega a la cara del hormigón')
t('COLUMN', '6,0', '')
check(near(max(v[0] for i in recs('WALL') for e in parts(i, 'PLINE') for v in e.d['v']), 5.85), 'el pilar corta el muro')
ci, _c = one('COLUMN')
select(ci)
t('ERASE')
check(near(max(v[0] for i in recs('WALL') for e in parts(i, 'PLINE') for v in e.d['v']), 6.0), 'sin el pilar, el muro se completa')

# ---- puertas y ventanas
clear()
t('WALL', '0,0', '6,0', '')
wi, _r = one('WALL')
t('DOOR', '2,0', '2.3,1', '')
di, d = one('DOOR')
check(near(G.dist(*W.jambs(d)), 0.8) and near(area('WALL'), 0.9 - 0.8 * 0.15, 1e-4), 'la puerta abre el muro (%.4f)' % area('WALL'))
check(d['P']['lado'] == 1 and d['P']['mano'] == -1, 'el segundo clic dice el lado y la bisagra')
arc = [e for e in parts(di, 'PLINE') if any(abs(v[2]) > 1e-9 for v in e.d['v'])]
check(len(arc) == 1 and near(arc[0].geom.length(), (0.8 - 0.08) * math.pi / 2, 0.01), 'abatimiento: arco exacto de 90°')
ys = [p[1] for p in E.geom_lines(arc[0].geom)[0]]
check(min(ys) > 0.07 and max(ys) < 0.8, 'el arco queda del lado que se indicó')
t('WINDOW', '4.5,0', '')
check(near(area('WALL'), 0.9 - 2.0 * 0.15, 1e-4), 'la ventana también abre el muro')
t('DOOR', '2,0', '', '')
check(len(recs('DOOR')) == 1 or not any(
    abs(G.mid(*W.jambs(r))[0] - 2.0) < 0.79 for i, r in recs('DOOR').items() if i != di), 'dos puertas no se enciman')
for i in recs('DOOR'):
    if i != di:
        select(i)
        t('ERASE')
check(near(area('WALL'), 0.9 - 2.0 * 0.15, 1e-4), 'borrar una puerta cierra el muro')
# espesor
select(wi)
t('URBEDIT', 'E', '0.25', 'S')
check(near(recs('DOOR')[di]['P']['esp'], 0.25) and near(area('WALL'), (6 - 2.0) * 0.25, 1e-4), 'las puertas toman el espesor nuevo')
t('U')
check(near(recs('DOOR')[di]['P']['esp'], 0.15) and near(area('WALL'), 0.6, 1e-4), 'un solo deshacer devuelve muro y puerta')
t('REDO')
t('U')
# mover y copiar el muro lleva sus vanos
select(wi)
t('MOVE', '0,0', '0,5')
check(near(W.jambs(recs('DOOR')[di])[0][1], 5.0) and near(area('WALL'), 0.6, 1e-4), 'mover el muro lleva la puerta y la ventana')
select(wi)
t('COPY', '0,0', '0,3', '')
check(len(recs('DOOR')) == 2 and len(recs('WINDOW')) == 2 and near(area('WALL'), 1.2, 1e-4), 'copiar el muro copia sus vanos')
t('U')
check(len(recs('DOOR')) == 1 and len(recs('WALL')) == 1, 'deshacer la copia')
select(wi)
t('MIRROR', '0,0', '1,0', 'S')
check(recs('DOOR')[di]['P']['lado'] == -1, 'al reflejar, la puerta abre hacia el otro lado')
arc = [e for e in parts(di, 'PLINE') if any(abs(v[2]) > 1e-9 for v in e.d['v'])][0]
check(max(p[1] for p in E.geom_lines(arc.geom)[0]) < -5.0, 'el dibujo reflejado coincide con su registro')
select(wi)
t('ERASE')
check(not recs(), 'borrar el muro borra sus puertas y ventanas')
t('U')
check(len(recs('DOOR')) == 1, 'y deshacer las devuelve')

# estirar
clear()
t('WALL', '0,0', '6,0', '')
wi, _r = one('WALL')
t('DOOR', '1,0', '1,1', '')
di, _d = one('DOOR')
x0 = W.jambs(recs('DOOR')[di])
t('STRETCH', '7,1', '5,-1', '6,0', '8,0')
check(near(recs('WALL')[wi]['v'][1][0], 8.0) and W.jambs(recs('DOOR')[di]) == x0, 'estirar el muro no mueve la puerta del otro extremo')
t('STRETCH', '9,1', '0.2,-1', '0,0', '1,0')
check(near(W.jambs(recs('DOOR')[di])[0][0], x0[0][0] + 1) and near(recs('WALL')[wi]['v'][1][0], 9.0), 'la puerta dentro de la ventana de captura se mueve entera')

# partir y recortar
clear()
t('WALL', '0,0', '8,0', '')
t('DOOR', '1,0', '1,1', '')
t('WINDOW', '7,0', '')
t('BREAK', '4,0', 'P', '3.5,0', '4.5,0')
check(len(recs('WALL')) == 2 and len(recs('DOOR')) == 1 and len(recs('WINDOW')) == 1, 'partir el muro conserva los vanos en cada trozo')
check(near(area('WALL'), 0.15 * (7 - 2.0), 1e-3), 'y cada trozo sigue abierto (%.4f)' % area('WALL'))

# muro curvo
clear()
t('WALL', '0,0', '3,0', 'A', '6,3', '')
t('DOOR', '1,0', '1,1', '')
p = G.segs_point_at(W.axis_segs(one('WALL')[1]), 3 + 2.3)
t('WINDOW', '%f,%f' % p, '')
wr = one('WINDOW')[1]
check(near(G.dist(*W.jambs(wr)), 1.2, 1e-3), 'ventana en muro curvo')
check(area('WALL') < 0.15 * (3 + 3 * math.pi / 2 - 1.9), 'el muro curvo se abre')

# ---- recintos
clear()
t('WALL', '0,0', '8,0', '8,4', '0,4', 'C')
t('PARTITION', '4,0', '4,4', '')
t('DOOR', '4,2', '3,2.2', '')
t('ROOM', '2,2', 'DORMITORIO 1', '6,2', 'ESTAR', '')
rooms = {r['P']['nombre']: r for r in recs('ROOM').values()}
a1 = W.polygon([v[:2] for v in rooms['DORMITORIO 1']['v'][1:]]).area()
check(near(a1, (4 - 0.075 - 0.05) * 3.85, 1e-6), 'recinto entre caras interiores, sin que la puerta lo corte (%.4f)' % a1)
pi, _p = one('PARTITION')
select(pi)
t('MOVE', '0,0', '1,0')
rooms = {r['P']['nombre']: (i, r) for i, r in recs('ROOM').items()}
i, r = rooms['DORMITORIO 1']
a2 = W.polygon([v[:2] for v in r['v'][1:]]).area()
check(near(a2, (5 - 0.125) * 3.85, 1e-6), 'mover el tabique recalcula la superficie')
check(any(e.a.get('texto') == '%.2f m²' % a2 for e in parts(i, 'TEXT')), 'y el texto del plano: %.2f m²' % a2)
t('ROOMTABLE', '', '20,0')
cells = [e for e in doc.entities() if e.kind == 'TABLE' and e.d.get('cells')]
check(len(cells) == 1 and cells[0].d['cells'][-1][0] == 'TOTAL', 'cuadro de recintos')
select(*recs())
t('COPY', '0,0', '0,10', '')
check(len(recs('ROOM')) == 4 and len(recs('DOOR')) == 2 and len(recs('WALL')) == 2, 'copiar el departamento completo')
check(len({round(W.polygon([v[:2] for v in r['v'][1:]]).area(), 6) for r in recs('ROOM').values()}) == 2, 'con las mismas superficies')

# ---- cuadro de vanos
clear()
t('WALL', '0,0', '20,0', '')
t('DOOR', '2,0', '2,1', '4,0', '4,1', 'A', '0.9', '6,0', '6,1', '')
t('WINDOW', '10,0', '13,0', '')
t('OPENINGTABLE', '', 'C', '0,-5')
marks = sorted(r['P']['marca'] for r in recs('DOOR').values())
check(marks == ['P1', 'P1', 'P2'] or marks == ['P1', 'P2', 'P2'], 'las puertas iguales comparten marca: %s' % marks)
check({r['P']['marca'] for r in recs('WINDOW').values()} == {'V1'}, 'ventanas V1')
tb = [e for e in doc.entities() if e.kind == 'TABLE' and e.d.get('cells')]
txt = {e.a['texto'] for e in doc.entities() if e.kind == 'TEXT'}
check(len(tb) == 1 and 'TOTAL' in txt and '5' in txt, 'cuadro con total')

# ---- escaleras
P = dict(U.TYPES['STAIR'][1])
n, ch, h = V.stair_numbers(P)
check((n, h) == (15, 14) and near(ch, 2.6 / 15), 'escalera de 2.60 m: 15 contrahuellas de 17.3 cm')
for forma, w, hh in (('Recta', 14 * 0.28, 1.0), ('Ele', None, None), ('U', None, 2.1), ('Caracol', None, None)):
    clear()
    t('STAIR', 'F', forma, '0,0', '5,0')
    if forma != 'Recta':
        t('3,3')
    _i, r = one('STAIR')
    g = lines('STAIR').boundingBox()
    ok = (w is None or near(g.xMaximum(), w, 1e-6)) and (hh is None or near(g.height(), hh, 0.02)) and r['P']['lado'] == 1
    check(ok, 'escalera %s (%.2f × %.2f)' % (forma, g.width(), g.height()))
    risers = len([e for e in parts(_i, 'PLINE')])
    check(risers >= 14, '%s: peldaños dibujados' % forma)
# ---- estructura
clear()
t('AXISGRID', '4 2x3', '3 5', 'N', 'S', '0,0')
check(len(recs('GRIDLINE')) == 7 and len(recs('COLUMN')) == 12, 'malla de ejes con pilares')
check(sorted(r['P']['marca'] for r in recs('GRIDLINE').values()) == ['1', '2', '3', '4', 'A', 'B', 'C'], 'ejes 1-4 y A-C')
t('BEAM', '0,0', '4,0', '')
t('BEAM', '4,0', '7,0', '')
check(sorted(r['P']['marca'] for r in recs('BEAM').values()) == ['V1', 'V2'], 'la marca de la viga avanza sola')
t('SLAB', 'R', '0,0', '4,3')
t('SHAFT', 'R', '1,1', '1.5,2')
t('FOOTING', '0,0', '4,0', '')
t('STRIPFOOTING', '0,8', '10,8', '')
t('REBAR', 'P', '0.2', 'G', '0.1', '0,12', '3,12', '')
t('RCSECTION', '20,0', '')
t('RCWALL', 'T', 'H', '0,15', '5,15', '')
txt = {e.a['texto'] for e in doc.entities() if e.kind == 'TEXT'}
for s in ('V1 20/50', 'L1 e=15', 'Z1 120×120×40', 'Z2 120×120×40', 'C.C. 50×60', 'Ø12@20 L=320', '2Ø16', '3Ø16', 'EØ8@20'):
    check(s in txt, 'rótulo «%s»' % s)
check(any(e.a.get('patron') == 'AR-CONC' for i in recs('RCWALL') for e in parts(i, 'HATCH')), 'trama de hormigón')
check([X.next_mark(s) for s in ('1', 'A', 'Z', 'AZ', 'V09', '')] == ['2', 'B', 'AA', 'BA', 'V10', ''], 'marca siguiente')

# ---- todos los elementos: crear, editar, copiar, girar, reflejar y volver sin diferencias entre dibujo y registro
def consistent(inst, core=False):
    """El dibujo del elemento es el que da su registro (sin contar los muros, que dependen de sus vecinos)."""
    rec = U.records(doc)[inst]
    want = U.make_items(doc, U.build(rec), inst)
    have = parts(inst)
    if core and U.records(doc)[inst]['tipo'] not in U.RELABEL:       # solo el contorno o eje: rótulos, flechas y colgadores se reparten según el largo
        big = max((g for k, g, _a in want if k == 'PLINE'), key=lambda g: g.length())
        return any(e.kind == 'PLINE' and e.geom.hausdorffDistance(big) < 1e-5 for e in have)
    if len(want) != len(have):
        return False
    for kind, g, a in want:
        hit = None
        for e in have:
            if e.kind != kind:
                continue
            if kind == 'TEXT':
                same = e.a['texto'] == a['texto'] and G.dist(E.point_of(e.geom), E.point_of(g)) < 1e-5
            else:
                same = e.geom.hausdorffDistance(g) < 2e-3      # los círculos giran sus vértices
            if same:
                hit = e
                break
        if hit is None:
            return False
        have.remove(hit)
    return True


NEW_LINEAR = ['PARTITION', 'COUNTER', 'CLOSET', 'RAILING', 'COLDWATER', 'HOTWATER', 'WASTEPIPE', 'GASPIPE', 'CONDUIT',
              'RCWALL', 'BEAM', 'STRIPFOOTING', 'REBAR']
for k in NEW_LINEAR:
    clear()
    t(k, *(['G', '0.2'] if k == 'REBAR' else []), '0,0', '4,0', '4,3', '')
    i, r = one(k)
    ok = consistent(i)
    select(i)
    t('ROTATE', '0,0', '37')
    ok = ok and consistent(i)
    select(i)
    t('MIRROR', '0,0', '1,0', 'S')
    ok = ok and consistent(i, True)
    select(i)
    t('SCALE', '0,0', '2')
    ok = ok and consistent(i, True)
    check(ok and bool(U.grips(doc, i, U.records(doc)[i])), '%s: girar, reflejar y escalar conservan el registro' % k)
FREE = {'STAIR': ('F', 'R', '0,0', '1,0'), 'ELEVATOR': ('0,0', '1,0', '1,1'), 'LEVELMARK': ('0,0', ''), 'SECTIONMARK': ('0,0', '5,0', '2,2', ''),
        'COLUMN': ('F', 'E', 'L', '0.6', '0,0', ''), 'FOOTING': ('0,0', ''), 'RCSECTION': ('0,0', ''), 'GRIDLINE': ('0,0', '5,0', ''),
        'SLAB': ('0,0', '4,0', '4,3', '0,3', 'C'), 'SHAFT': ('R', '0,0', '1,2')}
for k, pts in FREE.items():
    clear()
    t(k, *pts)
    i, r = one(k)
    ok = consistent(i)
    select(i)
    t('MOVE', '0,0', '3,1')
    ok = ok and consistent(i)
    select(i)
    t('ROTATE', '0,0', '30')
    ok = ok and consistent(i)
    select(i)
    t('SCALE', '0,0', '2')
    ok = ok and consistent(i)
    check(ok, '%s: mover, girar y escalar conservan el registro' % k)
    select(i)
    t('MIRROR', '0,0', '1,0', 'S')
    if k in ('STAIR', 'ELEVATOR', 'SECTIONMARK', 'SLAB', 'SHAFT', 'GRIDLINE', 'COLUMN'):
        rings = [e for e in parts(i, 'PLINE')]
        want = [g for kk, g, _a in U.make_items(doc, U.build(U.records(doc)[i]), i) if kk == 'PLINE']
        check(len(rings) == len(want) and QgsGeometry.unaryUnion([e.geom for e in rings]).hausdorffDistance(
            QgsGeometry.unaryUnion(want)) < 1e-4, '%s: reflejado igual que su registro' % k)
    gs = U.grips(doc, i, U.records(doc)[i])
    ok = bool(gs)
    for p, _s, (tag, idx) in gs:
        rr = U.grip_apply(U.copy.deepcopy(U.records(doc)[i]), tag, idx, (p[0] + 0.3, p[1] + 0.2), p)
        ok = ok and rr is not None and bool(U.build(rr))
    check(ok, '%s: pinzamientos' % k)

# EDITARURBANO recorre todas las opciones de cada tipo nuevo
for k in NEW_LINEAR + list(FREE) + ['DOOR', 'WINDOW', 'OPENING']:
    clear()
    if k in ('DOOR', 'WINDOW', 'OPENING'):
        t('WALL', '0,0', '9,0', '')
        t(k, '3,0', '')
        while eng.gen is not None:
            t('')
    else:
        t(k, *(FREE.get(k) or ('0,0', '4,0', '4,3', '')))
    i, r = one(k)
    ok = True
    n0 = len(errors)
    for key, o, c in U.TYPES[k][2]:
        select(i)
        val = {'dist': '0.45', 'dist0': '0.3', 'mm': '25', 'int': '3', 'pct': '1.5', 'text': 'X9', 'just': 'D', 'fill': 'A',
               'choice': str(U.CHOICES.get(key, [''])[-1])}[c]
        t('URBEDIT', o, val, 'S')
        ok = ok and eng.gen is None and i in recs() and len(errors) == n0
    for o in U.EDIT_EXTRA.get(k, {}):
        select(i)
        was = dict(recs()[i]['P'])
        t('URBEDIT', o, 'S')
        ok = ok and was != recs()[i]['P']
    check(ok, '%s: EDITARURBANO cambia todas sus medidas %s' % (k, errors[n0:n0 + 1]))
clear()
t('WALL', '0,0', '9,0', '')
t('DOOR', '3,0', '', '')
di, _d = one('DOOR')
select(di)
t('URBEDIT', 'A', '1.2', 'S')
d = recs('DOOR')[di]
check(near(G.dist(*W.jambs(d)), 1.2) and near(area('WALL'), (9 - 1.2) * 0.15, 1e-4), 'ensanchar la puerta abre más el muro')

# ---- símbolos: se dibujan, y los de muro se apoyan en él
clear()
t('WALL', '0,0', '10,0', '')
for key, _b, _l, _f, _d, _a, _e, wall in DS.SYMS:
    n0 = len(doc.meta.get('inserciones') or {})
    t(key, '3,0.2', '')
    ins = doc.meta.get('inserciones') or {}
    new = list(ins.values())[-1] if len(ins) == n0 + 1 else None
    ok = new is not None
    if ok and wall:
        ok = near(new['p'][1], 0.075) and near(math.cos(float(new['rot'])), 1.0)
    elif ok:
        ok = near(new['p'][1], 0.2)
    if not ok:
        check(False, 'símbolo %s %s' % (key, new and (new['p'], new['rot'])))
check(len(doc.meta['inserciones']) == len(DS.SYMS), '%d símbolos colocados' % len(DS.SYMS))
t('TOILET', '3,-0.3', '')
new = list(doc.meta['inserciones'].values())[-1]
check(near(new['p'][1], -0.075) and near(abs(G.norm_ang(float(new['rot']))), math.pi), 'del otro lado del muro se da vuelta solo')
t('TOILET', 'M', '3,0.3', '')
new = list(doc.meta['inserciones'].values())[-1]
check(near(new['p'][1], 0.3), 'Muro desactiva el apoyo')
t('TOILET', 'M', '')

# ---- estirar un mueble: entero o nada
clear()
t('SOFA', '0,0', '')
t('STRETCH', '5,5', '0.5,-5', '0,0', '2,0')
check(near(list(doc.meta['inserciones'].values())[0]['p'][0], 0.0) and len(list(doc.entities())) > 0, 'un bloque capturado a medias no se deforma')
t('STRETCH', '5,5', '-0.5,-5', '0,0', '2,0')
check(near(list(doc.meta['inserciones'].values())[0]['p'][0], 2.0), 'con su punto de inserción dentro, se mueve entero')

# ---- cortar y pegar un muro con su puerta; matriz; descomponer
clear()
t('WALL', '0,0', '4,0', '')
t('DOOR', '2,0', '2,1', '')
wi = one('WALL')[0]
one_width = G.dist(*W.jambs(one('DOOR')[1]))
select(wi)
t('COPYCLIP')
t('PASTECLIP', '10,10')
check(len(recs('DOOR')) == 2 and len(recs('WALL')) == 2 and near(area('WALL'), 2 * 0.15 * (4 - one_width), 1e-4), 'pegar un muro trae su puerta')
select(one('WALL')[0] if len(recs('WALL')) == 1 else wi)
t('EXPLODE')
check(len(recs('WALL')) == 1 and len(recs('DOOR')) == 2, 'descomponer un muro no borra sus puertas')

# ---- cotas asociadas siguen a un muro limpiado por el gancho
clear()
t('WALL', '0,0', '6,0', '')
t('DIMLINEAR', '0,-0.075', '6,-0.075', '3,-1')
t('WALL', '6,0', '6,4', '')
check(any(e.kind == 'DIM' for e in doc.entities()), 'la cota sobrevive al rehacer el contorno')

check(not errors, 'sin errores %s' % errors[:3])
check(all(COMMANDS[k].note and COMMANDS[k].spanish for k in NEW_LINEAR + list(FREE) + ['DOOR', 'WINDOW', 'OPENING', 'ROOM']), 'todos con nota y nombre en español')
print('FALLAS: %d' % fails)
sys.stdout.flush()
os._exit(1 if fails else 0)
