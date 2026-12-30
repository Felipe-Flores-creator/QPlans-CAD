"""Plantilla de capas: grosor de impresión y descripción de cada capa según lo que dibuja.

El criterio es el de un plano de arquitectura: lo cortado (muros, pilares) va grueso, lo que se ve en planta va fino
y lo auxiliar (cotas, ejes, achurados) muy fino. Las capas de los elementos nacen con estos valores; PLANTILLACAPAS
los aplica a las de un dibujo ya hecho. La descripción es el texto de la simbología de la lámina.
"""
from ..engine.requests import GetKeyword
from . import command
from . import urban as U

# capa -> (grosor en mm, descripción)
STANDARD = {
    'URB-MUROS': (0.50, 'Muros'), 'URB-EDIFICACION': (0.50, 'Edificación'), 'URB-CALZADA': (0.25, 'Calzada'),
    'URB-EJES': (0.13, 'Eje de calzada'), 'URB-SOLERAS': (0.30, 'Soleras'), 'URB-VEREDAS': (0.18, 'Veredas'),
    'URB-PUENTES': (0.35, 'Puentes'), 'URB-VEGETACION': (0.13, 'Vegetación'), 'URB-MOBILIARIO': (0.15, 'Mobiliario urbano'),
    'URB-PLATABANDA': (0.13, 'Platabandas'),
    'VIV-TABIQUES': (0.35, 'Tabiques'), 'VIV-PUERTAS': (0.20, 'Puertas'), 'VIV-VENTANAS': (0.20, 'Ventanas'),
    'VIV-VANOS': (0.13, 'Vanos y dinteles'), 'VIV-COCINA': (0.18, 'Muebles de cocina'), 'VIV-CLOSETS': (0.18, 'Clósets'),
    'VIV-BARANDAS': (0.20, 'Barandas'), 'VIV-ESCALERAS': (0.20, 'Escaleras'), 'VIV-ARTEFACTOS': (0.15, 'Artefactos sanitarios'),
    'VIV-MUEBLES': (0.13, 'Mobiliario'), 'VIV-RECINTOS': (0.18, 'Recintos'), 'VIV-NIVELES': (0.18, 'Niveles'),
    'VIV-ROTULOS': (0.18, 'Rótulos'), 'VIV-COTAS': (0.10, 'Cotas'),
    'VIV-AGUA-FRIA': (0.35, 'Agua fría'), 'VIV-AGUA-CALIENTE': (0.35, 'Agua caliente'), 'VIV-DESAGUE': (0.40, 'Desagüe'),
    'VIV-GAS': (0.35, 'Gas'), 'VIV-ELECTRICIDAD': (0.25, 'Electricidad'), 'VIV-ILUMINACION': (0.25, 'Iluminación'),
    'VIV-CORRIENTES-DEBILES': (0.25, 'Corrientes débiles'),
    'EST-MUROS-HA': (0.60, 'Muros de hormigón armado'), 'EST-PILARES': (0.60, 'Pilares'), 'EST-VIGAS': (0.35, 'Vigas'),
    'EST-LOSAS': (0.25, 'Losas'), 'EST-VACIOS': (0.18, 'Vacíos y pasadas'), 'EST-FUNDACIONES': (0.35, 'Fundaciones'),
    'EST-EJES': (0.10, 'Ejes'), 'EST-ENFIERRADURA': (0.40, 'Enfierradura'), 'EST-DETALLES': (0.25, 'Detalles'),
    'HID-AGUA-POTABLE': (0.40, 'Agua potable'), 'HID-ALCANTARILLADO': (0.40, 'Alcantarillado'),
    'HID-AGUAS-LLUVIA': (0.40, 'Aguas lluvia'), 'HID-DRENAJE': (0.35, 'Drenaje'), 'HID-CANALES': (0.35, 'Canales y cunetas'),
    'HID-ARTEFACTOS': (0.25, 'Cámaras y artefactos'),
    'ELE-BAJA-TENSION': (0.30, 'Baja tensión'), 'ELE-MEDIA-TENSION': (0.35, 'Media tensión'),
    'ELE-ALTA-TENSION': (0.40, 'Alta tensión'), 'ELE-SUBTERRANEA': (0.35, 'Red subterránea'),
    'ELE-ACOMETIDAS': (0.20, 'Acometidas'), 'ELE-POSTES': (0.25, 'Postes'), 'ELE-EQUIPOS': (0.25, 'Equipos eléctricos'),
}
# capas con nombre propio: se reconocen por una palabra del nombre; manda la primera que coincide
WORDS = [(('COTA', 'DIM', 'ACOTA'), 0.10), (('EJE', 'AXIS', 'GRID'), 0.10), (('ACHUR', 'HATCH', 'SOMBR', 'TRAMA'), 0.09),
         (('TEXT', 'ROTUL', 'NOTA', 'ANNO'), 0.18), (('TABIQ', 'PARTIT'), 0.35), (('MURO', 'WALL', 'PILAR', 'COLUM'), 0.50),
         (('VIGA', 'BEAM', 'LOSA', 'FUNDAC', 'CIMIENT'), 0.35), (('PUERT', 'VENTAN', 'DOOR', 'WINDOW', 'GLAZ', 'ESCAL'), 0.20),
         (('MUEBL', 'MOBIL', 'FURN', 'VEGET', 'ARBOL', 'ÁRBOL', 'JARDIN', 'ARTEF'), 0.13),
         (('PROYEC', 'AUXIL', 'OCULT', 'HIDDEN'), 0.13), (('AGUA', 'GAS', 'ALCANT', 'ELEC', 'RED'), 0.35)]
GROUPS = {'VIVIENDA': ('URB-MUROS', 'VIV-'), 'ESTRUCTURA': ('EST-',), 'URBANO': ('URB-',), 'REDES': ('HID-', 'ELE-')}


def standard_for(name):
    """(grosor, descripción) que corresponde a una capa, o None si no se reconoce."""
    up = name.upper()
    if up in STANDARD:
        return STANDARD[up]
    import re
    words = [w for w in re.split(r'[^A-ZÁÉÍÓÚÑ]+', up) if w]
    for keys, w in WORDS:
        if any(p.startswith(k) for p in words for k in keys):
            return w, ''
    return None


def describe(layer):
    """Texto de la capa para la simbología de la lámina."""
    std = STANDARD.get(layer['nombre'].upper())
    return (layer.get('descripcion') or '').strip() or (std[1] if std else layer['nombre'])


def apply_to(doc, layer):
    """Pone a la capa el grosor de la plantilla y, si no tiene, la descripción. None si no se reconoce; False si ya
    estaba igual; True si cambió."""
    std = standard_for(layer['nombre'])
    if std is None:
        return None
    ch = {}
    if abs(float(layer.get('grosor') or 0) - std[0]) > 1e-9:
        ch['grosor'] = std[0]
    if std[1] and not (layer.get('descripcion') or '').strip():
        ch['descripcion'] = std[1]
    if ch:
        doc.update_layer(layer['nombre'], **ch)
    return bool(ch)


@command('LAYERTEMPLATE', ['PLANTILLACAPAS', 'GROSORESCAPAS'], es='PLANTILLACAPAS',
         note='Pone a cada capa el grosor de impresión que le toca: muros cortados gruesos, muebles finos, cotas y ejes '
              'muy finos. «Dibujo» ajusta las capas que ya hay; Vivienda, Estructura, Urbano o Redes además crean las '
              'que falten. No cambia los colores.')
def LAYERTEMPLATE(ctx):
    k = yield GetKeyword('Plantilla de capas', options=['Dibujo', 'Vivienda', 'Estructura', 'Urbano', 'Redes', 'Todas'],
                         default='Dibujo')
    k = str(k).upper()
    if k != 'DIBUJO':
        prefixes = GROUPS.get(k)
        for name in STANDARD:
            if prefixes is None or name.startswith(prefixes):
                U._ensure_layer(ctx.doc, name)
    changed, unknown, rows = 0, [], []
    for layer in list(ctx.doc.cad_layers()):
        r = apply_to(ctx.doc, layer)
        if r is None:
            if layer['nombre'] not in ('0', 'Defpoints'):
                unknown.append(layer['nombre'])
            continue
        changed += r
        rows.append((standard_for(layer['nombre'])[0], layer['nombre']))
    for w, name in sorted(rows, reverse=True):
        ctx.msg('  %.2f mm  %s' % (w, name))
    ctx.msg('%d capa(s) ajustadas, %d ya estaban bien.' % (changed, len(rows) - changed))
    if unknown:
        ctx.msg('Sin cambios, porque su nombre no dice qué contienen: %s. Ajuste su grosor en CAPA.' % ', '.join(unknown))
