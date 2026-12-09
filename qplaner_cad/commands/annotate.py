"""Pestaña Anotar: textos, campos, directrices, tablas y escala de anotación."""
import csv
import datetime
import json
import math
import os

from qgis.core import QgsGeometry, QgsPointXY

from . import command, alias, FULL, PARTIAL, INFO
from ._util import is_kw, new_id, ensure
from ..core import entities as E
from ..core import geom as G
from ..engine.requests import GetPoint, GetCorner, GetDist, GetAngle, GetNumber, GetKeyword, GetString, Kw

JUST_OPTS = ['Alinear', 'aJustar', 'Centro', 'Medio', 'Derecha', 'SI', 'SC', 'SD', 'MI', 'MC', 'MD', 'II', 'IC', 'ID']
JUST_MAP = {'CENTRO': 'BC', 'MEDIO': 'MC', 'DERECHA': 'BR', 'SI': 'TL', 'SC': 'TC', 'SD': 'TR', 'MI': 'ML',
            'MC': 'MC', 'MD': 'MR', 'II': 'BL', 'IC': 'BC', 'ID': 'BR', 'ALINEAR': 'BL', 'AJUSTAR': 'BL',
            'TL': 'TL', 'TC': 'TC', 'TR': 'TR', 'ML': 'ML', 'MR': 'MR', 'BL': 'BL', 'BC': 'BC', 'BR': 'BR'}
TEXT_EDITABLE = ('TEXT', 'MTEXT', 'ATTDEF', 'ATTRIB', 'DIMTEXT', 'FIELD')


def style_height(ctx):
    st = (ctx.doc.meta.get('estilos_texto') or {}).get(ctx.var('TEXTSTYLE', 'Standard')) or {}
    return float(st.get('altura') or 0.0)


# ------------------------------------------------------------------ TEXT
@command('TEXT', ['DT', 'DTEXT', 'TEXTO'], es='TEXTO',
         note='Justificaciones SI..ID, Centro, Medio, Derecha; Alinear calcula la altura a partir de dos puntos.')
def TEXT(ctx):
    just = 'BL'
    while True:
        ctx.msg('Estilo de texto actual: "%s"  Altura de texto: %s  Anotativo: No  Justificar: %s' %
                (ctx.var('TEXTSTYLE', 'Standard'), ctx.fmt(float(ctx.var('TEXTSIZE', 2.5))), just))
        p = yield GetPoint('Precise punto inicial del texto', options=['Justificar', 'Estilo'])
        if is_kw(p, 'JUSTIFICAR'):
            j = yield GetKeyword('Indique una opción', options=JUST_OPTS)
            if j is not None:
                if str(j) in ('ALINEAR', 'AJUSTAR'):
                    p1 = yield GetPoint('Precise primer punto final de la línea base del texto')
                    p2 = yield GetPoint('Precise segundo punto final de la línea base del texto', base=p1)
                    txt = yield GetString('Indique texto', spaces=True)
                    if txt and not G.same(p1, p2):
                        w, _ = E.text_size(txt, 1.0)
                        h = G.dist(p1, p2) / max(w, 1e-9) if str(j) == 'ALINEAR' else float(ctx.var('TEXTSIZE', 2.5))
                        ctx.add_text(p1, txt, h, math.degrees(G.angle_of(p1, p2)), 'BL')
                    return
                just = JUST_MAP[str(j)]
            continue
        if is_kw(p, 'ESTILO'):
            name = yield GetString('Indique nombre de estilo o [?]', default=ctx.var('TEXTSTYLE', 'Standard'))
            if name == '?':
                ctx.msg('Estilos: ' + ', '.join(ctx.doc.meta.get('estilos_texto', {})))
            elif name in (ctx.doc.meta.get('estilos_texto') or {}):
                ctx.set_var('TEXTSTYLE', name)
            else:
                ctx.msg('No se encuentra el estilo de texto "%s".' % name)
            continue
        break
    if p is None:
        return
    h = style_height(ctx)
    if not h:
        h = yield GetDist('Precise altura', base=p, default=float(ctx.var('TEXTSIZE', 2.5)))
        ctx.set_var('TEXTSIZE', h)
    rot = yield GetAngle('Precise ángulo de rotación del texto', base=p, default=0.0)
    rot = math.degrees(rot or 0.0)
    line = 0
    while True:
        q = G.polar(p, math.radians(rot) - math.pi / 2, h * 1.6667 * line)
        txt = yield GetString('Indique texto (Intro en una línea vacía para terminar)', spaces=True, default='')
        if not txt:
            return
        ctx.add_text(q, txt, h, rot, just)
        line += 1


# ------------------------------------------------------------------ MTEXT
@command('MTEXT', ['T', 'MT', 'TEXTOM'], es='TEXTOM',
         note='Editor de texto de varias líneas con símbolos (%%c diámetro, %%d grados, %%p más/menos).')
def MTEXT(ctx):
    h = float(ctx.var('TEXTSIZE', 2.5))
    just = 'TL'
    rot = 0.0
    ctx.msg('Estilo de texto actual: "%s"  Altura de texto: %s  Anotativo: No' % (ctx.var('TEXTSTYLE', 'Standard'), ctx.fmt(h)))
    p1 = yield GetPoint('Precise primera esquina')
    while True:
        p2 = yield GetCorner('Precise esquina opuesta', base=p1,
                             options=['Altura', 'Justificar', 'Interlineado', 'Rotación', 'Estilo', 'Anchura', 'Columnas'])
        if is_kw(p2, 'ALTURA'):
            h = yield GetDist('Precise altura', default=h)
            ctx.set_var('TEXTSIZE', h)
        elif is_kw(p2, 'JUSTIFICAR'):
            j = yield GetKeyword('Indique justificación', options=['SI', 'SC', 'SD', 'MI', 'MC', 'MD', 'II', 'IC', 'ID'],
                                 default='SI')
            just = JUST_MAP[str(j)]
        elif is_kw(p2, 'ROTACIÓN'):
            rot = math.degrees((yield GetAngle('Precise ángulo de rotación', base=p1, default=0.0)) or 0.0)
        elif is_kw(p2, 'ESTILO'):
            name = yield GetString('Indique nombre de estilo', default=ctx.var('TEXTSTYLE', 'Standard'))
            if name in (ctx.doc.meta.get('estilos_texto') or {}):
                ctx.set_var('TEXTSTYLE', name)
        elif isinstance(p2, Kw):
            ctx.msg('Opción aceptada; el ajuste de líneas lo hace el editor (cada Intro es una línea nueva).')
        else:
            break
    from ..ui.dialogs import MTextDialog
    dlg = MTextDialog(ctx.dialog_parent(), '', h)
    if not dlg.run():
        return
    text = substitute_symbols(dlg.text())
    if not text.strip():
        return
    h = dlg.text_height()
    anchor = {'TL': p1, 'TC': ((p1[0] + p2[0]) / 2, p1[1]), 'TR': (p2[0], p1[1]),
              'ML': (p1[0], (p1[1] + p2[1]) / 2), 'MC': G.mid(p1, p2), 'MR': (p2[0], (p1[1] + p2[1]) / 2),
              'BL': (p1[0], p2[1]), 'BC': ((p1[0] + p2[0]) / 2, p2[1]), 'BR': p2}[just]
    ctx.add_text(anchor, text, h, rot, just, kind='MTEXT', datos={'w': abs(p2[0] - p1[0])})


def substitute_symbols(t):
    for a, b in (('%%c', 'Ø'), ('%%C', 'Ø'), ('%%d', '°'), ('%%D', '°'), ('%%p', '±'), ('%%P', '±'),
                 ('%%%', '%'), ('\\P', '\n')):
        t = t.replace(a, b)
    return t


@command('TEXTEDIT', ['DDEDIT', 'ED', 'EDITTEXTO'], es='EDITTEXTO', note='También con doble clic sobre el texto.')
def TEXTEDIT(ctx):
    while True:
        r = yield from ctx.entity('Designe un objeto de anotación', keys=('pto',), filt=lambda e: e.kind in TEXT_EDITABLE,
                                  allow_none=True)
        if not r:
            return
        e = r[0]
        if e.kind == 'MTEXT':
            from ..ui.dialogs import MTextDialog
            dlg = MTextDialog(ctx.dialog_parent(), e.a['texto'], e.a['altura'])
            if dlg.run():
                ctx.update(e, None, texto=substitute_symbols(dlg.text()), altura=dlg.text_height())
        elif e.kind == 'ATTRIB':
            v = yield GetString('Nuevo valor del atributo %s' % e.d.get('tag', ''), default=e.a['texto'], spaces=True)
            ctx.update(e, None, texto=v)
        elif e.kind == 'DIMTEXT':
            from .dims import edit_dim_text
            v = yield GetString('Nuevo texto de cota (<> = medida)', default='<>', spaces=True)
            edit_dim_text(ctx, e, v)
        else:
            v = yield GetString('Texto', default=e.a['texto'], spaces=True)
            ctx.update(e, None, texto=substitute_symbols(v))


# ------------------------------------------------------------------ STYLE
@command('STYLE', ['ST', 'ESTILO'], undo=True, es='ESTILO', note='Fuente, altura fija, factor de anchura y oblicuidad (estos dos se guardan pero no se dibujan).')
def STYLE(ctx):
    from ..ui.dialogs import TextStyleDialog
    dlg = TextStyleDialog(ctx.dialog_parent(), dict(ctx.doc.meta.get('estilos_texto') or {}), ctx.var('TEXTSTYLE', 'Standard'))
    if dlg.run():
        ctx.doc.set_meta('estilos_texto', dlg.styles)
        ctx.set_var('TEXTSTYLE', dlg.current)
        ctx.doc.dirty_style = True


# ------------------------------------------------------------------ utilidades de texto
def text_anchor(ent, just):
    """Punto de inserción que tendría el texto con otra justificación sin moverse."""
    box = E.text_box(ent)
    x = {'L': 0.0, 'C': 0.5, 'R': 1.0}[just[1]]
    y = {'B': 0.0, 'M': 0.5, 'T': 1.0}[just[0]]
    b0, b1, b2, b3 = box
    bottom = G.add(b0, G.mul(G.sub(b1, b0), x))
    top = G.add(b3, G.mul(G.sub(b2, b3), x))
    if just[0] == 'T' and ent.kind != 'MTEXT':
        h = ent.a.get('altura') or 2.5
        top = G.add(bottom, G.mul(G.norm(G.sub(top, bottom)), h))
    return G.add(bottom, G.mul(G.sub(top, bottom), y))


@command('JUSTIFYTEXT', ['JUSTIFICATEXTO'], es='JUSTIFICATEXTO')
def JUSTIFYTEXT(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind in TEXT_EDITABLE)
    if not ents:
        return
    j = yield GetKeyword('Indique una opción de justificación', options=['Izquierda', 'Centro', 'Medio', 'Derecha', 'SI', 'SC',
                                                                        'SD', 'MI', 'MC', 'MD', 'II', 'IC', 'ID'], default='Izquierda')
    just = {'IZQUIERDA': 'BL'}.get(str(j), JUST_MAP.get(str(j), 'BL'))
    for e in ents:
        p = text_anchor(e, just)
        ctx.update(e, QgsGeometry.fromPointXY(QgsPointXY(*p)), justif=just)


@command('SCALETEXT', ['ESCALATEXTO'], es='ESCALATEXTO')
def SCALETEXT(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind in TEXT_EDITABLE)
    if not ents:
        return
    yield GetKeyword('Indique opción de punto base para escala', options=['Existente', 'Izquierda', 'Centro', 'Medio',
                                                                          'Derecha'], default='Existente')
    h = yield GetDist('Precise nueva altura del modelo', options=['Coincidir objeto', 'Factor de escala'],
                      default=float(ctx.var('TEXTSIZE', 2.5)))
    if is_kw(h, 'COINCIDIR OBJETO'):
        r = yield from ctx.entity('Designe un objeto de texto con la altura deseada', keys=('pto',),
                                  filt=lambda e: e.kind in TEXT_EDITABLE)
        h = r[0].a.get('altura') if r else None
        if not h:      # antes se escribía altura vacía en todos los textos y desaparecían
            ctx.msg('No se designó un texto con altura.')
            return
        for e in ents:
            ctx.update(e, None, altura=h)
        return
    if is_kw(h, 'FACTOR DE ESCALA'):
        k = yield GetNumber('Precise factor de escala', default=1.0)
        for e in ents:
            ctx.update(e, None, altura=(e.a['altura'] or 2.5) * k)
        return
    for e in ents:
        ctx.update(e, None, altura=h)
    ctx.msg('%d objeto(s) cambiado(s).' % len(ents))


@command('TEXTALIGN', ['ALINEARTEXTO'], status=PARTIAL, es='ALINEARTEXTO',
         note='Alinea los textos con el de referencia a lo largo de la dirección indicada (opción Distribuir para espaciado uniforme).')
def TEXTALIGN(ctx):
    ents = yield from ctx.select('Designe objetos de texto que desea alinear', keys=('pto',), filt=lambda e: e.kind in TEXT_EDITABLE)
    if not ents:
        return
    r = yield from ctx.entity('Designe el objeto de texto con el que desea alinearlos', keys=('pto',))
    if not r:
        return
    ref = E.point_of(r[0].geom)
    q = yield GetPoint('Precise segundo punto', base=ref, options=['Distribuir'])
    dist_mode = is_kw(q, 'DISTRIBUIR')
    if dist_mode:
        q = yield GetPoint('Precise segundo punto', base=ref)
    if G.same(q, ref):
        ctx.msg('El segundo punto debe ser distinto del texto de referencia.')
        return
    d = G.norm(G.sub(q, ref))
    others = [e for e in ents if e.uid != r[0].uid]
    others.sort(key=lambda e: G.dot(G.sub(E.point_of(e.geom), ref), d))
    span = max([G.dot(G.sub(E.point_of(e.geom), ref), d) for e in others] or [1.0])
    for i, e in enumerate(others):
        t = span * (i + 1) / len(others) if dist_mode else G.dot(G.sub(E.point_of(e.geom), ref), d)
        p = G.add(ref, G.mul(d, t))
        ctx.update(e, QgsGeometry.fromPointXY(QgsPointXY(*p)))


@command('TXT2MTXT', ['TEXTOAMTEXTO'], es='TEXTOAMTEXTO')
def TXT2MTXT(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind in ('TEXT', 'MTEXT'))
    if not ents:
        return
    ents.sort(key=lambda e: (-E.point_of(e.geom)[1], E.point_of(e.geom)[0]))
    first = ents[0]
    box = E.text_box(first)
    text = '\n'.join(e.a['texto'] for e in ents)
    ctx.delete(ents)
    ctx.add_text(box[3], text, first.a['altura'], first.a['rotacion'], 'TL', kind='MTEXT', capa=first.a['capa'],
                 color=first.a['color'], estilo=first.a['estilo'])


@command('FIND', ['BUSCAR'], undo=True, es='BUSCAR', note='Buscar y reemplazar en textos, atributos y textos de cota.')
def FIND(ctx):
    from ..ui.dialogs import FindDialog
    dlg = FindDialog(ctx.dialog_parent(), ctx)
    dlg.run()


@command('SPELL', ['SP', 'ORTOGRAFIA', 'ORTOGRAFÍA'], status=PARTIAL, es='ORTOGRAFÍA',
         note='Lista las palabras dudosas comparando con un vocabulario básico en español y las palabras de AYUDA. '
              'No incluye un diccionario completo.')
def SPELL(ctx):
    from ..ui.dialogs import SpellDialog
    SpellDialog(ctx.dialog_parent(), ctx).run()


# ------------------------------------------------------------------ FIELD
FIELD_TYPES = ['Fecha', 'Hora', 'NombreArchivo', 'Autor', 'Titulo', 'Area', 'Longitud', 'Perimetro', 'Coordenadas',
               'NumeroObjetos', 'Expresion']


def eval_field(doc, d):
    t = d.get('campo')
    now = datetime.datetime.now()
    props = doc.meta.get('props') or {}
    prec = int(doc.var('LUPREC', 4))
    if t == 'Fecha':
        return now.strftime(d.get('fmt') or '%d/%m/%Y')
    if t == 'Hora':
        return now.strftime('%H:%M')
    if t == 'NombreArchivo':
        return os.path.basename(doc.path)
    if t == 'Autor':
        return props.get('autor', '')
    if t == 'Titulo':
        return props.get('titulo', '')
    if t == 'NumeroObjetos':
        return str(doc.count())
    if t in ('Area', 'Longitud', 'Perimetro', 'Coordenadas'):
        ent = None
        for k in ('pol', 'lin', 'pto'):
            ent = doc.get(k, d.get('uid', ''))
            if ent:
                break
        if not ent:
            return '####'
        if t == 'Coordenadas':
            c = ent.geom.centroid().asPoint()
            return '%s, %s' % (G.fmt(c.x(), prec), G.fmt(c.y(), prec))
        from ..commands._util import poly_from_closed
        if t == 'Area':
            g = poly_from_closed(ent)
            return G.fmt(g.area(), prec) if g else '####'
        if t == 'Perimetro':
            g = poly_from_closed(ent)
            return G.fmt(g.length(), prec) if g else G.fmt(ent.geom.length(), prec)
        return G.fmt(ent.geom.length(), prec)
    if t == 'Expresion':
        from qgis.core import QgsExpression, QgsExpressionContext, QgsExpressionContextUtils, QgsProject
        e = QgsExpression(d.get('expr', ''))
        c = QgsExpressionContext()
        c.appendScopes(QgsExpressionContextUtils.globalProjectLayerScopes(doc.layers['lin']))
        v = e.evaluate(c)
        return '####' if e.hasEvalError() else str(v)
    return '####'


@command('FIELD', ['CAMPO'], es='CAMPO', note='Fecha, hora, archivo, autor, título, área/longitud/perímetro de un objeto, '
                                              'número de objetos o una expresión de QGIS. Se actualizan con UPDATEFIELD.')
def FIELD(ctx):
    k = yield GetKeyword('Tipo de campo', options=['Fecha', 'Hora', 'NombreArchivo', 'Autor', 'Titulo', 'Area', 'Longitud',
                                                   'Perimetro', 'Coordenadas', 'NumeroObjetos', 'Expresion'], default='Fecha')
    t = next(x for x in FIELD_TYPES if x.upper() == str(k))
    d = {'campo': t}
    if t in ('Area', 'Longitud', 'Perimetro', 'Coordenadas'):
        r = yield from ctx.entity('Designe el objeto')
        if not r:
            return
        d['uid'] = r[0].uid
    if t == 'Expresion':
        d['expr'] = yield GetString('Expresión de QGIS (por ejemplo @project_title o now())', spaces=True)
    p = yield GetPoint('Precise punto de inserción del campo')
    pre = yield GetString('Texto antes del campo (opcional)', default='', spaces=True)
    d['pre'] = pre or ''
    ctx.add_text(p, d['pre'] + eval_field(ctx.doc, d), kind='FIELD', datos=d)


@command('UPDATEFIELD', ['ACTUALIZARCAMPO'], es='ACTUALIZARCAMPO')
def UPDATEFIELD(ctx):
    ents = yield from ctx.select(keys=('pto',), filt=lambda e: e.kind == 'FIELD')
    for e in ents:
        ctx.update(e, None, texto=e.d.get('pre', '') + eval_field(ctx.doc, e.d))
    ctx.msg('%d campo(s) actualizado(s).' % len(ents))


# ------------------------------------------------------------------ MLEADER
def arrow_poly(tip, ang, size):
    """Triángulo de flecha con la punta en `tip` apuntando en dirección `ang`."""
    w = size / 6.0
    back = G.polar(tip, ang + math.pi, size)
    a = G.polar(back, ang + math.pi / 2, w)
    b = G.polar(back, ang - math.pi / 2, w)
    return QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in (tip, a, b, tip)]])


def make_leader(ctx, pts, text, inst=None, kind='LEADER'):
    inst = inst or new_id()
    sz = float(ctx.var('DIMASZ', 2.5)) * float(ctx.var('DIMSCALE', 1.0))
    h = float(ctx.var('DIMTXT', 2.5)) * float(ctx.var('DIMSCALE', 1.0))
    items = [('LEADER', E.geom_from_points(pts), {'inst': inst, 'datos': {'pts': [list(p) for p in pts]}}),
             ('DIMARROW', arrow_poly(pts[0], G.angle_of(pts[1], pts[0]), sz), {'inst': inst})]
    land = pts[-1]
    right = pts[-1][0] >= pts[-2][0]
    if text:
        tp = G.add(land, (h * 0.5 if right else -h * 0.5, 0))
        items.append(('MTEXT', QgsGeometry.fromPointXY(QgsPointXY(*tp)),
                      {'inst': inst, 'texto': text, 'altura': h, 'justif': 'ML' if right else 'MR',
                       'estilo': ctx.var('TEXTSTYLE', 'Standard')}))
    return ctx.add_many(items)


@command('MLEADER', ['MLD', 'DIRECTRIZM'], es='DIRECTRIZM', note='Punta de flecha, punto de apoyo y texto. Opciones Primero contenido.')
def MLEADER(ctx):
    p = yield GetPoint('Precise ubicación de punta de flecha de directriz', options=['primero Pie', 'primero Contenido', 'Opciones'])
    content_first = False
    if is_kw(p, 'OPCIONES'):
        ctx.msg('Tamaño de flecha DIMASZ y altura de texto DIMTXT (se cambian con DIMSTYLE).')
        p = yield GetPoint('Precise ubicación de punta de flecha de directriz')
    if is_kw(p, 'PRIMERO CONTENIDO'):
        content_first = True
        q = yield GetPoint('Precise ubicación del texto')
        p = yield GetPoint('Precise ubicación de punta de flecha de directriz', base=q)
        pts = [p, q]
    else:
        if is_kw(p, 'PRIMERO PIE'):
            p = yield GetPoint('Precise ubicación de punta de flecha de directriz')
        q = yield GetPoint('Precise ubicación de pie de directriz', base=p)
        pts = [p, q]
    land = G.add(pts[-1], (float(ctx.var('DIMASZ', 2.5)) * (1 if pts[-1][0] >= pts[0][0] else -1), 0))
    pts.append(land)
    text = yield GetString('Indique el texto (use \\P para salto de línea)', spaces=True, default='')
    make_leader(ctx, pts, substitute_symbols(text or ''))


alias('QLEADER', 'MLEADER', PARTIAL, 'Se crea como directriz múltiple.')
alias('LEADER', 'MLEADER', PARTIAL, 'Se crea como directriz múltiple.')


@command('MLEADEREDIT', ['EDITDIRECTRIZM', 'MLE'], status=PARTIAL, es='EDITDIRECTRIZM', note='Añadir y Eliminar directrices.')
def MLEADEREDIT(ctx):
    r = yield from ctx.entity('Designe directriz múltiple', filt=lambda e: e.kind in ('LEADER', 'MTEXT', 'DIMARROW') and e.a.get('inst'))
    if not r:
        return
    inst = r[0].a['inst']
    parts = [e for e in ctx.doc.by_attr('inst', inst)]
    leaders = [e for e in parts if e.kind == 'LEADER']
    k = yield GetKeyword('Indique una opción', options=['Añadir directriz', 'Eliminar directriz'], default='Añadir directriz')
    if str(k).startswith('E'):
        rr = yield from ctx.entity('Designe directriz que desea eliminar', filt=lambda e: e.kind == 'LEADER' and e.a.get('inst') == inst)
        if rr and len(leaders) > 1:
            tip = tuple(rr[0].d['pts'][0])
            arrows = [e for e in parts if e.kind == 'DIMARROW' and e.geom.distance(QgsGeometry.fromPointXY(QgsPointXY(*tip))) < 1e-6]
            ctx.delete([rr[0]] + arrows[:1])
        return
    land = tuple(leaders[0].d['pts'][-2]) if leaders else E.point_of(r[0].geom)
    while True:
        p = yield GetPoint('Precise ubicación de punta de flecha de directriz', base=land, allow_none=True)
        if p is None:
            return
        sz = float(ctx.var('DIMASZ', 2.5)) * float(ctx.var('DIMSCALE', 1.0))
        ctx.add_many([('LEADER', E.geom_from_points([p, land]), {'inst': inst, 'datos': {'pts': [list(p), list(land)]}}),
                      ('DIMARROW', arrow_poly(p, G.angle_of(land, p), sz), {'inst': inst})])


@command('MLEADERALIGN', ['ALINEARDIRECTRIZM', 'MLA'], status=PARTIAL, es='ALINEARDIRECTRIZM',
         note='Alinea verticalmente los textos de las directrices con el de la directriz de referencia.')
def MLEADERALIGN(ctx):
    ents = yield from ctx.select('Designe directrices múltiples', filt=lambda e: e.kind == 'MTEXT' and e.a.get('inst'))
    texts = [e for e in ents if e.kind == 'MTEXT']
    r = yield from ctx.entity('Designe directriz múltiple con la que alinear', filt=lambda e: e.a.get('inst'))
    if not r or not texts:
        return
    ref = [e for e in ctx.doc.by_attr('inst', r[0].a['inst']) if e.kind == 'MTEXT']
    if not ref:
        return
    x = E.point_of(ref[0].geom)[0]
    for t in texts:
        p = E.point_of(t.geom)
        dx = x - p[0]
        for part in [e for e in ctx.doc.by_attr('inst', t.a['inst'])]:
            if part.kind == 'MTEXT':
                ctx.update(part, QgsGeometry.fromPointXY(QgsPointXY(p[0] + dx, p[1])))
            elif part.kind == 'LEADER':
                pts = [list(q) for q in part.d['pts']]
                pts[-1][0] += dx
                pts[-2][0] += dx
                ctx.update(part, E.geom_from_points([tuple(q) for q in pts]), datos={'pts': pts})


@command('MLEADERCOLLECT', ['RECOPILARDIRECTRIZM', 'MLC'], status=INFO, es='RECOPILARDIRECTRIZM',
         note='Las directrices con bloques no existen en QPlaner-CAD; use una directriz con texto de varias líneas.')
def MLEADERCOLLECT(ctx):
    ctx.msg('En AutoCAD junta varias directrices con bloque (globos) en una sola. En QPlaner-CAD las directrices '
            'llevan texto: escriba los números en una sola directriz (por ejemplo "1, 2, 3") con MLEADER.')


@command('MLEADERSTYLE', ['ESTILODIRECTRIZM', 'MLS'], status=PARTIAL, undo=False, es='ESTILODIRECTRIZM',
         note='El tamaño de flecha y la altura del texto se toman del estilo de cota (DIMSTYLE).')
def MLEADERSTYLE(ctx):
    from .dims import DIMSTYLE
    return DIMSTYLE(ctx)


# ------------------------------------------------------------------ TABLE
def _cell_value(cells, txt, depth=0):
    if not txt or not str(txt).startswith('=') or depth > 5:
        return txt
    from ..engine.inputparse import safe_eval
    expr = str(txt)[1:]
    import re

    def rng(m):
        c0, r0, c1, r1 = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
        vals = []
        for r in range(min(r0, r1), max(r0, r1) + 1):
            for c in range(min(ord(c0), ord(c1)), max(ord(c0), ord(c1)) + 1):
                v = _lookup(cells, chr(c), r, depth)
                try:
                    vals.append(float(v))
                except (TypeError, ValueError):
                    pass
        return repr(vals)
    expr = re.sub(r'([A-Z])(\d+):([A-Z])(\d+)', rng, expr.upper())
    names = {}
    for m in re.finditer(r'\b([A-Z])(\d+)\b', expr):
        try:
            names[m.group(0)] = float(_lookup(cells, m.group(1), int(m.group(2)), depth))
        except (TypeError, ValueError):
            names[m.group(0)] = 0.0
    expr = re.sub(r'SUM\(\[(.*?)\]\)', lambda m: '(' + ('+'.join(m.group(1).split(',')) or '0') + ')', expr)
    expr = re.sub(r'AVERAGE\(\[(.*?)\]\)', lambda m: '((%s)/%d)' % ('+'.join(m.group(1).split(',')) or '0',
                                                                    max(len(m.group(1).split(',')), 1)), expr)
    expr = re.sub(r'COUNT\(\[(.*?)\]\)', lambda m: str(len([x for x in m.group(1).split(',') if x.strip()])), expr)
    try:
        return G.fmt(safe_eval(expr, names), 4)
    except Exception:
        return '#####'


def _lookup(cells, col, row, depth):
    c = ord(col) - 65
    r = row - 1
    if 0 <= r < len(cells) and 0 <= c < len(cells[r]):
        return _cell_value(cells, cells[r][c], depth + 1)
    return None


def build_table(ctx, inst, meta):
    """(Re)crea líneas y textos de una tabla a partir de sus datos."""
    old = [e for e in ctx.doc.by_attr('inst', inst)]
    if old:
        ctx.delete(old)
    x0, y0 = meta['ins']
    cw, rh = meta['cw'], meta['rh']
    cells = meta['cells']
    nr = len(cells)
    nc = max(len(r) for r in cells) if cells else 1
    h = meta.get('h', rh * 0.4)
    items = []
    W = cw * nc
    H = rh * nr
    for i in range(nr + 1):
        items.append(('TABLE', E.geom_from_points([(x0, y0 - i * rh), (x0 + W, y0 - i * rh)]), {'inst': inst}))
    for j in range(nc + 1):
        y_end = y0 - H
        if j not in (0, nc) and meta.get('title'):
            items.append(('TABLE', E.geom_from_points([(x0 + j * cw, y0 - rh), (x0 + j * cw, y_end)]), {'inst': inst}))
        else:
            items.append(('TABLE', E.geom_from_points([(x0 + j * cw, y0), (x0 + j * cw, y_end)]), {'inst': inst}))
    items[0] = ('TABLE', items[0][1], {'inst': inst, 'datos': meta})
    for i, row in enumerate(cells):
        for j, txt in enumerate(row):
            v = _cell_value(cells, txt)
            if v in (None, ''):
                continue
            if i == 0 and meta.get('title'):
                if j > 0:
                    continue
                p = (x0 + W / 2, y0 - rh / 2)
            else:
                p = (x0 + j * cw + cw / 2, y0 - i * rh - rh / 2)
            items.append(('TEXT', QgsGeometry.fromPointXY(QgsPointXY(*p)),
                          {'inst': inst, 'texto': str(v), 'altura': h * (1.2 if i == 0 and meta.get('title') else 1.0),
                           'justif': 'MC', 'estilo': ctx.var('TEXTSTYLE', 'Standard')}))
    ctx.add_many(items)


@command('TABLE', ['TB', 'TABLA'], es='TABLA', note='Filas, columnas, título y celdas con fórmulas (=A1+B2, =SUM(A2:A5), AVERAGE, COUNT). '
                                                 'Se edita con TABLEDIT (o doble clic).')
def TABLE(ctx):
    from ..ui.dialogs import TableDialog
    dlg = TableDialog(ctx.dialog_parent())
    if not dlg.run():
        return
    v = dlg.values()
    p = yield GetPoint('Precise punto de inserción (esquina superior izquierda)')
    rows = v['rows'] + (1 if v['title'] else 0) + (1 if v['header'] else 0)
    cells = [['' for _ in range(v['cols'])] for _ in range(rows)]
    if v['title']:
        cells[0][0] = v['title']
    meta = {'ins': list(p), 'cw': v['cw'], 'rh': v['rh'], 'h': v['h'], 'cells': cells, 'title': bool(v['title'])}
    if v.get('csv'):
        try:
            with open(v['csv'], newline='', encoding='utf-8-sig') as f:
                data = list(csv.reader(f))
            start = 1 if v['title'] else 0
            meta['cells'] = cells[:start] + [r for r in data]
            width = max(len(r) for r in meta['cells'])
            meta['cells'] = [r + [''] * (width - len(r)) for r in meta['cells']]
            meta['link'] = v['csv']
        except Exception as ex:
            ctx.msg('No se pudo leer el CSV: %s' % ex)
    inst = new_id()
    build_table(ctx, inst, meta)
    ctx.msg('Tabla creada. Use TABLEDIT para escribir en las celdas.')


@command('TABLEDIT', ['EDITTABLA'], es='EDITTABLA')
def TABLEDIT(ctx):
    r = yield from ctx.entity('Designe una tabla', filt=lambda e: e.a.get('inst') and e.kind in ('TABLE', 'TEXT'))
    if not r:
        return
    inst = r[0].a['inst']
    head = [e for e in ctx.doc.by_attr('inst', inst) if e.kind == 'TABLE' and e.d.get('cells')]
    if not head:
        ctx.msg('No es una tabla.')
        return
    meta = head[0].d
    from ..ui.dialogs import TableEditDialog
    dlg = TableEditDialog(ctx.dialog_parent(), meta['cells'])
    if dlg.run():
        meta = dict(meta)
        meta['cells'] = dlg.cells()
        build_table(ctx, inst, meta)


@command('TABLESTYLE', ['ESTILOTABLA', 'TS'], status=PARTIAL, undo=False, es='ESTILOTABLA',
         note='El tamaño de celdas y la altura de texto se eligen al crear cada tabla.')
def TABLESTYLE(ctx):
    ctx.msg('Las tablas de QPlaner-CAD usan el estilo de texto actual (%s). Anchura de columna, altura de fila y '
            'altura de texto se indican en el cuadro de TABLE.' % ctx.var('TEXTSTYLE', 'Standard'))


@command('TABLEEXPORT', ['EXPORTARTABLA'], undo=False, es='EXPORTARTABLA')
def TABLEEXPORT(ctx):
    r = yield from ctx.entity('Designe una tabla', filt=lambda e: e.a.get('inst') and e.kind in ('TABLE', 'TEXT'))
    if not r:
        return
    head = [e for e in ctx.doc.by_attr('inst', r[0].a['inst']) if e.d.get('cells')]
    if not head:
        return
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getSaveFileName(ctx.dialog_parent(), 'Exportar tabla', '', 'CSV (*.csv)')
    if not path:
        return
    cells = head[0].d['cells']
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        for row in cells:
            w.writerow([_cell_value(cells, c) for c in row])
    ctx.msg('Tabla exportada a %s' % path)


# ------------------------------------------------------------------ escala de anotación
@command('CANNOSCALE', ['ESCALAANOTACION'], undo=False, es='ESCALAANOTACION',
         note='Fija la escala de anotación. La altura de textos y cotas nuevas se multiplica por el denominador '
              '(1:50 -> 2.5 mm en papel = 125 unidades).')
def CANNOSCALE(ctx):
    cur = ctx.var('CANNOSCALE', '1:1')
    ctx.msg('Escalas disponibles: ' + ', '.join(ctx.doc.meta.get('escalas') or []))
    v = yield GetString('Indique nuevo valor para CANNOSCALE', default=cur)
    if v and v.count(':') == 1:
        a, b = v.split(':')
        try:
            k = float(b) / float(a)
            if k <= 0:
                raise ValueError
            ctx.set_var('CANNOSCALE', v)
            ctx.set_var('DIMSCALE', k)
            ctx.msg('CANNOSCALE = %s. DIMSCALE ajustado a %s para cotas y directrices nuevas.' % (v, ctx.fmt(k)))
        except (ValueError, ZeroDivisionError):
            ctx.msg('Escala no válida: %s' % v)


@command('SCALELISTEDIT', ['EDITARLISTAESCALAS'], undo=True, es='EDITARLISTAESCALAS')
def SCALELISTEDIT(ctx):
    from ..ui.dialogs import ListEditDialog
    dlg = ListEditDialog(ctx.dialog_parent(), 'Lista de escalas', list(ctx.doc.meta.get('escalas') or []),
                         'Escriba escalas como 1:50 o 2:1')
    if dlg.run():
        ctx.doc.set_meta('escalas', dlg.items())


for _n, _t in (('OBJECTSCALE', 'Asigna varias escalas a un objeto anotativo.'),
               ('AIOBJECTSCALEADD', 'Añade escalas a objetos anotativos.'),
               ('AIOBJECTSCALEREMOVE', 'Suprime escalas de objetos anotativos.'),
               ('ANNORESET', 'Restablece la posición de los objetos anotativos.'),
               ('ANNOALLVISIBLE', 'Muestra los objetos anotativos de todas las escalas.'),
               ('ANNOAUTOSCALE', 'Añade la escala actual a los objetos anotativos.')):
    def _mk(n, t):
        @command(n, [], status=INFO, undo=False, needs_doc=False,
                 note='QPlaner-CAD no tiene objetos anotativos. Para cada escala de impresión fije CANNOSCALE antes de '
                      'crear textos y cotas, o cambie su altura con SCALETEXT.')
        def _f(ctx):
            ctx.msg('%s (AutoCAD): %s En QPlaner-CAD: fije CANNOSCALE antes de anotar o use SCALETEXT.' % (n, t))
        return _f
    _mk(_n, _t)
