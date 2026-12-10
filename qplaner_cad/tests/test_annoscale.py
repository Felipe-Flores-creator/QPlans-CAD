"""Escala de anotación y objetos anotativos.

Ejecutar con: python-qgis.bat tests/test_annoscale.py  (QT_QPA_PLATFORM=offscreen)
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
from qplaner_cad.core import anno as A
from qplaner_cad.core import entities as E
from qplaner_cad.commands import COMMANDS, INFO
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)

check(A.scale_factor('1:500') == 500 and A.scale_factor('2:1') == 0.5 and A.scale_factor('500') == 500,
      'lee escalas 1:500, 2:1 y 500')
check(A.scale_factor('abc') is None and A.scale_factor('1:0') is None, 'rechaza escalas no válidas')
check(A.scale_text(500) == '1:500' and A.scale_text(0.5) == '2:1', 'escribe escalas')

plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
check(COMMANDS['OBJECTSCALE'].status != INFO and COMMANDS['ANNORESET'].status != INFO, 'comandos anotativos reales')
eng = plugin.engine
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'anno.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
errors = []
eng.message.connect(lambda m: errors.append(m) if m.startswith('Error') or 'Traceback' in m else None)


def t(*xs):
    for x in xs:
        eng.input_text(x)


def texts():
    return [e for e in doc.entities(visible_only=False) if e.kind == 'TEXT' and not e.a.get('inst')]


def text_at(x, y):
    return next(e for e in texts() if abs(E.point_of(e.geom)[0] - x) < 1e-6 and abs(E.point_of(e.geom)[1] - y) < 1e-6)


def dim():
    return next(e for e in doc.entities(visible_only=False) if e.kind == 'DIM' and e.d.get('tipo'))


def leader_text():
    ld = next(e for e in doc.entities(visible_only=False) if e.kind == 'LEADER')
    return ld, next(e for e in doc.by_attr('inst', ld.a['inst']) if e.kind == 'MTEXT')


# texto normal (no anotativo)
t('TEXTO', '0,-10', '3', '0', 'fijo', '')
check(abs(text_at(0, -10).a['altura'] - 3.0) < 1e-9 and 'anno_k' not in text_at(0, -10).d, 'texto normal: 3 m, sin escala')

# escala 1:500 + anotativo
t('ESCALAANOTACION', '1:500')
check(doc.var('CANNOSCALE') == '1:500' and abs(float(doc.var('DIMSCALE')) - 0.5) < 1e-12,
      '1:500 -> 1 mm de papel = 0.5 m (DIMSCALE 0.5, no 500)')
t('ANOTATIVO')
check(int(doc.var('ANNOTATIVE')) == 1, 'ANOTATIVO activado')
check(plugin.annoscale_btn.text() == '▲ 1:500', 'la barra de estado muestra la escala y el modo anotativo')
t('TEXTO', '0,0', '2.5', '0', 'anotativo', '')
tx = text_at(0, 0)
check(abs(tx.a['altura'] - 1.25) < 1e-9 and abs(tx.d.get('anno_k') - 0.5) < 1e-12, 'texto de 2.5 mm a 1:500 = 1.25 m')

t('LINEA', '0,10', '20,10', '')
t('ACOLINEAL', '0,10', '20,10', '10,14')
d = dim()
check(abs(d.d['anno_k'] - 0.5) < 1e-12 and abs(d.d['st']['txt'] - 1.25) < 1e-9, 'cota anotativa: texto de 1.25 m')

t('DIRECTRIZM', '30,0', '35,5', 'nota')
ld, lt = leader_text()
check(abs(ld.d['anno_k'] - 0.5) < 1e-12 and abs(lt.a['altura'] - 1.25) < 1e-9, 'directriz anotativa')

# cambiar a 1:1000: todo se duplica (menos el texto fijo)
n_before = doc.count()
t('ESCALAANOTACION', '1:1000')
check(abs(text_at(0, 0).a['altura'] - 2.5) < 1e-9, 'el texto anotativo pasa a 2.5 m')
check(abs(dim().d['st']['txt'] - 2.5) < 1e-9 and abs(dim().d['val'] - 20) < 1e-9, 'la cota también, y sigue midiendo 20')
ld, lt = leader_text()
check(abs(lt.a['altura'] - 2.5) < 1e-9 and abs(ld.d['asz'] - 2.5) < 1e-9, 'la directriz también (texto y flecha)')
check(abs(text_at(0, -10).a['altura'] - 3.0) < 1e-9, 'el texto no anotativo no cambia')
check(doc.count() == n_before, 'no se duplicaron objetos')
check(set(dim().d.get('assoc') or {}) == {'p1', 'p2'}, 'la cota sigue asociada a la línea')

t('U')
check(doc.var('CANNOSCALE') == '1:500' and abs(text_at(0, 0).a['altura'] - 1.25) < 1e-9
      and abs(dim().d['st']['txt'] - 1.25) < 1e-9, 'un solo deshacer devuelve escala y tamaños')

# ESCALAOBJETO: quitar y agregar
eng.set_selection([text_at(0, 0)])
t('ESCALAOBJETO', 'Q')
eng.set_selection([text_at(0, -10)])
t('ESCALAOBJETO', 'A')
t('ESCALAANOTACION', '1:250')
check(abs(text_at(0, 0).a['altura'] - 1.25) < 1e-9, 'Quitar: el texto queda con tamaño fijo')
check(abs(text_at(0, -10).a['altura'] - 1.5) < 1e-9, 'Agregar: el texto fijo de 3 m (a 1:500) pasa a 1.5 m a 1:250')

# TRAZAR a escala fija ajusta la escala de anotación
from qplaner_cad.commands.output import sync_annotation_scale
from qplaner_cad.engine.engine import CommandContext
doc.begin('PRUEBA')
sync_annotation_scale(CommandContext(eng, 'PLOT'), {'escala': '1:2000'})
doc.end()
check(doc.var('CANNOSCALE') == '1:2000' and abs(dim().d['st']['txt'] - 5.0) < 1e-9, 'trazado 1:2000: anotación a 1:2000')
sync_annotation_scale(CommandContext(eng, 'PLOT'), {'escala': 'Ajustar'})
check(doc.var('CANNOSCALE') == '1:2000', 'trazado Ajustar (sin escala): no cambia nada')

# ACTUALIZARANOTATIVOS no rompe nada si ya está al día
t('ACTUALIZARANOTATIVOS')
check(abs(dim().d['st']['txt'] - 5.0) < 1e-9, 'ACTUALIZARANOTATIVOS deja todo igual si ya coincide')

t('ANOTATIVO')
t('TEXTO', '0,50', '2', '0', 'otra vez fijo', '')
check('anno_k' not in text_at(0, 50).d and abs(text_at(0, 50).a['altura'] - 2.0) < 1e-9, 'ANOTATIVO apagado: tamaño fijo')
t('ESCALAANOTACION', 'x:y')
check(doc.var('CANNOSCALE') == '1:2000', 'escala no válida: se rechaza sin cambiar nada')

check(not errors, 'sin errores: %s' % errors[:3])
plugin.unload()
print('\n%s' % ('TODO OK' if not fails else '%d FALLOS' % fails))
sys.exit(1 if fails else 0)
