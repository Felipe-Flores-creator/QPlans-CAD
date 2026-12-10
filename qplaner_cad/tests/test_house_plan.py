"""Casas y edificios de planta libre (polígono).

Ejecutar con: python-qgis.bat tests/test_house_plan.py  (QT_QPA_PLATFORM=offscreen)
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
from qplaner_cad.commands import urban as U
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'casas.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
errors = []
msgs = []
eng.message.connect(lambda m: (msgs.append(m), errors.append(m) if m.startswith('Error') else None))


def t(*xs):
    for x in xs:
        eng.input_text(x)


def clear():
    eng.cancel()
    ents = list(doc.entities(visible_only=False))
    if ents:
        doc.delete(ents)
    doc.set_meta('urbanos', {}, undo=False)
    doc.undo_stack = []


def plans(tipo='HOUSE'):
    return [(k, r) for k, r in (doc.meta.get('urbanos') or {}).items() if r['tipo'] == tipo and r.get('forma') == 'planta']


def area(r):
    return abs(G.polygon_area([tuple(v[:2]) for v in r['v']]))


L_SHAPE = ['0,0', '10,0', '10,4', '4,4', '4,10', '0,10']

# ---- casa en L dibujada como polígono (Intro cierra)
clear()
t('CASA', 'P', *L_SHAPE)
t('')
ps = plans()
check(len(ps) == 1 and len(ps[0][1]['v']) == 6, 'casa en L con 6 vértices (%s)' % [len(r['v']) for _, r in ps])
check(bool(ps) and abs(area(ps[0][1]) - 64) < 1e-9, 'la casa en L mide 64 m²')
inst = ps[0][0] if ps else None
parts = doc.by_attr('inst', inst) if inst else []
kinds = sorted(e.kind for e in parts)
pats = sorted(e.a.get('patron') for e in parts if e.kind == 'HATCH')
check(kinds == ['HATCH', 'HATCH', 'PLINE'] and pats == ['ANSI31', 'SOLID'],
      'queda con relleno, achurado y contorno (%s %s)' % (kinds, pats))
check(all(e.a['capa'] == 'URB-EDIFICACION' for e in parts), 'en la capa URB-EDIFICACION')

# ---- clic en el primer vértice cierra la planta
clear()
t('CASA', 'P', '0,0', '8,0', '8,6', '0,6', '0,0')
ps = plans()
check(len(ps) == 1 and len(ps[0][1]['v']) == 4 and eng.gen is None, 'clic en el primer vértice cierra la casa')

# ---- deshacer la casa la quita por completo
t('U')
check(not doc.count(), 'U deshace la casa (%d objetos)' % doc.count())

# ---- lados que se cruzan: no se crea
clear()
msgs.clear()
t('CASA', 'P', '0,0', '10,10', '10,0', '0,10', '')
check(not plans() and not doc.count(), 'una planta con lados cruzados no se crea')
check(any('no pueden cruzarse' in m for m in msgs), 'y se avisa por qué')

# ---- Objeto: convierte un contorno cerrado en casa
clear()
t('RECTANG', '0,0', '12,7')
t('CASA', 'O')
eng.input_entity_at((6, 0))
ps = plans()
check(len(ps) == 1 and abs(area(ps[0][1]) - 84) < 1e-9, 'el rectángulo se convierte en casa de 84 m²')
check(not [e for e in doc.entities() if not e.a.get('inst')], 'el contorno original se reemplaza')

# ---- pinzamientos: mover un vértice y agregar uno en un lado
clear()
t('CASA', 'P', '0,0', '10,0', '10,10', '0,10', '')
inst, rec = plans()[0]
ent = doc.by_attr('inst', inst)[0]
gr = U.grips(doc, inst, rec)
tags = sorted({g[2][0] for g in gr})
check(tags == ['ins', 'm', 'v'], 'pinzamientos de vértice, de lado y de centro (%s)' % tags)
doc.begin('PINZ')
from qplaner_cad.engine.engine import CommandContext
cctx = CommandContext(eng, 'PINZ')
U.grip_edit(cctx, ent, ('v', 2), (14, 12), (10, 10))
inst2, rec2 = plans()[0]
check(rec2['v'][2][:2] == [14, 12], 'el pinzamiento de vértice lo mueve (%s)' % rec2['v'][2][:2])
ent = doc.by_attr('inst', inst)[0]
U.grip_edit(cctx, ent, ('ins', 0), (5, -3), (5, 0))
rec3 = plans()[0][1]
check(len(rec3['v']) == 5 and rec3['v'][1][:2] == [5, -3], 'el pinzamiento de lado agrega un vértice')
doc.end()

# ---- RECORTEJUSTO parte una casa en L en dos casas
clear()
t('CASA', 'P', *L_SHAPE)
t('')
t('RECORTEJUSTO', '2,-1', '2,11', '')
ps = plans()
check(len(ps) == 2 and abs(sum(area(r) for _, r in ps) - 64) < 1e-6,
      'RECORTEJUSTO deja dos casas que suman 64 m² (%s)' % [round(area(r), 3) for _, r in ps])

# ---- COPIA: la copia sigue siendo casa de planta libre
clear()
t('CASA', 'P', *L_SHAPE)
t('')
inst = plans()[0][0]
eng.set_selection(doc.by_attr('inst', inst))
t('COPIA', '0,0', '30,0', '')
ps = plans()
check(len(ps) == 2 and any(min(v[0] for v in r['v']) == 30 for _, r in ps), 'la copia es otra casa de planta libre')

# ---- doble clic / EDITARURBANO sobre una planta libre informa sin error
errors.clear()
t('EDITARURBANO')
eng.input_entity_at((2, 0))
check(not errors and eng.gen is None, 'EDITARURBANO informa la planta libre (%s)' % errors)

# ---- edificio de planta libre (opción Polígono)
clear()
t('EDIFICIO', 'P', *L_SHAPE)
t('')
pb = plans('BUILDING')
check(len(pb) == 1 and abs(area(pb[0][1]) - 64) < 1e-9, 'edificio de planta libre')

# ---- el modo rectángulo sigue funcionando
clear()
t('CASA', '0,0', '10,0', '')
rects = [r for r in (doc.meta.get('urbanos') or {}).values() if r['tipo'] == 'HOUSE' and not r.get('forma')]
check(len(rects) == 1 and abs(rects[0]['P']['fondo']) == 10, 'CASA › Rectángulo sigue creando la casa de fachada y fondo')

check(len(rects) == 1 and rects[0]['P'].get('techo') == 'Cuatro aguas', 'por defecto, techo a cuatro aguas como antes')

# ---- diseños de techo: cada uno dibuja algo distinto, sin errores
from qplaner_cad.commands import urban as U
seen = {}
for roof in U.ROOFS:
    clear()
    t('CASA', 'T', roof, '0,0', '12,0', '0,8')
    recs = [r for r in (doc.meta.get('urbanos') or {}).values() if r['tipo'] == 'HOUSE']
    ents = [e for e in doc.entities(visible_only=False) if e.a.get('inst')]
    ok = len(recs) == 1 and recs[0]['P']['techo'] == roof and len(ents) >= 2
    check(ok, 'techo %s: %d objetos' % (roof, len(ents)))
    seen[roof] = tuple(sorted((round(e.geom.length(), 3), round(e.geom.centroid().asPoint().x(), 3),
                               round(e.geom.centroid().asPoint().y(), 3)) for e in ents))
check(len(set(seen.values())) == len(U.ROOFS), 'los %d techos se dibujan distinto' % len(U.ROOFS))
check(doc.var('URB_HOUSE', {}).get('techo') == U.ROOFS[-1],
      'la casa siguiente recuerda el último techo elegido')

# ---- cambiar el techo de una casa existente con URBEDIT
clear()
t('CASA', 'T', 'Cuatro aguas', '0,0', '10,0', '')
k = next(iter(doc.meta['urbanos']))
eng.set_selection([])
t('URBEDIT')
eng.input_entity_at((0.0, 5.0))
t('T', 'Dos aguas', 'S')
check(doc.meta['urbanos'][k]['P']['techo'] == 'Dos aguas', 'URBEDIT › Techo cambia el diseño')
t('U')
check(doc.meta['urbanos'][k]['P']['techo'] == 'Cuatro aguas', 'deshacer vuelve al techo anterior')

# ---- registros antiguos sin 'techo' siguen dibujando cuatro aguas
cs = [(0, 0), (10, 0), (10, 6), (0, 6)]
old = U.roof_lines('HOUSE', {'fondo': 6.0}, cs)
check(len(old) == len(U._hip_roof(cs)), 'casas antiguas sin techo guardado: cuatro aguas')

check(not errors, 'sin errores: %s' % errors)
plugin.unload()
print('FALLOS: %d' % fails)
sys.exit(1 if fails else 0)
