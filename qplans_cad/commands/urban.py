"""Biblioteca urbana paramétrica: muros, veredas, soleras, calles, puentes,
edificaciones, vegetación y mobiliario urbano, en planta y en metros.

Cada elemento lineal (MURO, VEREDA, SOLERA, CALLE, PUENTE) guarda su EJE y sus
MEDIDAS en el dibujo (meta 'urbanos'), y su geometría se reconstruye a partir de
ellos. Así se puede, igual que con los muros de AutoCAD Architecture:

- engrosar o angostar: pinzamiento en el borde, o doble clic > Ancho/Espesor;
- alargar o acortar: pinzamiento del extremo (se mueve en la misma dirección),
  o doble clic > Largo;
- mover vértices, cambiar el radio de las curvas, las pistas, las veredas...

El eje admite curvas de dos formas:
- Radio: cada quiebre del eje se redondea con ese radio (radio de giro).
- Arco: tramos en arco tangente, como en la polilínea (opción Arco / Línea).

CASA y EDIFICIO (3 puntos) también son paramétricos: ancho de fachada y fondo.
ARBOL, PALMERA, ARBUSTO, BANCA, POSTE, BASURERO y AUTO son bloques URB_...; un
pinzamiento en su borde los agranda o achica, y CONTAR los cuenta.
"""
import copy
import math

from qgis.core import Qgis, QgsExpression, QgsGeometry, QgsPointXY

from . import command
from ._util import is_kw, new_id
from .blocks import blocks, define_block, insert_block, block_preview, reinsert
from ..core import entities as E
from ..core import geom as G
from ..engine.requests import GetPoint, GetDist, GetAngle, GetKeyword, GetNumber, GetString, Kw

LAYERS = {
    'URB-MUROS': '#d9d9d9', 'URB-EDIFICACION': '#ff8a65', 'URB-CALZADA': '#b0b6bd', 'URB-EJES': '#ffd84a',
    'URB-SOLERAS': '#ffffff', 'URB-VEREDAS': '#d8c7a0', 'URB-PUENTES': '#4aa3ff', 'URB-VEGETACION': '#5fd38d',
    'URB-MOBILIARIO': '#ffae42', 'URB-PLATABANDA': '#7cc96b',
}

JUST_NAMES = {'C': 'Centro', 'I': 'Izquierda', 'D': 'Derecha'}

# tipo -> (nombre, parámetros por defecto, [(clave, opción, clase)])
TYPES = {
    'WALL': ('Muro', {'esp': 0.15, 'just': 'C', 'relleno': 'Sólido', 'radio': 0.0},
             [('esp', 'Espesor', 'dist'), ('just', 'Justificación', 'just'), ('radio', 'Radio', 'dist0'),
              ('relleno', 'Relleno', 'fill')]),
    'SIDEWALK': ('Vereda', {'ancho': 2.0, 'just': 'C', 'pano': 2.0, 'radio': 0.0},
                 [('ancho', 'Ancho', 'dist'), ('just', 'Justificación', 'just'), ('radio', 'Radio', 'dist0'),
                  ('pano', 'Paños', 'dist0')]),
    'CURB': ('Solera', {'ancho': 0.15, 'just': 'C', 'radio': 0.0},
             [('ancho', 'Ancho', 'dist'), ('just', 'Justificación', 'just'), ('radio', 'Radio', 'dist0')]),
    'ROAD': ('Calle', {'ancho': 7.0, 'pistas': 2, 'solera': 0.0, 'platabanda': 0.0, 'vereda': 0.0, 'radio': 0.0},
             [('ancho', 'Ancho', 'dist'), ('radio', 'Radio', 'dist0'), ('pistas', 'Pistas', 'int'),
              ('solera', 'Solera', 'dist0'), ('platabanda', 'PLatabanda', 'dist0'), ('vereda', 'Vereda', 'dist0')]),
    'BRIDGE': ('Puente', {'ancho': 8.0, 'baranda': 0.3, 'radio': 0.0},
               [('ancho', 'Ancho', 'dist'), ('radio', 'Radio', 'dist0'), ('baranda', 'Baranda', 'dist0')]),
    'HOUSE': ('Casa', {'fondo': 10.0, 'techo': 'Cuatro aguas'}, [('fondo', 'Fondo', 'dist'), ('techo', 'Techo', 'choice')]),
    'BUILDING': ('Edificio', {'fondo': 15.0, 'techo': 'Plano'}, [('fondo', 'Fondo', 'dist'), ('techo', 'Techo', 'choice')]),
}
# diseños de techo de casas y edificios (se ven en planta como en un plano de loteo)
ROOFS = ['Cuatro aguas', 'Dos aguas', 'Una agua', 'Mansarda', 'Mariposa', 'Plano']
LINEAR = ['WALL', 'SIDEWALK', 'CURB', 'ROAD', 'BRIDGE']
LENGTH_KEYS = ['esp', 'ancho', 'pano', 'radio', 'solera', 'platabanda', 'vereda', 'baranda', 'fondo']
# extensión (redes de agua, electricidad...): otros módulos registran aquí sus tipos
BUILDERS = {}        # tipo -> función(rec, pts, closed) que devuelve la geometría como build()
WIDTH_KEYS = {'WALL': 'esp', 'SIDEWALK': 'ancho', 'CURB': 'ancho'}   # tipos con pinzamiento de ancho
CHOICES = {'techo': ROOFS}   # clave de parámetro -> opciones de una lista (material, tensión, techo...)
FLOW_TYPES = set()   # tipos con sentido de escurrimiento (se puede invertir)
SQUARE_TYPES = {'WALL', 'SIDEWALK', 'CURB', 'ROAD'}   # elementos que ofrecen la opción ÁNgulos rectos
SQUARE_OPT = 'ÁNgulos rectos'
SMOOTH_OPT = 'SUavizar esquinas'      # radio de curva suave en las esquinas (mismo parámetro que Radio)
# radio sugerido para suavizar las esquinas de cada tipo (m); el resto usa 1.5
SMOOTH_DEFAULT = {'ROAD': 8.0, 'WALL': 0.5, 'SIDEWALK': 4.0, 'CURB': 4.0, 'POWERLINE': 3.0, 'UGCABLE': 2.0}
# elementos que no tienen eje (puerta, escalera, pilar, losa...): sus puntos 'v' se pasan tal cual al constructor
FREE_TYPES = set()
NOT_CLOSABLE = {'BRIDGE'}    # lineales que no ofrecen Cerrar
GRIP_FNS = {}        # tipo -> función(rec) con sus pinzamientos: [(punto, 'u', (etiqueta, índice))]
GRIP_APPLY = {}      # tipo -> función(rec, etiqueta, índice, punto, base) que modifica rec
EDIT_EXTRA = {}      # tipo -> {opción: función(rec)} que EDITARURBANO ofrece además de las medidas
NORMALIZE = {}       # tipo -> función(rec) que ajusta los puntos tras cambiar una medida (p. ej. el ancho de una puerta)
RELABEL = {'DITCH'}  # lineales cuyo rótulo dice medidas: al escalar o reflejar se vuelven a generar
VERTEX_TYPES = set() # sin eje pero con contorno propio (losa, vacío): ESTIRA mueve sus vértices
AFTER_DRAW = {}      # tipo -> función(ctx, P) al terminar de dibujarlo (p. ej. la marca del eje siguiente)
MIRROR_SIGN = {'lado'}       # parámetros ±1 que cambian de signo al reflejar
WALL_BACKED = set()  # símbolos que se apoyan de espaldas en el muro más cercano (artefactos, muebles, enchufes)
HINTS = {}           # clave de parámetro -> pregunta, para los tipos que registran otros módulos
ZERO_IS_NO = {'solera', 'platabanda', 'vereda', 'baranda', 'pano', 'rotulo', 'vano'}   # 0 = no lleva
PROMPT_NOTES = {'ROAD': ' · Se dibuja por el EJE de la calle.', 'BRIDGE': ' · Se dibuja por el EJE del puente.'}


# ------------------------------------------------------------------ registro y parámetros
def records(doc):
    return dict(doc.meta.get('urbanos') or {})


def record_of(doc, ent):
    inst = ent.a.get('inst') if ent is not None else None
    if not inst or ent.a.get('bloque'):
        return None, None
    rec = (doc.meta.get('urbanos') or {}).get(inst)
    return (inst, rec) if rec else (None, None)


# versión de los valores por defecto: si cambia, se descartan las claves indicadas de lo guardado antes
# (la calle pasó a dibujar solo la calzada: soleras y veredas guardadas con la versión 1 no se arrastran)
PARAM_VERSION = {'ROAD': (2, ('solera', 'vereda'))}


def current_params(ctx, tipo):
    P = dict(TYPES[tipo][1])
    saved = ctx.var('URB_' + tipo, None)
    if isinstance(saved, dict):
        ver, drop = PARAM_VERSION.get(tipo, (0, ()))
        old = saved.get('_v', 1) < ver
        P.update({k: v for k, v in saved.items() if k in P and not (old and k in drop)})
    return P


def save_params(ctx, tipo, P):
    d = dict(P)
    if tipo in PARAM_VERSION:
        d['_v'] = PARAM_VERSION[tipo][0]
    ctx.set_var('URB_' + tipo, d)


def describe(ctx, tipo, P):
    parts = []
    for key, label, cls in TYPES[tipo][2]:
        v = P.get(key, TYPES[tipo][1].get(key))
        label = label[0] + label[1:].lower()
        if cls == 'just':
            parts.append('%s = %s' % (label, JUST_NAMES.get(v, v)))
        elif cls == 'fill':
            parts.append('%s = %s' % (label, v))
        elif cls == 'int':
            parts.append('%s = %d' % (label, int(v)))
        elif cls == 'choice':
            parts.append('%s = %s' % (label, v))
        elif cls == 'mm':
            parts.append('%s = Ø%d mm' % (label, int(v)))
        elif cls == 'pct':
            parts.append('%s = %s %%' % (label, G.fmt(float(v), 2)))
        elif key == 'radio' and not v:
            parts.append('Radio = sin curvas')
        elif cls == 'text':
            parts.append('%s = %s' % (label, v or '—'))
        elif key in ZERO_IS_NO and not v:
            parts.append('%s = no' % label)
        else:
            parts.append('%s = %s' % (label, ctx.fmt_len(abs(v))))
    return '%s: %s' % (TYPES[tipo][0], '  '.join(parts))


def ask_param(ctx, tipo, P, kw):
    """Generador: si `kw` es una opción de parámetro, la pregunta y actualiza P. Devuelve True si la trató."""
    for key, label, cls in TYPES[tipo][2]:
        if not is_kw(kw, label.upper()):
            continue
        if cls == 'just':
            k = yield GetKeyword('Indique justificación (lado del eje donde queda el elemento)',
                                 options=['Centro', 'Izquierda', 'Derecha'], default=JUST_NAMES[P['just']])
            if k:
                P['just'] = str(k)[0].upper()
        elif cls == 'fill':
            k = yield GetKeyword('Relleno', options=['Sólido', 'Achurado', 'Ninguno'], default=P['relleno'])
            if k:
                P['relleno'] = str(k).capitalize()
        elif cls == 'int':
            n = yield GetNumber('Indique %s' % label.lower(), default=int(P[key]), integer=True, minimum=1)
            if n:
                P[key] = int(n)
        elif cls == 'choice':
            opts = CHOICES[key]
            k = yield GetKeyword('Indique %s' % label.lower(), options=opts, default=P.get(key, opts[0]))
            if k:
                from ..engine.requests import plain
                P[key] = next((o for o in opts if plain(o) == plain(str(k))), str(k))
        elif cls == 'mm':
            n = yield GetNumber('%s en mm' % (label[0] + label[1:].lower()), default=int(P[key]), integer=True, minimum=1)
            if n:
                P[key] = int(n)
        elif cls == 'pct':
            n = yield GetNumber('Pendiente en %% (baja en el sentido en que se dibuja)', default=float(P[key]))
            if n is not None:
                P[key] = float(n)
        elif cls == 'text':
            s = yield GetString(HINTS.get(key, 'Indique %s' % label.lower()) + ' (- = ninguna)',
                                default=str(P.get(key) or ''), spaces=True)
            if s is not None:
                P[key] = '' if s.strip() == '-' else s.strip()
        else:
            hint = {'radio': 'Radio de las curvas en los quiebres del eje (0 = esquinas vivas)',
                    'pano': 'Largo de los paños (juntas); 0 = sin juntas',
                    'solera': 'Ancho de solera (0 = sin solera)', 'vereda': 'Ancho de vereda (0 = sin vereda)',
                    'platabanda': 'Ancho de platabanda: franja verde entre la solera y la vereda (0 = sin platabanda)',
                    'baranda': 'Ancho de baranda (0 = sin baranda)',
                    'rotulo': 'Altura del rótulo (0 = sin rótulo)',
                    'vano': 'Distancia entre postes (0 = sin postes)'}.get(
                        key, HINTS.get(key, 'Indique %s' % label.lower()))
            v = yield GetDist(hint, default=abs(P.get(key, TYPES[tipo][1].get(key, 0.0))))
            if v is not None and (v or cls == 'dist0'):
                P[key] = abs(v)
        return True
    return False


# ------------------------------------------------------------------ geometría
def _offset(pts, d, closed=False):
    """Paralela a la polilínea `pts` a distancia d (positiva = a la izquierda del sentido del eje)."""
    pts = [(p[0], p[1]) for p in pts]
    ring = pts + [pts[0]] if closed else pts
    if abs(d) < 1e-12:
        return [ring]
    if closed:
        # en un anillo la paralela es el contorno de un buffer (offsetCurve falla hacia afuera)
        poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in ring]])
        inward = d if G.polygon_area(pts) > 0 else -d       # a la izquierda de un anillo antihorario = adentro
        b = poly.buffer(-inward, 8, Qgis.EndCapStyle.Flat, Qgis.JoinStyle.Miter, 5.0)
        if b is None or b.isEmpty():
            return []
        out = []
        for pg in (b.asMultiPolygon() if b.isMultipart() else [b.asPolygon()]):
            if pg:
                out.append([(q.x(), q.y()) for q in pg[0]])
        return out
    g = QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in ring])
    o = g.offsetCurve(d, 8, Qgis.JoinStyle.Miter, 5.0)
    if o is None or o.isEmpty():
        return []
    parts = [list(l) for l in E.geom_lines(o) if len(l) >= 2]
    if not closed:
        # según la versión de GEOS la paralela derecha sale invertida: se deja en el sentido del eje
        for i, l in enumerate(parts):
            if G.dist(l[-1], pts[0]) < G.dist(l[0], pts[0]):
                parts[i] = l[::-1]
    return parts


def _main(parts):
    return max(parts, key=lambda l: sum(G.dist(a, b) for a, b in zip(l, l[1:]))) if parts else None


def _band(pts, left, right, closed=False):
    """Franja entre la paralela izquierda a `left` y la derecha a `right`. Devuelve (anillos, polígono) o None."""
    if closed:
        outer = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in pts + [pts[0]]]])
        ccw = G.polygon_area(pts) > 0          # antihorario: la izquierda es el interior
        inner_d, outer_d = (left, right) if ccw else (right, left)
        big = outer.buffer(outer_d, 8, Qgis.EndCapStyle.Flat, Qgis.JoinStyle.Miter, 5.0) if outer_d > 0 else outer
        small = outer.buffer(-inner_d, 8, Qgis.EndCapStyle.Flat, Qgis.JoinStyle.Miter, 5.0) if inner_d > 0 else outer
        poly = big.difference(small)
        if poly is None or poly.isEmpty():
            return None
        rings = []
        for pg in (poly.asMultiPolygon() if poly.isMultipart() else [poly.asPolygon()]):
            for r in pg:
                rings.append([(q.x(), q.y()) for q in r])
        return rings, poly
    L = _main(_offset(pts, left))
    R = _main(_offset(pts, -right))
    if not L or not R:
        return None
    ring = L + R[::-1] + [L[0]]
    poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in ring]])
    if not poly.isGeosValid():
        poly = poly.makeValid()
    return [ring], poly


def _side_band(pts, side, d1, d2, closed=False):
    """Polígono de la franja entre las distancias d1 y d2 del eje, a un lado (1 = izquierda, -1 = derecha)."""
    outer = _band(pts, d2, 0.0, closed) if side > 0 else _band(pts, 0.0, d2, closed)
    inner = _band(pts, d1, 0.0, closed) if side > 0 else _band(pts, 0.0, d1, closed)
    if not outer:
        return None
    poly = outer[1].difference(inner[1]) if inner else outer[1]
    return None if poly is None or poly.isEmpty() else poly


def _split(width, just):
    return {'C': (width / 2, width / 2), 'I': (width, 0.0), 'D': (0.0, width)}.get(just, (width / 2, width / 2))


def fillet_verts(verts, r, closed):
    """Redondea con radio r los quiebres entre tramos rectos (los tramos en arco se respetan)."""
    verts = [list(v) + [0.0] * (3 - len(v)) for v in verts]
    if r <= 0 or len(verts) < 3:
        return verts
    n = len(verts)
    out = []
    for i in range(n):
        v = verts[i]
        if not closed and (i == 0 or i == n - 1):
            out.append(list(v))
            continue
        pv, nx = verts[i - 1], verts[(i + 1) % n]
        if abs(pv[2]) > 1e-12 or abs(v[2]) > 1e-12:
            out.append(list(v))
            continue
        a, b, c = (pv[0], pv[1]), (v[0], v[1]), (nx[0], nx[1])
        la, lb = G.dist(a, b), G.dist(b, c)
        if la < 1e-9 or lb < 1e-9:
            out.append(list(v))
            continue
        u1, u2 = G.norm(G.sub(b, a)), G.norm(G.sub(c, b))
        defl = math.atan2(u1[0] * u2[1] - u1[1] * u2[0], u1[0] * u2[0] + u1[1] * u2[1])
        if abs(defl) < 1e-6 or abs(defl) > math.pi - 1e-3:
            out.append(list(v))
            continue
        t = min(r * math.tan(abs(defl) / 2), la / 2, lb / 2)
        t1, t2 = G.sub(b, G.mul(u1, t)), G.add(b, G.mul(u2, t))
        out.append([t1[0], t1[1], math.tan(defl / 4)])
        out.append([t2[0], t2[1], 0.0])
    return out


def axis_points(rec):
    """Eje densificado (curvas incluidas) del elemento."""
    closed = bool(rec.get('closed'))
    v = fillet_verts(rec['v'], float(rec['P'].get('radio', 0.0) or 0.0), closed)
    segs = G.pline_segs([tuple(x) for x in v], closed)
    if not segs:
        return [tuple(x[:2]) for x in rec['v']]
    pts = [(p[0], p[1]) for p in G.segs_points(segs, math.radians(3))]
    if closed and len(pts) > 2 and G.same(pts[0], pts[-1], 1e-9):
        pts = pts[:-1]
    return pts


def _length(pts, closed=False):
    seq = pts + ([pts[0]] if closed else [])
    return sum(G.dist(a, b) for a, b in zip(seq, seq[1:]))


def _point_at(pts, t):
    """Punto y dirección (unitaria) a la distancia t a lo largo de pts."""
    acc = 0.0
    for a, b in zip(pts, pts[1:]):
        L = G.dist(a, b)
        if L > 0 and acc + L >= t:
            u = G.mul(G.sub(b, a), 1.0 / L)
            return G.add(a, G.mul(u, t - acc)), u
        acc += L
    a, b = pts[-2], pts[-1]
    return b, G.norm(G.sub(b, a))


def _joints(pts, left, right, closed, step):
    if step <= 0:
        return []
    seq = pts + ([pts[0]] if closed else [])
    total = _length(pts, closed)
    if total / step > 3000:
        return []
    out = []
    s = step
    while s < total - 1e-6:
        p, u = _point_at(seq, s)
        n = (-u[1], u[0])
        out.append([G.add(p, G.mul(n, left)), G.sub(p, G.mul(n, right))])
        s += step
    return out


def _hip_roof(cs):
    a, b, c, d = cs
    la, lb = G.dist(a, b), G.dist(b, c)
    if la < 1e-9 or lb < 1e-9:
        return []
    if la >= lb:
        m1, m2 = G.mid(a, d), G.mid(b, c)
        u = G.norm(G.sub(m2, m1))
        r1, r2 = G.add(m1, G.mul(u, lb / 2)), G.sub(m2, G.mul(u, lb / 2))
        return [[r1, r2], [a, r1], [d, r1], [b, r2], [c, r2]]
    m1, m2 = G.mid(a, b), G.mid(d, c)
    u = G.norm(G.sub(m2, m1))
    r1, r2 = G.add(m1, G.mul(u, la / 2)), G.sub(m2, G.mul(u, la / 2))
    return [[r1, r2], [a, r1], [b, r1], [d, r2], [c, r2]]


def _lerp(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def _long_axis(cs):
    """(m1, m2, ancho): eje medio a lo largo del lado mayor del rectángulo y el ancho (lado menor)."""
    a, b, c, d = cs
    la, lb = G.dist(a, b), G.dist(b, c)
    if la >= lb:
        return G.mid(a, d), G.mid(b, c), lb, (a, b), (d, c)     # lados largos: a-b y d-c
    return G.mid(a, b), G.mid(d, c), la, (b, c), (a, d)


def _arrow(p, q, size):
    """Flecha de pendiente de p a q (baja hacia q)."""
    u = G.norm(G.sub(q, p))
    n = (-u[1], u[0])
    back = G.sub(q, G.mul(u, size))
    return [[p, q], [G.add(back, G.mul(n, size * 0.45)), q, G.sub(back, G.mul(n, size * 0.45))]]


def _gable_roof(cs):
    """Dos aguas: cumbrera a lo largo del lado mayor y flechas de caída hacia los aleros."""
    m1, m2, w, s1, s2 = _long_axis(cs)
    if w < 1e-9:
        return []
    c = G.mid(m1, m2)
    sz = min(w * 0.12, 1.0)
    e1, e2 = G.mid(*s1), G.mid(*s2)
    return [[m1, m2]] + _arrow(_lerp(c, e1, 0.25), _lerp(c, e1, 0.75), sz) + \
        _arrow(_lerp(c, e2, 0.25), _lerp(c, e2, 0.75), sz)


def _shed_roof(cs):
    """Una agua: cae desde el fondo hacia la fachada; línea de canal junto a la fachada y flecha."""
    a, b, c, d = cs
    if G.dist(a, b) < 1e-9 or G.dist(b, c) < 1e-9:
        return []
    depth = G.dist(b, c)
    off = min(0.4, depth * 0.08)
    u = G.norm(G.sub(d, a))
    gut = [G.add(a, G.mul(u, off)), G.add(b, G.mul(u, off))]
    top, bot = G.mid(d, c), G.mid(a, b)
    out = [gut]
    for t in (0.25, 0.5, 0.75):
        p = _lerp(_lerp(d, c, t), _lerp(a, b, t), 0.2)
        q = _lerp(_lerp(d, c, t), _lerp(a, b, t), 0.7)
        out += _arrow(p, q, min(depth * 0.1, 0.9)) if t == 0.5 else [[p, q]]
    return out


def _mansard_roof(cs):
    """Mansarda: faldones perimetrales empinados y la parte alta (rectángulo interior) casi plana."""
    a, b, c, d = cs
    w = min(G.dist(a, b), G.dist(b, c))
    if w < 1e-9:
        return []
    k = min(w * 0.22, 1.5)
    poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in cs + [cs[0]]]])
    small = poly.buffer(-k, 1, Qgis.EndCapStyle.Flat, Qgis.JoinStyle.Miter, 5.0)
    if small is None or small.isEmpty() or small.isMultipart():
        return _hip_roof(cs)
    ring = [(q.x(), q.y()) for q in small.asPolygon()[0]][:-1]
    out = [ring + [ring[0]]]
    for p in cs:
        out.append([p, min(ring, key=lambda r: G.dist(r, p))])
    return out


def _butterfly_roof(cs):
    """Mariposa: dos faldones que caen hacia una limahoya central a lo largo del lado mayor."""
    m1, m2, w, s1, s2 = _long_axis(cs)
    if w < 1e-9:
        return []
    c = G.mid(m1, m2)
    sz = min(w * 0.12, 1.0)
    e1, e2 = G.mid(*s1), G.mid(*s2)
    return [[m1, m2]] + _arrow(_lerp(e1, c, 0.25), _lerp(e1, c, 0.75), sz) + \
        _arrow(_lerp(e2, c, 0.25), _lerp(e2, c, 0.75), sz)


def roof_lines(tipo, P, cs):
    t = str(P.get('techo') or ('Cuatro aguas' if tipo == 'HOUSE' else 'Plano')).upper()
    if t.startswith('DOS'):
        return _gable_roof(cs)
    if t.startswith('UNA'):
        return _shed_roof(cs)
    if t.startswith('MANS'):
        return _mansard_roof(cs)
    if t.startswith('MARI'):
        return _butterfly_roof(cs)
    if t.startswith('PLA'):
        return _flat_roof(cs)
    return _hip_roof(cs)


def _flat_roof(cs):
    poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in cs + [cs[0]]]])
    small = poly.buffer(-0.3, 1, Qgis.EndCapStyle.Flat, Qgis.JoinStyle.Miter, 5.0)
    out = [[cs[0], cs[2]], [cs[1], cs[3]]]
    if small is not None and not small.isEmpty() and not small.isMultipart():
        out.insert(0, [(q.x(), q.y()) for q in small.asPolygon()[0]])
    return out


def is_plan(rec):
    """Casa o edificio de planta libre (polígono) en vez de rectángulo de fachada y fondo."""
    return rec.get('forma') == 'planta'


def plan_rec(tipo, pts, P, base=None):
    """Registro de una edificación de planta libre. pts: vértices sin repetir el primero."""
    rec = {k: v for k, v in (base or {}).items() if k not in ('v', 'P', 'forma', 'closed', 'tipo')}
    rec.update({'tipo': tipo, 'forma': 'planta', 'v': [[p[0], p[1], 0.0] for p in pts], 'closed': True,
                'P': dict(P)})
    return rec


def plan_polygon(rec):
    cs = house_corners(rec)
    return QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in cs + [cs[0]]]])


def _plan_house(tipo, cs, P=None):
    """Planta libre con el aspecto de edificación de un plano urbano: relleno suave, achurado diagonal
    alineado con el lado más largo y contorno marcado (edificio: además el antepecho del techo plano)."""
    lay = 'URB-EDIFICACION'
    poly = QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in cs + [cs[0]]]])
    n = len(cs)
    i = max(range(n), key=lambda k: G.dist(cs[k], cs[(k + 1) % n]))
    ang = math.degrees(G.angle_of(cs[i], cs[(i + 1) % n]))
    out = [(lay, 'fill', poly, {'patron': 'SOLID', 'transparencia': 80}),
           (lay, 'fill', QgsGeometry(poly), {'patron': 'ANSI31', 'escala_pat': 0.25, 'angulo_pat': ang}),
           (lay, 'ring', cs, {'grosor': 0.5})]
    if tipo == 'BUILDING' or str(P.get('techo', '')).upper().startswith('PLA'):
        small = poly.buffer(-0.3, 1, Qgis.EndCapStyle.Flat, Qgis.JoinStyle.Miter, 5.0)
        if small is not None and not small.isEmpty() and not small.isMultipart():
            out.append((lay, 'line', [(q.x(), q.y()) for q in small.asPolygon()[0]], {}))
    return out


def house_corners(rec):
    if is_plan(rec):
        return [(v[0], v[1]) for v in rec['v']]
    p1, p2 = tuple(rec['v'][0][:2]), tuple(rec['v'][1][:2])
    u = G.norm(G.sub(p2, p1))
    n = (-u[1], u[0])
    d = float(rec['P']['fondo'])
    return [p1, p2, G.add(p2, G.mul(n, d)), G.add(p1, G.mul(n, d))]


def wall_fill(P):
    """Atributos del relleno de un muro según su opción Relleno, o None."""
    fill = str(P.get('relleno', 'Sólido')).upper()
    if fill.startswith('S'):
        return {'patron': 'SOLID', 'transparencia': 40}
    if fill.startswith('A'):
        return {'patron': 'ANSI31', 'escala_pat': 0.02}
    return None


def build(rec):
    """Geometría del elemento: lista de (capa, 'line'|'ring'|'fill', datos, atributos extra)."""
    tipo, P, closed = rec['tipo'], rec['P'], bool(rec.get('closed'))
    out = []
    if tipo in ('HOUSE', 'BUILDING'):
        cs = house_corners(rec)
        if is_plan(rec):
            return _plan_house(tipo, cs, P) if len(cs) >= 3 else [('URB-EDIFICACION', 'line', cs, {})]
        out.append(('URB-EDIFICACION', 'ring', cs, {}))
        for l in roof_lines(tipo, P, cs):
            out.append(('URB-EDIFICACION', 'line', l, {}))
        return out
    if tipo in FREE_TYPES:
        return BUILDERS[tipo](rec, [tuple(v[:2]) for v in rec['v']], closed)
    pts = axis_points(rec)
    if len(pts) < 2:
        return out
    if tipo in BUILDERS:
        return BUILDERS[tipo](rec, pts, closed)
    if tipo in ('WALL', 'SIDEWALK', 'CURB'):
        lay = {'WALL': 'URB-MUROS', 'SIDEWALK': 'URB-VEREDAS', 'CURB': 'URB-SOLERAS'}[tipo]
        w = P['esp'] if tipo == 'WALL' else P['ancho']
        l, r = _split(w, P['just'])
        res = _band(pts, l, r, closed)
        if not res:
            return out
        rings, poly = res
        if tipo == 'WALL':
            fill = wall_fill(P)
            if fill:
                out.append((lay, 'fill', poly, fill))
        for rg in rings:
            out.append((lay, 'ring', rg, {}))
        if tipo == 'SIDEWALK':
            for j in _joints(pts, l, r, closed, float(P.get('pano', 0) or 0)):
                out.append((lay, 'line', j, {}))
        return out
    if tipo == 'ROAD':
        w, n, s, v = float(P['ancho']), max(1, int(P['pistas'])), float(P['solera']), float(P['vereda'])
        g = float(P.get('platabanda', 0.0) or 0.0)
        h = w / 2
        for side in (1, -1):
            for l in _offset(pts, side * h, closed):
                out.append(('URB-CALZADA', 'line', l, {}))
            if s > 0:
                for l in _offset(pts, side * (h + s), closed):
                    out.append(('URB-SOLERAS', 'line', l, {}))
            if g > 0:
                # platabanda: franja verde entre la solera y la vereda
                band = _side_band(pts, side, h + s, h + s + g, closed)
                if band is not None:
                    out.append(('URB-PLATABANDA', 'fill', band, {'patron': 'SOLID', 'transparencia': 45}))
                for l in _offset(pts, side * (h + s + g), closed):
                    out.append(('URB-PLATABANDA', 'line', l, {}))
            if v > 0:
                for l in _offset(pts, side * (h + s + g + v), closed):
                    out.append(('URB-VEREDAS', 'line', l, {}))
        for i in range(1, n):
            d = -h + w * i / n
            lt = 'CENTER' if abs(d) < 1e-9 else 'DASHED'
            for l in _offset(pts, d, closed):
                out.append(('URB-EJES', 'line', l, {'tipo_linea': lt, 'escala_tl': 0.1}))
        return out
    if tipo == 'BRIDGE':
        w, b = float(P['ancho']), float(P['baranda'])
        h = w / 2
        lines = _offset(pts, h) + _offset(pts, -h)
        if 0 < b < h:
            lines += _offset(pts, h - b) + _offset(pts, -(h - b))
        wing = max(1.5, w * 0.3)
        for end, nxt in ((pts[0], pts[1]), (pts[-1], pts[-2])):
            u = G.norm(G.sub(nxt, end))
            nn = (-u[1], u[0])
            a, c = G.add(end, G.mul(nn, h)), G.sub(end, G.mul(nn, h))
            lines.append([a, c])
            for corner, side in ((a, 1), (c, -1)):
                dd = G.norm(G.add(G.mul(u, -1), G.mul(nn, side)))
                lines.append([corner, G.add(corner, G.mul(dd, wing))])
        for l in lines:
            out.append(('URB-PUENTES', 'line', l, {}))
    return out


def preview_lines(rec):
    try:
        lines = []
        for _lay, k, data, _a in build(rec):
            if k == 'line':
                lines.append(list(data))
            elif k == 'ring':
                lines.append(list(data) + [data[0]])
            elif k == 'curve':
                lines.append(G.segs_points(G.pline_segs(data)))
        return lines or [axis_points(rec)]
    except Exception:
        return [[tuple(v[:2]) for v in rec['v']]]


def _ensure_layer(doc, name):
    if not doc.cad_layer(name):
        from .layertemplate import apply_to
        apply_to(doc, doc.ensure_layer(name, LAYERS.get(name, '#ffffff')))      # nace con su grosor de impresión
    return name


def entities_of(doc, inst):
    return list(doc.entities(expr='"inst" = %s' % QgsExpression.quotedValue(inst), visible_only=False))


def make_items(doc, geo, inst):
    """Convierte la geometría de build() en entidades para add_many: [(entidad, geometría, atributos)].

    Además de 'line', 'ring', 'fill' y 'text', 'curve' es una polilínea abierta con arcos exactos: vértices
    (x, y, curvatura), para que el abatimiento de una puerta sea un arco de verdad y no tramos rectos."""
    items = []
    for lay, k, data, extra in geo:
        _ensure_layer(doc, lay)
        a = dict(extra)
        a.update(capa=lay, inst=inst)
        if k == 'fill':
            items.append(('HATCH', data, a))
            continue
        if k == 'text':
            pt, txt, h, rot = data
            a.update(texto=txt, altura=h, rotacion=rot, justif=a.get('justif', 'BC'), estilo='Standard')
            items.append(('TEXT', QgsGeometry.fromPointXY(QgsPointXY(*pt)), a))
            continue
        pts = list(data)
        closed = k == 'ring'
        if closed and len(pts) > 2 and G.same(pts[0], pts[-1]):
            pts = pts[:-1]
        if len(pts) < 2:
            continue
        d = {'v': [[p[0], p[1], float(p[2]) if k == 'curve' and len(p) > 2 else 0.0] for p in pts], 'closed': closed}
        a['datos'] = d
        items.append(('PLINE', E.curve_geom('PLINE', d), a))
    return items


def create(ctx, rec, inst=None):
    """Dibuja el elemento y lo registra. Devuelve (inst, entidades)."""
    inst = inst or new_id()
    ents = ctx.add_many(make_items(ctx.doc, build(rec), inst))
    urb = records(ctx.doc)
    urb[inst] = copy.deepcopy(rec)
    ctx.doc.set_meta('urbanos', urb)
    ctx.engine.last_rebuilt = ents
    return inst, ents


def rebuild(ctx, inst, rec):
    """Vuelve a generar el elemento con su eje y medidas nuevas (mismo identificador)."""
    old = entities_of(ctx.doc, inst)
    if old:
        ctx.delete(old)
    return create(ctx, rec, inst)[1]


# ------------------------------------------------------------------ eje editable (herramientas de Inicio)
class AxisProxy:
    """Representa el EJE de un elemento urbano lineal como si fuera una polilínea.

    Las herramientas de Inicio (empalme, chaflán, recortar, alargar, partir, longitud, desfase,
    estirar, unir) trabajan sobre él; al cambiarlo se regenera el elemento con sus medidas, así que
    un muro sigue siendo muro, una calle sigue siendo calle, etc."""
    is_axis = True
    key = 'lin'
    kind = 'PLINE'

    def __init__(self, doc, inst, rec, src):
        self.inst = inst
        self.src = src
        self.own_uids = {e.uid for e in entities_of(doc, inst)}
        self._load(rec)

    def _load(self, rec):
        self.rec = copy.deepcopy(rec)
        self.uid = 'eje:' + self.inst
        self.a = dict(self.src.a)
        self.a['entidad'] = 'PLINE'
        self.d = {'v': [list(x[:3]) + [0.0] * (3 - len(x[:3])) for x in rec['v']], 'closed': bool(rec.get('closed'))}
        self.geom = E.curve_geom('PLINE', self.d)

    @property
    def tipo(self):
        return self.rec['tipo']

    def with_verts(self, verts, closed):
        rec = copy.deepcopy(self.rec)
        rec['v'] = [[float(x[0]), float(x[1]), float(x[2]) if len(x) > 2 else 0.0] for x in verts]
        rec['closed'] = bool(closed)
        return rec

    def set_verts(self, ctx, verts, closed):
        if len(verts) < 2:
            return self.erase(ctx)
        rec = self.with_verts(verts, closed)
        rebuild(ctx, self.inst, rec)
        self._load(rec)

    def set_segs(self, ctx, segs):
        verts, closed = G.segs_to_verts(segs)
        self.set_verts(ctx, verts, closed)

    def apply(self, ctx, ch):
        import json
        d = ch.get('datos')
        if isinstance(d, str):
            d = json.loads(d or '{}')
        if d and 'v' in d:
            self.set_verts(ctx, d['v'], d.get('closed', False))
        elif d and 'c' in d:                 # una sola pieza en arco o recta
            self.set_segs(ctx, E.curve_segs(ch.get('entidad', 'ARC'), d))
        return self

    def erase(self, ctx):
        old = entities_of(ctx.doc, self.inst)
        if old:
            ctx.doc.delete(old)
        urb = records(ctx.doc)
        if urb.pop(self.inst, None) is not None:
            ctx.doc.set_meta('urbanos', urb)

    def replace(self, ctx, pieces):
        """Sustituye el eje por una o varias cadenas de segmentos (cada una, un elemento con las mismas medidas)."""
        pieces = [p for p in pieces if p]
        if not pieces:
            return self.erase(ctx)
        self.set_segs(ctx, pieces[0])
        for segs in pieces[1:]:
            verts, closed = G.segs_to_verts(segs)
            if len(verts) >= 2:
                create(ctx, self.with_verts(verts, closed))
        return []


def axis_of(doc, ent):
    """Eje editable de un elemento urbano lineal (muro, calle, cañería...) o None."""
    if ent is None or getattr(ent, 'is_axis', False):
        return ent if ent is not None and getattr(ent, 'is_axis', False) else None
    inst, rec = record_of(doc, ent)
    if not rec or rec.get('tipo') not in LINEAR or len(rec.get('v') or []) < 2:
        return None
    return AxisProxy(doc, inst, rec, ent)


def axes_in(doc, ents):
    """Separa una selección: (ejes de elementos urbanos sin repetir, resto de entidades)."""
    axes, rest = {}, []
    for e in ents:
        inst = e.a.get('inst')
        if inst in axes:
            continue
        ax = axis_of(doc, e)
        if ax is not None:
            axes[inst] = ax
        else:
            rest.append(e)
    return list(axes.values()), [e for e in rest if e.a.get('inst') not in axes]


def split_stretch(doc, ents, inside):
    """Reparte lo que captura ESTIRA: (piezas que se desplazan enteras, [(inst, registro)] que mueven sus vértices
    dentro de la ventana, resto de objetos). Una puerta, una escalera o un bloque no se deforman: se mueven
    completos si su punto de inserción (o todos sus puntos) está dentro, y si no, se quedan."""
    urb = doc.meta.get('urbanos') or {}
    allins = doc.meta.get('inserciones') or {}
    whole, shapes, rest, seen = [], [], [], set()
    for e in ents:
        inst = e.a.get('inst')
        rec = urb.get(inst) if inst else None
        ins = allins.get(inst) if inst else None
        if not (rec and rec['tipo'] in FREE_TYPES) and not ins:
            rest.append(e)
            continue
        if inst in seen:
            continue
        seen.add(inst)
        if ins:
            if inside(tuple(ins['p'][:2])):
                whole += entities_of(doc, inst)
        elif all(inside(tuple(v[:2])) for v in rec['v']):
            whole += entities_of(doc, inst)
        elif rec['tipo'] in VERTEX_TYPES and any(inside(tuple(v[:2])) for v in rec['v']):
            shapes.append((inst, rec))
    return whole, shapes, rest


def stretched(rec, inside, dx, dy):
    rec = copy.deepcopy(rec)
    for v in rec['v']:
        if inside(tuple(v[:2])):
            v[0] += dx
            v[1] += dy
    return rec


def transform_records(ctx, pairs, M):
    """Mantiene eje y medidas al desplazar, girar, escalar, reflejar o copiar (pairs: [(inst, inst_destino)])."""
    urb = records(ctx.doc)
    changed = False
    for old, new in pairs:
        rec = urb.get(old)
        if not rec:
            continue
        rec = copy.deepcopy(rec)
        mir = M.mirrored
        rec['v'] = [list(M.apply(v[:2])) + [(-v[2] if mir else v[2]) if len(v) > 2 else 0.0] for v in rec['v']]
        s = M.scale
        for k in LENGTH_KEYS:
            if k in rec['P'] and isinstance(rec['P'][k], (int, float)):
                rec['P'][k] = rec['P'][k] * s
        if mir:
            if rec['P'].get('just') in ('I', 'D'):
                rec['P']['just'] = 'D' if rec['P']['just'] == 'I' else 'I'
            if 'fondo' in rec['P']:
                rec['P']['fondo'] = -rec['P']['fondo']
            for k in MIRROR_SIGN:
                if k in rec['P']:
                    rec['P'][k] = -rec['P'][k]
        urb[new] = rec
        changed = True
    if changed:
        ctx.doc.set_meta('urbanos', urb)


# ------------------------------------------------------------------ pinzamientos
def grips(doc, inst, rec):
    """Pinzamientos de un elemento urbano: (punto, 'u', (etiqueta, índice))."""
    tipo, P = rec['tipo'], rec['P']
    if tipo in GRIP_FNS:
        return GRIP_FNS[tipo](rec)
    out = []
    if tipo in ('HOUSE', 'BUILDING') and is_plan(rec):
        cs = house_corners(rec)
        n = len(cs)
        out += [(c, 'u', ('v', i)) for i, c in enumerate(cs)]
        # centro de cada lado: arrastrarlo agrega un vértice (para quebrar la planta)
        out += [(G.mid(cs[i], cs[(i + 1) % n]), 'u', ('ins', i)) for i in range(n)]
        c = plan_polygon(rec).pointOnSurface().asPoint()
        out.append(((c.x(), c.y()), 'u', ('m', 0)))
        return out
    if tipo in ('HOUSE', 'BUILDING'):
        cs = house_corners(rec)
        out += [(cs[0], 'u', ('v', 0)), (cs[1], 'u', ('v', 1))]
        out.append((G.mid(cs[2], cs[3]), 'u', ('fondo', 0)))
        out.append((G.mid(cs[0], cs[3]), 'u', ('lado', 0)))
        out.append((G.mid(cs[1], cs[2]), 'u', ('lado', 1)))
        out.append((G.mid(cs[0], cs[2]), 'u', ('m', 0)))
        return out
    closed = bool(rec.get('closed'))
    n = len(rec['v'])
    for i, v in enumerate(rec['v']):
        tag = 'e' if not closed and i in (0, n - 1) else 'v'
        out.append(((v[0], v[1]), 'u', (tag, i)))
    # pinzamiento de curvatura en el centro de cada tramo: arrastrarlo a un lado curva el tramo
    bends = [(_seg_mid_point(rec['v'], i), 'u', ('b', i)) for i in range(n if closed else n - 1)]
    out += [g for g in bends if g[0] is not None]
    pts = axis_points(rec)
    total = _length(pts)
    if total <= 0:
        return out
    p, u = _point_at(pts, total / 2)
    nrm = (-u[1], u[0])
    pm = p
    if any(G.dist(pm, g[0]) < 1e-6 for g in bends if g[0] is not None):
        pm = _point_at(pts, total / 4)[0]        # que no tape el pinzamiento de curvatura
    out.append((pm, 'u', ('m', 0)))
    if tipo == 'ROAD':
        h = P['ancho'] / 2
        g = float(P.get('platabanda', 0.0) or 0.0)
        out.append((G.add(p, G.mul(nrm, h)), 'u', ('w', 1)))
        if g > 0:
            out.append((G.add(p, G.mul(nrm, h + P['solera'] + g)), 'u', ('wp', 1)))
        if P['vereda'] > 0:
            out.append((G.add(p, G.mul(nrm, h + P['solera'] + g + P['vereda'])), 'u', ('wv', 1)))
    elif tipo == 'BRIDGE':
        out.append((G.add(p, G.mul(nrm, P['ancho'] / 2)), 'u', ('w', 1)))
    elif tipo in WIDTH_KEYS:
        w = P[WIDTH_KEYS[tipo]]
        l, r = _split(w, P.get('just', 'C'))
        if l > 0:
            out.append((G.add(p, G.mul(nrm, l)), 'u', ('w', 1)))
        if r > 0:
            out.append((G.sub(p, G.mul(nrm, r)), 'u', ('w', -1)))
    return out


def _seg_mid_point(v, i):
    """Punto medio del tramo i del eje (recto o en arco), o None si el tramo no tiene largo."""
    a, b = v[i], v[(i + 1) % len(v)]
    pa, pb = (a[0], a[1]), (b[0], b[1])
    c = G.dist(pa, pb)
    if c < 1e-9:
        return None
    u = G.norm(G.sub(pb, pa))
    bulge = a[2] if len(a) > 2 else 0.0
    # curvatura positiva = arco a la derecha del tramo; flecha = curvatura × cuerda / 2
    return G.add(G.mid(pa, pb), G.mul((u[1], -u[0]), bulge * c / 2))


def _dist_to_axis(rec, p):
    pts = axis_points(rec)
    seq = pts + ([pts[0]] if rec.get('closed') else [])
    return QgsGeometry.fromPolylineXY([QgsPointXY(*q) for q in seq]).distance(QgsGeometry.fromPointXY(QgsPointXY(*p)))


def grip_apply(rec, tag, idx, p, base):
    """Copia de rec con el pinzamiento (tag, idx) llevado al punto p."""
    rec = copy.deepcopy(rec)
    tipo, P = rec['tipo'], rec['P']
    v = rec['v']
    if tipo in GRIP_APPLY and GRIP_APPLY[tipo](rec, tag, idx, p, base):
        return rec
    if tag == 'm':
        dx, dy = p[0] - base[0], p[1] - base[1]
        for x in v:
            x[0] += dx
            x[1] += dy
    elif tag == 'v':
        v[idx][0], v[idx][1] = p[0], p[1]
    elif tag == 'ins':
        v.insert(idx + 1, [p[0], p[1], 0.0])
    elif tag == 'e':
        # alargar / acortar: el extremo se mueve en la dirección de su tramo (si es recto)
        j = 1 if idx == 0 else idx - 1
        seg_b = v[0][2] if idx == 0 else v[idx - 1][2]
        a, b = (v[j][0], v[j][1]), (v[idx][0], v[idx][1])
        if abs(seg_b) < 1e-12 and G.dist(a, b) > 1e-9:
            u = G.norm(G.sub(b, a))
            t = max(G.dot(G.sub(p, a), u), 0.01)
            q = G.add(a, G.mul(u, t))
            v[idx][0], v[idx][1] = q[0], q[1]
        else:
            v[idx][0], v[idx][1] = p[0], p[1]
    elif tag == 'w':
        d = _dist_to_axis(rec, p)
        if tipo in ('ROAD', 'BRIDGE'):
            P['ancho'] = max(2 * d, 0.01)
        elif tipo in WIDTH_KEYS:
            key = WIDTH_KEYS[tipo]
            P[key] = max(2 * d if P.get('just', 'C') == 'C' else d, 0.01)
    elif tag == 'b':
        # curvar el tramo: el centro del tramo sigue al cursor hacia un lado (casi recto = recto)
        j = (idx + 1) % len(v)
        a, b = (v[idx][0], v[idx][1]), (v[j][0], v[j][1])
        c = G.dist(a, b)
        if c > 1e-9:
            u = G.norm(G.sub(b, a))
            d = G.dot(G.sub(p, G.mid(a, b)), (-u[1], u[0]))
            bulge = -2.0 * d / c
            v[idx][2] = 0.0 if abs(bulge) < 0.01 else max(-1.0, min(1.0, bulge))
    elif tag == 'wp':
        d = _dist_to_axis(rec, p)
        P['platabanda'] = max(d - P['ancho'] / 2 - P['solera'], 0.0)
    elif tag == 'wv':
        d = _dist_to_axis(rec, p)
        P['vereda'] = max(d - P['ancho'] / 2 - P['solera'] - float(P.get('platabanda', 0.0) or 0.0), 0.0)
    elif tag == 'fondo':
        p1, p2 = tuple(v[0][:2]), tuple(v[1][:2])
        u = G.norm(G.sub(p2, p1))
        P['fondo'] = G.dot(G.sub(p, p1), (-u[1], u[0])) or P['fondo']
    elif tag == 'lado':
        p1, p2 = tuple(v[0][:2]), tuple(v[1][:2])
        u = G.norm(G.sub(p2, p1))
        if idx == 0:
            q = G.add(p2, G.mul(u, min(G.dot(G.sub(p, p2), u), -0.01)))
            v[0][0], v[0][1] = q
        else:
            q = G.add(p1, G.mul(u, max(G.dot(G.sub(p, p1), u), 0.01)))
            v[1][0], v[1][1] = q
    return rec


def grip_edit(ctx, ent, tagidx, p, base):
    inst, rec = record_of(ctx.doc, ent)
    if rec:
        rebuild(ctx, inst, grip_apply(rec, tagidx[0], tagidx[1], p, base))


def grip_preview(doc, ent, tagidx, p, base):
    inst, rec = record_of(doc, ent)
    if not rec:
        return [[base, p]]
    return preview_lines(grip_apply(rec, tagidx[0], tagidx[1], p, base))


# ---- pinzamiento de tamaño de los símbolos (bloques URB_)
def symbol_radius(doc, name):
    from .blocks import block_lines
    bdef = (doc.meta.get('bloques') or {}).get(name) or {}
    # el punto del dibujo más alejado del centro
    r = max((math.hypot(q[0], q[1]) for part in block_lines(bdef) for q in part), default=0.0)
    return r or 1.0


def symbol_grip(doc, ins):
    R = symbol_radius(doc, ins['name']) * abs(ins.get('sx', 1.0))
    return G.polar(tuple(ins['p']), ins.get('rot', 0.0), R)


def symbol_scale(ctx, inst, p):
    allins = dict(ctx.doc.meta.get('inserciones') or {})
    ins = dict(allins.get(inst) or {})
    if not ins:
        return
    s = max(G.dist(tuple(ins['p']), p) / symbol_radius(ctx.doc, ins['name']), 0.01)
    ins['sx'] = ins['sy'] = s
    allins[inst] = ins
    ctx.doc.set_meta('inserciones', allins)
    reinsert(ctx, inst)
    ctx.engine.last_rebuilt = entities_of(ctx.doc, inst)


def symbol_preview(doc, ins, p):
    from .blocks import block_lines, insert_matrix
    bdef = (doc.meta.get('bloques') or {}).get(ins['name'])
    if not bdef:
        return []
    s = max(G.dist(tuple(ins['p']), p) / symbol_radius(doc, ins['name']), 0.01)
    M = insert_matrix(tuple(ins['p']), s, s, ins.get('rot', 0.0))
    return [[M.apply(q) for q in part] for part in block_lines(bdef)]


# ------------------------------------------------------------------ trazado del eje
def _end_tangent(verts):
    if len(verts) < 2:
        return None
    segs = G.pline_segs([tuple(v) for v in verts])
    if not segs:
        return None
    s = segs[-1]
    return G.seg_dir_at(s, G.seg_length(s))


# ------------------------------------------------------------------ adosar a un elemento paralelo
ADJOIN_TYPES = {'WALL', 'SIDEWALK', 'CURB', 'ROAD', 'BRIDGE', 'DITCH'}   # elementos con ancho que se adosan


def extents(tipo, P):
    """(ancho a la izquierda, ancho a la derecha) del eje, medido en un tramo recto de prueba."""
    try:
        ys = [0.0]
        for _lay, k, data, _a in build({'tipo': tipo, 'v': [[0, 0, 0], [100, 0, 0]], 'closed': False, 'P': dict(P)}):
            if k in ('line', 'ring'):
                ys.extend(p[1] for p in data)
        return max(max(ys), 0.0), max(-min(ys), 0.0)
    except Exception:
        return 0.0, 0.0


def _outer_edge(ents, q, n, s, u, raw):
    """Distancia del eje al borde exterior del elemento, del lado s, cerca del punto q del eje."""
    best = None
    for e in ents:
        if e.kind not in ('PLINE', 'LINE', 'ARC'):
            continue
        for sg in E.entity_segs(e):
            m = G.seg_nearest(sg, raw)[0]
            if abs(G.dot(G.sub(m, q), u)) > 0.5 + 1e-6 * G.dist(m, q):
                continue
            d = s * G.dot(G.sub(m, q), n)
            if d >= -1e-9 and (best is None or d > best):
                best = d
    return best


def adjoin_fn(doc, tipo, P):
    """Función para GetPoint(adjoin=...): con REFENT activo, al acercar el cursor a un muro, vereda, solera o
    calle paralela, el eje se corre para que los bordes queden juntos (sin hueco ni encima)."""
    if tipo not in ADJOIN_TYPES:
        return None
    left, right = extents(tipo, P)
    if left + right <= 1e-9:
        return None
    reach = max(left, right) * 2

    def adj(raw, snapped, tol, base):
        from qgis.core import QgsRectangle
        r = reach + tol * 2 + 1.0
        rect = QgsRectangle(raw[0] - r - 40, raw[1] - r - 40, raw[0] + r + 40, raw[1] + r + 40)
        urb = doc.meta.get('urbanos') or {}
        groups = {}
        # solo piezas de elementos urbanos: las líneas comunes ni se leen (el filtro lo resuelve el GeoPackage)
        for e in doc.entities(rect=rect, keys=('lin',), expr='"inst" <> \'\''):
            inst = e.a.get('inst')
            rec = urb.get(inst) if inst and not e.a.get('bloque') else None
            if rec and rec.get('tipo') in ADJOIN_TYPES:
                groups.setdefault(inst, []).append(e)
        cands = []
        axes = {}
        for inst in groups:
            rec = urb[inst]
            segs = G.pline_segs([tuple(x) for x in fillet_verts(rec['v'], float(rec['P'].get('radio', 0) or 0),
                                                                    bool(rec.get('closed')))], bool(rec.get('closed')))
            if segs:
                axes[inst] = segs

        def frame(segs, p):
            i = min(range(len(segs)), key=lambda k: G.seg_nearest(segs[k], p)[1])
            q, _d, t = G.seg_nearest(segs[i], p)
            a = G.seg_dir_at(segs[i], t)
            u = (math.cos(a), math.sin(a))
            return q, u, (-u[1], u[0])

        def overlaps(p, h, skip):
            """¿El elemento nuevo, con eje en p, quedaría encima de otro elemento?"""
            for inst, segs in axes.items():
                if inst == skip:
                    continue
                q, u, n = frame(segs, p)
                if abs(G.dot(G.sub(p, q), u)) > tol:
                    continue
                side = G.dot(G.sub(p, q), n)
                sb = 1.0 if side >= 0 else -1.0
                eb = _outer_edge(groups[inst], q, n, sb, u, p)
                if eb is not None and sb * side - eb < h - 1e-6:
                    return True
            return False

        for inst, segs in axes.items():
            ents = groups[inst]
            rec = urb[inst]
            q, u, n = frame(segs, raw)
            if abs(G.dot(G.sub(raw, q), u)) > tol * 2:          # más allá del extremo del elemento
                continue
            side = G.dot(G.sub(raw, q), n)
            s = 1.0 if side >= 0 else -1.0
            edge = _outer_edge(ents, q, n, s, u, raw)
            if edge is None:
                continue
            # dirección del elemento nuevo: la del tramo que se está marcando, o la del vecino si es el primer punto
            if base is not None and G.dist(base, raw) > tol:
                dn = G.norm(G.sub(raw, base))
                if abs(G.dot(dn, u)) < math.cos(math.radians(20)):  # no es paralelo: no se adosa
                    continue
                same = G.dot(dn, u) >= 0
            else:
                same = True
            h = (right if s > 0 else left) if same else (left if s > 0 else right)
            gap = s * side - edge                  # distancia del cursor al borde exterior del vecino
            if gap < -tol or gap > 2 * h + tol:
                continue
            along = snapped if snapped is not None else raw
            q2 = G.add(q, G.mul(u, G.dot(G.sub(along, q), u)))
            p = G.add(q2, G.mul(n, s * (edge + h)))
            L = max(h * 3, tol * 6)
            fa = G.add(q2, G.mul(n, s * edge))
            cands.append((abs(gap - h), p, h, inst, [(G.sub(fa, G.mul(u, L)), G.add(fa, G.mul(u, L)))],
                          'Adosado a %s' % TYPES.get(rec['tipo'], (rec['tipo'],))[0].lower()))
        for _g, p, h, inst, track, text in sorted(cands, key=lambda c: c[0]):
            if not overlaps(p, h, inst):
                return p, track, text
        return None
    return adj


def _square_msg(on):
    if on:
        return ('Ángulos rectos ACTIVADO: cada tramo sale en línea o a 90° del anterior (el primero es libre). '
                'SU suaviza las esquinas con una curva; Mayús lo suspende mientras se mantiene; AN lo desactiva.')
    return ('Escriba AN (ÁNgulos rectos) para que cada tramo salga a 90° del anterior, '
            'y SU (SUavizar esquinas) para redondearlas con una curva.')


def _ask_smooth(ctx, tipo, P):
    """Generador: radio de las curvas suaves de las esquinas (0 = esquinas vivas)."""
    cur = float(P.get('radio') or 0.0)
    v = yield GetDist('Radio de la curva suave en las esquinas (0 = esquinas vivas)',
                      default=cur if cur > 0 else SMOOTH_DEFAULT.get(tipo, 1.5))
    if v is None:
        return False
    P['radio'] = abs(v)
    ctx.msg('Esquinas suaves con radio %s.' % ctx.fmt_len(abs(v)) if v else 'Esquinas vivas (sin curva).')
    return True


def _toggle_square(ctx, on):
    on = not on
    ctx.set_var('URBSQUARE', 1 if on else 0)
    ctx.msg(_square_msg(on) if on else 'Ángulos rectos desactivado.')
    return on


def draw_linear(ctx, tipo):
    P = current_params(ctx, tipo)
    ctx.msg(describe(ctx, tipo, P) + PROMPT_NOTES.get(tipo, ''))
    popts = [o for _k, o, _c in TYPES[tipo][2]]
    can_square = tipo in SQUARE_TYPES
    square = [bool(int(ctx.var('URBSQUARE', 0) or 0))] if can_square else [False]
    if can_square:
        popts = popts + [SQUARE_OPT, SMOOTH_OPT]
        ctx.msg(_square_msg(square[0]))
    while True:
        p = yield GetPoint('Precise punto inicial del eje', options=popts, adjoin=adjoin_fn(ctx.doc, tipo, P))
        if p is None:
            return
        if can_square and is_kw(p, SQUARE_OPT.upper()):
            square[0] = _toggle_square(ctx, square[0])
            continue
        if can_square and is_kw(p, SMOOTH_OPT.upper()):
            if (yield from _ask_smooth(ctx, tipo, P)):
                save_params(ctx, tipo, P)
            continue
        if isinstance(p, Kw):
            if (yield from ask_param(ctx, tipo, P, p)):
                save_params(ctx, tipo, P)
                ctx.msg(describe(ctx, tipo, P))
            continue
        break
    verts = [[p[0], p[1], 0.0]]
    mode = 'L'
    closed = False
    closable = tipo not in NOT_CLOSABLE

    def rec_with(tail=None, tail_bulge=None):
        v = [list(x) for x in verts]
        if tail is not None:
            if tail_bulge is not None:
                v[-1][2] = tail_bulge
            v.append([tail[0], tail[1], 0.0])
        return {'tipo': tipo, 'v': v, 'closed': False, 'P': dict(P)}

    def arc_bulge_to(q):
        tan = _end_tangent(verts)
        if tan is None:
            return 0.0
        s = G.arc_start_end_dir((verts[-1][0], verts[-1][1]), q, tan)
        return G.arc_bulge(s) if s and s[0] == 'A' else 0.0

    while True:
        last = (verts[-1][0], verts[-1][1])
        extra = ['Cerrar'] if closable and len(verts) > 2 else []
        if mode == 'L':
            # en ángulos rectos, cada tramo sale alineado o a 90° del anterior (el primero es libre)
            tan = _end_tangent(verts) if square[0] else None
            odir = (math.cos(tan), math.sin(tan)) if tan is not None else None
            q = yield GetPoint('Precise punto siguiente del eje' + (' (ángulos rectos)' if odir else ''), base=last,
                               options=['Arco'] + popts + ['Deshacer'] + extra, allow_none=True,
                               preview=lambda c: preview_lines(rec_with(c)), ortho_dir=odir,
                               adjoin=adjoin_fn(ctx.doc, tipo, P))
        else:
            q = yield GetPoint('Precise punto final del arco', base=last,
                               options=['Línea'] + popts + ['Deshacer'] + extra, allow_none=True, rubber=False,
                               preview=lambda c: preview_lines(rec_with(c, arc_bulge_to(c))))
        if q is None:
            break
        if isinstance(q, Kw):
            if is_kw(q, 'ARCO'):
                mode = 'A'
                if len(verts) < 2:
                    ctx.msg('Primero marque un tramo recto: el arco sale tangente a él.')
                    mode = 'L'
            elif is_kw(q, 'LÍNEA', 'LINEA'):
                mode = 'L'
            elif is_kw(q, 'DESHACER'):
                if len(verts) > 1:
                    verts.pop()
                    verts[-1][2] = 0.0
            elif is_kw(q, 'CERRAR'):
                closed = True
                break
            elif can_square and is_kw(q, SQUARE_OPT.upper()):
                square[0] = _toggle_square(ctx, square[0])
            elif can_square and is_kw(q, SMOOTH_OPT.upper()):
                if (yield from _ask_smooth(ctx, tipo, P)):
                    save_params(ctx, tipo, P)
            elif (yield from ask_param(ctx, tipo, P, q)):
                save_params(ctx, tipo, P)
                ctx.msg(describe(ctx, tipo, P))
            continue
        if G.same(q, last):
            continue
        if mode == 'A':
            verts[-1][2] = arc_bulge_to(q)
        verts.append([q[0], q[1], 0.0])
    if len(verts) < 2:
        return
    rec = {'tipo': tipo, 'v': verts, 'closed': closed, 'P': dict(P)}
    _inst, ents = create(ctx, rec)
    if not ents:
        ctx.msg('No se pudo construir %s con ese eje.' % TYPES[tipo][0].lower())
        return
    if tipo in AFTER_DRAW:
        AFTER_DRAW[tipo](ctx, P)
    ctx.msg('%s de %s de largo. Para engrosar, angostar o alargar: designe y use los pinzamientos, o doble clic. '
            'Para curvar un tramo, arrastre hacia un lado el pinzamiento del centro del tramo.'
            % (TYPES[tipo][0], ctx.fmt_len(_length(axis_points(rec), closed))))


@command('WALL', ['MURO', 'MUROS', 'PARED', 'WALLADD'], es='MURO',
         note='Como el muro de AutoCAD Architecture: espesor (0.15 m), justificación, radio de curvas, tramos en arco '
              'y relleno. Paramétrico: pinzamientos para engrosar y alargar; doble clic para editar.')
def WALL(ctx):
    yield from draw_linear(ctx, 'WALL')


@command('SIDEWALK', ['VEREDA', 'VEREDAS', 'ACERA'], es='VEREDA',
         note='Vereda de 2 m con juntas de paños y curvas (Radio o Arco). Paramétrica: pinzamientos y doble clic.')
def SIDEWALK(ctx):
    yield from draw_linear(ctx, 'SIDEWALK')


@command('CURB', ['SOLERA', 'SOLERAS', 'BORDILLO'], es='SOLERA',
         note='Solera de 0.15 m con curvas (Radio o Arco). Paramétrica: pinzamientos y doble clic.')
def CURB(ctx):
    yield from draw_linear(ctx, 'CURB')


@command('ROAD', ['CALLE', 'CARRETERA', 'CALZADA', 'CAMINO', 'VIA'], es='CALLE',
         note='Calzada por donde circulan los autos, sobre su eje: 7 m y 2 pistas con su eje central, con curvas '
              '(Radio o Arco). Solo la calzada: Solera, PLatabanda y Vereda se agregan con sus opciones (0 = no). '
              'Paramétrica: pinzamientos de ancho y uno en el centro de cada tramo para curvarlo; doble clic para editar.')
def ROAD(ctx):
    yield from draw_linear(ctx, 'ROAD')


@command('BRIDGE', ['PUENTE', 'PASARELA'], es='PUENTE',
         note='Tablero de 8 m sobre el eje, barandas y aletas de estribos, con curvas. Paramétrico.')
def BRIDGE(ctx):
    yield from draw_linear(ctx, 'BRIDGE')


# ------------------------------------------------------------------ CASA / EDIFICIO
def draw_footprint(ctx, tipo):
    """Casa o edificio: dos esquinas de la fachada y el fondo, con el techo elegido (Cuatro aguas, Dos aguas,
    Una agua, Mansarda, Mariposa, Plano). Opciones Polígono (planta libre) y Objeto (convertir un contorno)."""
    P = current_params(ctx, tipo)
    what = TYPES[tipo][0].lower()
    shape = 'rect'
    while True:
        ctx.msg('%s: techo %s, fondo %s.' % (TYPES[tipo][0], P.get('techo'), ctx.fmt_len(abs(P['fondo']))))
        if shape == 'planta':
            p1 = yield GetPoint('Precise primer vértice de la %s' % what, options=['Rectángulo', 'Objeto', 'Techo'])
        else:
            p1 = yield GetPoint('Precise primera esquina de la fachada (%s)' % what,
                                options=['Polígono', 'Objeto', 'Techo'])
        if is_kw(p1, 'TECHO'):
            yield from ask_param(ctx, tipo, P, p1)
            save_params(ctx, tipo, P)
            continue
        if is_kw(p1, 'RECTÁNGULO'):
            shape = 'rect'
            continue
        if is_kw(p1, 'POLÍGONO'):
            shape = 'planta'
            continue
        if is_kw(p1, 'OBJETO'):
            yield from _footprint_from_object(ctx, tipo, P)
            return
        if not isinstance(p1, tuple):
            return
        break
    if shape == 'planta':
        yield from _draw_plan(ctx, tipo, P, p1)
        return
    p2 = yield GetPoint('Precise segunda esquina de la fachada', base=p1)
    if not isinstance(p2, tuple) or G.same(p1, p2):
        return
    u = G.norm(G.sub(p2, p1))
    n = (-u[1], u[0])

    def rec_for(q):
        d = G.dot(G.sub(q, p1), n) if q is not None else abs(P['fondo'])
        if abs(d) < 1e-9:
            d = abs(P['fondo'])
        PP = dict(P)
        PP['fondo'] = d
        return {'tipo': tipo, 'v': [[p1[0], p1[1], 0.0], [p2[0], p2[1], 0.0]], 'closed': True, 'P': PP}
    q = yield GetPoint('Precise el fondo (Intro = %s)' % ctx.fmt_len(abs(P['fondo'])), base=p2, allow_none=True,
                       preview=lambda c: preview_lines(rec_for(c)))
    rec = rec_for(q if isinstance(q, tuple) else None)
    P['fondo'] = abs(rec['P']['fondo'])
    save_params(ctx, tipo, P)
    create(ctx, rec)
    cs = house_corners(rec)
    ctx.msg('%s (techo %s) de %s × %s = %s. Pinzamientos: esquinas, lados y fondo; doble clic para cambiar el '
            'techo o las medidas.' % (
        TYPES[tipo][0], str(P.get('techo', '')).lower(), ctx.fmt_len(G.dist(cs[0], cs[1])), ctx.fmt_len(abs(rec['P']['fondo'])),
        ctx.fmt_area(abs(G.polygon_area(cs)))))


def _clean_ring(pts):
    """Quita puntos repetidos y el cierre; None si no forma un polígono válido."""
    out = []
    for p in pts:
        if not out or not G.same(p, out[-1]):
            out.append(p)
    if len(out) > 1 and G.same(out[0], out[-1]):
        out.pop()
    if len(out) < 3 or abs(G.polygon_area(out)) < 1e-9:
        return None
    if not QgsGeometry.fromPolygonXY([[QgsPointXY(*p) for p in out + [out[0]]]]).isGeosValid():
        return None
    return out


def _finish_plan(ctx, tipo, P, pts):
    ring = _clean_ring(pts)
    if ring is None:
        ctx.msg('La planta necesita al menos 3 vértices y sus lados no pueden cruzarse.')
        return None
    rec = plan_rec(tipo, ring, P)
    inst, _ents = create(ctx, rec)
    g = plan_polygon(rec)
    ctx.msg('%s de %s (perímetro %s). Pinzamientos: vértices, centro de cada lado (agrega un vértice) y centro '
            '(desplazar).' % (TYPES[tipo][0], ctx.fmt_area(g.area()), ctx.fmt_len(g.length())))
    return inst


def _draw_plan(ctx, tipo, P, p1):
    pts = [p1]

    def prev(c):
        if len(pts) < 2:
            return [[pts[-1], c]]
        return preview_lines(plan_rec(tipo, pts + [c], P))
    while True:
        q = yield GetPoint('Precise vértice siguiente (Intro o C = cerrar)', base=pts[-1], allow_none=True,
                           options=['Deshacer', 'Cerrar'], preview=prev)
        if q is None or is_kw(q, 'CERRAR'):
            break
        if is_kw(q, 'DESHACER'):
            if len(pts) > 1:
                pts.pop()
            continue
        if not isinstance(q, tuple) or G.same(q, pts[-1]):
            continue
        if len(pts) >= 3 and G.same(q, pts[0]):
            break               # clic en el primer vértice: cierra
        pts.append(q)
    _finish_plan(ctx, tipo, P, pts)


def _footprint_from_object(ctx, tipo, P):
    from ._util import poly_from_closed
    r = yield from ctx.entity('Designe un contorno cerrado (polilínea, rectángulo, polígono)', keys=('lin', 'pol'),
                              filt=lambda e: not e.a.get('inst'))
    if not r:
        return
    g = poly_from_closed(r[0])
    if g is None or g.isEmpty():
        ctx.msg('El objeto no es un contorno cerrado.')
        return
    polys = g.asMultiPolygon() if g.isMultipart() else [g.asPolygon()]
    if len(polys) != 1 or not polys[0]:
        ctx.msg('El contorno debe ser una sola figura cerrada.')
        return
    ring = [(q.x(), q.y()) for q in polys[0][0]]
    if _finish_plan(ctx, tipo, P, ring) is not None:
        ctx.delete([r[0]])


@command('HOUSE', ['CASA', 'VIVIENDA'], es='CASA',
         note='Vivienda: dos esquinas de la fachada y el fondo (10 m). Techo a elegir: Cuatro aguas, Dos aguas, '
              'Una agua, Mansarda, Mariposa o Plano (opción Techo, o doble clic después). Opciones Polígono '
              '(planta libre con relleno y achurado) y Objeto (convierte un contorno cerrado). Paramétrica.')
def HOUSE(ctx):
    yield from draw_footprint(ctx, 'HOUSE')


@command('BUILDING', ['EDIFICIO', 'EDIFICACION', 'EDIFICACIÓN'], es='EDIFICIO',
         note='Edificio: dos puntos de fachada y el fondo (15 m); techo plano con antepecho por defecto, u otro '
              'diseño con la opción Techo. Polígono para una planta libre. Paramétrico.')
def BUILDING(ctx):
    yield from draw_footprint(ctx, 'BUILDING')


# ------------------------------------------------------------------ edición
def reverse_verts(v, closed=False):
    """Eje recorrido al revés (las curvas cambian de signo y pasan al vértice que inicia el tramo)."""
    n = len(v)
    if closed:
        out = [[v[(-i) % n][0], v[(-i) % n][1], -v[(-i - 1) % n][2] if len(v[(-i - 1) % n]) > 2 else 0.0] for i in range(n)]
        return out
    out = []
    for i in range(n - 1, -1, -1):
        b = -v[i - 1][2] if i > 0 and len(v[i - 1]) > 2 else 0.0
        out.append([v[i][0], v[i][1], b])
    return out


def _set_length(rec, L):
    """Alarga o acorta el elemento por su extremo final hasta el largo total L."""
    rec = copy.deepcopy(rec)
    cur = _length(axis_points(rec), rec.get('closed'))
    v = rec['v']
    if rec.get('closed') or len(v) < 2 or abs(v[-2][2]) > 1e-12:
        return None
    a, b = tuple(v[-2][:2]), tuple(v[-1][:2])
    new = G.dist(a, b) + (L - cur)
    if new <= 0.01:
        return None
    q = G.add(a, G.mul(G.norm(G.sub(b, a)), new))
    v[-1][0], v[-1][1] = q
    return rec


@command('URBEDIT', ['EDITARURBANO', 'EDURB'], es='EDITARURBANO',
         note='Cambia las medidas de un elemento ya dibujado: muro, calle, casa, cañería, puerta, ventana, escalera, '
              'pilar, viga, losa... (ancho, largo, radio de curvas, pistas, tipo de hoja). También con doble clic sobre el elemento.')
def URBEDIT(ctx):
    sel = [e for e in ctx.engine.selection if record_of(ctx.doc, e)[1]]
    if sel:
        ent = sel[0]
    else:
        r = yield from ctx.entity('Designe un elemento urbano (muro, vereda, calle...)', allow_none=True)
        if not r or isinstance(r, Kw):
            return
        ent = r[0]
    inst, rec = record_of(ctx.doc, ent)
    if not rec:
        ctx.msg('Ese objeto no es un elemento urbano paramétrico.')
        return
    tipo = rec['tipo']
    if tipo in ('HOUSE', 'BUILDING') and is_plan(rec):
        g = plan_polygon(rec)
        ctx.msg('%s de planta libre: %s, perímetro %s, %d vértices. Se edita con sus pinzamientos (vértices, '
                'centro de cada lado para agregar un vértice) o con RECORTEJUSTO. Los diseños de techo son para casas '
                'de fachada y fondo.' % (
                    TYPES[tipo][0], ctx.fmt_area(g.area()), ctx.fmt_len(g.length()), len(rec['v'])))
        return
    while True:
        P = rec['P']
        L = _length(axis_points(rec), rec.get('closed')) if tipo in LINEAR else None
        ctx.msg(describe(ctx, tipo, P) + ('  Largo = %s' % ctx.fmt_len(L) if L is not None else ''))
        opts = [o for _k, o, _c in TYPES[tipo][2]]
        if tipo in LINEAR and not rec.get('closed'):
            opts.append('Largo')
        if tipo in ('HOUSE', 'BUILDING'):
            opts.append('Frente')
        if tipo in FLOW_TYPES:
            opts.append('Invertir')
        extra = EDIT_EXTRA.get(tipo, {})
        opts += list(extra)
        k = yield GetKeyword('Indique qué cambiar', options=opts + ['Salir'], allow_none=True)
        if not k or is_kw(k, 'SALIR'):
            break
        new = copy.deepcopy(rec)
        act = next((fn for o, fn in extra.items() if is_kw(k, o.upper())), None)
        if act is not None:
            act(new)
        elif is_kw(k, 'INVERTIR'):
            new['v'] = reverse_verts(rec['v'], rec.get('closed'))
            ctx.msg('Sentido de escurrimiento invertido.')
        elif is_kw(k, 'LARGO'):
            val = yield GetDist('Nuevo largo total (se alarga o acorta por el extremo final)', default=L)
            if val:
                r2 = _set_length(rec, abs(val))
                if r2 is None:
                    ctx.msg('El último tramo es un arco o el largo es muy corto: use el pinzamiento del extremo.')
                    continue
                new = r2
        elif is_kw(k, 'FRENTE'):
            p1, p2 = tuple(rec['v'][0][:2]), tuple(rec['v'][1][:2])
            val = yield GetDist('Nuevo ancho de fachada', default=G.dist(p1, p2))
            if val:
                q = G.add(p1, G.mul(G.norm(G.sub(p2, p1)), abs(val)))
                new['v'][1][0], new['v'][1][1] = q
        else:
            sign = -1 if P.get('fondo', 0) < 0 else 1
            yield from ask_param(ctx, tipo, new['P'], k)
            if 'fondo' in new['P']:
                new['P']['fondo'] = sign * abs(new['P']['fondo'])
            if tipo in NORMALIZE:
                NORMALIZE[tipo](new)
        if new != rec:
            rebuild(ctx, inst, new)
            rec = new
            ctx.engine.set_selection(entities_of(ctx.doc, inst))


# ------------------------------------------------------------------ SÍMBOLOS (bloques)
def _circle(c, r, n=48):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]


def _wavy(r, lobes, amp, n=120, phase=0.0):
    pts = []
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        rr = r * (1 - amp + amp * abs(math.cos(lobes * t / 2 + phase)))
        pts.append((rr * math.cos(t), rr * math.sin(t)))
    return pts


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def _sym_tree():
    out = [_wavy(2.0, 9, 0.12), _circle((0, 0), 0.15, 16)]
    for i in range(6):
        a = 2 * math.pi * i / 6 + 0.3
        out.append([(0.15 * math.cos(a), 0.15 * math.sin(a)), (1.2 * math.cos(a), 1.2 * math.sin(a))])
    return out


def _sym_palm():
    out = [_circle((0, 0), 0.2, 16)]
    for i in range(9):
        a = 2 * math.pi * i / 9
        u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        frond = [G.mul(u, 0.2)]          # una hoja = nervio central con foliolos, en una sola polilínea
        for k in range(1, 6):
            s = 0.2 + k * 0.4
            w = 0.35 * (1 - k / 7)
            p = G.mul(u, s)
            tip = G.mul(u, s + 0.3)
            frond += [p, G.add(tip, G.mul(n, w)), p, G.sub(tip, G.mul(n, w)), p]
        frond.append(G.mul(u, 2.5))
        out.append(frond)
    return out


def _sym_bush():
    return [_wavy(0.75, 7, 0.18), _wavy(0.4, 5, 0.2, 60, 0.5)]


def _sym_bench():
    out = [_rect(-0.9, -0.2, 0.9, 0.25), _rect(-0.9, 0.25, 0.9, 0.35)]
    for y in (-0.05, 0.1):
        out.append([(-0.9, y), (0.9, y)])
    for x in (-0.75, 0.75):
        out.append([(x, -0.2), (x, 0.35)])
    return out


def _sym_light():
    return [_circle((0, 0), 0.12, 16), [(0.12, 0), (1.5, 0)], _rect(1.5, -0.12, 1.9, 0.12),
            _circle((1.7, 0), 0.6, 32)]


def _sym_traffic():
    # poste, brazo sobre la calzada y cabezal con tres luces (en planta)
    out = [_circle((0, 0), 0.15, 16), [(0.15, 0), (3.0, 0)], _rect(3.0, -0.2, 4.0, 0.2)]
    for x in (3.17, 3.5, 3.83):
        out.append(_circle((x, 0), 0.12, 16))
    return out


def _sym_bin():
    return [_circle((0, 0), 0.3, 24), _circle((0, 0), 0.22, 24)]


def _sym_car():
    L, W, r = 4.5, 1.8, 0.35
    pts = []
    for cx, cy, a0 in ((L / 2 - r, W / 2 - r, 0), (-L / 2 + r, W / 2 - r, 90), (-L / 2 + r, -W / 2 + r, 180),
                       (L / 2 - r, -W / 2 + r, 270)):
        for k in range(7):
            a = math.radians(a0 + 15 * k)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return [pts + [pts[0]], [(1.0, 0.75), (0.7, 0.0), (1.0, -0.75)], [(-1.3, 0.72), (-1.45, 0.0), (-1.3, -0.72)],
            [(1.0, 0.75), (-1.3, 0.72)], [(1.0, -0.75), (-1.3, -0.72)]]


SYMBOLS = {
    'TREE': ('URB_ARBOL', 'URB-VEGETACION', _sym_tree, 'Árbol (copa de 4 m)'),
    'PALM': ('URB_PALMERA', 'URB-VEGETACION', _sym_palm, 'Palmera (5 m)'),
    'SHRUB': ('URB_ARBUSTO', 'URB-VEGETACION', _sym_bush, 'Arbusto (1.5 m)'),
    'BENCH': ('URB_BANCA', 'URB-MOBILIARIO', _sym_bench, 'Banca (1.8 × 0.55 m)'),
    'STREETLIGHT': ('URB_POSTE', 'URB-MOBILIARIO', _sym_light, 'Poste de luminaria'),
    'TRAFFICLIGHT': ('URB_SEMAFORO', 'URB-MOBILIARIO', _sym_traffic, 'Semáforo (brazo de 3 m sobre la calzada)'),
    'TRASHBIN': ('URB_BASURERO', 'URB-MOBILIARIO', _sym_bin, 'Basurero (Ø 0.6 m)'),
    'CAR': ('URB_AUTO', 'URB-MOBILIARIO', _sym_car, 'Automóvil (4.5 × 1.8 m)'),
}


def ensure_symbol(ctx, key):
    name, _lay, gen, desc = SYMBOLS[key]
    if name in blocks(ctx.doc):
        return name
    ents = [ctx.add_pline([[x, y, 0.0] for x, y in l], False, capa='0', color='PorBloque') for l in gen()]
    define_block(ctx, name, (0.0, 0.0), ents, desc)
    ctx.delete(ents)
    return name


def _num(ctx, var, default):
    try:
        return float(ctx.var(var, default))
    except (TypeError, ValueError):
        return default


def _place_symbol(ctx, key):
    name = ensure_symbol(ctx, key)
    _n, lay, _g, desc = SYMBOLS[key]
    _ensure_layer(ctx.doc, lay)
    s = _num(ctx, 'URB_ESC_' + key, 1.0)
    rot = math.radians(_num(ctx, 'URB_ROT_' + key, 0.0))
    ctx.msg('%s: Escala = %s  Rotación = %s°  · Clic para colocar; Intro para terminar. '
            'Después, el pinzamiento del borde lo agranda o achica.' % (desc, ctx.fmt(s), ctx.fmt(math.degrees(rot))))
    count = 0
    backed = key in WALL_BACKED
    walls = None
    if backed:
        from .walls import live_walls, wall_pose
        walls = live_walls(ctx.doc)

    def pose(q):
        """Punto y giro: junto a un muro, los artefactos y muebles quedan de espaldas a él."""
        if backed and walls and int(_num(ctx, 'URBADOSAR', 1)):
            r = wall_pose(walls, q, reach=0.5)
            if r:
                return r
        return q, rot

    def preview(q):
        pt, a = pose(q)
        return block_preview(ctx, name, pt, s, s, a)
    if backed:
        ctx.msg('Cerca de un muro se apoya solo contra él; M (Muro) activa o desactiva ese apoyo.')
    while True:
        p = yield GetPoint('Precise punto de inserción', options=['Escala', 'Girar', 'Alinear'] + (['Muro'] if backed else []),
                           allow_none=True, preview=preview)
        if p is None:
            break
        if is_kw(p, 'ESCALA'):
            s = (yield GetNumber('Factor de escala (1 = tamaño real)', default=s)) or s
            ctx.set_var('URB_ESC_' + key, s)
            continue
        if is_kw(p, 'GIRAR'):
            a = yield GetAngle('Ángulo de rotación', default=rot)
            if a is not None:
                rot = a
                ctx.set_var('URB_ROT_' + key, math.degrees(rot))
            continue
        if is_kw(p, 'ALINEAR'):
            a1 = yield GetPoint('Primer punto de la dirección (por ejemplo, borde de la vereda)')
            if isinstance(a1, tuple):
                a2 = yield GetPoint('Segundo punto de la dirección', base=a1)
                if isinstance(a2, tuple):
                    rot = G.angle_of(a1, a2)
                    ctx.set_var('URB_ROT_' + key, math.degrees(rot))
            continue
        if is_kw(p, 'MURO'):
            on = 0 if int(_num(ctx, 'URBADOSAR', 1)) else 1
            ctx.set_var('URBADOSAR', on)
            ctx.msg('Apoyo en el muro %s.' % ('activado' if on else 'desactivado: manda el giro indicado'))
            continue
        if not isinstance(p, tuple):
            continue
        pt, a = pose(p)
        insert_block(ctx, name, pt, s, s, a, layer=lay)
        count += 1
    if count:
        ctx.msg('%s: %d colocados.' % (desc.split(' (')[0], count))


@command('TREE', ['ARBOL', 'ÁRBOL', 'ARBOLES'], es='ÁRBOL', note=SYMBOLS['TREE'][3] + '. Se colocan varios seguidos.')
def TREE(ctx):
    yield from _place_symbol(ctx, 'TREE')


@command('PALM', ['PALMERA', 'PALMA'], es='PALMERA', note=SYMBOLS['PALM'][3] + '. Se colocan varias seguidas.')
def PALM(ctx):
    yield from _place_symbol(ctx, 'PALM')


@command('SHRUB', ['ARBUSTO', 'SETO'], es='ARBUSTO', note=SYMBOLS['SHRUB'][3] + '. Se colocan varios seguidos.')
def SHRUB(ctx):
    yield from _place_symbol(ctx, 'SHRUB')


@command('BENCH', ['BANCA', 'BANCO', 'ESCAÑO'], es='BANCA', note=SYMBOLS['BENCH'][3] + '. Alinear la orienta con la vereda.')
def BENCH(ctx):
    yield from _place_symbol(ctx, 'BENCH')


@command('STREETLIGHT', ['POSTE', 'LUMINARIA', 'FAROL'], es='POSTE', note=SYMBOLS['STREETLIGHT'][3] + '.')
def STREETLIGHT(ctx):
    yield from _place_symbol(ctx, 'STREETLIGHT')


@command('TRAFFICLIGHT', ['SEMAFORO', 'SEMÁFORO', 'SEMAFOROS'], es='SEMÁFORO',
         note=SYMBOLS['TRAFFICLIGHT'][3] + '. Girar o Alinear orienta el brazo hacia la calzada.')
def TRAFFICLIGHT(ctx):
    yield from _place_symbol(ctx, 'TRAFFICLIGHT')


@command('TRASHBIN', ['BASURERO', 'PAPELERO'], es='BASURERO', note=SYMBOLS['TRASHBIN'][3] + '.')
def TRASHBIN(ctx):
    yield from _place_symbol(ctx, 'TRASHBIN')


@command('CAR', ['AUTO', 'AUTOMOVIL', 'VEHICULO'], es='AUTO', note=SYMBOLS['CAR'][3] + '.')
def CAR(ctx):
    yield from _place_symbol(ctx, 'CAR')
