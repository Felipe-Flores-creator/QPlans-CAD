"""Peticiones que un comando puede hacer al usuario.

Los comandos son generadores de Python: cada `yield` entrega una petición y
recibe la respuesta (un punto, un número, una palabra clave, una selección...).
Así se escribe un comando igual que se "lee" en la línea de comandos de AutoCAD:

    p1 = yield GetPoint('Precise primer punto')
    p2 = yield GetPoint('Precise punto siguiente', base=p1)
"""
import unicodedata


class Kw(str):
    """Respuesta de palabra clave (opción entre corchetes)."""


def abbrev(option):
    """Letras de atajo de una opción: 'CErrar' -> 'CE', 'Arco' -> 'A', 'aJustar' -> 'J'."""
    out = ''
    started = False
    for ch in option:
        if ch.isupper() or ch.isdigit() or (started and ch in '-+'):
            out += ch
            started = True
        elif started:
            break
    return out or option[:1].upper()


def plain(s):
    """Mayúsculas sin tildes, para comparar lo que se escribe con las opciones."""
    s = unicodedata.normalize('NFD', (s or '').upper())
    return ''.join(c for c in s if unicodedata.category(c) != 'Mn' or c == '̃')


# Opciones de AutoCAD en inglés (con sus mayúsculas de atajo) -> opción en español.
# Así quien aprendió AutoCAD en inglés puede escribir R (Rows), X (eXit), H (Halfwidth)...
EN_OPTIONS = {
    'Arc': 'Arco', 'Close': 'Cerrar', 'Halfwidth': 'Anchura', 'Length': 'Longitud', 'Undo': 'Deshacer', 'Width': 'Anchura',
    'Radius': 'Radio', 'Diameter': 'Diámetro', 'Trim': 'Recortar', 'No trim': 'No recortar', 'Multiple': 'Múltiple',
    'Polyline': 'Polilínea', 'Through': 'Punto a atravesar', 'Erase': 'Borrar', 'Layer': 'Capa', 'eXit': 'Salir',
    'COLumns': 'Columnas', 'Rows': 'Filas', 'COUnt': 'Recuento', 'Spacing': 'Intervalo', 'Base point': 'Punto base',
    'Copy': 'Copiar', 'Reference': 'Referencia', 'Yes': 'Sí', 'No': 'No', 'All': 'Todo', 'Extents': 'Extensión',
    'Window': 'Ventana', 'Previous': 'Previo', 'Object': 'Objeto', 'Scale': 'Escala', 'Distance': 'Distancia',
    'Angle': 'Ángulo', 'cuTting edges': 'Aristas de corte', 'Edge': 'Arista', 'Fence': 'Borde', 'mOde': 'Modo',
    'New': 'Nueva', 'Set': 'Definir', 'ON': 'Act', 'OFF': 'Des', 'Color': 'Color', 'Freeze': 'Inutilizar',
    'Thaw': 'Reutilizar', 'LOck': 'Bloquear', 'Unlock': 'Desbloquear', 'Make': 'Crear', 'Join': 'Unir', 'Fit': 'Ajustar',
    'Spline': 'Spline', 'Decurve': 'Curvar', 'Edit vertex': 'Editar vértice', 'Ltype gen': 'Generar tipo de línea',
    'Reverse': 'Invertir', 'Center': 'Centro', 'Ttr': 'Ttr (tangente tangente radio)', 'Chamfer': 'Chaflán',
    'Elevation': 'Elevación', 'Fillet': 'Empalme', 'Thickness': 'Grosor', 'Dimensions': 'Cotas', 'Area': 'Área',
    'Rotation': 'Rotación', 'Rotate': 'Girar', 'Inscribed in circle': 'Inscrito en el círculo',
    'Circumscribed about circle': 'Circunscrito alrededor del círculo', 'Align': 'Alinear', 'Justify': 'Justificar',
    'Style': 'Estilo', 'Height': 'Altura', 'Mtext': 'Mtexto', 'Text': 'Texto', 'Horizontal': 'Horizontal',
    'Vertical': 'Vertical', 'ROtated': 'Girada', 'Name': 'Nombre', 'Save': 'Guardar', 'Restore': 'Restituir',
    'Delete': 'Suprimir', 'World': 'Universal', 'View': 'Vista', 'ZAxis': 'ejeZ', 'ORigin': 'Origen', 'Face': 'Cara',
    'Path': 'Trayectoria', 'Polar': 'Polar', 'Rectangular': 'Rectangular', 'Hidden': 'Oculto', 'Realistic': 'Realista',
    'Conceptual': 'Conceptual', 'Wireframe': 'Estructura alámbrica', '2dwireframe': 'Estructura alámbrica 2D',
    'X-ray': 'Rayos X', 'Method': 'Método', 'Knots': 'Nudos', 'Control vertices': 'Vértices de control',
    'Elliptical': 'Elíptico', 'Rename': 'Renombrar', 'Select objects': 'Seleccionar objetos', 'Pattern': 'Patrón',
    'seTtings': 'Configuración', 'Remove': 'Eliminar', 'Linear': 'Lineal', 'ALigned': 'Alineada', 'Baseline': 'Línea base',
    'Continue': 'Continua', 'STaggered': 'Escalonada', 'Total': 'Total', 'Percent': 'Porcentaje', 'DYnamic': 'Dinámica',
    'DElta': 'Incremento', 'Front': 'Delante', 'Back': 'Detrás', 'Above objects': 'Por encima de objetos',
    'Under objects': 'Por debajo de objetos', 'Grid': 'Rejilla', 'Snap': 'Forzcursor', 'Limits': 'Límites',
    'Retain': 'Retener', 'Discard': 'Descartar', 'Bisect': 'Bisect', 'Freehand': 'Mano alzada', 'Position': 'Posición',
    'Direction': 'Dirección', 'Lower': 'Inferior', 'Upper': 'Superior', 'Left': 'Izquierda', 'Right': 'Derecha',
    'Middle': 'Medio', 'Start': 'Inicio', 'End': 'Final', 'Points': 'Puntos', 'Block': 'Bloque', 'Blocks': 'Bloques',
    'Layers': 'Capas', 'Linetypes': 'Tipos de línea', 'Ltype': 'TLínea', 'LWeight': 'GLínea', 'TRansparency': 'TRansparencia',
    'Description': 'Descripción', 'Measure': 'Medir', 'Divide': 'Dividir', 'Volume': 'Volumen', 'Quick': 'Rápido',
    'Add area': 'Añadir área', 'Subtract area': 'Restar área', 'Displacement': 'Desplazamiento', 'Expression': 'Expresion',
    'Tangent': 'Tangente', 'Lineweight': 'Grosor', 'State': 'Estado', 'Type': 'Tipo', 'Explode': 'Descomponer',
    'Pick objects': 'Seleccionar', 'Boundary': 'Contorno', 'Region': 'Región', 'Hatch': 'Sombreado', 'Table': 'Tabla',
    'Uppercase': 'MAYÚSCULAS', 'Lowercase': 'minúsculas', 'Sentence': 'Oración', 'Title': 'Título', 'toGgle': 'Invertir',
}
_EN_BY_ES = {}
for _en, _es in EN_OPTIONS.items():
    _EN_BY_ES.setdefault(plain(_es), []).append(_en)


def match_option(text, options):
    t = plain((text or '').strip())
    if not t:
        return None
    for o in options:
        if t == plain(o) or t == plain(abbrev(o)):
            return o.upper()
    for o in options:
        if len(t) >= len(abbrev(o)) and plain(o).startswith(t):
            return o.upper()
    # equivalentes en inglés (solo si no coincide ninguna opción en español)
    for o in options:
        for en in _EN_BY_ES.get(plain(o), ()):
            if t == plain(en) or t == plain(abbrev(en)):
                return o.upper()
    for o in options:
        for en in _EN_BY_ES.get(plain(o), ()):
            if len(t) >= len(abbrev(en)) and plain(en).startswith(t):
                return o.upper()
    return None


class Request:
    kind = 'base'

    def __init__(self, prompt, options=None, default=None, allow_none=False):
        self.prompt = prompt
        self.options = list(options or [])
        self.default = default
        self.allow_none = allow_none or default is not None

    def prompt_text(self):
        s = self.prompt
        if self.options:
            s += ' [' + '/'.join(self.options) + ']'
        if self.default is not None and self.default != '':
            s += ' <%s>' % self._fmt_default()
        return s + ':'

    def _fmt_default(self):
        d = self.default
        if self.kind == 'dist' and isinstance(d, (int, float)) and not isinstance(d, bool):
            from ..core import units
            return units.fmt_num(float(d))
        if isinstance(d, float):
            return ('%.4f' % d).rstrip('0').rstrip('.')
        if isinstance(d, (tuple, list)) and len(d) == 2:
            return '%.4f,%.4f' % tuple(d)
        return str(d)


class GetPoint(Request):
    kind = 'point'

    def __init__(self, prompt, base=None, options=None, default=None, preview=None, allow_none=False,
                 rubber=True, sketch=False, free_text=False, ortho_dir=None, adjoin=None, osnap=True):
        super().__init__(prompt, options, default, allow_none)
        # False: punto libre (dentro de un recinto, hacia qué lado...); una referencia cercana lo desviaría
        self.osnap = osnap
        self.free_text = free_text  # si no es un punto, se devuelve el texto escrito
        self.base = base
        # dirección (vector) a la que se ajusta el cursor en ángulos rectos: a lo largo de ella o perpendicular
        self.ortho_dir = ortho_dir
        # función (cursor, punto de referencia, tolerancia, base) -> (punto, líneas guía, texto) o None:
        # adosa el elemento que se dibuja al costado de otro paralelo (vereda junto al muro...)
        self.adjoin = adjoin
        self.preview = preview
        self.rubber = rubber
        self.sketch = sketch


class GetCorner(GetPoint):
    """Segunda esquina de un rectángulo (dibuja el rectángulo elástico)."""
    kind = 'corner'


class GetDist(Request):
    """Distancia: se escribe un número o se marcan puntos."""
    kind = 'dist'

    def __init__(self, prompt, base=None, options=None, default=None, allow_none=False, preview=None):
        super().__init__(prompt, options, default, allow_none)
        self.base = base
        self.preview = preview


class GetAngle(GetDist):
    kind = 'angle'


class GetNumber(Request):
    kind = 'number'

    def __init__(self, prompt, options=None, default=None, integer=False, allow_none=False, minimum=None):
        super().__init__(prompt, options, default, allow_none)
        self.integer = integer
        self.minimum = minimum


class GetString(Request):
    kind = 'string'

    def __init__(self, prompt, default=None, spaces=False, allow_none=True, options=None):
        super().__init__(prompt, options, default, allow_none)
        self.spaces = spaces


class GetKeyword(Request):
    kind = 'keyword'


class SelectRaw(Request):
    """Petición interna usada por ctx.select(): clic, ventana o texto."""
    kind = 'select'

    def __init__(self, prompt, options=None, single=False):
        super().__init__(prompt, options, None, True)
        self.single = single


class GetEntity(Request):
    """Designar un solo objeto con el cuadro de selección."""
    kind = 'entity'

    def __init__(self, prompt, options=None, filt=None, allow_none=False, keys=None):
        super().__init__(prompt, options, None, allow_none)
        self.filt = filt
        self.keys = keys


class Wait(Request):
    """Pausa (DELAY) en milisegundos."""
    kind = 'wait'

    def __init__(self, ms):
        super().__init__('Pausa de %d ms' % ms)
        self.ms = ms
