"""Planos más completos: acotado automático, números que no se pisan, interrupción de cotas, cuadro de vanos que se
actualiza, plantilla de capas y lámina con norte, escala gráfica y simbología (lecciones 42 a 46).

Ejecutar con: python-qgis.bat tests/test_planos.py  (QT_QPA_PLATFORM=offscreen; LAMINA=ruta.png guarda la lámina)
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_smoke.py'), encoding='utf-8').read().split('# geometría de base')[0])
from qgis.core import (QgsApplication, QgsExpression, QgsExpressionContext, QgsExpressionContextScope, QgsGeometry,
                       QgsLayoutItemMap, QgsLayoutItemPicture, QgsLayoutItemScaleBar, QgsLayoutItemLabel)
from qplans_cad.core import entities as E, geom as G, styling
from qplans_cad.commands import dims as D, layertemplate as LT, output as O, urban as U, walls as W
from qplans_cad.engine.engine import CommandContext

fails, errors = 0, []
QgsApplication.messageLog().messageReceived.connect(
    lambda *a: errors.append(str(a[0])) if 'Al cerrar' in str(a[0]) else None)
eng.message.connect(lambda m: errors.append(m) if m.startswith('Error') else None)


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m, flush=True)
    if not c:
        fails += 1


def clear():
    eng.cancel()
    eng.set_selection([])
    ents = list(doc.entities(visible_only=False))
    if ents:
        doc.delete(ents)
    for k in ('urbanos', 'inserciones'):
        doc.set_meta(k, {}, undo=False)
    doc.undo_stack = []


def heads():
    return [e for e in doc.entities() if e.kind == 'DIM' and e.d.get('tipo')]


def numbers():
    return [e for e in doc.entities() if e.kind == 'DIMTEXT']


def vals(ang=None, y=None):
    """Medidas de las cotas en una dirección (grados), en orden."""
    out = []
    for h in heads():
        d = h.d
        if ang is not None and abs(math.degrees(d['ang']) - ang) > 1e-6:
            continue
        out.append(d)
    return out


def overlaps():
    b = [E.outline_geom(e).buffer(-0.005, 1) for e in numbers()]
    return sum(b[i].intersects(b[j]) for i in range(len(b)) for j in range(i))


def rows_of(ds):
    """Agrupa las cotas de una fachada por línea de cota: {posición: [medidas]}."""
    out = {}
    for d in ds:
        a = d['ang']
        n = G.perp((math.cos(a), math.sin(a)))
        out.setdefault(round(G.dot(tuple(d['pd']), n), 3), []).append(round(d['val'], 3))
    return out


def house(ang=0.0, ox=0.0, oy=0.0):
    """Casa de 9 × 6 m (a ejes) con un tabique interior, dos puertas y tres ventanas, girada ang grados."""
    a = math.radians(ang)

    def P(x, y):
        return '%.9f,%.9f' % (ox + x * math.cos(a) - y * math.sin(a), oy + x * math.sin(a) + y * math.cos(a))
    t('WALL', P(0, 0), P(9, 0), P(9, 6), P(0, 6), 'C')
    t('WALL', P(4, 0), P(4, 6), '')
    t('DOOR', 'A', '0.9', P(2, 0), P(2, 1), '')
    t('DOOR', 'A', '0.8', P(4, 3), P(5, 3), '')
    t('WINDOW', 'A', '1.5', P(6.5, 0), P(2, 6), P(6.5, 6), '')


# ---- número y flechas que no caben
clear()
t('DIMSCALE', '0.05') if 'DIMSCALE' in eng.commands else doc.set_var('DIMSCALE', 0.05)
t('DIMLINEAR', '0,0', '5,0', '2,-1')
t('DIMLINEAR', '10,0', '10.15,0', '10.07,-1')
n = {e.a['texto']: E.point_of(e.geom) for e in numbers()}
check(abs(n['5.00'][0] - 2.5) < 1e-9, 'si cabe, el número va al centro')
check(n['0.15'][0] > 10.15, 'si no cabe, sale a un costado (x = %.2f)' % n['0.15'][0])
small = next(h for h in heads() if abs(h.d['val'] - 0.15) < 1e-9)
arrows = [e for e in doc.by_attr('inst', small.a['inst']) if e.kind == 'DIMARROW']
xs = [p for e in arrows for p in (e.geom.boundingBox().xMinimum(), e.geom.boundingBox().xMaximum())]
check(min(xs) < 9.95 and max(xs) > 10.2, 'y las flechas apuntan desde afuera')
big = next(e for e in numbers() if e.a['texto'] == '5.00')
D.edit_number(CommandContext(eng, 'X'), big, altura=3.0)
big = next(e for e in numbers() if e.a['texto'] == '5.00')
check(abs(E.point_of(big.geom)[0] - 2.5) < 1e-9, 'agrandado a mano se queda en su lugar')

# ---- fondo del número y directriz
def halo():
    lb = doc.layers['pto'].labeling().settings()
    from qgis.core import QgsPalLayerSettings
    return lb.dataDefinedProperties().isActive(QgsPalLayerSettings.Property.BufferDraw)


check(halo(), 'el número lleva fondo')
t('SETVAR', 'DIMTFILL', '0')
check(not halo(), 'DIMTFILL = 0 lo quita al momento')
t('SETVAR', 'DIMTFILL', '1')
eng.set_selection([])
t('MLEADEREDIT')
eng.input_entity_at(E.outline_geom(arrows[0]).centroid().asPoint())
eng.cancel()
check(not errors, 'EDITDIRECTRIZM sobre la flecha de una cota no falla')

# ---- ORDENARCOTAS
clear()
doc.set_var('DIMFIT', 0)
for i in range(6):
    t('DIMLINEAR', '%s,0' % (i * 0.15), '%s,0' % ((i + 1) * 0.15), '0,-1')
doc.set_var('DIMFIT', 1)
before = overlaps()
measures = sorted(h.d['val'] for h in heads())
t('ORDENARCOTAS', 'T', '')
check(before > 0 and overlaps() == 0, 'seis cotas de 15 cm: %d encimados -> %d' % (before, overlaps()))
check(measures == sorted(h.d['val'] for h in heads()), 'las medidas no cambian')
t('ORDENARCOTAS', 'T', '')
check(overlaps() == 0 and len(heads()) == 6, 'repetirlo no las desordena')
t('U')
check(overlaps() == before, 'se deshace')

# ---- INTERRUPCIÓNCOTA
clear()
t('DIMLINEAR', '0,0', '4,0', '2,-3')
t('DIMLINEAR', '-1,-1', '6,-1', '2,-1.6')
whole = {h.a['inst']: h.geom.length() for h in heads()}
t('INTERRUPCIONCOTA', '', 'T', '')
cut = {h.a['inst']: h.geom.length() for h in heads()}
check(sum(cut[i] < whole[i] - 1e-6 for i in whole) == 1 and sum(len(h.d.get('cortes') or []) for h in heads()) == 2,
      'dos cruces abiertos, solo en una de las dos cotas')
t('MOVE', 'T', '', '0,0', '10,10')
check(all(abs(h.geom.length() - cut[h.a['inst']]) < 1e-6 for h in heads()), 'los huecos se mueven con la cota')
h = next(h for h in heads() if h.d.get('cortes'))
D.rebuild(CommandContext(eng, 'X'), h, override='<> m')
check(abs(next(x for x in heads() if x.d.get('cortes')).geom.length() - cut[h.a['inst']]) < 1e-6 and
      sum(len(x.d.get('cortes') or []) for x in heads()) == 2, 'y se conservan al editarla')
t('INTERRUPCIONCOTA', 'Q', 'T', '')
check(not any(h.d.get('cortes') for h in heads()), 'Quitar las cierra')

# ---- ACOTARPLANTA
clear()
house()
t('ACOTARPLANTA', '', '', '1:50')
check(abs(doc.var('DIMSCALE') - 0.05) < 1e-9, 'escala 1:50')
south = rows_of([d for d in vals(0.0) if d['pd'][1] < 0])
check(len(south) == 3, 'tres líneas de cota abajo (%s)' % south)
lines = [south[k] for k in sorted(south, reverse=True)]
check(lines[0] == [1.625, 0.9, 3.3, 1.5, 1.825], 'vanos: %s' % lines[0])
check(lines[1] == [4.0, 5.0], 'ejes: %s' % lines[1])
check(lines[2] == [9.15], 'total por fuera: %s' % lines[2])
check(abs(sum(lines[0]) - 9.15) < 1e-6, 'la suma de los vanos da el total')
north = rows_of([d for d in vals(180.0)])
check(sorted(map(len, north.values())) == [1, 2, 5], 'arriba también (%s)' % north)
east = rows_of([d for d in vals(90.0)])
check(sorted(map(len, east.values())) == [1, 1], 'a la derecha no hay vanos: ejes y total (%s)' % east)
check(not any(0.7 < d['val'] < 0.81 for h in heads() for d in [h.d]), 'la puerta interior no aparece en las fachadas')
check(overlaps() == 0, 'ningún número encimado')
check({h.a['capa'] for h in heads()} == {'VIV-COTAS'}, 'van en su capa')
n = len(heads())
t('ACOTARPLANTA', '', '', '')
check(len(heads()) == n, 'repetirlo reemplaza (%d cotas)' % len(heads()))
t('U')
check(len(heads()) == n, 'y se deshace de una vez')
t('DIMLINEAR', '0,1', '4,1', '2,2')
t('ACOTARPLANTA', '', 'I', '')
check(any(not h.d.get('auto') for h in heads()) and len(heads()) == 1 + 8 + 2, 'solo inferior e izquierda; las hechas a mano quedan (%d)' % len(heads()))

for ang in (30.0, -20.0):
    clear()
    house(ang, 350000, 6300000)
    t('ACOTARPLANTA', '', '', '1:50')
    got = sorted(round(h.d['val'], 3) for h in heads())
    check(got.count(9.15) == 2 and got.count(6.15) == 2 and got.count(0.9) == 1 and got.count(1.5) == 3,
          'casa girada %g° en coordenadas UTM: mismas medidas (%d cotas)' % (ang, len(got)))
clear()
t('WALL', '0,0', '10,0', '10,4', '4,4', '4,8', '0,8', 'C')
t('ACOTARPLANTA', '', '', '1:50')
top = rows_of(vals(180.0))
check([4.15, 6.0] in [sorted(v) for v in top.values()], 'planta en L: acota el quiebre de la fachada (%s)' % top)
clear()
t('ACOTARPLANTA')
check(eng.gen is None and not heads(), 'sin muros avisa y termina')

# ---- cuadro de vanos al día
clear()
house()
t('CUADROVANOS', '', 'C', '0,-8')


def table():
    return next(e for e in doc.entities() if e.kind == 'TABLE' and e.d.get('cells'))


def total():
    return sum(int(r[6]) for r in table().d['cells'][2:-1])


check(total() == 5, 'el cuadro cuenta 5')
t('WINDOW', 'A', '0.6', '9,3', '')
cells = table().d['cells']
check(total() == 6 and any(r[3] == '0.6' for r in cells), 'una ventana nueva entra sola al cuadro')
marks = [r['P'].get('marca') for r in W.live_openings(doc).values()]
check(all(marks) and {r[0] for r in cells[2:-1]} == set(marks), 'y queda marcada en el plano %s' % sorted(marks))
t('U')
check(total() == 5 and len(W.live_openings(doc)) == 5, 'un deshacer quita ventana y fila')
d = next(i for i, r in W.live_openings(doc).items() if r['tipo'] == 'DOOR')
eng.set_selection(doc.by_attr('inst', d))
t('ERASE')
check(total() == 4, 'al borrar una puerta baja el total')
eng.set_selection([])

# ---- plantilla de capas
clear()
t('WALL', '0,0', '5,0', '')
check(doc.cad_layer('URB-MUROS')['grosor'] == 0.5, 'la capa de muros nace con 0.50 mm')
doc.ensure_layer('A-MUROS EXISTENTES'); doc.ensure_layer('Cotas generales'); doc.ensure_layer('XYZ')
doc.update_layer('URB-MUROS', grosor=0.25)
color = doc.cad_layer('URB-MUROS')['color']
msgs.clear()
t('PLANTILLACAPAS', '')
g = {l['nombre']: l['grosor'] for l in doc.cad_layers()}
check((g['URB-MUROS'], g['A-MUROS EXISTENTES'], g['Cotas generales'], g['XYZ']) == (0.5, 0.5, 0.1, 0.25), 'grosores por nombre')
check(doc.cad_layer('URB-MUROS')['color'] == color and any('XYZ' in m for m in msgs), 'no cambia colores y avisa lo que no reconoce')
t('U')
check(doc.cad_layer('URB-MUROS')['grosor'] == 0.25, 'se deshace')
t('PLANTILLACAPAS', 'E')
check(doc.cad_layer('EST-PILARES')['grosor'] == 0.6, 'Estructura crea sus capas')
check(set(U.LAYERS) - {'PERFILES', 'MANTENCION'} - set(LT.STANDARD) == set() or
      not [n for n in U.LAYERS if n[:4] in ('URB-', 'VIV-', 'EST-', 'HID-', 'ELE-') and n not in LT.STANDARD],
      'todas las capas de elementos están en la plantilla')

# ---- en papel: grosores finos reales y blanco como negro
lyr = doc.layers['lin']


def on(expr, layout, feat):
    c = QgsExpressionContext()
    s = QgsExpressionContextScope()
    if layout:
        s.setVariable('layout_name', 'x')
    c.appendScope(s)
    c.setFields(lyr.fields())
    c.setFeature(feat)
    ex = QgsExpression(expr)
    v = ex.evaluate(c)
    assert not ex.hasEvalError() and not ex.hasParserError(), ex.evalErrorString() + ex.parserErrorString()
    return v


clear()
doc.set_meta('capa_actual', '0', undo=False)
t('L', '0,0', '5,0', '')
doc.update_layer('0', grosor=0.13, color='#ffffff')
f = next(lyr.getFeatures())
check(on(styling.width_expr(doc), True, f) == 0.13 and on(styling.width_expr(doc), False, f) == 0, 'grosor fino: 0.13 mm en papel')
check(str(on(styling.color_expr(doc), True, f)).startswith('0,0,0') and
      str(on(styling.color_expr(doc), False, f)).startswith('255,255,255'), 'el blanco se imprime negro')

# ---- lámina
clear()
house()
t('COLDWATER', '0.3,5.5', '8,5.5', '')
t('ACOTARPLANTA', '', '', '1:50')
ctx = CommandContext(eng, 'PLOT')
st = O.page_settings(doc)
st['escala'] = '1:50'
lay, mp = O.build_layout(ctx, st)
its = lay.items()
pic = [i for i in its if isinstance(i, QgsLayoutItemPicture)]
bar = [i for i in its if isinstance(i, QgsLayoutItemScaleBar)]
txt = [i.text() for i in its if isinstance(i, QgsLayoutItemLabel)]
check(len(pic) == 1 and os.path.exists(pic[0].picturePath()) and pic[0].linkedMap() is mp, 'norte vinculado al mapa')
check(len(bar) == 1 and bar[0].linkedMap() is mp and bar[0].unitsPerSegment() == 0.5,
      'escala gráfica de %g m por tramo' % bar[0].unitsPerSegment())
r = bar[0].rectWithFrame()
check(bar[0].pos().x() + r.width() <= 420 - 10 + 0.5, 'la escala gráfica cabe en la columna')
check({'Muros', 'Puertas', 'Ventanas', 'Agua fría'} <= set(txt) and 'Cotas' not in txt, 'simbología: %s' % txt[-8:])
check(abs(mp.scale() - 50) < 0.5, 'el mapa sigue a 1:50 (%.2f)' % mp.scale())
mr = mp.pos().x() + mp.rect().width()
check(all(i.pos().x() >= mr - 0.01 for i in pic + bar), 'la columna no tapa el dibujo')
out = os.environ.get('LAMINA') or os.path.join(tempfile.mkdtemp(), 'lamina.png')
st['dpi'] = 130
check(O.export_layout(ctx, lay, out, st) and os.path.getsize(out) > 5000, 'la lámina se exporta')
msgs.clear()
O.build_layout(ctx, dict(st, papel='A4', escala='1:20'))
check(any('no cabe entero' in m for m in msgs), 'avisa si el dibujo no cabe a esa escala')
lay2, mp2 = O.build_layout(ctx, dict(st, norte=False, grafica=False, leyenda=False))
check(abs(mp2.rect().width() - 400) < 0.01, 'sin las tres opciones, el mapa ocupa todo el ancho')
check(O.nice_step(0.9) == 0.5 and O.nice_step(37) == 20 and O.nice_step(1) == 1, 'tramos redondos')

check(not errors, 'sin errores %s' % errors[:3])
print('fallas: %d' % fails)
sys.stdout.flush()
os._exit(1 if fails else 0)
