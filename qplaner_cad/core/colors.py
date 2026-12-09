"""Colores de AutoCAD (ACI, Índice de Color de AutoCAD) y conversión a #rrggbb."""
import colorsys

_BASIC = {1: (255, 0, 0), 2: (255, 255, 0), 3: (0, 255, 0), 4: (0, 255, 255), 5: (0, 0, 255), 6: (255, 0, 255),
          7: (255, 255, 255), 8: (128, 128, 128), 9: (192, 192, 192)}
_GRAYS = [51, 91, 132, 173, 214, 255]
_LEVELS = [1.0, 1.0, 0.8, 0.8, 0.6, 0.6, 0.5, 0.5, 0.3, 0.3]

NAMES = {'rojo': 1, 'red': 1, 'amarillo': 2, 'yellow': 2, 'verde': 3, 'green': 3, 'cyan': 4, 'cian': 4,
         'azul': 5, 'blue': 5, 'magenta': 6, 'blanco': 7, 'white': 7, 'negro': 7, 'black': 7, 'gris': 8, 'gray': 8,
         'grey': 8, 'gris claro': 9}


def aci_rgb(i):
    i = int(i)
    if i in _BASIC:
        return _BASIC[i]
    if 250 <= i <= 255:
        g = _GRAYS[i - 250]
        return (g, g, g)
    if 10 <= i <= 249:
        h = ((i // 10) - 1) * 15.0 / 360.0
        k = i % 10
        v = _LEVELS[k]
        s = 1.0 if k % 2 == 0 else 0.5
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        return (round(r * 255), round(g * 255), round(b * 255))
    return (255, 255, 255)


def aci_hex(i):
    return '#%02x%02x%02x' % aci_rgb(i)


_TABLE = None


def to_aci(hexcolor):
    """ACI más próximo a un color #rrggbb (para exportar a DXF)."""
    global _TABLE
    if _TABLE is None:
        _TABLE = [(i, aci_rgb(i)) for i in range(1, 256)]
    try:
        c = hexcolor.lstrip('#')
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    except (ValueError, AttributeError, IndexError):
        return 7
    best = min(_TABLE, key=lambda t: (t[1][0] - r) ** 2 + (t[1][1] - g) ** 2 + (t[1][2] - b) ** 2)
    return best[0]


def parse_color(text):
    """'PorCapa', 'PorBloque', número ACI, nombre, '#rrggbb' o 'r,g,b' -> valor almacenado."""
    t = (text or '').strip()
    if not t:
        return None
    lo = t.lower().replace(' ', '')
    if lo in ('porcapa', 'bylayer', 'capa'):
        return 'PorCapa'
    if lo in ('porbloque', 'byblock', 'bloque'):
        return 'PorBloque'
    if t.lower() in NAMES:
        return aci_hex(NAMES[t.lower()])
    if t.isdigit() and 1 <= int(t) <= 255:
        return aci_hex(int(t))
    if t.startswith('#') and len(t) == 7:
        try:
            int(t[1:], 16)
            return t.lower()
        except ValueError:
            return None
    parts = t.replace(';', ',').split(',')
    if len(parts) == 3:
        try:
            r, g, b = (max(0, min(255, int(float(x)))) for x in parts)
            return '#%02x%02x%02x' % (r, g, b)
        except ValueError:
            return None
    return None


def describe(value):
    """Texto para mostrar un color como lo haría AutoCAD."""
    if value in (None, '', 'PorCapa'):
        return 'PorCapa'
    if value == 'PorBloque':
        return 'PorBloque'
    if isinstance(value, int) or (isinstance(value, str) and value.isdigit()):
        value = aci_hex(max(1, min(255, int(value))))
    value = str(value)
    if not (value.startswith('#') and len(value) == 7):
        p = parse_color(value)
        if p is None or p in ('PorCapa', 'PorBloque'):
            return p or value
        value = p
    i = to_aci(value)
    if aci_hex(i) == value.lower():
        names = {1: 'Rojo', 2: 'Amarillo', 3: 'Verde', 4: 'Cyan', 5: 'Azul', 6: 'Magenta', 7: 'Blanco'}
        return names.get(i, 'Color %d' % i)
    c = value.lstrip('#')
    return '%d,%d,%d' % (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
