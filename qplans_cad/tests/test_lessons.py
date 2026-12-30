"""Lecciones de «Vivienda y estructura»: sigue los pasos tal como están escritos, con clics imprecisos y las
referencias a objetos activas, y comprueba lo que la lección promete en «Debería ver».

Ejecutar con: python-qgis.bat tests/test_lessons.py  (QT_QPA_PLATFORM=offscreen)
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
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem

iface = get_iface()
fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m, flush=True)
    if not c:
        fails += 1


import qplans_cad


def stop(t_, v, tb):
    traceback.print_exception(t_, v, tb, file=sys.stdout)
    sys.stdout.flush()
    os._exit(1)


sys.excepthook = stop
plugin = qplans_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'lecciones.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
from qplans_cad.commands import urban as U, walls as W
from qplans_cad.ui.lessons import LESSONS
tool, tut = plugin.tool, plugin.tutorial_dock
# sin pantalla el lienzo mide unos pocos píxeles: se simula uno de 900 de ancho para las tolerancias
plugin.canvas.mapUnitsPerPixel = lambda: plugin.canvas.extent().width() / 900.0
log, errors = [], []
eng.message.connect(log.append)
QgsApplication.messageLog().messageReceived.connect(
    lambda *a: errors.append(str(a[0])) if 'Al cerrar' in str(a[0]) else None)
org = [0.0, 0.0]
old = set()


def prepare(n):
    """Pulsa «Preparar ejercicio» de la lección n y recuerda a dónde se trasladó."""
    global old
    i = next(i for i, L in enumerate(LESSONS) if L['title'].startswith('%d. ' % n))
    print('--- ' + LESSONS[i]['title'], flush=True)
    old = set(doc.used_insts())
    x0, y0, x1, _y1 = LESSONS[i]['prep']['box']
    ext = doc.extent()
    org[1] = math.floor((0.0 if ext.isNull() else ext.yMinimum()) - y0) if not ext.isNull() else -y0
    tut.go(i)
    tut._prepare()
    for _ in range(3000):
        app.processEvents()
        if not eng.script and eng.gen is None:
            break
    check(eng.gen is None and not eng.script, 'el ejercicio se dibuja y queda en «Comando:»')
    org[0] = tut._reserved[id(doc)] - x1
    print('     tolerancia de referencias: %.3f m' % tool.snap_tolerance())
    log.clear()


def move(x, y, ortho=False):
    plugin.settings.set('ORTHOMODE', ortho)
    p, code = tool.compute((x + org[0], y + org[1]))
    if code:
        print('     clic (%g, %g) -> %s (%.3f, %.3f)' % (x, y, code, p[0] - org[0], p[1] - org[1]))
    plugin.settings.set('ORTHOMODE', False)
    return p


def click(x, y, ortho=False):
    eng.input_point(move(x, y, ortho))


def t(*xs):
    for x in xs:
        eng.input_text(x)


def window(x0, y0, x1, y1):
    """Ventana de izquierda a derecha en «Designe objetos», e Intro."""
    t('V')
    eng.input_point((x0 + org[0], y0 + org[1]))
    eng.input_point((x1 + org[0], y1 + org[1]))
    t('')


def recs(tipo):
    live = doc.used_insts()
    return {i: r for i, r in U.records(doc).items() if i in live and i not in old and r['tipo'] == tipo}


def texts():
    return [e.a.get('texto') for e in doc.entities() if e.a.get('texto') and e.geom.boundingBox().xMinimum() > org[0] - 5]


def blocks():
    live = doc.used_insts()
    return [v for i, v in (doc.meta.get('inserciones') or {}).items() if i in live and i not in old]


def idle(m):
    check(eng.gen is None, '%s: el comando termina' % m)


def grip_drag(inst, at, to):
    """Clic en el elemento y arrastre del pinzamiento más cercano a `at`."""
    eng.set_selection([e for e in doc.by_attr('inst', inst)][:1])
    g = min(tool.grips, key=lambda g: math.hypot(g['pt'][0] - at[0] - org[0], g['pt'][1] - at[1] - org[1]))
    tool.hot = g
    tool.grip_mode = 0
    tool._apply_grip((to[0] + org[0], to[1] + org[1]))
    eng.set_selection([])


def shift(x, y, d):
    """DESPLAZA el objeto bajo (x, y), como lo explican las lecciones."""
    t('DESPLAZA')
    eng.input_point((x + org[0], y + org[1]))
    t('', '%g,%g' % (org[0], org[1]), d)


def rooms():
    """Superficies de los recintos que forman los muros del ejercicio, en orden."""
    ws = W.live_walls(doc, solids=True)
    out = {}
    for x in range(0, 33):
        for y in range(0, 25):
            r = W.room_at(ws, (org[0] + x / 4 + 0.13, org[1] + y / 4 + 0.13))
            if r:
                g = W.polygon(r)
                c = g.centroid().asPoint()
                out.setdefault((round(c.x(), 2), round(c.y(), 2)), round(g.area(), 2))
    return sorted(out.values())


# ---- 28
prepare(28)
t('TABIQUE')
click(4.05, 5.97)
click(3.9, 0.04, ortho=True)
t('')
t('TABIQUE')
click(4.03, 3.2)
click(7.98, 3.1, ortho=True)
t('')
idle('28')
check(len(recs('PARTITION')) == 2, 'dos tabiques')
check(len(rooms()) == 3, 'tres habitaciones: %s' % rooms())
second = next(i for i, r in recs('PARTITION').items() if abs(r['v'][0][1] - r['v'][-1][1]) < 0.01)
v = recs('PARTITION')[second]['v']
m = ((v[0][0] + v[-1][0]) / 2 - org[0], v[0][1] - org[1])
before = rooms()
shift(m[0] + 1, m[1] + 0.05, '@0,1')
check(rooms() == [7.27, 15.02, 22.67], 'al mover el tabique los encuentros se rehacen: %s' % rooms())

# ---- 29
prepare(29)
t('PUERTA', 'A', '0.8')
click(4.03, 2.6)
click(3.3, 2.4)
t('A', '0.9')
click(2.1, 0.02)
click(1.9, 0.8)
t('')
t('VENTANA', 'A', '1.5')
click(0.03, 3.1)
click(7.96, 2.9)
t('')
idle('29')
d = sorted(recs('DOOR').values(), key=lambda r: r['P']['ancho'])
check([r['P']['ancho'] for r in d] == [0.8, 0.9] and len(recs('WINDOW')) == 2, 'dos puertas y dos ventanas')
check({r['P']['ancho'] for r in recs('WINDOW').values()} == {1.5}, 'ventanas de 1.5 m')
check('0.8×2' in texts() and '0.9×2' in texts() and texts().count('1.5×1.2 a=0.9') == 2, 'rótulos %s' % texts())
check(len(rooms()) == 2, 'los recintos siguen cerrados %s' % rooms())

# ---- 30
prepare(30)
t('CUADROVANOS', 'D')
window(-1, -1, 9, 7)
t('')
click(11, 5)
idle('30')
tx = texts()
check(all(any((s or '').startswith(m + ' ') for s in tx) for m in ('P1', 'P2', 'V1', 'V2')), 'marcas en el plano')
row = [s for s in log if s.startswith(('P1', 'P2', 'V1', 'V2'))]
print('    ', row)
check([s.split()[-1] for s in row] == ['1', '1', '1', '2'] and '0.8×2' in row[0] and '0.9×2' in row[1]
      and '1×1.2' in row[2] and '1.5×1.2' in row[3], 'P1, P2, V1 y V2 con su cantidad')
check('TOTAL' in tx and '5' in tx, 'TOTAL 5')

# ---- 31
prepare(31)
t('RECINTO')
click(2, 3.2)
t('DORMITORIO')
click(6, 3.3)
t('ESTAR', '')
idle('31')
t('CUADRORECINTOS', 'D')
window(-1, -1, 9, 7)
click(11, 5)
tx = texts()
check(tx.count('22.67 m²') == 2 and '45.34' in tx, 'superficies y total: %s' % [s for s in tx if 'm²' in s or '45' in s])
shift(4.05, 1.5, '@0.5,0')
tx = texts()
check('25.59 m²' in tx and '19.74 m²' in tx, 'al mover el tabique cambian solas: %s' % [s for s in tx if 'm²' in s])
dr = [r for r in recs('DOOR').values() if r['P']['ancho'] == 0.8][0]
check(abs(dr['v'][0][0] - org[0] - 4.5) < 0.01, 'la puerta va con el tabique')

# ---- 32
prepare(32)
t('INODORO')
click(0.6, 0.35)
t('')
t('LAVAMANOS')
click(1.5, 0.3)
t('')
t('DUCHA')
click(0.6, 2.75)
t('')
t('MESON', 'J', 'I')
click(5.9, 0.1)
click(5.91, 2.9)
t('')
t('LAVAPLATOS')
click(5.7, 0.9)
t('')
t('COCINA')
click(5.7, 2.2)
t('')
idle('32')
bl = blocks()
check(len(bl) == 5, '5 artefactos (%d)' % len(bl))
print('    ', [{k: v for k, v in b.items() if k in ('bloque', 'ins', 'rot', 'x', 'y')} for b in bl][:5])
c = next(iter(recs('COUNTER').values()))
check(max(abs(v[0] - org[0] - 5.925) for v in c['v']) < 0.01, 'el mesón va por la cara del muro %s' % c['v'])
body = [e.geom.boundingBox() for i in recs('COUNTER') for e in doc.by_attr('inst', i)]
check(min(b.xMinimum() for b in body) < org[0] + 5.4, 'y queda hacia adentro')

# ---- 33
prepare(33)
t('ESCALERA', 'F', 'U', 'AL', '2.6')
click(0.02, 0.03)
click(0.2, 2, ortho=True)
click(1, 0.5)
idle('33')
check('SUBE 15 × 17.3 / 28' in texts(), 'rótulo %s' % texts())
check(any('cómoda' in s for s in log), 'avisa que es cómoda')
st = next(iter(recs('STAIR')))
bb = None
for e in doc.by_attr('inst', st):
    if e.kind != 'TEXT':
        b = e.geom.boundingBox()
        bb = b if bb is None else (bb.combineExtentWith(b) or bb)
print('     caja', [round(v, 3) for v in (bb.xMinimum() - org[0], bb.yMinimum() - org[1], bb.xMaximum() - org[0], bb.yMaximum() - org[1])])
check(abs(bb.xMinimum() - org[0] + 0.5) < 1e-6 and abs(bb.xMaximum() - org[0] - 1.6) < 1e-6 and abs(bb.yMaximum() - org[1] - 2.96) < 1e-6, 'cabe en su caja')

# ---- 34
prepare(34)
t('CENTROLUZ')
click(2, 1.5)
t('')
t('INTERRUPTOR')
click(1.35, 0.2)
t('')
t('CANALIZACION')
click(1.36, 0.12)
click(2.02, 1.49)
t('')
t('AGUAFRIA')
click(0.1, 2.9)
click(2, 2.85)
t('')
t('DESAGUE')
click(3.2, 2.75)
click(3.97, 2.2)
t('')
idle('34')
tx = texts()
check(all(s in tx for s in ('C1 3 cond. Ø20', 'AF PPR Ø20', 'PVC Ø110 i=2%')), 'rótulos %s' % tx)

# ---- 35
prepare(35)
t('MALLAEJES', '4 4 3', '3 4', '', 'S')
click(0, 0)
idle('35')
tx = texts()
check(len(recs('GRIDLINE')) == 7 and all(s in tx for s in ('1', '2', '3', '4', 'A', 'B', 'C')), 'siete ejes')
check(len(recs('COLUMN')) == 12 and 'P1 30/30' in tx and 'P12 30/30' in tx, 'doce pilares %s' % sorted(tx))

# ---- 36
prepare(36)
t('MUROHORMIGON')
click(0.04, 0.03)
click(-0.03, 3.96)
t('')
t('VIGA')
click(0.03, 4.04)
click(5.96, 3.98)
t('')
t('')
click(0.03, -0.04)
click(5.96, 0.03)
t('')
t('LOSA', 'R')
click(0.03, -0.03)
click(6.04, 4.02)
idle('36')
tx = texts()
check('V1 20/50' in tx and 'V2 20/50' in tx and 'L1 e=15' in tx, 'rótulos %s' % tx)
for r in list(recs('BEAM').values()) + list(recs('RCWALL').values()) + list(recs('SLAB').values()):
    check(all(min(abs(v[0] - org[0] - x) for x in (0, 6)) < 1e-6 and min(abs(v[1] - org[1] - y) for y in (0, 4)) < 1e-6
              for v in r['v']), '%s va de centro a centro de pilar %s' % (r['tipo'], [[round(v[0] - org[0], 3), round(v[1] - org[1], 3)] for v in r['v']]))

# ---- 37
prepare(37)
t('ZAPATA')
click(0.03, 0.04)
click(4.97, -0.03)
t('')
t('CIMIENTO')
click(0.04, 4.03)
click(4.97, 3.98)
t('')
t('ENFIERRADURA', 'DI', '12', 'CA', '4')
click(0.5, 2)
tool.last_map = None
tool._update_motion((3 + org[0], 2.02 + org[1]))
t('3.2')
t('')
t('SECCIONHA')
click(7, 1)
t('')
idle('37')
tx = texts()
check(any(s.startswith('Z1 120×120×40') for s in tx) and 'C.C. 50×60' in tx and '4Ø12 L=320' in tx, 'rótulos %s' % tx)
check(len(recs('RCSECTION')) == 1, 'la sección')
for r in recs('FOOTING').values():
    check(min(abs(r['v'][0][0] - org[0] - x) for x in (0, 5)) < 1e-6 and abs(r['v'][0][1] - org[1]) < 1e-6, 'zapata centrada en el pilar')
# ---- 41 (los clics sobre el número se comprueban en test_dimnumber.py)
prepare(41)
nums = [e for e in doc.entities() if e.kind == 'DIMTEXT' and e.a['inst'] not in old]
check([e.a['texto'] for e in nums] == ['60.00'], 'la cota del ejercicio dice 60.00')
eng.input_selection(nums, 'pick')
check([e.kind for e in eng.selection] == ['DIMTEXT'], 'su número se designa solo')
eng.set_selection([])


def mine(kind):
    return [e for e in doc.entities() if e.kind == kind and e.a['inst'] not in old]


def feed(*xs):
    for x in xs:
        plugin.cmdline._submit(x)


def pick(ents):
    eng.input_selection(ents, 'window')
    feed('')


# ---- 42
prepare(42)
walls = [e for e in doc.entities() if e.a['inst'] not in old and e.a['capa'] in ('URB-MUROS', 'VIV-TABIQUES')]
feed('ACOTARPLANTA', 'D')
pick(walls)
feed('', '1:50')
got = sorted(round(e.d['val'], 2) for e in mine('DIM'))
check(eng.gen is None and got.count(8.15) == 2 and got.count(6.15) == 2, 'cuatro fachadas con su total: %s' % got)

# ---- 43
prepare(43)
heads = mine('DIM')
small = [e for e in heads if abs(e.d['val'] - 0.15) < 1e-6]
rest = [e for e in heads if e not in small]
check(len(small) == 6 and len(rest) == 2, 'seis cotas chicas y dos que se cruzan')


def boxes():
    b = [__import__('qplans_cad.core.entities', fromlist=['x']).outline_geom(e).buffer(-0.005, 1)
         for e in mine('DIMTEXT') if e.a['texto'] == '0.15']
    return sum(b[i].intersects(b[j]) for i in range(len(b)) for j in range(i))


check(boxes() > 0, 'al empezar se enciman')
feed('ORDENARCOTAS')
pick(small)
check(boxes() == 0, 'ordenadas, ninguna se encima')
feed('INTERRUPCIONCOTA', '')
pick([e for e in mine('DIM') if e.d['val'] > 1])
check(sum(len(e.d.get('cortes') or []) for e in mine('DIM')) == 2, 'dos cruces abiertos')

# ---- 44
prepare(44)
feed('PLANTILLACAPAS', 'V')
check([doc.cad_layer(n)['grosor'] for n in ('URB-MUROS', 'VIV-MUEBLES', 'VIV-COTAS')] == [0.5, 0.13, 0.1], 'grosores de la lección')
feed('PLANTILLACAPAS', '')
check(eng.gen is None, 'también con Dibujo')

# ---- 45 (la lámina se comprueba en test_planos.py)
prepare(45)
from qplans_cad.commands.output import legend_rows
from qgis.core import QgsRectangle
rows = [r[0] for r in legend_rows(doc, QgsRectangle(org[0] - 1, org[1] - 1, org[0] + 9, org[1] + 7))]
check({'Muros', 'Tabiques', 'Puertas', 'Ventanas'} <= set(rows), 'simbología de la lección: %s' % rows)
check(not errors, 'sin errores de los ganchos %s' % errors[:2])
print('fallas: %d' % fails)
sys.stdout.flush()
os._exit(1 if fails else 0)
