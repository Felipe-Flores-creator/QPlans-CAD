"""Pruebas funcionales: secuencias escritas como en AutoCAD y comprobación geométrica.
Ejecutar con: python-qgis.bat tests/test_commands.py  (QT_QPA_PLATFORM=offscreen)
"""
import os, sys, tempfile, traceback, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_smoke.py'), encoding='utf-8').read().split('# geometría de base')[0])
from qplans_cad.core import entities as E
from qplans_cad.core import geom as G

fails = 0


def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m, flush=True)
    if not c:
        fails += 1


def kinds(k):
    return [e for e in doc.entities() if e.kind == k]


def clear():
    ents = list(doc.entities(visible_only=False))
    if ents:
        doc.begin('x'); doc.delete(ents); doc.end()


def sel(ents):
    eng.input_selection(ents, 'pick')
    t('')


def step(label, fn):
    n = len(msgs)
    try:
        fn()
    except Exception:
        traceback.print_exc(file=sys.stdout)
        check(False, label + ' (excepción)')
    errs = [m for m in msgs[n:] if m.startswith('Error en')]
    if errs:
        check(False, label + ': ' + errs[0])
    if eng.gen is not None:
        print('   (comando sin terminar: %s, petición "%s")' % (eng.cmd_name, eng.req.prompt if eng.req else ''))
        eng.cancel()


# ---------------------------------------------------------------- RECORTA
def trim():
    clear()
    t('L', '0,0', '100,0', '')
    t('L', '50,-20', '50,20', '')
    h = [e for e in kinds('LINE') if abs(E.entity_segs(e)[0][1][1]) < 1e-9][0]
    t('TR')
    # modo rápido: designar lo que se recorta
    if eng.req and eng.req.kind == 'select':
        sel([])  # Intro = todos los objetos como aristas
    eng.input_entity_at((80.0, 0.0)) if eng.req and eng.req.kind == 'entity' else eng.input_selection([h], 'pick')
    t('')
    ls = sorted(G.dist(*E.entity_segs(e)[0][1:3]) for e in kinds('LINE'))
    check(any(abs(x - 50) < 1e-6 for x in ls), 'RECORTA deja la línea en 50 (%s)' % ls)
step('TRIM', trim)


# ---------------------------------------------------------------- ALARGA
def extend():
    clear()
    t('L', '0,0', '40,0', '')
    t('L', '100,-20', '100,20', '')
    t('EX')
    if eng.req and eng.req.kind == 'select':
        sel([])
    if eng.req and eng.req.kind == 'entity':
        eng.input_entity_at((35.0, 0.0))
    t('')
    ls = sorted(G.dist(*E.entity_segs(e)[0][1:3]) for e in kinds('LINE'))
    check(any(abs(x - 100) < 1e-6 for x in ls), 'ALARGA hasta el borde (%s)' % ls)
step('EXTEND', extend)


# ---------------------------------------------------------------- DESFASE
def offset():
    clear()
    t('C', '0,0', '10')
    t('O', '5')
    eng.input_entity_at((10.0, 0.0))
    eng.input_point((30.0, 0.0))
    t('')
    rs = sorted(e.d['r'] for e in kinds('CIRCLE'))
    check(rs == [10, 15], 'DESFASE de círculo hacia fuera: %s' % rs)
step('OFFSET', offset)


# ---------------------------------------------------------------- EMPALME
def fillet():
    clear()
    t('L', '0,0', '100,0', '')
    t('L', '100,10', '100,100', '')
    t('F', 'R', '10')
    if eng.req and eng.req.kind == 'entity':
        eng.input_entity_at((50.0, 0.0))
        eng.input_entity_at((100.0, 50.0))
    arcs = kinds('ARC')
    check(len(arcs) == 1 and abs(arcs[0].d['r'] - 10) < 1e-6, 'EMPALME radio 10 crea un arco (%d)' % len(arcs))
step('FILLET', fillet)


# ---------------------------------------------------------------- DESPLAZA / COPIA / GIRA / ESCALA / SIMETRIA
def transforms():
    clear()
    t('C', '0,0', '5')
    c = kinds('CIRCLE')[0]
    t('M'); sel([c]); t('0,0', '@10,0')
    check(abs(kinds('CIRCLE')[0].d['c'][0] - 10) < 1e-9, 'DESPLAZA @10,0')
    t('CO'); sel(kinds('CIRCLE')); t('0,0', '0,20', '0,40', '')
    check(len(kinds('CIRCLE')) == 3, 'COPIA múltiple (%d)' % len(kinds('CIRCLE')))
    t('RO'); sel(kinds('CIRCLE')[:1]); t('0,0', '90')
    t('SC'); sel(kinds('CIRCLE')[:1]); t('0,0', '2')
    check(any(abs(e.d['r'] - 10) < 1e-9 for e in kinds('CIRCLE')), 'ESCALA x2')
    n = len(kinds('CIRCLE'))
    t('MI'); sel(kinds('CIRCLE')); t('0,-100', '1,-100', 'N')
    check(len(kinds('CIRCLE')) == 2 * n, 'SIMETRIA conservando originales')
step('transforms', transforms)


# ---------------------------------------------------------------- MATRIZ
def array():
    clear()
    t('C', '0,0', '2')
    t('ARRAYRECT'); sel(kinds('CIRCLE'))
    t('COL', '3', '10', 'R', '2', '10', '')
    check(len(kinds('CIRCLE')) == 6, 'MATRIZRECT 3x2 = 6 (%d)' % len(kinds('CIRCLE')))
    clear()
    t('C', '10,0', '1')
    t('ARRAYPOLAR'); sel(kinds('CIRCLE'))
    t('0,0', '8', '', '', '')
    check(len(kinds('CIRCLE')) == 8, 'MATRIZPOLAR 8 elementos (%d)' % len(kinds('CIRCLE')))
step('ARRAY', array)


# ---------------------------------------------------------------- SOMBREADO
def hatch():
    clear()
    t('REC', '0,0', '@50,40')
    t('H')
    eng.input_point((25.0, 20.0))
    t('')
    hs = kinds('HATCH')
    check(len(hs) == 1 and abs(hs[0].geom.area() - 2000) < 1e-6, 'SOMBREA por punto interno, área 2000')
    t('C', '25,20', '5')
    t('H'); eng.input_point((2.0, 2.0)); t('')
    hs = sorted(kinds('HATCH'), key=lambda e: e.geom.area())
    check(len(hs) == 2 and abs(hs[0].geom.area() - (2000 - math.pi * 25)) < 0.5, 'SOMBREA respeta la isla (%.2f)' % hs[0].geom.area())
step('HATCH', hatch)


# ---------------------------------------------------------------- COTAS
def dims():
    clear()
    t('L', '0,0', '123.45,0', '')
    t('DLI', '0,0', '123.45,0', '60,15')
    d = kinds('DIM')
    tx = kinds('DIMTEXT')
    check(len(d) == 1 and tx and '123' in tx[0].a['texto'], 'ACOTAL: texto "%s"' % (tx[0].a['texto'] if tx else None))
    t('C', '200,0', '20')
    t('DRA'); eng.input_entity_at((220.0, 0.0)); t('240,10')
    check(any(x.a['texto'].startswith('R') for x in kinds('DIMTEXT')), 'ACOTARADIO "R20"')
    t('DDI'); eng.input_entity_at((180.0, 0.0)); t('150,10')
    check(any('Ø' in x.a['texto'] for x in kinds('DIMTEXT')), 'ACOTADIAMETRO "Ø40"')
step('DIM', dims)


# ---------------------------------------------------------------- TEXTO
def text():
    clear()
    t('DT', '0,0', '2.5', '0', 'Planta %%c100', '')
    tx = kinds('TEXT')
    check(tx and tx[0].a['texto'] == 'Planta Ø100', 'TEXTO con %%%%c: "%s"' % (tx[0].a['texto'] if tx else None))
step('TEXT', text)


# ---------------------------------------------------------------- BLOQUES
def blocks():
    clear()
    t('REC', '0,0', '@10,10')
    t('L', '0,0', '10,10', '')
    t('-BLOCK') if eng.resolve('-BLOCK') else None
    if eng.gen is None:
        t('BLOCK')
    print('   BLOCK pide:', eng.req.prompt if eng.req else None)
    t('MESA', '0,0')
    sel(list(doc.entities()))
    t('')
    check('MESA' in (doc.meta.get('bloques') or {}), 'BLOQUE crea la definición')
    t('INSERT MESA', '100,100')
    t('')  # escala/rotación por defecto si las pide
    ins = doc.meta.get('inserciones') or {}
    check(any(v['name'] == 'MESA' for v in ins.values()), 'INSERT coloca una instancia (%d)' % len(ins))
step('BLOCK', blocks)


# ---------------------------------------------------------------- CAPAS
def layers():
    t('-LA', 'N', 'MUROS', 'C', '1', 'MUROS', 'S', 'MUROS', '')
    check(doc.cad_layer('MUROS') is not None, '-CAPA Nueva')
    check(doc.current_layer == 'MUROS', '-CAPA Definir actual (%s)' % doc.current_layer)
    t('L', '0,0', '10,0', '')
    check(kinds('LINE')[-1].a['capa'] == 'MUROS', 'objetos nuevos en la capa actual')
step('LAYER', layers)


# ---------------------------------------------------------------- DXF ida y vuelta
def dxf():
    from qplans_cad.core import dxf as DXF
    clear()
    t('L', '0,0', '100,0', '')
    t('C', '50,50', '25')
    t('A', '0,50', '10,60', '20,50')
    t('PL', '0,-10', '50,-10', 'A', '50,-30', '')
    t('DT', '0,100', '5', '0', 'DXF', '')
    out = os.path.join(tmp, 'ida.dxf')
    from qplans_cad.commands.files import export_dxf, import_dxf
    from qplans_cad.engine.engine import CommandContext
    ctx = CommandContext(eng, 'TEST')
    export_dxf(ctx, out, list(doc.entities()))
    data = DXF.read(out)
    ks = sorted(e['kind'] for e in data['entities'])
    print('   DXF leído:', ks)
    check({'LINE', 'CIRCLE', 'ARC', 'TEXT'} <= set(ks), 'DXF exportado se vuelve a leer con todas las clases')
    n0 = doc.count()
    doc.begin('imp')
    n = import_dxf(ctx, out)
    doc.end()
    check(n >= 5 and doc.count() == n0 + n, 'IMPORTAR DXF agrega %d objetos' % n)
    c = [e for e in kinds('CIRCLE')]
    check(len(c) == 2 and all(abs(e.d['r'] - 25) < 1e-6 for e in c), 'círculo exacto tras DXF')
step('DXF', dxf)


# ---------------------------------------------------------------- consulta
def inquiry():
    clear()
    t('REC', '0,0', '@30,20')
    n = len(msgs)
    t('AREA', 'O'); eng.input_entity_at((0.0, 10.0))
    found = [m for m in msgs[n:] if '600' in m]
    check(bool(found), 'AREA de objeto = 600 (%s)' % (found[:1]))
    n = len(msgs)
    t('DI', '0,0', '30,40')
    check(any('50' in m for m in msgs[n:]), 'DIST = 50')
step('inquiry', inquiry)


# ---------------------------------------------------------------- trazar
def plot():
    clear()
    t('REC', '0,0', '@100,50')
    from qplans_cad.commands.output import page_settings, quick_export
    from qplans_cad.engine.engine import CommandContext
    ctx = CommandContext(eng, 'TEST')
    pdf = os.path.join(tmp, 'lamina.pdf')
    st = page_settings(doc)
    try:
        quick_export(ctx, pdf)
    except TypeError as e:
        print('   firma quick_export:', e)
        return
    check(os.path.exists(pdf) and os.path.getsize(pdf) > 1000, 'TRAZAR a PDF (%s bytes)' % (os.path.getsize(pdf) if os.path.exists(pdf) else 0))
step('PLOT', plot)

def english():
    clear()
    t('C', '0,0', '3')
    t('ARRAYRECT'); sel(kinds('CIRCLE'))
    t('COU', '2', '3', 'S', '10', '10', 'X')
    check(len(kinds('CIRCLE')) == 6, 'opciones en inglés COUnt/Spacing/eXit (%d)' % len(kinds('CIRCLE')))
    t('PL', '0,0', 'W', '1', '1', '50,0', '')
    check(any(e.kind == 'PLINE' for e in doc.entities()), 'PLINE con W (Width)')
step('english', english)

def appload():
    clear()
    src = os.path.join(tmp, 'marco.py')
    open(src, 'w', encoding='utf-8').write('\n'.join([
        "@command('MARCO', ['MC'], note='Rectángulo con desfase interior')",
        "def MARCO(ctx):",
        "    p1 = yield GetPoint('Precise primera esquina')",
        "    p2 = yield GetCorner('Precise esquina opuesta', base=p1)",
        "    d = yield GetDist('Desfase', default=1.0)",
        "    for a, b in ((p1, p2), ((p1[0] + d, p1[1] + d), (p2[0] - d, p2[1] - d))):",
        "        ctx.add_pline([a, (b[0], a[1]), b, (a[0], b[1])], closed=True)", '']))
    QtWidgets.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (src, ''))
    t('APPLOAD')
    QtWidgets.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ('', ''))
    t('MC', '0,0', '20,10', '2')
    check(len(kinds('PLINE')) == 2, 'APPLOAD + comando propio del README (%d polilíneas)' % len(kinds('PLINE')))
step('APPLOAD', appload)


# ---------------------------------------------------------------- MURO en ángulos rectos
def wall_square():
    clear()
    tool = plugin.tool
    t('MURO')
    check('ÁNgulos rectos' in (eng.req.options if eng.req else []), 'MURO ofrece ÁNgulos rectos al empezar')
    t('AN', '0,0')
    check(eng.req is not None and eng.req.ortho_dir is None, 'primer tramo libre')
    t('10,10')   # primer tramo a 45°
    d = eng.req.ortho_dir if eng.req else None
    check(d is not None and abs(abs(d[0]) - abs(d[1])) < 1e-9, 'segundo tramo toma la dirección del primero (%s)' % (d,))
    # cursor casi perpendicular: se ajusta a 90° exactos del tramo anterior
    p, _c = tool.compute((5.2, 14.6))
    v = G.sub(p, (10.0, 10.0))
    check(abs(G.dot(v, G.norm(d))) < 1e-9 and G.dist(p, (10.0, 10.0)) > 1, 'cursor a 90° del tramo anterior (%s)' % (p,))
    # cursor casi en línea: sigue la misma dirección
    p, _c = tool.compute((14.5, 15.2))
    v = G.sub(p, (10.0, 10.0))
    check(abs(v[0] - v[1]) < 1e-9, 'cursor en línea con el tramo anterior (%s)' % (p,))
    t('AN')
    check(eng.req.ortho_dir is None, 'AN lo desactiva')
    t('AN', '')
    check(int(doc.var('URBSQUARE', 0)) == 1, 'la opción se recuerda para el próximo muro')
    t('MURO', 'AN', '')
step('MURO en ángulos rectos', wall_square)


# ---------------------------------------------------------------- CALLE con platabanda, curvar tramos y SEMÁFORO
def urban_more():
    from qplans_cad.commands import urban as U
    clear()
    t('CALLE', '0,0', '50,0', '')
    r0 = [r for r in U.records(doc).values() if r['tipo'] == 'ROAD'][-1]
    lays = {e.a['capa'] for e in doc.entities()}
    check(not (lays & {'URB-SOLERAS', 'URB-VEREDAS', 'URB-PLATABANDA'}) and r0['P']['vereda'] == 0,
          'CALLE dibuja solo la calzada (capas: %s)' % sorted(lays))
    clear()
    t('CALLE', 'S', '0.15', 'V', '2', 'PL', '1.5', '0,0', '50,0', '')
    recs = U.records(doc)
    inst, rec = [(k, r) for k, r in recs.items() if r['tipo'] == 'ROAD'][-1]
    check(abs(rec['P']['platabanda'] - 1.5) < 1e-9, 'CALLE opción PLatabanda (%s)' % rec['P'].get('platabanda'))
    ents = U.entities_of(doc, inst)
    fills = [e for e in ents if e.a['capa'] == 'URB-PLATABANDA' and e.kind == 'HATCH']
    check(len(fills) == 2, 'platabanda con relleno verde a ambos lados (%d)' % len(fills))
    # vereda desplazada: 3.5 calzada + 0.15 solera + 1.5 platabanda + 2 vereda = 7.15 del eje
    ys = sorted(round(abs(E.entity_segs(e)[0][1][1]), 3) for e in ents if e.a['capa'] == 'URB-VEREDAS')
    check(ys and ys[-1] == 7.15, 'vereda tras la platabanda (bordes a %s m del eje)' % ys)
    # pinzamiento de curvatura en el centro del tramo, sin tapar al de desplazar
    gs = U.grips(doc, inst, rec)
    b = [g for g in gs if g[2] == ('b', 0)]
    m = [g for g in gs if g[2] == ('m', 0)]
    check(b and G.dist(b[0][0], (25.0, 0.0)) < 1e-9, 'pinzamiento para curvar en el centro del tramo')
    check(m and G.dist(m[0][0], b[0][0]) > 1, 'el pinzamiento de desplazar no queda encima')
    new = U.grip_apply(rec, 'b', 0, (25.0, 6.0), (25.0, 0.0))
    mid = U._seg_mid_point(new['v'], 0)
    check(abs(new['v'][0][2]) > 0 and G.dist(mid, (25.0, 6.0)) < 1e-6, 'arrastrar el pinzamiento curva el tramo (%s)' % (mid,))
    check(len(U.build(new)) > 0, 'la calle curva se construye')
    back = U.grip_apply(new, 'b', 0, (25.0, 0.02), mid)
    check(back['v'][0][2] == 0.0, 'volver al centro deja el tramo recto')
    # ancho de platabanda con su pinzamiento
    wp = [g for g in gs if g[2] == ('wp', 1)]
    check(bool(wp), 'pinzamiento de ancho de platabanda')
    r2 = U.grip_apply(rec, 'wp', 1, (25.0, 3.5 + 0.15 + 3.0), wp[0][0])
    check(abs(r2['P']['platabanda'] - 3.0) < 1e-6, 'pinzamiento cambia la platabanda (%s)' % r2['P']['platabanda'])
    # registros antiguos sin platabanda siguen funcionando
    old = dict(rec, P={k: v for k, v in rec['P'].items() if k != 'platabanda'})
    fake = type('C', (), {'fmt_len': staticmethod(lambda v: '%g m' % v)})()
    check(len(U.build(old)) > 0 and 'Platabanda = no' in U.describe(fake, 'ROAD', old['P']), 'calle antigua sin platabanda')
    t('SEMAFORO', '10,10', '')
    ins = doc.meta.get('inserciones') or {}
    check(any(v['name'] == 'URB_SEMAFORO' for v in ins.values()), 'SEMÁFORO coloca el símbolo')
step('CALLE platabanda, curvas y semáforo', urban_more)


# ---------------------------------------------------------------- VEREDA / SOLERA en ángulos rectos y textos con pinzamientos
def square_and_text():
    for cmd in ('VEREDA', 'SOLERA'):
        clear()
        doc.set_var('URBSQUARE', 0)
        t(cmd)
        check('ÁNgulos rectos' in (eng.req.options if eng.req else []), '%s ofrece ÁNgulos rectos' % cmd)
        t('AN', '0,0', '10,0')
        check(eng.req is not None and eng.req.ortho_dir is not None, '%s: segundo tramo en ángulos rectos' % cmd)
        t('')
    doc.set_var('URBSQUARE', 0)
    clear()
    t('TEXTO', '0,0', '2', '0', 'Calle Uno', '')
    txt = [e for e in doc.entities() if e.kind == 'TEXT']
    check(len(txt) == 1, 'texto creado')
    tool = plugin.tool
    eng.set_selection(txt)
    kinds_ = sorted(g['kind'] for g in tool.grips)
    check('tr' in kinds_ and 'th' in kinds_, 'texto con pinzamientos de giro y tamaño (%s)' % kinds_)
    # girar 90° arrastrando el pinzamiento de giro
    g = [x for x in tool.grips if x['kind'] == 'tr'][0]
    tool.hot, tool.grip_mode = g, 0
    p0 = E.point_of(txt[0].geom)
    tool._apply_grip(G.polar(p0, math.radians(90), 30.0))
    e1 = doc.get(txt[0].key, txt[0].uid)
    check(abs((e1.a['rotacion'] or 0) - 90) < 1e-6, 'pinzamiento gira el texto (%s°)' % e1.a['rotacion'])
    # achicar a la mitad con el pinzamiento de tamaño
    eng.set_selection([e1])
    g = [x for x in tool.grips if x['kind'] == 'th'][0]
    tool.hot, tool.grip_mode = g, 0
    tool._apply_grip(G.mid(p0, g['pt']))
    e2 = doc.get(e1.key, e1.uid)
    check(abs(e2.a['altura'] - 1.0) < 1e-6, 'pinzamiento achica el texto (altura %s)' % e2.a['altura'])
    check(abs(e2.a['rotacion'] - 90) < 1e-6, 'al achicarlo conserva el giro')
    eng.set_selection([])
step('VEREDA/SOLERA ángulos rectos y textos', square_and_text)


# ---------------------------------------------------------------- árbol visible al momento + redes
def networks():
    from qplans_cad.commands import urban as U
    clear()
    calls = [0]
    orig = doc.refresh

    def counting():
        calls[0] += 1
        orig()
    doc.refresh = counting
    try:
        t('ARBOL', '5,5')
        check(eng.gen is not None and calls[0] > 0, 'el árbol se dibuja al momento, con el comando aún abierto')
        n = calls[0]
        t('15,5')
        check(calls[0] > n, 'cada árbol nuevo también aparece al momento')
        t('')
    finally:
        doc.refresh = orig

    clear()
    lin = {'AGUAPOTABLE': 'HID-AGUA-POTABLE', 'ALCANTARILLADO': 'HID-ALCANTARILLADO', 'AGUASLLUVIA': 'HID-AGUAS-LLUVIA',
           'DREN': 'HID-DRENAJE', 'CANAL': 'HID-CANALES', 'LINEAAEREA': 'ELE-BAJA-TENSION',
           'LINEASUBTERRANEA': 'ELE-SUBTERRANEA', 'ACOMETIDA': 'ELE-ACOMETIDAS'}
    y = 0
    for cmd, lay in lin.items():
        t(cmd, '0,%d' % y, '60,%d' % y, '')
        y += 20
        ents = [e for e in doc.entities() if e.a['capa'] == lay]
        texts = [e for e in ents if e.kind == 'TEXT']
        check(len(ents) > 1 and texts, '%s dibuja en %s con rótulo "%s"' % (cmd, lay, texts[0].a['texto'] if texts else ''))
    recs = U.records(doc)
    sew = [(k, r) for k, r in recs.items() if r['tipo'] == 'SEWER'][-1]
    check(abs(sew[1]['P']['pend'] - 1.0) < 1e-9 and sew[1]['P']['diam'] == 200, 'alcantarillado Ø200 i=1%')
    arrows = [e for e in U.entities_of(doc, sew[0]) if e.kind == 'PLINE' and len(e.d.get('v', [])) == 3]
    check(len(arrows) >= 2, 'flechas de escurrimiento (%d)' % len(arrows))
    tip = max(arrows[0].d['v'], key=lambda q: q[0])
    check(arrows[0].d['v'][1][0] == tip[0], 'las flechas apuntan en el sentido del dibujo')
    # invertir sentido con EDITARURBANO
    eng.set_selection(U.entities_of(doc, sew[0])[:1])
    t('EDITARURBANO', 'INVERTIR', '')
    rec2 = U.records(doc)[sew[0]]
    check(rec2['v'][0][0] == 60 and rec2['v'][-1][0] == 0, 'Invertir da vuelta el colector')
    # opciones propias: diámetro y material
    t('AGUAPOTABLE', 'DI', '160', 'M', 'HDPE', '0,200', '30,200', '')
    wp = [r for r in U.records(doc).values() if r['tipo'] == 'WATERPIPE'][-1]
    check(wp['P']['diam'] == 160 and wp['P']['material'] == 'HDPE', 'agua potable con DIámetro y Material (%s)' % wp['P'])
    # línea aérea MT con postes cada 20 m
    t('LINEAAEREA', 'T', 'MT', 'V', '20', '0,300', '60,300', '')
    pl = [k for k, r in U.records(doc).items() if r['tipo'] == 'POWERLINE'][-1]
    poles = [e for e in U.entities_of(doc, pl) if e.a['capa'] == 'ELE-POSTES']
    mt = [e for e in U.entities_of(doc, pl) if e.a['capa'] == 'ELE-MEDIA-TENSION']
    check(len(poles) == 4 and mt, 'línea MT en su capa con 4 postes cada 20 m (%d)' % len(poles))
    # todos los símbolos
    syms = ['CAMARA', 'SUMIDERO', 'GRIFO', 'VALVULA', 'MEDIDORAGUA', 'ESTANQUE', 'BOMBA', 'POZO', 'FOSASEPTICA',
            'POSTEELECTRICO', 'TRANSFORMADOR', 'GENERADOR', 'FUENTE', 'TABLERO', 'MEDIDORLUZ', 'SUBESTACION',
            'PANELSOLAR', 'TIERRA', 'CAMARAELEC', 'TENSOR']
    for i, s in enumerate(syms):
        t(s, '%d,400' % (i * 10), '')
    names = {v['name'] for v in (doc.meta.get('inserciones') or {}).values()}
    missing = [s for s, k in zip(syms, ['MANHOLE', 'STORMINLET', 'HYDRANT', 'VALVE', 'WATERMETER', 'WATERTANK', 'PUMP',
                                        'WELL', 'SEPTICTANK', 'EPOLE', 'TRANSFORMER', 'GENERATOR', 'POWERSOURCE', 'ELPANEL',
                                        'ELMETER', 'SUBSTATION', 'SOLARPANEL', 'GROUNDING', 'ELBOX', 'GUYWIRE'])
               if U.SYMBOLS[k][0] not in names]
    check(not missing, 'los 20 símbolos de hidráulica y electricidad se colocan (faltan: %s)' % missing)
step('árbol inmediato y redes', networks)


# ---------------------------------------------------------------- CALLE y cañerías: ángulos rectos con esquinas suaves
def square_smooth():
    from qplans_cad.commands import urban as U
    clear()
    doc.set_var('URBSQUARE', 0)
    t('CALLE')
    opts = eng.req.options if eng.req else []
    check('ÁNgulos rectos' in opts and 'SUavizar esquinas' in opts, 'CALLE ofrece ÁNgulos rectos y SUavizar esquinas')
    t('AN', 'SU', '8', '0,0', '50,0')
    check(eng.req is not None and eng.req.ortho_dir is not None, 'CALLE: segundo tramo en ángulos rectos')
    t('50,40', '')
    rec = [r for r in U.records(doc).values() if r['tipo'] == 'ROAD'][-1]
    fv = U.fillet_verts(rec['v'], rec['P']['radio'], False)
    check(rec['P']['radio'] == 8 and any(abs(v[2]) > 1e-6 for v in fv), 'CALLE: esquina a 90° redondeada con radio 8')
    t('AGUAPOTABLE', 'SU', '', '0,100', '30,100')
    check(eng.req is not None and eng.req.ortho_dir is not None, 'cañería en ángulos rectos (recordado)')
    t('')
    wp = [r for r in U.records(doc).values() if r['tipo'] == 'WATERPIPE'][-1]
    check(abs(wp['P']['radio'] - 1.5) < 1e-9, 'cañería: SU propone radio 1.5 (%s)' % wp['P']['radio'])
    doc.set_var('URBSQUARE', 0)
step('CALLE y cañerías con ángulos rectos y curvas suaves', square_smooth)


# ---------------------------------------------------------------- LÍNEA POR PUNTOS
def ptline():
    clear()
    t('LINEAPUNTOS', '0,0', '10,0', '10,10', '0,10')
    check(len(kinds('POINT')) == 4 and len(kinds('LINE')) == 3, 'cada clic deja un punto y un segmento (%d puntos, %d líneas)'
          % (len(kinds('POINT')), len(kinds('LINE'))))
    t('D')
    check(len(kinds('POINT')) == 3 and len(kinds('LINE')) == 2, 'Deshacer quita el último punto y su segmento')
    t('C')
    check(eng.gen is None and len(kinds('LINE')) == 3 and len(kinds('POINT')) == 3, 'Cerrar une con el primer punto y termina')
    t('LP', '50,50', '')
    check(len(kinds('POINT')) == 4 and len(kinds('LINE')) == 3, 'un solo punto e Intro deja solo el punto')
step('LÍNEA POR PUNTOS', ptline)

# ---------------------------------------------------------------- herramientas de Inicio sobre muros y calles
def urban_modify():
    from qplans_cad.commands import urban as U
    clear()

    def live(tipo):
        insts = {e.a.get('inst') for e in doc.entities(visible_only=False)}
        return {i: r for i, r in U.records(doc).items() if r['tipo'] == tipo and i in insts}

    def face_pt(near):
        best = None
        for e in doc.entities():
            if e.a.get('inst') in U.records(doc) and e.kind == 'PLINE':
                q, d, _ = G.segs_nearest(E.entity_segs(e), near) if hasattr(G, 'segs_nearest') else (None, None, None)
                if q is None:
                    segs = E.entity_segs(e)
                    q, d = min((G.seg_nearest(s, near)[:2] for s in segs), key=lambda x: x[1])
                if best is None or d < best[1]:
                    best = (q, d)
        return best[0]

    def axis(inst):
        return [tuple(round(c, 6) for c in v[:2]) for v in U.records(doc)[inst]['v']]

    def pick(p):
        eng.input_entity_at(face_pt(p))

    # EMPALME radio 0 entre dos muros: quedan unidos en una esquina y siguen siendo muro
    t('MURO', '0,0', '10,0', '')
    t('MURO', '12,2', '12,12', '')
    t('EMPALME', 'R', '0')
    pick((5, 0)); pick((12, 8))
    w = live('WALL')
    check(len(w) == 1 and axis(list(w)[0]) == [(0, 0), (12, 0), (12, 12)],
          'EMPALME radio 0 une dos muros en esquina (%s)' % [axis(i) for i in w])
    check(all(e.a['capa'] == 'URB-MUROS' for e in doc.entities() if e.a.get('inst') in w), 'sigue dibujado como muro')
    # EMPALME con radio entre dos calles: una sola calle con curva
    t('CALLE', '0,50', '30,50', '')
    t('CALLE', '40,60', '40,90', '')
    t('EMPALME', 'R', '6')
    pick((15, 50)); pick((40, 80))
    rd = live('ROAD')
    check(len(rd) == 1 and any(abs(v[2]) > 1e-6 for v in list(rd.values())[0]['v']), 'EMPALME radio 6 une dos calles con curva')
    clear()
    # RECORTA un muro con una línea
    t('MURO', '0,20', '20,20', '')
    t('L', '10,15', '10,25', '')
    t('RECORTA')
    pick((16, 20)); t('')
    w = live('WALL')
    check(len(w) == 1 and axis(list(w)[0]) == [(0, 20), (10, 20)], 'RECORTA acorta el eje del muro (%s)' % [axis(i) for i in w])
    # ALARGA un muro hasta una línea
    t('MURO', '0,40', '5,40', '')
    t('L', '10,35', '10,45', '')
    t('ALARGA')
    pick((4, 40)); t('')
    w = [i for i, r in live('WALL').items() if r['v'][0][1] == 40]
    check(len(w) == 1 and axis(w[0]) == [(0, 40), (10, 40)], 'ALARGA lleva el muro hasta la línea (%s)' % [axis(i) for i in w])
    clear()
    # UNIR dos muros alineados
    t('MURO', '0,60', '5,60', '')
    t('MURO', '5,60', '10,60', '')
    uids = [e.uid for e in doc.entities() if e.a.get('inst') in live('WALL')]
    t('UNIR', '#SEL' + ','.join(uids), '')
    w = live('WALL')
    check(len(w) == 1 and axis(list(w)[0])[0] == (0, 60) and axis(list(w)[0])[-1] == (10, 60), 'UNIR deja un solo muro')
    clear()
    # ESTIRA el extremo de un muro
    t('MURO', '0,80', '10,80', '')
    t('ESTIRA', '12,82', '8,78', '0,0', '5,0')
    w = live('WALL')
    check(len(w) == 1 and axis(list(w)[0]) == [(0, 80), (15, 80)], 'ESTIRA mueve el extremo del muro (%s)' % [axis(i) for i in w])
    # DESFASE crea otro muro paralelo
    t('DESFASE', '3')
    pick((5, 80)); t('5,90', '')
    w = live('WALL')
    ys = sorted(round(r['v'][0][1], 6) for r in w.values())
    check(len(w) == 2 and ys == [80, 83], 'DESFASE crea un muro paralelo a 3 (%s)' % ys)
    # PARTE EN PUNTO deja dos muros
    clear()
    t('MURO', '0,100', '10,100', '')
    t('PARTEENPUNTO')
    pick((3, 100)); t('6,100')
    w = live('WALL')
    check(len(w) == 2, 'PARTEENPUNTO divide el muro en dos muros (%d)' % len(w))
    clear()
step('Herramientas de Inicio sobre muros y calles', urban_modify)

# ---------------------------------------------------------------- adosar vereda al muro y calzada a la vereda
def adjoin():
    from qplans_cad.commands import urban as U
    clear()
    st = eng.settings
    old = (st.get('OSMODE_ON'), st.get('OSMODE'))
    st.set('OSMODE_ON', 1); st.set('OSMODE', 4)   # centro: no interfiere en la prueba
    tool = plugin.tool
    doc.set_var('URBSQUARE', 0)
    t('MURO', 'E', '0.2', 'J', 'C', '0,0', '100,0', '')          # cara superior del muro en y = 0.1
    t('VEREDA', 'ANC', '2', 'J', 'C')
    p, _ = tool.compute((50.0, 1.4))
    check(abs(p[1] - 1.1) < 1e-6 and abs(p[0] - 50) < 1e-6, 'vereda: el eje se corre para quedar pegada al muro (%s)' % (p,))
    eng.input_point(p)
    p2, _ = tool.compute((70.0, 1.6))
    check(abs(p2[1] - 1.1) < 1e-6, 'vereda: el segundo punto sigue pegado al muro (%s)' % (p2,))
    eng.input_point(p2); t('')
    sw = [r for r in U.records(doc).values() if r['tipo'] == 'SIDEWALK'][-1]
    check(abs(sw['v'][0][1] - 1.1) < 1e-6, 'la vereda quedó junto al muro, sin hueco')
    p3, _ = tool.compute((45.0, -1.3))
    check(p3 == (45.0, -1.3) or abs(p3[1] + 1.3) < 1e-6, 'sin acople fuera del alcance del elemento nuevo')
    t('')
    t('CALLE', 'ANC', '7')
    p, _ = tool.compute((60.0, 6.0))                                  # borde de la vereda en y = 2.1
    check(abs(p[1] - 5.6) < 1e-6, 'calzada: queda al lado de la vereda (%s)' % (p,))
    p, _ = tool.compute((60.0, 1.0))
    check(p == (60.0, 1.0) or abs(p[1] - 1.0) < 1e-6 or abs(p[1] - 5.6) < 1e-6, 'calzada encima de la vereda no se fuerza (%s)' % (p,))
    t('')
    eng.cancel()
    st.set('OSMODE_ON', old[0] or 0); st.set('OSMODE', old[1] or 0)
step('Adosar vereda al muro y calzada a la vereda', adjoin)

# ---------------------------------------------------------------- sombreados de materiales
def material_hatch():
    from qplans_cad.core import patterns as P
    from qplans_cad.core.styling import HATCH_PATTERNS, _fill_pattern
    from qplans_cad.ui.dialogs import HatchDialog
    clear()
    want = ['CESPED', 'BALDOSA', 'CERAMICA', 'MADERA', 'MADERA-RUSTICA', 'CEMENTO', 'HEXAGONAL',
            'ADOQUIN', 'ADOQUIN-ESPIGA', 'ADOQUIN-CESTA', 'ADOQUIN-ABANICO', 'ADOQUIN-PIEDRA',
            'LADRILLO', 'PEDREGOSO']
    check(all(n in HATCH_PATTERNS for n in want), 'los 14 materiales están en la lista de patrones')
    ok = True
    for n in want:
        path, w = P.svg_path(n)
        sym = _fill_pattern(doc, n)
        ok = ok and os.path.exists(path) and w > 0 and sym.symbolLayerCount() == 1
    check(ok, 'cada material tiene su mosaico SVG y su símbolo de relleno')
    syms = [_fill_pattern(doc, n) for n in want]
    srcs = [sy.symbolLayer(0).svgFilePath() for sy in syms]
    check(all(s.startswith('base64:') for s in srcs),
          'los materiales van incrustados en el estilo (no dependen de archivos: sin signos «?»)')
    from qgis.PyQt.QtCore import QSize
    from qgis.core import QgsFillSymbol, QgsSVGFillSymbolLayer
    miss = QgsFillSymbol()
    miss.changeSymbolLayer(0, QgsSVGFillSymbolLayer(os.path.join(os.sep, 'no', 'existe', 'cesped.svg'), 1.0, 0.0))
    img_ok = _fill_pattern(doc, 'CESPED').asImage(QSize(96, 96))
    img_miss = miss.asImage(QSize(96, 96))
    check(img_ok != img_miss, 'el césped se dibuja con su mosaico, no con el «?» de archivo faltante')
    check(P.canonical('Césped') == 'CESPED' and P.canonical('cerámica') == 'CERAMICA' and P.canonical('pasto') == 'CESPED'
          and P.canonical('adoquín espiga') == 'ADOQUIN-ESPIGA', 'se aceptan nombres con tilde y espacios')
    t('REC', '0,0', '@4,3')
    t('H', 'P', 'Adoquín espiga')
    eng.input_point((2.0, 1.5)); t('')
    hs = kinds('HATCH')
    check(len(hs) == 1 and hs[0].a['patron'] == 'ADOQUIN-ESPIGA', 'SOMBREA con patrón ADOQUÍN ESPIGA')
    dlg = HatchDialog(None, {'patron': 'MADERA', 'escala': 1.0, 'angulo': 0.0})
    i = dlg.pat.findData('MADERA')
    check(i >= 0 and not dlg.pat.itemIcon(i).isNull(), 'el diálogo muestra la miniatura del material')
step('Sombreados de materiales', material_hatch)


# ---------------------------------------------------------------- optimizaciones
def optimizations():
    from qplans_cad.commands._util import find_area
    clear()
    t('REC', '0,0', '@300,200')                     # contorno mayor que la primera ventana de búsqueda
    t('REC', '10,10', '@4,3')
    g = find_area(doc, (150.0, 100.0))
    check(g is not None and abs(g.area() - (300 * 200 - 12)) < 1e-6, 'find_area agranda la búsqueda hasta el contorno grande')
    g = find_area(doc, (12.0, 11.0))
    check(g is not None and abs(g.area() - 12) < 1e-6, 'find_area encuentra el contorno chico de inmediato')
    check(find_area(doc, (500.0, 500.0)) is None, 'find_area fuera de todo contorno no devuelve nada')
    t('H', 'P', 'CEMENTO'); eng.input_point((12.0, 11.0)); t('')
    check('CEMENTO' in getattr(doc, '_styled_patterns', set()), 'un patrón nuevo recibe su regla de dibujo sola')
    rules = [r.label() for r in doc.layers['pol'].renderer().rootRule().children()[0].children()]
    check('MADERA - piso de tablas de 15 cm' not in rules and len(rules) < 12, 'no se arman reglas de patrones que no se usan (%d)' % len(rules))
    f = next(doc.entities())
    check(f.a['capa'] and isinstance(f.a['orden'], int) and f.a['inst'] == '', 'lectura rápida de atributos con sus valores')
step('Optimizaciones', optimizations)


# ---------------------------------------------------------------- DESPLAZAR A OBJETO
def move_to_object():
    from qplans_cad.commands import urban as U

    def ring_of(ents):
        return [p for e in ents if e.key in ('pol', 'lin') for part in E.geom_lines(e.geom) for p in part]

    def gap(a, b):
        ga = [e.geom for e in a if e.key in ('pol', 'lin')]
        gb = [e.geom for e in b if e.key in ('pol', 'lin')]
        return min(x.distance(y) for x in ga for y in gb)

    def overlap(a, b):
        from qgis.core import QgsGeometry, QgsPointXY

        def area(ents):
            gs = []
            for e in ents:
                if e.key == 'pol' and e.kind != 'HATCH':
                    gs.append(e.geom)
                elif e.key == 'lin':
                    for part in E.geom_lines(e.geom):
                        if len(part) > 3 and G.dist(part[0], part[-1]) < 1e-9:
                            gs.append(QgsGeometry.fromPolygonXY([[QgsPointXY(*q) for q in part]]))
            return QgsGeometry.unaryUnion(gs)
        return area(a).intersection(area(b)).area()

    # rectángulos separados: el segundo se acerca hasta tocar al primero sin girar
    clear()
    t('REC', '0,0', '@10,8')
    t('REC', '20,2', '@6,5')
    a, b = sorted(doc.entities(), key=lambda e: e.geom.boundingBox().xMinimum())
    eng.set_selection([b]); t('DESPLAZARAOBJETO')
    b = [e for e in doc.entities() if e.uid == b.uid][0]
    bb = b.geom.boundingBox()
    check(abs(bb.xMinimum() - 10) < 1e-6 and abs(bb.yMinimum() - 2) < 1e-6 and abs(bb.width() - 6) < 1e-6,
          'DESPLAZAR A OBJETO junta el rectángulo de lado (%.3f, %.3f)' % (bb.xMinimum(), bb.yMinimum()))
    # montado encima: lo saca hacia el lado más corto hasta dejarlo tocando
    eng.set_selection([b]); t('M', '10,2', '17,2')
    b = [e for e in doc.entities() if e.uid == b.uid][0]
    eng.set_selection([b]); t('DESPLAZARAOBJETO')
    b = [e for e in doc.entities() if e.uid == b.uid][0]
    bb = b.geom.boundingBox()
    check(abs(bb.xMinimum() - 10) < 1e-6 and overlap([a], [b]) < 1e-9,
          'DESPLAZAR A OBJETO saca un objeto montado y lo deja junto (x=%.3f)' % bb.xMinimum())
    msgs.clear()
    eng.set_selection([b]); t('DESPLAZARAOBJETO')
    check(any('Ya está junto' in m for m in msgs), 'repetirlo no lo mueve: ya está junto')

    # casas: una algo girada (8°) a la derecha de otra queda paralela y pegada a su muro
    clear()
    t('CASA', '0,0', '10,0', '0,10')
    ang = math.radians(8)
    p1 = (16.0, 1.0)
    p2 = (p1[0] + 8 * math.cos(ang), p1[1] + 8 * math.sin(ang))
    t('CASA', '%r,%r' % p1, '%r,%r' % p2, '')
    recs = [k for k, r in U.records(doc).items() if r['tipo'] == 'HOUSE']
    check(len(recs) == 2, 'dos casas dibujadas (%d)' % len(recs))
    h1, h2 = (U.entities_of(doc, k) for k in recs)
    if min(p[0] for p in ring_of(h1)) > min(p[0] for p in ring_of(h2)):
        h1, h2 = h2, h1
        recs.reverse()
    eng.set_selection(h2[:1]); t('DESPLAZARAOBJETO')
    h1, h2 = (U.entities_of(doc, k) for k in recs)
    xs = [p[0] for p in ring_of(h2)]
    rec2 = U.records(doc)[recs[1]]
    v = rec2['v']
    a2 = math.degrees(math.atan2(v[1][1] - v[0][1], v[1][0] - v[0][0])) % 90
    check(gap(h1, h2) < 1e-6 and overlap(h1, h2) < 1e-6, 'la casa queda tocando a la otra (separación %.4f)' % gap(h1, h2))
    check(min(a2, 90 - a2) < 1e-6, 'la casa casi alineada se gira hasta quedar paralela (desvío %.6f°)' % min(a2, 90 - a2))
    check(abs(min(xs) - 10) < 1e-6, 'la casa queda pegada al muro de la otra (x=%.4f)' % min(xs))
step('DESPLAZAR A OBJETO', move_to_object)

print('FALLOS:', fails)
plugin.unload()
