"""Express Tools de AutoCAD."""
import csv
import json
import math

from qgis.core import QgsGeometry, QgsPointXY

from . import command, alias, FULL, PARTIAL, INFO, QGIS
from ._util import is_kw, new_id, ensure, apply_transform, poly_from_closed
from ..core import entities as E
from ..core import geom as G
from ..engine.requests import GetPoint, GetDist, GetAngle, GetNumber, GetKeyword, GetString

TXT = ('TEXT', 'MTEXT', 'ATTRIB', 'ATTDEF', 'DIMTEXT', 'FIELD')


@command('XLIST', ['LISTARANIDADO'], undo=False, es='LISTARANIDADO', note='Propiedades de un objeto dentro de un bloque.')
def XLIST(ctx):
    r = yield from ctx.entity('Designe objeto anidado')
    if r:
        e = r[0]
        ctx.msg('Objeto: %s  Bloque: %s  Capa: %s  Color: %s  Tipo de línea: %s' % (
            E.KIND_NAMES.get(e.kind, e.kind), e.a.get('bloque') or '(ninguno)', e.a['capa'], e.a['color'], e.a['tipo_linea']))


@command('NCOPY', ['COPIARANIDADO'], es='COPIARANIDADO', note='Copia objetos de un bloque como objetos independientes.')
def NCOPY(ctx):
    ents = []
    while True:
        r = yield from ctx.entity('Designe objetos anidados que desea copiar', allow_none=True, filt=lambda e: bool(e.a.get('bloque')))
        if not r:
            break
        ents.append(r[0])
        ctx.engine.set_highlight(ents)
    if not ents:
        return
    p1 = yield GetPoint('Precise punto base', default=(0.0, 0.0))
    p2 = yield GetPoint('Precise segundo punto', base=p1, default=p1)
    new = apply_transform(ctx, ents, G.Affine.translate(p2[0] - p1[0], p2[1] - p1[1]), copy=True)
    for e in new:
        ctx.update(e, None, bloque='', inst='')


@command('BURST', ['DESCOMPONERATRIBUTOS'], es='DESCOMPONERATRIBUTOS', note='Descompone bloques convirtiendo los atributos en textos con su valor.')
def BURST(ctx):
    ents = yield from ctx.select(filt=lambda e: bool(e.a.get('bloque')))
    insts = {e.a['inst'] for e in ents if e.a.get('inst')}
    n = 0
    for e in list(ctx.doc.entities(visible_only=False)):
        if e.a.get('inst') in insts:
            ch = {'bloque': '', 'inst': ''}
            if e.kind == 'ATTRIB':
                ctx.update(e, None, entidad='TEXT', **ch)
            else:
                ctx.update(e, None, **ch)
            n += 1
    ins = dict(ctx.doc.meta.get('inserciones') or {})
    for i in insts:
        ins.pop(i, None)
    ctx.doc.set_meta('inserciones', ins)
    ctx.msg('%d bloques descompuestos (%d objetos).' % (len(insts), n))


@command('ATTOUT', ['EXPORTARATRIBUTOS'], undo=False, es='EXPORTARATRIBUTOS', note='Exporta los atributos a un archivo CSV/TXT editable.')
def ATTOUT(ctx):
    ents = yield from ctx.select(filt=lambda e: bool(e.a.get('bloque')))
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getSaveFileName(ctx.dialog_parent(), 'Exportar atributos', ctx.engine.plugin.default_folder(),
                                          'Texto separado por tabuladores (*.txt);;CSV (*.csv)')
    if not path:
        return
    insts = []
    for e in ents:
        if e.a.get('inst') and e.a['inst'] not in insts:
            insts.append(e.a['inst'])
    rows = []
    tags = []
    for inst in insts:
        vals = {}
        name = ''
        for e in ctx.doc.entities(visible_only=False, expr='"inst" = \'%s\'' % inst):
            name = e.a.get('bloque') or name
            if e.kind == 'ATTRIB':
                t = e.d.get('tag', '')
                vals[t] = e.a['texto']
                if t not in tags:
                    tags.append(t)
        rows.append((inst, name, vals))
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f, delimiter='\t' if path.lower().endswith('.txt') else ';')
        w.writerow(['HANDLE', 'BLOCKNAME'] + tags)
        for inst, name, vals in rows:
            w.writerow(["'" + inst, name] + [vals.get(t, '') for t in tags])
    ctx.msg('%d bloques exportados. Edite el archivo y use ATTIN para importarlo.' % len(rows))


@command('ATTIN', ['IMPORTARATRIBUTOS'], es='IMPORTARATRIBUTOS')
def ATTIN(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getOpenFileName(ctx.dialog_parent(), 'Importar atributos', ctx.engine.plugin.default_folder(),
                                          'Texto o CSV (*.txt *.csv)')
    if not path:
        return
    with open(path, newline='', encoding='utf-8-sig') as f:
        data = list(csv.reader(f, delimiter='\t' if path.lower().endswith('.txt') else ';'))
    ensure(data, 'Archivo vacío.')
    tags = data[0][2:]
    n = 0
    for row in data[1:]:
        inst = row[0].lstrip("'")
        vals = dict(zip(tags, row[2:]))
        for e in list(ctx.doc.entities(visible_only=False, expr='"inst" = \'%s\'' % inst.replace("'", "''"))):
            if e.kind == 'ATTRIB' and e.d.get('tag') in vals and vals[e.d['tag']] != e.a['texto']:
                ctx.update(e, None, texto=vals[e.d['tag']])
                n += 1
    ctx.msg('%d atributos actualizados.' % n)


@command('ARCTEXT', ['TEXTOARCO'], es='TEXTOARCO', note='Coloca un texto letra a letra a lo largo de un arco.')
def ARCTEXT(ctx):
    r = yield from ctx.entity('Designe un arco', keys=('lin',), filt=lambda e: e.kind in ('ARC', 'CIRCLE'))
    if not r:
        return
    txt = yield GetString('Texto', spaces=True)
    if not txt:
        return
    h = yield GetDist('Altura', default=float(ctx.var('TEXTSIZE', 2.5)))
    k = yield GetKeyword('Posición', options=['Exterior', 'Interior'], default='Exterior')
    d = r[0].d
    c, rad = tuple(d['c']), d['r']
    outside = str(k).startswith('E')
    R = rad + (h * 0.3 if outside else -h * 1.3)
    widths = [E.text_size(ch, h)[0] * 1.05 for ch in txt]
    total = sum(widths) / R
    mid_a = d['a0'] + d['sw'] / 2 if r[0].kind == 'ARC' else math.pi / 2
    a = mid_a + total / 2 if outside else mid_a - total / 2
    inst = new_id()
    items = []
    for ch, w in zip(txt, widths):
        da = w / R
        am = a - da / 2 if outside else a + da / 2
        p = G.polar(c, am, R)
        rot = math.degrees(am - math.pi / 2) if outside else math.degrees(am + math.pi / 2)
        items.append(('TEXT', QgsGeometry.fromPointXY(QgsPointXY(*p)), {'texto': ch, 'altura': h, 'rotacion': rot, 'justif': 'BC',
                                                                      'inst': inst, 'estilo': ctx.var('TEXTSTYLE', 'Standard')}))
        a = a - da if outside else a + da
    ctx.add_many(items)


@command('TEXTFIT', ['AJUSTARTEXTO'], es='AJUSTARTEXTO', note='Ajusta la altura de un texto para que ocupe entre dos puntos.')
def TEXTFIT(ctx):
    r = yield from ctx.entity('Designe texto', keys=('pto',), filt=lambda e: e.kind in TXT)
    if not r:
        return
    e = r[0]
    p = E.point_of(e.geom)
    q = yield GetPoint('Precise punto final', base=p)
    w, _ = E.text_size(e.a['texto'], 1.0)
    ctx.update(e, None, altura=G.dist(p, q) / max(w, 1e-9), rotacion=math.degrees(G.angle_of(p, q)))


@command('TEXTMASK', ['MASCARATEXTO'], es='MÁSCARATEXTO', note='Crea una cobertura detrás de cada texto (deja ver el texto sobre sombreados).')
def TEXTMASK(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind in TXT)
    off = yield GetDist('Desfase de la máscara (factor de la altura)', default=0.35)
    for e in ents:
        box = E.outline_geom(e).buffer((e.a['altura'] or 2.5) * off, 2)
        ctx.add('WIPEOUT', box, capa=e.a['capa'], inst=e.a.get('inst') or '')
        ctx.doc.max_order += 1
        ctx.update(e, None, orden=ctx.doc.max_order)   # el texto queda delante de su máscara


@command('TEXTUNMASK', ['QUITARMASCARA'], es='QUITARMÁSCARA')
def TEXTUNMASK(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind in TXT)
    for e in ents:
        p = QgsGeometry.fromPointXY(QgsPointXY(*E.point_of(e.geom)))
        for w in list(ctx.doc.entities(rect=e.geom.buffer(1, 1).boundingBox(), keys=('pol',))):
            if w.kind == 'WIPEOUT' and w.geom.contains(p):
                ctx.delete([w])


@command('TCASE', ['CAMBIARMAYUSCULAS'], es='CAMBIARMAYÚSCULAS', note='Oración, minúsculas, MAYÚSCULAS, Título, iNVERTIR.')
def TCASE(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind in TXT)
    k = yield GetKeyword('Tipo', options=['Oración', 'minúsculas', 'MAYÚSCULAS', 'Título', 'iNVERTIR'], default='MAYÚSCULAS')
    k = str(k)
    f = {'ORACIÓN': lambda t: t[:1].upper() + t[1:].lower(), 'MINÚSCULAS': str.lower, 'MAYÚSCULAS': str.upper,
         'TÍTULO': str.title, 'INVERTIR': str.swapcase}.get(k, str.upper)
    for e in ents:
        ctx.update(e, None, texto=f(e.a['texto'] or ''))


@command('TCOUNT', ['NUMERARTEXTO'], es='NUMERARTEXTO', note='Numera textos (prefijo, sufijo, reemplazar) en orden X, Y o de selección.')
def TCOUNT(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind in TXT)
    if not ents:
        return
    k = yield GetKeyword('Ordenar objetos de texto por', options=['X', 'Y', 'Orden de selección'], default='Y')
    if str(k) == 'X':
        ents.sort(key=lambda e: E.point_of(e.geom)[0])
    elif str(k) == 'Y':
        ents.sort(key=lambda e: -E.point_of(e.geom)[1])
    start = yield GetString('Número inicial, incremento', default='1,1')
    try:
        a, b = (float(x) for x in start.split(','))
    except ValueError:
        a, b = 1.0, 1.0
    mode = yield GetKeyword('Colocar numeración', options=['Sobrescribir', 'Prefijo', 'Sufijo', 'Buscar y reemplazar'], default='Prefijo')
    find = ''
    if str(mode).startswith('B'):
        find = yield GetString('Texto que se reemplaza', spaces=True)
    for i, e in enumerate(ents):
        n = a + b * i
        s = str(int(n)) if n == int(n) else G.fmt(n, 4)
        t = e.a['texto'] or ''
        m = str(mode)
        nt = s if m == 'SOBRESCRIBIR' else (s + ' ' + t if m == 'PREFIJO' else (t + ' ' + s if m == 'SUFIJO' else t.replace(find, s)))
        ctx.update(e, None, texto=nt)


@command('TORIENT', ['ORIENTARTEXTO'], es='ORIENTARTEXTO', note='Gira los textos para que sean legibles (o a un ángulo dado).')
def TORIENT(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind in TXT)
    a = yield GetAngle('Nuevo ángulo absoluto (Intro = más legible)', allow_none=True)
    for e in ents:
        rot = math.degrees(a) if a is not None else E.readable(e.a['rotacion'] or 0.0)
        ctx.update(e, None, rotacion=rot)


@command('TCIRCLE', ['CIRCULOTEXTO'], es='CÍRCULOTEXTO', note='Encierra textos en círculos, ranuras o rectángulos.')
def TCIRCLE(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind in TXT)
    off = yield GetNumber('Distancia de desfase (factor de la altura)', default=0.35)
    k = yield GetKeyword('Encerrar con', options=['Círculos', 'Ranuras', 'Rectángulos'], default='Círculos')
    for e in ents:
        h = e.a['altura'] or 2.5
        box = E.text_box(e)
        c = G.mid(box[0], box[2])
        if str(k).startswith('C'):
            r = G.dist(box[0], box[2]) / 2 + h * off
            ctx.add_curve('CIRCLE', {'c': list(c), 'r': r}, capa=e.a['capa'])
        else:
            from qgis.core import Qgis
            poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in list(box) + [box[0]]]])
            if str(k).startswith('RA'):
                g = poly.buffer(h * off, 8)
            else:
                g = poly.buffer(h * off, 1, Qgis.EndCapStyle.Square, Qgis.JoinStyle.Miter, 5.0)
            ring = E.geom_lines(g)[0]
            ctx.add_pline([(p[0], p[1], 0.0) for p in ring[:-1]], True, capa=e.a['capa'])


alias('MPEDIT', 'PEDIT', FULL, 'Use la opción Múltiple de PEDIT.')


@command('FLATTEN', ['APLANAR'], es='APLANAR', note='Pone elevación y altura 3D a cero.')
def FLATTEN(ctx):
    ents = yield from ctx.select()
    k = yield GetKeyword('¿Eliminar líneas ocultas?', options=['Sí', 'No'], default='No')
    for e in ents:
        ctx.update(e, None, elev=0.0, altura_3d=0.0, entidad='REGION' if e.kind == 'SOLID3D' else e.kind)
    ctx.msg('%d objetos aplanados.' % len(ents))


@command('MOCORO', ['MOVCOPIAGIRAESCALA'], es='MOVCOPIAGIRAESCALA', note='Desplazar, Copiar, Girar y Escala en un solo comando.')
def MOCORO(ctx):
    ents = yield from ctx.select()
    if not ents:
        return
    base = yield GetPoint('Punto base')
    while True:
        k = yield GetKeyword('Opción', options=['Desplazar', 'Copiar', 'Girar', 'Escala', 'Base', 'Salir'], default='Salir')
        k = str(k)
        if k == 'SALIR':
            return
        if k == 'BASE':
            base = yield GetPoint('Nuevo punto base')
        elif k == 'DESPLAZAR':
            p = yield GetPoint('Segundo punto', base=base)
            M = G.Affine.translate(p[0] - base[0], p[1] - base[1])
            ents = apply_transform(ctx, ents, M)
            base = p
        elif k == 'COPIAR':
            p = yield GetPoint('Segundo punto', base=base)
            apply_transform(ctx, ents, G.Affine.translate(p[0] - base[0], p[1] - base[1]), copy=True)
        elif k == 'GIRAR':
            a = yield GetAngle('Ángulo de rotación', base=base)
            ents = apply_transform(ctx, ents, G.Affine.rotate(a, base))
        else:
            s = yield GetNumber('Factor de escala', default=1.0)
            ents = apply_transform(ctx, ents, G.Affine.scale_about(s, base))


@command('BREAKLINE', ['LINEAQUIEBRE', 'LÍNEAQUIEBRE'], es='LÍNEAQUIEBRE', note='Línea con el símbolo de quiebre en el centro.')
def BREAKLINE(ctx):
    p1 = yield GetPoint('Precise primer punto de la línea de quiebre')
    p2 = yield GetPoint('Precise segundo punto', base=p1)
    s = yield GetDist('Tamaño del símbolo', default=G.dist(p1, p2) / 10)
    m = G.mid(p1, p2)
    a = G.angle_of(p1, p2)
    u = G.polar((0, 0), a, 1.0)
    n = G.perp(u)
    pts = [p1, G.sub(m, G.mul(u, s / 2)), G.add(G.sub(m, G.mul(u, s / 4)), G.mul(n, s)),
           G.sub(G.add(m, G.mul(u, s / 4)), G.mul(n, s)), G.add(m, G.mul(u, s / 2)), p2]
    ctx.add_pline([(p[0], p[1], 0.0) for p in pts])


@command('SUPERHATCH', ['SUPERSOMBREADO'], status=INFO, undo=False, es='SUPERSOMBREADO', note='Use ARRAYRECT de un bloque recortado por un contorno con TRIM.')
def SUPERHATCH(ctx):
    ctx.msg('SUPERHATCH rellena con imágenes o bloques. Alternativa: ARRAYRECT del bloque y recorte con TRIM o EXTRIM.')


@command('SYSVDLG', ['DIALOGOVARIABLES'], undo=False, needs_doc=False, es='DIÁLOGOVARIABLES', note='Lista de variables de sistema editable.')
def SYSVDLG(ctx):
    from ..ui.dialogs import SysvarDialog
    SysvarDialog(ctx.dialog_parent(), ctx).run()


@command('DIMEX', ['EXPORTARESTILOCOTA'], undo=False, es='EXPORTARESTILOCOTA')
def DIMEX(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getSaveFileName(ctx.dialog_parent(), 'Exportar estilo de cota', ctx.engine.plugin.default_folder(),
                                          'Estilo de cota (*.dim.json)')
    if path:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({k: v for k, v in ctx.doc.meta.get('vars', {}).items() if k.startswith('DIM')}, f, indent=1)
        ctx.msg('Estilo de cota exportado.')


@command('DIMIM', ['IMPORTARESTILOCOTA'], undo=True, es='IMPORTARESTILOCOTA')
def DIMIM(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getOpenFileName(ctx.dialog_parent(), 'Importar estilo de cota', ctx.engine.plugin.default_folder(),
                                          'Estilo de cota (*.dim.json *.json)')
    if path:
        with open(path, encoding='utf-8') as f:
            for k, v in json.load(f).items():
                ctx.set_var(k, v)
        ctx.msg('Estilo de cota importado.')


@command('SHOWURLS', ['MOSTRARURL'], undo=False, es='MOSTRARURL')
def SHOWURLS(ctx):
    n = 0
    for e in ctx.doc.entities():
        if e.a.get('url'):
            ctx.msg('%s %s: %s' % (E.KIND_NAMES.get(e.kind, e.kind), e.uid, e.a['url']))
            n += 1
    ctx.msg('%d hipervínculos.' % n)
    ctx.engine.plugin.show_history()


@command('CHURLS', ['CAMBIARURL'], es='CAMBIARURL')
def CHURLS(ctx):
    r = yield from ctx.entity('Designe objeto con hipervínculo', filt=lambda e: bool(e.a.get('url')))
    if r:
        u = yield GetString('Nueva URL', default=r[0].a['url'], spaces=True)
        ctx.update(r[0], None, url=u or '')


@command('REPURLS', ['REEMPLAZARURL'], es='REEMPLAZARURL')
def REPURLS(ctx):
    a = yield GetString('Texto que se busca en las URL', spaces=True)
    b = yield GetString('Reemplazar por', spaces=True, default='')
    n = 0
    for e in list(ctx.doc.entities()):
        if e.a.get('url') and a and a in e.a['url']:
            ctx.update(e, None, url=e.a['url'].replace(a, b))
            n += 1
    ctx.msg('%d hipervínculos cambiados.' % n)


@command('EXPLAN', ['PLANEXPRESS'], status=PARTIAL, undo=False, es='PLANEXPRESS')
def EXPLAN(ctx):
    from .view import PLAN
    yield from PLAN(ctx)


@command('LSP', ['LISTALISP'], status=INFO, undo=False, needs_doc=False, es='LISTALISP', note='Las rutinas AutoLISP no se ejecutan; ver APPLOAD (Python).')
def LSP(ctx):
    ctx.msg('QPlaner-CAD no ejecuta AutoLISP. Los guiones .scr sí (SCRIPT) y las ampliaciones se escriben en Python (APPLOAD).')
