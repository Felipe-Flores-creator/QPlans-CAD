"""Patrones de sombreado de materiales (césped, baldosas, madera, adoquines...) como mosaicos SVG.

Cada patrón es un mosaico que se repite sin costuras. A escala 1 tiene su medida REAL en metros
(baldosa de 40 cm, adoquín de 20 x 10 cm...). Los colores y el grosor de línea usan los parámetros de
QGIS (param(outline), param(outline-width)) para seguir el color de la entidad.
"""
import math
import os

STROKE = 'stroke="param(outline) #000000" stroke-width="param(outline-width) 1" fill="none" ' \
         'stroke-linecap="round" stroke-linejoin="round"'
FILL = 'fill="param(outline) #000000" stroke="none"'


class _Rnd:
    """Generador determinista (xorshift32) para el trazo «a mano» de los mosaicos.

    No es aleatoriedad de seguridad: solo hace que cada patrón salga siempre igual a partir de su
    semilla. Se usa en lugar del módulo random para no depender de él en un contexto decorativo.
    """

    def __init__(self, seed):
        self.s = (seed * 2654435761) & 0xFFFFFFFF or 1

    def _next(self):
        x = self.s
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        self.s = x
        return x / 4294967296.0

    def uniform(self, a, b):
        return a + (b - a) * self._next()

    def randrange(self, n):
        return min(int(self._next() * n), n - 1)

    def choice(self, seq):
        return seq[self.randrange(len(seq))]


def _f(v):
    return ('%.3f' % v).rstrip('0').rstrip('.')


def _path(pts, close=False):
    d = 'M' + ' L'.join('%s,%s' % (_f(x), _f(y)) for x, y in pts)
    return '<path d="%s%s" %s/>' % (d, ' Z' if close else '', STROKE)


def _rect(x0, y0, x1, y1, r=0.0):
    return '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" %s/>' % (
        _f(x0), _f(y0), _f(x1 - x0), _f(y1 - y0), _f(r), STROKE)


def _svg(w, h, body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%s" height="%s" viewBox="0 0 %s %s">\n%s\n</svg>\n'
            % (_f(w), _f(h), _f(w), _f(h), '\n'.join(body)))


def _shift(w, h, body, dx, dy):
    """Corre el diseño (dx, dy) repitiéndolo en los vecinos: así ninguna junta queda justo en el borde del mosaico."""
    out = []
    for i in (0, -1):
        for j in (0, -1):
            out.append('<g transform="translate(%s,%s)">%s</g>' % (_f(dx + i * w), _f(dy + j * h), ''.join(body)))
    return out


def _wrap(w, h, x, y):
    """Copias de un punto en el mosaico vecino (para que lo que cruza el borde siga del otro lado)."""
    return [(x + i * w, y + j * h) for i in (-1, 0, 1) for j in (-1, 0, 1)]


# ------------------------------------------------------------------ diseños (unidades: cm)
def cesped():
    w = h = 50.0
    rnd = _Rnd(7)
    body = []
    for _ in range(11):
        cx, cy = rnd.uniform(0, w), rnd.uniform(0, h)
        for x, y in _wrap(w, h, cx, cy):
            # mata de pasto: hojas que salen de un punto hacia arriba (en el plano, y crece hacia abajo en SVG)
            for a in (-35, -12, 8, 30):
                a2 = math.radians(a + rnd.uniform(-6, 6))
                L = rnd.uniform(3.0, 5.0)
                body.append(_path([(x, y), (x + L * math.sin(a2), y - L * math.cos(a2))]))
    return w, h, body


def baldosa():
    w = h = 40.0
    return w, h, [_path([(0, 20), (40, 20)]), _path([(20, 0), (20, 40)])]


def ceramica():
    w = h = 30.0
    g = 0.4      # cantería (junta) de 8 mm
    body = [_path([(0, 15 - g), (30, 15 - g)]), _path([(0, 15 + g), (30, 15 + g)]),
            _path([(15 - g, 0), (15 - g, 30)]), _path([(15 + g, 0), (15 + g, 30)])]
    # brillo de esmalte en una esquina de cada pieza
    for cx, cy in ((15 + g, 15 + g), (15 + g - 30, 15 + g), (15 + g, 15 + g - 30), (15 + g - 30, 15 + g - 30)):
        body.append(_path([(cx + 2.5, cy + 6.5), (cx + 6.5, cy + 2.5)]))
    return w, h, body


def _planks(w, h, rows, ends, rnd, waves, knots=0):
    """Tablas horizontales de alto h/rows, con uniones en las posiciones `ends` de cada fila y vetas."""
    body = []
    ph = h / rows
    for i in range(rows):
        y0 = i * ph
        body.append(_path([(0, y0), (w, y0)]))
        for x in ends[i]:
            body.append(_path([(x, y0), (x, y0 + ph)]))
        for k in range(waves):
            yb = y0 + ph * (k + 1) / (waves + 1) + rnd.uniform(-ph * 0.08, ph * 0.08)
            amp = rnd.uniform(0.15, 0.35) * ph / waves
            per = rnd.choice([w / 2, w / 3, w])
            ph0 = rnd.uniform(0, 2 * math.pi)
            pts = [(x, yb + amp * math.sin(2 * math.pi * x / per + ph0)) for x in [w * t / 48 for t in range(49)]]
            body.append(_path(pts))
    body.append(_path([(0, h), (w, h)]))
    for _ in range(knots):
        i = rnd.randrange(rows)
        cx = rnd.uniform(w * 0.1, w * 0.9)
        cy = i * ph + ph / 2
        for rr in (0.9, 1.8):
            body.append('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" %s/>' % (_f(cx), _f(cy), _f(rr * 2.2), _f(rr), STROKE))
    return body


def madera():
    w, h = 120.0, 60.0
    rnd = _Rnd(3)
    return w, h, _shift(w, h, _planks(w, h, 4, [[30], [90], [60], [10]], rnd, 2), 3, 3)


def madera_rustica():
    w, h = 160.0, 80.0
    rnd = _Rnd(11)
    body = _planks(w, h, 4, [[50], [130], [20, 100], [75]], rnd, 3, knots=4)
    # clavos junto a las uniones
    for i, ends in enumerate([[50], [130], [20, 100], [75]]):
        for x in ends:
            for dx in (-2.5, 2.5):
                for fy in (0.3, 0.7):
                    body.append('<circle cx="%s" cy="%s" r="0.6" %s/>' % (_f(x + dx), _f(i * 20 + 20 * fy), FILL))
    return w, h, _shift(w, h, body, 4, 4)


def cemento():
    w = h = 40.0
    rnd = _Rnd(5)
    body = []
    for _ in range(26):
        cx, cy = rnd.uniform(0, w), rnd.uniform(0, h)
        r = rnd.uniform(0.25, 0.55)
        for x, y in _wrap(w, h, cx, cy):
            body.append('<circle cx="%s" cy="%s" r="%s" %s/>' % (_f(x), _f(y), _f(r), FILL))
    for _ in range(7):     # áridos (piedrecillas triangulares)
        cx, cy = rnd.uniform(0, w), rnd.uniform(0, h)
        s = rnd.uniform(1.2, 2.2)
        a0 = rnd.uniform(0, 2 * math.pi)
        for x, y in _wrap(w, h, cx, cy):
            pts = [(x + s * math.cos(a0 + k * 2.1), y + s * math.sin(a0 + k * 2.1)) for k in range(3)]
            body.append(_path(pts, close=True))
    return w, h, body


def hexagonal():
    s = 12.0                         # lado del hexágono (cm)
    w, h = math.sqrt(3) * s, 3 * s
    body = []
    for i in range(-1, 3):
        for j in range(-1, 3):
            cx = i * w + (j % 2) * w / 2
            cy = j * 1.5 * s
            pts = [(cx + s * math.cos(math.radians(30 + 60 * k)), cy + s * math.sin(math.radians(30 + 60 * k)))
                   for k in range(6)]
            body.append(_path(pts, close=True))
    return w, h, body


def adoquin():
    """Adoquín rectangular de 20 x 10 cm en hileras trabadas (a soga)."""
    w, h = 20.0, 20.0
    body = [_path([(0, 0), (20, 0)]), _path([(0, 10), (20, 10)]), _path([(0, 20), (20, 20)]),
            _path([(10, 0), (10, 10)]), _path([(0, 10), (0, 20)]), _path([(20, 10), (20, 20)])]
    return w, h, _shift(w, h, body, 2.5, 2.5)


def adoquin_espiga():
    """Espiga (punto de Hungría) con adoquín de 20 x 10 cm; red de repetición (1,1) y (3,-1) en módulos de 10 cm."""
    u = 10.0
    w = h = 4 * u
    body = []
    for m in range(-6, 7):
        for n in range(-4, 5):
            ox, oy = m + 3 * n, m - n
            if not (-4 <= ox <= 6 and -4 <= oy <= 6):
                continue
            body.append(_rect(ox * u, oy * u, (ox + 2) * u, (oy + 1) * u))           # horizontal
            body.append(_rect((ox - 2) * u, (oy - 1) * u, (ox - 1) * u, (oy + 1) * u))  # vertical
    return w, h, _shift(w, h, body, 2.5, 2.5)


def adoquin_cesta():
    """Tejido de cesta: pares de adoquines de 20 x 10 cm que alternan su dirección."""
    w = h = 40.0
    body = [_rect(0, 0, 40, 40), _path([(20, 0), (20, 40)]), _path([(0, 20), (40, 20)]),
            _path([(0, 10), (20, 10)]), _path([(30, 0), (30, 20)]),        # arriba: horizontal | vertical
            _path([(10, 20), (10, 40)]), _path([(20, 30), (40, 30)])]      # abajo:  vertical | horizontal
    return w, h, _shift(w, h, body, 5, 5)


def adoquin_abanico():
    """Adoquín en abanico (escamas), como el empedrado de plazas: arcos de 40 cm con piedras."""
    R = 20.0
    w, h = 2 * R, 2 * R
    body = []
    for i in range(-1, 3):
        for j in range(-1, 4):
            cx = i * w + (j % 2) * R
            cy = j * R
            for rr in (R, R * 0.66, R * 0.33):
                n = 24
                pts = [(cx + rr * math.cos(math.pi + math.pi * k / n), cy + rr * math.sin(math.pi + math.pi * k / n))
                       for k in range(n + 1)]
                body.append(_path(pts))
            for k in range(1, 6):                    # juntas radiales entre piedras
                a = math.pi + math.pi * k / 6
                r0 = R * (0.33 if k % 2 else 0.66)
                body.append(_path([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
                                   (cx + R * math.cos(a), cy + R * math.sin(a))]))
    return w, h, body


def adoquin_piedra():
    """Adoquín de piedra (empedrado): hileras de 12 cm con piedras de largos distintos y bordes redondeados."""
    w, h = 100.0, 60.0
    rnd = _Rnd(9)
    body = []
    rows = 5
    rh = h / rows
    for i in range(rows):
        lens = []
        while True:
            L = rnd.uniform(14, 24)
            if sum(lens) + L >= w - 12:
                lens.append(w - sum(lens))
                break
            lens.append(L)
        shift = rnd.uniform(0, w)
        x = shift
        for L in lens:
            for xx in (x - w, x):
                body.append(_rect(xx + 0.8, i * rh + 0.8, xx + L - 0.8, (i + 1) * rh - 0.8, r=2.5))
            x += L
    return w, h, body


def ladrillo():
    """Muro de ladrillo a la vista: ladrillos de 29 x 7 cm trabados a media pieza, con junta de mortero de 1 cm."""
    w, h = 30.0, 16.0
    body = [_rect(0.5, 0.5, 29.5, 7.5)] + [_rect(x + 0.5, 8.5, x + 29.5, 15.5) for x in (-15, 15)]
    return w, h, body


def _clip(poly, n, d):
    """Parte del polígono convexo con n·p <= d."""
    out = []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        da, db = a[0] * n[0] + a[1] * n[1] - d, b[0] * n[0] + b[1] * n[1] - d
        if da <= 0:
            out.append(a)
        if (da < 0 < db) or (db < 0 < da):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def pedregoso():
    """Suelo o muro pedregoso: piedras irregulares de 10 a 25 cm, de cantos redondeados, encajadas entre sí."""
    w = h = 100.0
    n = 6
    c = w / n
    rnd = _Rnd(21)
    # una piedra por casilla, corrida al azar: tamaños distintos sin dejar huecos (celdas de Voronoi)
    sites = [((i + 0.5 + rnd.uniform(-0.42, 0.42)) * c, (j + 0.5 + rnd.uniform(-0.42, 0.42)) * c)
             for j in range(n) for i in range(n)]
    near = [q for x, y in sites for q in _wrap(w, h, x, y)]
    body = []
    for sx, sy in sites:
        poly = [(sx - 40, sy - 40), (sx + 40, sy - 40), (sx + 40, sy + 40), (sx - 40, sy + 40)]
        for x, y in near:
            dx, dy = x - sx, y - sy
            dd = math.hypot(dx, dy)
            if 1e-6 < dd < 80:
                u = (dx / dd, dy / dd)
                poly = _clip(poly, u, sx * u[0] + sy * u[1] + dd / 2 - 0.6)       # 0.6: media junta
        for _ in range(3):                  # redondea los cantos (Chaikin)
            poly = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                    for a, b in zip(poly, poly[1:] + poly[:1]) for t in (0.25, 0.75)]
        for dx, dy in _wrap(w, h, 0.0, 0.0):
            pts = [(x + dx, y + dy) for x, y in poly]
            if max(p[0] for p in pts) > 0 and min(p[0] for p in pts) < w \
                    and max(p[1] for p in pts) > 0 and min(p[1] for p in pts) < h:
                body.append(_path(pts, close=True))
    return w, h, body


# nombre -> (descripción, función)
DESIGNS = {
    'CESPED': ('CÉSPED - pasto, áreas verdes', cesped),
    'BALDOSA': ('BALDOSA - baldosas de 40 x 40 cm', baldosa),
    'CERAMICA': ('CERÁMICA - piso cerámico de 30 x 30 cm con junta', ceramica),
    'MADERA': ('MADERA - piso de tablas de 15 cm', madera),
    'MADERA-RUSTICA': ('MADERA RÚSTICA - tablones de 20 cm con nudos y clavos', madera_rustica),
    'CEMENTO': ('CEMENTO - radier u hormigón', cemento),
    'HEXAGONAL': ('HEXAGONAL - baldosas hexagonales de 12 cm de lado', hexagonal),
    'ADOQUIN': ('ADOQUÍN - 20 x 10 cm trabado (a soga)', adoquin),
    'ADOQUIN-ESPIGA': ('ADOQUÍN ESPIGA - 20 x 10 cm en espiga', adoquin_espiga),
    'ADOQUIN-CESTA': ('ADOQUÍN CESTA - 20 x 10 cm en tejido de cesta', adoquin_cesta),
    'ADOQUIN-ABANICO': ('ADOQUÍN ABANICO - empedrado en abanico', adoquin_abanico),
    'ADOQUIN-PIEDRA': ('ADOQUÍN PIEDRA - empedrado de piedras irregulares', adoquin_piedra),
    'LADRILLO': ('LADRILLO - muro de ladrillo a la vista de 29 x 7 cm', ladrillo),
    'PEDREGOSO': ('PEDREGOSO - piedras irregulares de 10 a 25 cm', pedregoso),
}

# nombres con tilde o en otras formas que también se aceptan al escribir el patrón
ALIASES = {'CÉSPED': 'CESPED', 'PASTO': 'CESPED', 'CERÁMICA': 'CERAMICA', 'MADERA-RÚSTICA': 'MADERA-RUSTICA',
           'MADERARUSTICA': 'MADERA-RUSTICA', 'HEXAGONO': 'HEXAGONAL', 'HEXÁGONO': 'HEXAGONAL', 'ADOQUÍN': 'ADOQUIN',
           'HORMIGON': 'CEMENTO', 'HORMIGÓN': 'CEMENTO', 'ESPIGA': 'ADOQUIN-ESPIGA', 'CESTA': 'ADOQUIN-CESTA',
           'ABANICO': 'ADOQUIN-ABANICO', 'EMPEDRADO': 'ADOQUIN-PIEDRA', 'LADRILLOS': 'LADRILLO',
           'PIEDRA': 'PEDREGOSO', 'PIEDRAS': 'PEDREGOSO', 'PIRCA': 'PEDREGOSO'}


def canonical(name):
    n = (name or '').strip().upper().replace(' ', '-')
    n = ALIASES.get(n, n)
    for a, b in (('Á', 'A'), ('É', 'E'), ('Í', 'I'), ('Ó', 'O'), ('Ú', 'U')):
        n2 = n.replace(a, b)
        if n2 in DESIGNS:
            return n2
    return n


def tile(name):
    """(ancho del mosaico en metros, texto SVG)."""
    w, h, body = DESIGNS[name][1]()
    return w / 100.0, _svg(w, h, body)


def _dir():
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'hatch')
    try:
        os.makedirs(d, exist_ok=True)
        if os.access(d, os.W_OK):
            return d
    except OSError:
        pass
    import tempfile
    d = os.path.join(tempfile.gettempdir(), 'qplans_cad_hatch')
    os.makedirs(d, exist_ok=True)
    return d


_cache = {}


def svg_path(name):
    """Ruta del archivo SVG del patrón (se escribe si falta o cambió) y ancho del mosaico en metros."""
    if name in _cache:
        return _cache[name]
    width, text = tile(name)
    path = os.path.join(_dir(), name.lower() + '.svg')
    try:
        with open(path, encoding='utf-8') as fh:
            same = fh.read() == text
    except OSError:
        same = False
    if not same:
        with open(path, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text)
    _cache[name] = (path, width)
    return _cache[name]


_emb = {}


def svg_embedded(name):
    """('base64:…', ancho del mosaico en metros): el SVG va dentro del propio estilo de la capa.

    Así la simbología no depende de ningún archivo: no aparecen signos «?» si se mueve, renombra o
    reinstala la carpeta del complemento, ni al abrir el proyecto en otro equipo o sin el complemento."""
    if name not in _emb:
        import base64
        width, text = tile(name)
        _emb[name] = ('base64:' + base64.b64encode(text.encode('utf-8')).decode('ascii'), width)
    return _emb[name]


def preview_svg(name, color='#e6e6e6', width=1.0):
    """SVG con los parámetros reemplazados (para iconos y vistas previas fuera de QGIS)."""
    text = tile(name)[1]
    return (text.replace('param(outline) #000000', color)
            .replace('param(outline-width) 1', _f(width)))
