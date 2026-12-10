"""Perfil del objeto (PERFILOBJETO, DIBUJARPERFIL y la paleta).

Ejecutar con: python-qgis.bat tests/test_profile.py  (QT_QPA_PLATFORM=offscreen)
"""
import datetime
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from qgis.testing import start_app
app = start_app()
from qgis.testing.mocked import get_iface
from qgis.core import QgsCoordinateReferenceSystem
from qgis.PyQt.QtCore import QPoint, QPointF, Qt
from qgis.PyQt.QtGui import QMouseEvent
from qgis.PyQt.QtWidgets import QApplication, QComboBox

iface = get_iface()
fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m)
    if not c:
        fails += 1


import qplaner_cad
from qplaner_cad.core import profiles as PR
from qplaner_cad.commands import profile as CP
from qplaner_cad.commands.urban import entities_of
sys.excepthook = lambda t, v, tb: traceback.print_exception(t, v, tb, file=sys.stdout)

# ------------------------------------------------------------------ modelo (sin interfaz)
for kind in PR.KINDS:
    rec = PR.default_record(kind)
    pcs = PR.build(rec)
    secs = PR.sections(kind, rec['P'])
    check(set(p['sec'] for p in pcs) <= set(secs), '%s: las piezas son secciones conocidas' % kind)
    check(all(len(p['poly']) >= 4 for p in pcs), '%s: cada pieza tiene contorno' % kind)
    x0, y0, x1, y1 = PR.extent(pcs)
    top = -y0 if kind in PR.UNDERGROUND else y1
    check(abs(top - rec['P']['altura']) < rec['P']['altura'] * 0.25 + 0.5, '%s: la altura del perfil es la del objeto' % kind)

rec = PR.default_record('STREETLIGHT')
pcs = PR.build(rec)
check(PR.hit(pcs, (0.0, 4.0)) == 'fuste', 'clic en el fuste del poste')
check(PR.hit(pcs, (0.0, -0.6)) == 'fundacion', 'clic bajo el suelo = fundación')
check(PR.hit(pcs, (0.9, 9.0 + 0.9 * 0.176), tol=0.1) == 'brazo', 'clic en el brazo (con tolerancia)')
check(PR.hit(pcs, (5.0, 5.0)) is None, 'clic en el aire = nada')

tree = PR.default_record('TREE')
check(PR.hit(PR.build(tree), (0.0, 1.0)) == 'tronco', 'árbol: clic bajo la copa = tronco')
check(PR.hit(PR.build(tree), (1.5, 6.5)) == 'copa', 'árbol: clic en el follaje = copa')
ax = PR.branch_axis(tree['P'], 0)
mid = ((ax[0][0] + ax[1][0]) / 2, (ax[0][1] + ax[1][1]) / 2)
check(PR.hit(PR.build(tree), mid) == 'rama1', 'árbol: la rama tapa a la copa')

tree['sec'] = {'copa': {'accion': 'Rebaje de copa', 'rebaje': 1.5},
               'rama2': {'accion': 'Retiro de rama'}, 'rama3': {'accion': 'Acortamiento', 'corte': 40},
               'tronco': {'accion': 'Revisar', 'nota': 'grieta'}}
check(len(PR.pending(tree)) == 4, 'cuatro acciones anotadas')
check(len(PR.marks(tree)) == 3, 'tres marcas de corte (rebaje, retiro, acortamiento)')
new, done = PR.apply_pruning(tree, datetime.date(2026, 12, 10))
check(abs(new['P']['altura'] - 6.5) < 1e-9, 'rebaje: 8 m -> 6.5 m')
check(new['P']['rf'][1] == 0.0 and abs(new['P']['rf'][2] - 0.4) < 1e-9, 'rama 2 retirada, rama 3 al 40 %')
check(PR.section_action(new, 'tronco') == 'Revisar', 'el estado del tronco no es poda: se conserva')
check(new['hist'] and new['hist'][0]['fecha'] == '2026-12-10' and len(done) == 3, 'historial con fecha')
check(PR.branch_axis(new['P'], 1) is None and 'rama2' not in {p['sec'] for p in PR.build(new)},
      'la rama retirada ya no se dibuja')
lift = PR.default_record('TREE')
lift['sec'] = {'copa': {'accion': 'Levantamiento de copa', 'despeje': 4.0}}
new, _ = PR.apply_pruning(lift)
check(new['P']['fuste'] == 4.0 and new['P']['rf'][0] == 0.0, 'levantamiento: sube la altura libre y quita ramas bajas')
odd = PR.normalize({'kind': 'TREE', 'P': {'ramas': 6, 'rf': [1.0]}, 'sec': {'rama9': {'accion': 'x'}}})
check(len(odd['P']['rf']) == 6 and 'rama9' not in odd['sec'], 'normalizar: ramas nuevas y secciones inexistentes')

# ------------------------------------------------------------------ en QGIS
plugin = qplaner_cad.classFactory(iface)
plugin.initGui()
eng = plugin.engine
doc = plugin.new_document(os.path.join(tempfile.mkdtemp(), 'perfil.gpkg'), QgsCoordinateReferenceSystem('EPSG:32719'))
plugin.activate()
errors = []
eng.message.connect(lambda m: errors.append(m) if m.startswith('Error') or 'Traceback' in m else None)


def t(*xs):
    for x in xs:
        eng.input_text(x)


def pump():
    for _ in range(3):
        QApplication.processEvents()


t('ARBOL', '100,100', '')
t('POSTE', '120,100', '')
t('LINEA', '0,0', '10,0', '')
ins = doc.meta.get('inserciones') or {}
tree_inst = next(k for k, v in ins.items() if v['name'] == 'URB_ARBOL')
pole_inst = next(k for k, v in ins.items() if v['name'] == 'URB_POSTE')
line = next(e for e in doc.entities(visible_only=False) if e.kind == 'LINE')
check(CP.profile_inst(doc, line) is None, 'una línea no tiene perfil')
check(CP.profile_inst(doc, entities_of(doc, tree_inst)[0]) == tree_inst, 'el árbol sí')
check(abs(CP.get_record(doc, tree_inst)['P']['copa'] - 4.0) < 1e-6, 'la copa del perfil sale de la planta (4 m)')

# PERFILOBJETO con selección previa
eng.set_selection(entities_of(doc, pole_inst))
t('PERFILOBJETO')
pump()
panel = plugin.profile_dock
check(not panel.isHidden() and panel.inst == pole_inst, 'PERFILOBJETO abre la paleta con el poste')
check(panel.rec['kind'] == 'STREETLIGHT', 'ficha de poste de luminaria')
check(eng.gen is None, 'el comando terminó')

# PERFILOBJETO designando
eng.set_selection([])
t('POB')
check(eng.gen is not None, 'sin selección pide designar')
eng.input_entity_at((100.0, 100.0))
pump()
check(panel.inst == tree_inst, 'designar el árbol cambia la paleta')

# clic en el dibujo del perfil -> sección
panel.resize(320, 700)
panel.view.resize(300, 380)
panel.view._xf = panel.view._transform()
px = panel.view._to_px((0.0, 1.0))
ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(px), QPointF(px), Qt.MouseButton.LeftButton,
                 Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
panel.view.mousePressEvent(ev)
pump()
check(panel.sid == 'tronco', 'clic en el perfil designa el tronco')
check(panel.box.title() == 'Sección: Tronco', 'el formulario muestra la sección')

# cambiar la copa desde el perfil -> cambia la planta; deshacer vuelve
panel.select_section('copa')
pump()
w = panel._widgets['copa']
w.setValue(6.0)
pump()
check(abs(doc.meta['inserciones'][tree_inst]['sx'] - 1.5) < 1e-6, 'copa 6 m -> el símbolo de planta escala 1.5')
check(abs(CP.get_record(doc, tree_inst)['P']['copa'] - 6.0) < 1e-6, 'y el perfil la conserva')
check(len(entities_of(doc, tree_inst)) > 0, 'el árbol sigue en la planta')
t('U')
pump()
check(abs(doc.meta['inserciones'][tree_inst]['sx'] - 1.0) < 1e-6, 'deshacer devuelve la copa de 4 m')

# anotar una poda y aplicarla
panel.select_section('copa')
pump()
cb = panel._widgets['#accion']
cb.setCurrentText('Rebaje de copa')
pump()
check(PR.section_action(CP.get_record(doc, tree_inst), 'copa') == 'Rebaje de copa', 'poda anotada')
check('#valor' in panel._widgets, 'el rebaje pide cuántos metros')
panel._widgets['#valor'].setValue(2.0)
pump()
check(panel.apply_btn.isEnabled(), 'Aplicar poda habilitado')
panel._apply_pruning()
pump()
r = CP.get_record(doc, tree_inst)
check(abs(r['P']['altura'] - 6.0) < 1e-6 and not PR.pending(r) and r['hist'], 'poda aplicada: altura 6 m e historial')
check(not panel.apply_btn.isEnabled(), 'sin podas pendientes, el botón se apaga')

# nota en una rama
panel.select_section('rama1')
pump()
panel._widgets['#nota'].setText('rama sobre cables')
panel._widgets['#nota'].editingFinished.emit()
pump()
check(CP.get_record(doc, tree_inst)['sec']['rama1']['nota'] == 'rama sobre cables', 'nota guardada')

# DIBUJARPERFIL
n0 = doc.count()
eng.set_selection(entities_of(doc, pole_inst))
t('DIBUJARPERFIL', '200,100')
check(eng.gen is None, 'DIBUJARPERFIL terminó')
check(doc.count() > n0 + 3, 'el perfil quedó en el dibujo')
check(doc.cad_layer('URB-PERFILES') is not None, 'capa URB-PERFILES creada')
t('U')
check(doc.count() == n0, 'deshacer borra el perfil dibujado entero')

# borrar el objeto: la paleta lo dice y no falla
panel.set_object(pole_inst)
eng.set_selection(entities_of(doc, pole_inst))
t('BORRA')
pump()
check(not entities_of(doc, pole_inst), 'poste borrado')
panel.refresh()
check(panel.rec is None and not panel.draw_btn.isEnabled(), 'objeto borrado: paleta vacía, sin error')

# banca y cámara
t('BANCA', '400,100', '')
t('CAMARA', '420,100', '')
ins = doc.meta.get('inserciones') or {}
for bname, kind, sec, st in (('URB_BANCA', 'BENCH', 'asiento', 'Reparar'), ('NET_CAMARA', 'MANHOLE', 'tapa', 'Falta tapa')):
    i2 = next(k for k, v in ins.items() if v['name'] == bname)
    eng.set_selection(entities_of(doc, i2))
    t('POB')
    pump()
    check(panel.inst == i2 and panel.rec['kind'] == kind, '%s: abre su perfil' % kind)
    panel.select_section(sec)
    pump()
    panel._widgets['#accion'].setCurrentText(st)
    pump()
    check(PR.section_action(CP.get_record(doc, i2), sec) == st, '%s: estado %s anotado' % (kind, st))
check(PR.hit(PR.build(PR.default_record('MANHOLE')), (0.0, -1.5)) == 'radier', 'cámara: el fondo es el radier')

# marcas de estado en la planta
t('ARBOL', '300,100', '')
ins = doc.meta.get('inserciones') or {}
t3 = next(k for k, v in ins.items() if v['name'] == 'URB_ARBOL' and v['p'] == [300.0, 100.0])
panel.set_object(t3)
panel.select_section('tronco')
pump()
panel._widgets['#accion'].setCurrentText('Tala')
pump()
ov = plugin.tool.overlay
lv = {tuple(c): l for c, _r, l in ov.status}
check(lv.get((300.0, 100.0)) == 3, 'tala anotada: anillo rojo en la planta')
check(lv.get((100.0, 100.0)) is None, 'el árbol podado y sin pendientes no lleva anillo')
img_ok = True
try:
    from qgis.PyQt.QtGui import QImage, QPainter
    im = QImage(400, 300, QImage.Format.Format_ARGB32)
    qp = QPainter(im)
    ov.paint(qp)
    qp.end()
except Exception as ex:
    img_ok = False
    print(ex)
check(img_ok, 'el lienzo pinta los anillos sin error')
t('MARCASESTADO')
check(plugin.tool.overlay.status == [], 'MARCASESTADO las apaga')
t('MARCASESTADO')
check(plugin.tool.overlay.status, 'y las vuelve a encender')

# lista de mantención (CSV)
csvp = os.path.join(tempfile.mkdtemp(), 'mant.csv')
eng.run_command('INFORMEMANTENCION ' + csvp)
t('T')
import csv as _csv
with open(csvp, encoding='utf-8-sig') as f:
    rows = list(_csv.reader(f, delimiter=';'))
check(rows[0][:3] == ['id', 'objeto', 'x'], 'CSV con encabezado')
body = rows[1:]
check(any(r[0] == t3 and r[8] == 'Tala' and r[7] == 'Retirar o reemplazar' for r in body), 'la tala aparece con prioridad')
check(any(r[0] == tree_inst and r[11] for r in body), 'el árbol podado lleva su última intervención')
check(all(r[0] != pole_inst for r in body), 'el poste borrado no aparece')
csv2 = os.path.join(tempfile.mkdtemp(), 'pend.csv')
eng.run_command('LMT ' + csv2)
t('P')
with open(csv2, encoding='utf-8-sig') as f:
    rows2 = list(_csv.reader(f, delimiter=';'))[1:]
check(rows2 and all(r[8] for r in rows2), 'Pendientes: solo filas con algo anotado')

# la paleta se cierra con la ✕ (QDockWidget cerrable)
from qgis.PyQt.QtWidgets import QDockWidget
check(bool(panel.features() & QDockWidget.DockWidgetFeature.DockWidgetClosable), 'la paleta tiene ✕')

check(not errors, 'sin errores: %s' % errors[:3])
plugin.unload()
print('\n%s' % ('TODO OK' if not fails else '%d FALLOS' % fails))
sys.exit(1 if fails else 0)
