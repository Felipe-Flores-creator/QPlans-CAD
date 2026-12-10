"""Escala de anotación (CANNOSCALE) y objetos anotativos.

El dibujo está en metros; los tamaños de anotación se piensan en milímetros de papel, como en AutoCAD.
A la escala 1:N, 1 mm de papel ocupa N/1000 m en el dibujo:  k = N / 1000  (2.5 mm a 1:500 = 1.25 m).

Un objeto anotativo (texto, texto múltiple, cota, directriz) guarda en sus datos 'anno_k', el factor para el
que está dimensionado. Al cambiar CANNOSCALE, todos se reajustan por k_nuevo / k_guardado (rescale_all), en
una sola operación del dibujo. Cada objeto tiene una sola representación: la de la escala actual.
"""
import json

from qgis.core import QgsExpression

PAPER_MM_TO_M = 0.001


def scale_factor(text):
    """'1:500' -> 500.0, '2:1' -> 0.5, '500' -> 500.0; None si no es una escala."""
    t = str(text or '').strip().replace(' ', '')
    try:
        if ':' in t:
            a, b = t.split(':', 1)
            f = float(b.replace(',', '.')) / float(a.replace(',', '.'))
        else:
            f = float(t.replace(',', '.'))
        return f if f > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def scale_text(f):
    if f >= 1:
        return '1:%s' % ('%g' % f)
    return '%s:1' % ('%g' % (1.0 / f))


def k_of(doc):
    """Metros del dibujo por milímetro de papel a la escala de anotación actual."""
    f = scale_factor(doc.var('CANNOSCALE', '1:1') if doc is not None else '1:1') or 1.0
    return f * PAPER_MM_TO_M


def text_style_annotative(doc):
    st = (doc.meta.get('estilos_texto') or {}).get(doc.var('TEXTSTYLE', 'Standard')) or {}
    return bool(st.get('anotativo'))


def is_on(doc, text=False):
    """¿Los objetos nuevos son anotativos? (ANOTATIVO activado, o el estilo de texto actual lo es)."""
    if doc is None:
        return False
    try:
        if int(doc.var('ANNOTATIVE', 0)):
            return True
    except (TypeError, ValueError):
        pass
    return bool(text and text_style_annotative(doc))


def paper_text_height(doc):
    try:
        return float(doc.var('ANNOTEXTSIZE', 2.5))
    except (TypeError, ValueError):
        return 2.5


def _like(key):
    return '"datos" LIKE %s' % QgsExpression.quotedValue('%"' + key + '"%')


def annotative_entities(doc):
    """(textos sueltos, cabezas de cota, directrices) anotativos."""
    texts = [e for e in doc.entities(expr='"entidad" IN (\'TEXT\', \'MTEXT\') AND ' + _like('anno_k'), keys=('pto',),
                                     visible_only=False) if not e.a.get('inst')]
    dims = [e for e in doc.entities(expr='"entidad" = \'DIM\' AND ' + _like('anno_k'), keys=('lin',), visible_only=False)]
    leaders = [e for e in doc.entities(expr='"entidad" = \'LEADER\' AND ' + _like('anno_k'), keys=('lin',),
                                       visible_only=False)]
    return texts, dims, leaders


def has_annotative(doc):
    return any(annotative_entities(doc))


DIM_LEN_KEYS = ('txt', 'asz', 'exo', 'exe', 'gap', 'tsz')


def rescale_all(doc, k):
    """Lleva todos los objetos anotativos al factor k. Devuelve cuántos cambiaron. Va dentro de la operación
    abierta (o abre una): se deshace de una vez."""
    from ..commands.dimassoc import _rebuild
    from ..commands.annotate import arrow_poly
    from . import geom as G
    n = 0
    doc.begin('ESCALAANOTACION')
    try:
        texts, dims, leaders = annotative_entities(doc)
        for e in texts:
            old = float(e.d.get('anno_k') or k)
            r = k / old if old > 0 else 1.0
            if abs(r - 1.0) < 1e-12:
                continue
            d = dict(e.d)
            d['anno_k'] = k
            if 'w' in d and isinstance(d['w'], (int, float)):
                d['w'] = d['w'] * r
            doc.update(e, None, altura=(e.a.get('altura') or 0.0) * r, datos=d)
            n += 1
        for head in dims:
            data = dict(head.d)
            old = float(data.get('anno_k') or k)
            r = k / old if old > 0 else 1.0
            if abs(r - 1.0) < 1e-12:
                continue
            st = dict(data.get('st') or {})
            for key in DIM_LEN_KEYS:
                if isinstance(st.get(key), (int, float)):
                    st[key] = st[key] * r
            data['st'] = st
            data['anno_k'] = k
            data.pop('tp', None)            # el texto vuelve a su lugar junto a la línea de cota
            _rebuild(doc, head, data)
            n += 1
        for ld in leaders:
            d = dict(ld.d)
            old = float(d.get('anno_k') or k)
            r = k / old if old > 0 else 1.0
            if abs(r - 1.0) < 1e-12:
                continue
            pts = [tuple(p) for p in d.get('pts') or []]
            if len(pts) < 2:
                continue
            land = pts[-1]
            for part in doc.by_attr('inst', ld.a['inst']):
                if part.kind == 'DIMARROW':
                    from qgis.core import QgsGeometry
                    g = arrow_poly(pts[0], G.angle_of(pts[1], pts[0]), float(d.get('asz', 2.5)) * r)
                    doc.update(part, QgsGeometry(g))
                elif part.kind in ('MTEXT', 'TEXT'):
                    from .entities import point_of
                    from qgis.core import QgsGeometry, QgsPointXY
                    tp = point_of(part.geom)
                    np_ = G.add(land, G.mul(G.sub(tp, land), r))
                    doc.update(part, QgsGeometry.fromPointXY(QgsPointXY(*np_)), altura=(part.a.get('altura') or 0.0) * r)
            d['anno_k'] = k
            d['asz'] = float(d.get('asz', 2.5)) * r
            doc.update(ld, None, datos=json.dumps(d))
            n += 1
    finally:
        doc.end()
    return n


def set_scale(doc, text):
    """Fija CANNOSCALE (y DIMSCALE para las cotas no anotativas) y reajusta los anotativos. La variable se
    guarda dentro de la operación, así deshacer devuelve escala y tamaños juntos."""
    f = scale_factor(text)
    if f is None:
        return None
    k = f * PAPER_MM_TO_M
    doc.begin('ESCALAANOTACION')
    try:
        v = dict(doc.meta.get('vars') or {})
        v['CANNOSCALE'] = scale_text(f)
        v['DIMSCALE'] = k
        doc.set_meta('vars', v)
        n = rescale_all(doc, k)
    finally:
        doc.end()
    return scale_text(f), k, n
