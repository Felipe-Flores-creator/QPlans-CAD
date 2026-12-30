"""Cinta de opciones de QPlans-CAD, organizada como la de AutoCAD.

- Pestañas y paneles curados como en AutoCAD; cada herramienta con su icono.
- Botones divididos (Círculo ▾, Cota ▾, Matriz ▾...) que recuerdan la última variante.
- El título de cada panel (▾) despliega el resto de herramientas de esa área de la guía.
- Se adapta al ancho de la ventana: de derecha a izquierda, los paneles pasan de
  grande -> mediano -> solo iconos -> un único botón desplegable. Nunca ensancha QGIS.
- Menú de aplicación (QP ▾) con archivo y el árbol completo de la guía, buscador
  de comandos y botón para minimizar la cinta.
"""
import re

from qgis.PyQt.QtCore import QSize, QStringListModel, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPixmap
from qgis.PyQt.QtWidgets import (QComboBox, QCompleter, QDockWidget, QFrame, QGridLayout, QHBoxLayout, QLineEdit,
                                 QMenu, QScrollArea, QSizePolicy, QStackedWidget, QTabBar, QToolButton, QVBoxLayout,
                                 QWidget)

from ..commands import FULL, PARTIAL, QGIS, INFO, STATUS_LABEL
from ..compat import QAction, QActionGroup
from ..core import catalog as CAT
from ..core import howto as HT
from . import icons as IC
from ..core.log import ignorado

LARGE, MEDIUM, SMALL, COLLAPSED = range(4)
ROW_H = 22
LARGE_H = 68
CONTENT_H = 3 * ROW_H + 4
HEAD_H = 26          # pestañas, búsqueda y botones
GRIP_H = 8           # tirador inferior: se arrastra para recoger o desplegar la cinta

LABELS = {
    'LINE': 'Línea', 'PTLINE': 'Línea por puntos', 'PLINE': 'Polilínea', 'CIRCLE': 'Círculo', 'ARC': 'Arco', 'RECTANG': 'Rectángulo',
    'POLYGON': 'Polígono', 'ELLIPSE': 'Elipse', 'HATCH': 'Sombreado', 'GRADIENT': 'Degradado', 'BOUNDARY': 'Contorno',
    'SPLINE': 'Spline', 'XLINE': 'Línea auxiliar', 'RAY': 'Rayo', 'POINT': 'Punto', 'DIVIDE': 'Dividir',
    'MEASURE': 'Graduar', 'MOVE': 'Desplazar', 'MOVETOOBJECT': 'Desplazar a objeto', 'COPY': 'Copiar', 'STRETCH': 'Estirar', 'ROTATE': 'Girar',
    'MIRROR': 'Simetría', 'SCALE': 'Escala', 'TRIM': 'Recortar', 'EXTEND': 'Alargar', 'FILLET': 'Empalme',
    'CHAMFER': 'Chaflán', 'BLEND': 'Fusionar curvas', 'ARRAYRECT': 'Matriz', 'ARRAYPATH': 'Matriz de trayectoria',
    'ARRAYPOLAR': 'Matriz polar', 'ERASE': 'Borrar', 'EXPLODE': 'Descomponer', 'OFFSET': 'Desfase', 'JUSTCUT': 'Recorte justo', 'SMOOTHVERTEX': 'Suavizar',
    'MTEXT': 'Texto', 'TEXT': 'Texto de una línea', 'DIM': 'Cota', 'DIMLINEAR': 'Lineal', 'DIMALIGNED': 'Alineada',
    'DIMANGULAR': 'Angular', 'DIMARC': 'Longitud de arco', 'DIMRADIUS': 'Radio', 'DIMDIAMETER': 'Diámetro',
    'DIMJOGGED': 'Con recodo', 'DIMORDINATE': 'Coordenada', 'DIMCONTINUE': 'Continua', 'DIMBASELINE': 'Línea base',
    'QDIM': 'Acotación rápida', 'DIMSPACE': 'Ajustar espacio', 'DIMBREAK': 'Partir cota', 'DIMTIDY': 'Ordenar cotas', 'AUTODIM': 'Acotar planta',
    'LAYERTEMPLATE': 'Plantilla de capas', 'CENTERMARK': 'Marca de centro',
    'CENTERLINE': 'Línea de centro', 'TOLERANCE': 'Tolerancia', 'DIMEDIT': 'Editar cota', 'DIMSTYLE': 'Estilo de cota',
    'MLEADER': 'Directriz', 'MLEADEREDIT': 'Añadir directriz', 'MLEADERALIGN': 'Alinear directrices',
    'MLEADERSTYLE': 'Estilo de directriz', 'TABLE': 'Tabla', 'TABLESTYLE': 'Estilo de tabla', 'TABLEEXPORT': 'Exportar tabla',
    'LAYER': 'Propiedades de capa', 'INSERT': 'Insertar', 'BLOCK': 'Crear', 'BEDIT': 'Editar', 'ATTDEF': 'Definir atributos',
    'EATTEDIT': 'Editar atributo', 'BATTMAN': 'Administrar atributos', 'ATTSYNC': 'Sincronizar', 'WBLOCK': 'Bloque a archivo',
    'MATCHPROP': 'Igualar propiedades', 'LIST': 'Lista', 'GROUP': 'Agrupar', 'UNGROUP': 'Desagrupar',
    'GROUPEDIT': 'Editar grupo', 'PICKSTYLE': 'Selección de grupo', 'MEASUREGEOM': 'Medir', 'DIST': 'Distancia',
    'AREA': 'Área', 'AREATABLE': 'Cuadro de superficies', 'ID': 'Coordenadas', 'MASSPROP': 'Propiedades físicas', 'QSELECT': 'Selección rápida',
    'SELECTALL': 'Seleccionar todo', 'SELECTSHAPE': 'Forma de selección', 'QUICKCALC': 'Calculadora', 'COUNT': 'Contar', 'PASTECLIP': 'Pegar',
    'PASTEBLOCK': 'Pegar como bloque', 'PASTEORIG': 'Pegar en coord. originales', 'CUTCLIP': 'Cortar',
    'COPYCLIP': 'Copiar', 'COPYBASE': 'Copiar con punto base', 'ZOOM': 'Zoom', 'PAN': 'Encuadre',
    'ISOLATEOBJECTS': 'Aislar', 'HIDEOBJECTS': 'Ocultar', 'UNISOLATEOBJECTS': 'Mostrar todo',
    'BLOCKSPALETTE': 'Paleta de bloques', 'BLOCKREPLACE': 'Reemplazar bloque', 'XATTACH': 'Enlazar',
    'ATTACH': 'Enlazar archivo', 'IMPORT': 'Importar', 'PDFIMPORT': 'Importar PDF', 'FIELD': 'Campo',
    'UPDATEFIELD': 'Actualizar campos', 'DATAEXTRACTION': 'Extraer datos', 'HYPERLINK': 'Hipervínculo',
    'GEOGRAPHICLOCATION': 'Ubicación geográfica', 'ADCENTER': 'DesignCenter', 'STYLE': 'Estilo de texto',
    'TEXTEDIT': 'Editar texto', 'FIND': 'Buscar', 'SPELL': 'Ortografía', 'SCALETEXT': 'Escalar texto', 'JUSTIFYTEXT': 'Justificar',
    'TXT2MTXT': 'Unir textos', 'REVCLOUD': 'Nube de revisión', 'CANNOSCALE': 'Escala de anotación', 'ANNOTATIVE': 'Anotativo', 'OBJECTSCALE': 'Escala de objeto', 'ANNORESET': 'Actualizar anotativos',
    'AUTOCONSTRAIN': 'Restricción automática', 'PARAMETERS': 'Parámetros', 'DELCONSTRAINT': 'Suprimir restricciones',
    '3DORBIT': 'Órbita', 'VIEW': 'Vistas', 'VSCURRENT': 'Estilo visual', 'VPORTS': 'Ventanas', 'UCS': 'SCP',
    'UCSMAN': 'SCP guardados', 'UCSICON': 'Icono SCP', 'PLAN': 'Planta', 'REGEN': 'Regenerar',
    'PROPERTIES': 'Propiedades', 'TOOLPALETTES': 'Paletas', 'ACTRECORD': 'Grabar', 'ACTSTOP': 'Detener',
    'CUI': 'Interfaz de usuario', 'ALIASEDIT': 'Editar alias', 'APPLOAD': 'Cargar aplicación', 'SCRIPT': 'Ejecutar guion',
    'PURGE': 'Limpiar', 'AUDIT': 'Revisar', 'RECOVER': 'Recuperar', 'OVERKILL': 'Suprimir duplicados',
    'OPTIONS': 'Opciones', 'DSETTINGS': 'Parámetros de dibujo', 'UNITS': 'Unidades', 'LIMITS': 'Límites',
    'PLOT': 'Trazar', 'PREVIEW': 'Vista preliminar', 'PAGESETUP': 'Configurar página', 'EXPORTPDF': 'Exportar PDF',
    'EXPORT': 'Exportar', 'PUBLISH': 'Publicar', 'LAYOUT': 'Presentación', 'MVIEW': 'Ventana gráfica',
    'BOX': 'Caja', 'CYLINDER': 'Cilindro', 'CONE': 'Cono', 'SPHERE': 'Esfera', 'PYRAMID': 'Pirámide', 'WEDGE': 'Cuña',
    'TORUS': 'Toroide', 'POLYSOLID': 'Polisólido', 'EXTRUDE': 'Extrusión', 'PRESSPULL': 'Pulsar tirar',
    'UNION': 'Unión', 'SUBTRACT': 'Diferencia', 'INTERSECT': 'Intersección', 'RENDER': 'Render',
    'LAYMCUR': 'Hacer actual', 'LAYMCH': 'Igualar capa', 'LAYISO': 'Aislar capa', 'LAYUNISO': 'Desaislar capa',
    'LAYOFF': 'Desactivar capa', 'LAYFRZ': 'Inutilizar capa', 'LAYLCK': 'Bloquear capa', 'LAYON': 'Activar todas',
    'LAYTHW': 'Reutilizar todas', 'LAYERP': 'Capa previa', 'NEW': 'Nuevo', 'OPEN': 'Abrir', 'QSAVE': 'Guardar',
    'SAVEAS': 'Guardar como', 'WALL': 'Muro', 'HOUSE': 'Casa', 'BUILDING': 'Edificio', 'ROAD': 'Calle',
    'SIDEWALK': 'Vereda', 'CURB': 'Solera', 'BRIDGE': 'Puente', 'TREE': 'Árbol', 'PALM': 'Palmera', 'SHRUB': 'Arbusto',
    'BENCH': 'Banca', 'URBEDIT': 'Editar elemento urbano', 'LENUNIT': 'Unidad de longitud', 'SNAPTOL': 'Tolerancia del snap', 'STREETLIGHT': 'Poste', 'TRAFFICLIGHT': 'Semáforo',
    'WATERPIPE': 'Agua potable', 'SEWER': 'Alcantarillado', 'STORMPIPE': 'Aguas lluvia', 'SUBDRAIN': 'Dren',
    'DITCH': 'Canal / cuneta', 'MANHOLE': 'Cámara', 'STORMINLET': 'Sumidero', 'HYDRANT': 'Grifo', 'VALVE': 'Válvula',
    'WATERMETER': 'Medidor de agua', 'WATERTANK': 'Estanque', 'PUMP': 'Bomba', 'WELL': 'Pozo', 'SEPTICTANK': 'Fosa séptica',
    'POWERLINE': 'Línea aérea', 'UGCABLE': 'Línea subterránea', 'SERVICEDROP': 'Acometida', 'EPOLE': 'Poste eléctrico',
    'TRANSFORMER': 'Transformador', 'GENERATOR': 'Generador', 'POWERSOURCE': 'Fuente', 'ELPANEL': 'Tablero',
    'ELMETER': 'Medidor eléctrico', 'SUBSTATION': 'Subestación', 'SOLARPANEL': 'Panel solar', 'GROUNDING': 'Puesta a tierra',
    'ELBOX': 'Cámara eléctrica', 'GUYWIRE': 'Tensor', 'TRASHBIN': 'Basurero', 'OBJPROFILE': 'Perfil del objeto', 'DRAWPROFILE': 'Dibujar perfil', 'MAINTREPORT': 'Lista de mantención', 'MAINTMARKS': 'Marcas de estado', 'CAR': 'Auto', 'MLINE': 'Línea múltiple', 'CLOSE': 'Cerrar', 'HELP': 'Ayuda', 'TUTORIAL': 'Tutorial',
    'WALLJOIN': 'Unir muros', 'DOOR': 'Puerta', 'WINDOW': 'Ventana', 'OPENING': 'Vano', 'OPENINGTABLE': 'Cuadro de vanos',
    'PARTITION': 'Tabique', 'ROOM': 'Recinto', 'ROOMTABLE': 'Cuadro de recintos', 'STAIR': 'Escalera',
    'ELEVATOR': 'Ascensor', 'RAILING': 'Baranda', 'LEVELMARK': 'Cota de nivel', 'SECTIONMARK': 'Marca de corte',
    'COUNTER': 'Mesón', 'CLOSET': 'Clóset', 'COLDWATER': 'Agua fría', 'HOTWATER': 'Agua caliente',
    'WASTEPIPE': 'Desagüe', 'GASPIPE': 'Gas', 'CONDUIT': 'Canalización',
    'TOILET': 'Inodoro', 'BIDET': 'Bidé', 'BASIN': 'Lavamanos', 'VANITY': 'Vanitorio', 'BATHTUB': 'Tina', 'SHOWER': 'Ducha',
    'RADIATOR': 'Radiador', 'KITCHENSINK': 'Lavaplatos', 'COOKTOP': 'Cocina', 'FRIDGE': 'Refrigerador',
    'DISHWASHER': 'Lavavajillas', 'WASHER': 'Lavadora', 'LAUNDRYTUB': 'Lavadero', 'WATERHEATER': 'Calefont',
    'DOUBLEBED': 'Cama doble', 'SINGLEBED': 'Cama simple', 'NIGHTSTAND': 'Velador', 'SOFA': 'Sofá', 'ARMCHAIR': 'Sillón',
    'COFFEETABLE': 'Mesa de centro', 'DININGTABLE': 'Comedor 6', 'DININGTABLE4': 'Comedor 4', 'CHAIR': 'Silla',
    'DESK': 'Escritorio', 'TVUNIT': 'Rack de TV', 'BOOKCASE': 'Estante', 'OUTLET': 'Enchufe', 'OUTLET2': 'Enchufe doble',
    'LIGHTSWITCH': 'Interruptor', 'LIGHTSWITCH2': 'Interruptor doble', 'TWOWAYSWITCH': 'Conmutador',
    'CEILINGLIGHT': 'Centro de luz', 'WALLLIGHT': 'Aplique', 'FLUORESCENT': 'Tubo LED', 'DATAOUTLET': 'TV / datos',
    'INTERCOM': 'Citófono', 'SMOKEDETECTOR': 'Detector de humo', 'FLOORDRAIN': 'Pileta', 'WATERTAP': 'Punto de agua',
    'GASTAP': 'Punto de gas', 'RCWALL': 'Muro de hormigón', 'COLUMN': 'Pilar', 'BEAM': 'Viga', 'SLAB': 'Losa',
    'SHAFT': 'Vacío / shaft', 'STRIPFOOTING': 'Cimiento corrido', 'FOOTING': 'Zapata', 'GRIDLINE': 'Eje',
    'REBAR': 'Enfierradura', 'RCSECTION': 'Sección de hormigón', 'AXISGRID': 'Malla de ejes',
}
VARIANT_LABELS = {
    'CIRCLE': 'Centro, radio', 'CIRCLE>2P': '2 puntos', 'CIRCLE>3P': '3 puntos', 'CIRCLE>T': 'Tan, tan, radio',
    'CIRCLE>TTT': 'Tan, tan, tan', 'ARC': '3 puntos', 'ARC>CE': 'Centro, inicio, fin', 'ELLIPSE': 'Ejes, fin',
    'ELLIPSE>C': 'Centro', 'ELLIPSE>A': 'Arco elíptico', 'ZOOM>E': 'Extensión', 'ZOOM>V': 'Ventana', 'ZOOM>P': 'Previo',
    'ZOOM>T': 'Todo', 'ZOOM>O': 'Objeto', 'ZOOM>C': 'Centro', 'ZOOM>D': 'Dinámico',
}
FAMILY_LABELS = {'ZOOM>E': 'Zoom', 'DIMLINEAR': 'Lineal', 'ARRAYRECT': 'Matriz', 'TRIM': 'Recortar',
                 'FILLET': 'Empalme', 'MEASUREGEOM': 'Medir', 'MTEXT': 'Texto', 'UNION': 'Unión', 'BOX': 'Caja'}

DIM_FAMILY = ['DIMLINEAR', 'DIMALIGNED', 'DIMANGULAR', 'DIMARC', 'DIMRADIUS', 'DIMDIAMETER', 'DIMJOGGED', 'DIMORDINATE']
ZOOM_FAMILY = ['ZOOM>E', 'ZOOM>V', 'ZOOM>P', 'ZOOM>T', 'ZOOM>O', 'ZOOM>C', 'ZOOM>D']
ISO_FAMILY = ['ISOLATEOBJECTS', 'HIDEOBJECTS', 'UNISOLATEOBJECTS']


def P(title, glyph, large=(), small=(), guide=(), kind=None, icons_only=False):
    return {'title': title, 'glyph': glyph, 'large': list(large), 'small': list(small), 'guide': list(guide),
            'kind': kind, 'icons_only': icons_only}


# guide: (número de sección de la guía, prefijo de subsección) -> alimenta el desplegable ▾ del panel
RIBBON = [
    ('Inicio', [
        P('Dibujo', 'LINE', ['LINE', 'PTLINE', 'PLINE', ['CIRCLE', 'CIRCLE>2P', 'CIRCLE>3P', 'CIRCLE>T', 'CIRCLE>TTT'], ['ARC', 'ARC>CE']],
          [['RECTANG', 'POLYGON'], ['ELLIPSE', 'ELLIPSE>C', 'ELLIPSE>A'], ['HATCH', 'GRADIENT', 'BOUNDARY'], 'SPLINE',
           ['XLINE', 'RAY'], ['POINT', 'DIVIDE', 'MEASURE']], [(3, 'Panel Dibujo')]),
        P('Modificar', 'MOVE', [], ['MOVE', 'COPY', 'STRETCH', 'ROTATE', 'MIRROR', 'SCALE', ['TRIM', 'EXTEND'],
                                    ['FILLET', 'CHAMFER', 'BLEND'], ['ARRAYRECT', 'ARRAYPATH', 'ARRAYPOLAR'], 'ERASE', 'EXPLODE',
                                    'OFFSET', 'JUSTCUT', 'SMOOTHVERTEX'], [(3, 'Panel Modificar')]),
        P('Anotación', 'MTEXT', [['MTEXT', 'TEXT', 'TEXTEDIT'], 'DIM'], [DIM_FAMILY, ['MLEADER', 'MLEADEREDIT', 'MLEADERALIGN'], 'TABLE'],
          [(3, 'Panel Anotación')]),
        P('Capas', 'LAYER', ['LAYER'], ['LAYERTEMPLATE', 'LAYMCUR', 'LAYMCH', 'LAYISO', 'LAYUNISO', 'LAYOFF', 'LAYFRZ', 'LAYLCK', 'LAYON',
                                        'LAYTHW', 'LAYERP'], [(3, 'Panel Capas')], kind='layers'),
        P('Bloque', 'INSERT', ['INSERT'], ['BLOCK', 'BEDIT', ['ATTDEF', 'EATTEDIT', 'BATTMAN', 'ATTSYNC']], [(3, 'Panel Bloque')]),
        P('Propiedades', 'MATCHPROP', ['MATCHPROP'], ['LIST'], [(3, 'Panel Propiedades'), (14, '')], kind='props'),
        P('Grupos', 'GROUP', ['GROUP'], ['UNGROUP', 'GROUPEDIT', 'PICKSTYLE'], [(3, 'Panel Grupos')]),
        P('Utilidades', 'MEASUREGEOM', [['MEASUREGEOM', 'DIST', 'AREA', 'AREATABLE', 'ID', 'MASSPROP']], ['SELECTSHAPE', 'QSELECT', 'SELECTALL', 'QUICKCALC'],
          [(3, 'Panel Utilidades'), (18, ''), (13, '')]),
        P('Portapapeles', 'PASTECLIP', [['PASTECLIP', 'PASTEBLOCK', 'PASTEORIG']], ['CUTCLIP', ['COPYCLIP', 'COPYBASE']],
          [(3, 'Panel Portapapeles')]),
        P('Vista', 'ZOOM', [], [ZOOM_FAMILY, 'PAN', ISO_FAMILY], [(3, 'Panel Vista'), (12, '')]),
    ]),
    ('Insertar', [
        P('Bloque', 'INSERT', ['INSERT'], ['BLOCKSPALETTE', 'BLOCKREPLACE', 'BCONVERT'], [(4, 'Bloques')]),
        P('Definición de bloque', 'BLOCK', ['BLOCK'], ['ATTDEF', 'BEDIT', ['EATTEDIT', 'BATTMAN', 'ATTSYNC'], 'WBLOCK'], [(17, '')]),
        P('Referencia', 'XATTACH', ['XATTACH'], ['ATTACH'], [(4, 'Referencias'), (4, 'Nubes')]),
        P('Importar', 'IMPORT', ['IMPORT'], ['PDFIMPORT', 'MARKUPIMPORT'], [(4, 'Importar')]),
        P('Datos', 'FIELD', [], ['FIELD', 'UPDATEFIELD', 'DATAEXTRACTION', 'HYPERLINK'], [(4, 'Datos')]),
        P('Ubicación', 'GEOGRAPHICLOCATION', ['GEOGRAPHICLOCATION'], [], [(4, 'Ubicación'), (4, 'Geo')]),
        P('Contenido', 'ADCENTER', ['ADCENTER'], [], [(4, 'Contenido')]),
    ]),
    ('Urbano', [
        P('Construcción', 'WALL', ['WALL', 'HOUSE', 'BUILDING'], ['URBEDIT', 'MLINE', 'OFFSET'], []),
        P('Vialidad', 'ROAD', ['ROAD'], ['SIDEWALK', 'CURB', 'BRIDGE'], []),
        P('Vegetación', 'TREE', ['TREE'], ['PALM', 'SHRUB'], []),
        P('Mobiliario', 'BENCH', ['BENCH'], ['STREETLIGHT', 'TRAFFICLIGHT', 'TRASHBIN', 'CAR', 'COUNT'], []),
        P('Perfil', 'OBJPROFILE', ['OBJPROFILE'], ['DRAWPROFILE', 'MAINTREPORT', 'MAINTMARKS'], []),
        P('Medidas', 'LENUNIT', ['LENUNIT'], ['SNAPTOL', 'DIST', 'AREA'], []),
    ]),
    ('Hidráulica', [
        P('Agua potable', 'WATERPIPE', ['WATERPIPE'], ['VALVE', 'HYDRANT', 'WATERMETER', 'PUMP', 'WATERTANK', 'WELL'], []),
        P('Alcantarillado', 'SEWER', ['SEWER'], ['MANHOLE', 'SEPTICTANK'], []),
        P('Aguas lluvia y drenaje', 'STORMPIPE', ['STORMPIPE'], ['SUBDRAIN', 'DITCH', 'STORMINLET'], []),
        P('Editar', 'URBEDIT', ['URBEDIT'], ['COUNT', 'DIST'], []),
    ]),
    ('Eléctrica', [
        P('Líneas', 'POWERLINE', ['POWERLINE', 'UGCABLE'], ['SERVICEDROP', 'GUYWIRE'], []),
        P('Postes y cámaras', 'EPOLE', ['EPOLE', 'OBJPROFILE'], ['ELBOX', 'STREETLIGHT', 'GROUNDING', 'DRAWPROFILE', 'MAINTREPORT'], []),
        P('Equipos', 'TRANSFORMER', ['TRANSFORMER', 'GENERATOR'],
          ['POWERSOURCE', 'SOLARPANEL', 'SUBSTATION', 'ELPANEL', 'ELMETER'], []),
        P('Editar', 'URBEDIT', ['URBEDIT'], ['COUNT'], []),
    ]),
    ('Vivienda', [
        P('Muros', 'PARTITION', ['WALL', 'PARTITION'], ['WALLJOIN', 'RAILING', 'URBEDIT'], []),
        P('Puertas y ventanas', 'DOOR', ['DOOR', 'WINDOW'], ['OPENING', 'OPENINGTABLE'], []),
        P('Cotas', 'AUTODIM', ['AUTODIM'], ['DIMTIDY', 'LAYERTEMPLATE'], []),
        P('Recintos', 'ROOM', ['ROOM'], ['ROOMTABLE', 'LEVELMARK', 'SECTIONMARK'], []),
        P('Circulación', 'STAIR', ['STAIR'], ['ELEVATOR'], []),
        P('Baño', 'TOILET', ['TOILET'], ['BASIN', 'VANITY', 'SHOWER', 'BATHTUB', 'BIDET', 'RADIATOR'], []),
        P('Cocina y lavadero', 'COUNTER', ['COUNTER'],
          ['KITCHENSINK', 'COOKTOP', 'FRIDGE', 'DISHWASHER', 'WASHER', 'LAUNDRYTUB'], []),
        P('Muebles', 'DOUBLEBED', [['DOUBLEBED', 'SINGLEBED', 'NIGHTSTAND']],
          ['CLOSET', ['SOFA', 'ARMCHAIR', 'COFFEETABLE'], ['DININGTABLE', 'DININGTABLE4', 'CHAIR'], 'DESK', 'TVUNIT',
           'BOOKCASE'], []),
        P('Agua, desagüe y gas', 'COLDWATER', ['COLDWATER'],
          ['HOTWATER', 'WASTEPIPE', 'GASPIPE', ['WATERTAP', 'GASTAP'], 'FLOORDRAIN', 'WATERHEATER'], []),
        P('Electricidad', 'OUTLET', ['CONDUIT'],
          [['OUTLET', 'OUTLET2'], ['LIGHTSWITCH', 'LIGHTSWITCH2', 'TWOWAYSWITCH'],
           ['CEILINGLIGHT', 'WALLLIGHT', 'FLUORESCENT'], ['DATAOUTLET', 'INTERCOM'], 'SMOKEDETECTOR', 'ELPANEL'], []),
    ]),
    ('Estructura', [
        P('Ejes', 'AXISGRID', ['AXISGRID'], ['GRIDLINE', 'SECTIONMARK', 'LEVELMARK'], []),
        P('Muros y pilares', 'RCWALL', ['RCWALL', 'COLUMN'], ['WALL', 'WALLJOIN', 'OPENING'], []),
        P('Vigas y losas', 'BEAM', ['BEAM', 'SLAB'], ['SHAFT', 'STAIR'], []),
        P('Fundaciones', 'FOOTING', ['STRIPFOOTING', 'FOOTING'], [], []),
        P('Enfierradura', 'REBAR', ['REBAR', 'RCSECTION'], [], []),
        P('Editar', 'URBEDIT', ['URBEDIT'], ['COUNT', 'DIST', 'AREA'], []),
    ]),
    ('Anotar', [
        P('Texto', 'MTEXT', [['MTEXT', 'TEXT']], ['TEXTEDIT', 'STYLE', 'FIND', 'SPELL', 'SCALETEXT', 'JUSTIFYTEXT', 'TXT2MTXT'], [(5, 'Texto')]),
        P('Cotas', 'DIM', ['DIM'], [DIM_FAMILY, ['DIMCONTINUE', 'DIMBASELINE'], 'QDIM', 'AUTODIM', 'DIMTIDY', 'DIMSPACE', 'DIMBREAK',
                                    ['CENTERMARK', 'CENTERLINE'], 'TOLERANCE', 'DIMEDIT', 'DIMSTYLE'], [(5, 'Cotas')]),
        P('Directrices', 'MLEADER', ['MLEADER'], ['MLEADEREDIT', 'MLEADERALIGN', 'MLEADERSTYLE'], [(5, 'Directrices')]),
        P('Tablas', 'TABLE', ['TABLE'], ['TABLESTYLE', 'TABLEEXPORT'], [(5, 'Tablas')]),
        P('Marcas', 'REVCLOUD', ['REVCLOUD'], [], [(5, 'Marcas')]),
        P('Escala de anotación', 'CANNOSCALE', [], ['CANNOSCALE', 'ANNOTATIVE', 'OBJECTSCALE', 'ANNORESET', 'SCALELISTEDIT'], [(5, 'Escala'), (5, 'Sombreados')]),
    ]),
    ('Paramétrico', [
        P('Geométricas', 'AUTOCONSTRAIN', ['AUTOCONSTRAIN'],
          ['GCCOINCIDENT', 'GCCOLLINEAR', 'GCCONCENTRIC', 'GCFIX', 'GCPARALLEL', 'GCPERPENDICULAR', 'GCHORIZONTAL',
           'GCVERTICAL', 'GCTANGENT', 'GCSMOOTH', 'GCSYMMETRIC', 'GCEQUAL'], [(6, '')], icons_only=True),
        P('Dimensionales', 'DCLINEAR', [['DCLINEAR', 'DCHORIZONTAL', 'DCVERTICAL']],
          ['DCALIGNED', 'DCANGULAR', ['DCRADIUS', 'DCDIAMETER'], 'DIMCONSTRAINT'], []),
        P('Administrar', 'PARAMETERS', ['PARAMETERS'], ['DELCONSTRAINT', 'CONSTRAINTBAR'], []),
    ]),
    ('Vista', [
        P('Navegar', 'ZOOM', [ZOOM_FAMILY], ['PAN', '3DORBIT', 'NAVBAR'], [(7, 'Naveg')]),
        P('Vistas', 'VIEW', ['VIEW'], ['VSCURRENT', 'VPORTS'], [(7, 'Ventanas'), (7, 'Vistas')]),
        P('Coordenadas', 'UCS', ['UCS'], ['UCSMAN', 'UCSICON', 'PLAN'], [(7, 'Coord'), (7, 'Sistema')]),
        P('Visibilidad', 'ISOLATEOBJECTS', [], ISO_FAMILY + ['REGEN'], []),
        P('Paletas', 'PROPERTIES', [], ['PROPERTIES', 'LAYER', 'TOOLPALETTES', 'BLOCKSPALETTE', 'QUICKCALC', 'ACTIVITYINSIGHTS'],
          [(7, 'Paletas'), (7, 'Interfaz')]),
        P('Interfaz', 'RIBBON', [], ['RIBBON', 'COMMANDLINE', 'CLEANSCREENON', 'DRAWINGS', 'COMPARE', 'TEXTSCR'],
          [(7, 'Comparar'), (1, '')]),
    ]),
    ('Administrar', [
        P('Grabadora de acciones', 'ACTRECORD', ['ACTRECORD'], ['ACTSTOP', 'ACTPLAY', 'ACTUSERMESSAGE'], [(8, 'Grabadora')]),
        P('Personalización', 'CUI', ['CUI'], ['ALIASEDIT', 'TOOLPALETTES'], [(8, 'Personal'), (20, '')]),
        P('Aplicaciones', 'APPLOAD', ['APPLOAD'], ['SCRIPT', 'VLISP'], [(8, 'Aplicaciones')]),
        P('Normas CAD', 'STANDARDS', [], ['STANDARDS', 'CHECKSTANDARDS', 'LAYTRANS'], [(8, 'Normas')]),
        P('Mantenimiento', 'PURGE', [], ['PURGE', 'AUDIT', 'RECOVER', 'OVERKILL'], [(8, 'Limpieza'), (19, '')]),
        P('Ajustes', 'OPTIONS', ['OPTIONS'], ['DSETTINGS', 'UNITS', 'LENUNIT', 'SNAPTOL', 'LIMITS', 'SYSVDLG'], [(14, ''), (12, '')]),
    ]),
    ('Salida', [
        P('Trazar', 'PLOT', ['PLOT'], ['PREVIEW', 'PAGESETUP', 'PLOTSTAMP', 'PLOTMONO'], [(9, '')]),
        P('Exportar', 'EXPORTPDF', ['EXPORTPDF'], ['EXPORT', 'PUBLISH', 'ETRANSMIT'], [(10, '')]),
        P('Presentación', 'LAYOUT', ['LAYOUT'], ['MVIEW', 'VPSCALE', 'SHEETSET', 'MODEL'], [(11, '')]),
    ]),
    ('3D', [
        P('Primitivas', 'BOX', [['BOX', 'CYLINDER', 'CONE', 'SPHERE', 'PYRAMID', 'WEDGE', 'TORUS']], ['POLYSOLID'],
          [(16, 'Primitiv'), (16, 'Sólidos primitivos')]),
        P('Sólidos desde 2D', 'EXTRUDE', ['EXTRUDE'], ['PRESSPULL'], [(16, 'Desde'), (16, 'Sólidos a partir')]),
        P('Edición de sólidos', 'UNION', [['UNION', 'SUBTRACT', 'INTERSECT']],
          ['INTERFERE', 'SLICE', 'SOLIDEDIT', 'XEDGES', 'FLATSHOT'], [(16, 'Edición')]),
        P('Superficies y mallas', 'SPHERE', [], [], [(16, 'Superficies'), (16, 'Mallas'), (16, 'Modificación')]),
        P('Visualización', 'RENDER', ['RENDER'], ['VSCURRENT', 'MATERIALS', '3DORBIT'], [(16, 'Render'), (16, 'Visual')]),
    ]),
    ('Express Tools', [
        P('Bloques', 'BURST', [], ['XLIST', 'NCOPY', 'BURST', 'ATTOUT', 'ATTIN'], [(21, 'Bloques')]),
        P('Texto', 'ARCTEXT', [], ['ARCTEXT', 'TEXTFIT', 'TEXTMASK', 'TEXTUNMASK', 'TCASE', 'TCOUNT', 'TORIENT', 'TCIRCLE'],
          [(21, 'Texto')]),
        P('Modificar', 'MPEDIT', [], ['MPEDIT', 'FLATTEN', 'MOCORO', 'BREAKLINE'], [(21, 'Modificar')]),
        P('Utilidades', 'SYSVDLG', [], ['SYSVDLG', 'DIMEX', 'DIMIM', 'SHOWURLS', 'EXPLAN'], [(21, 'Util')]),
    ]),
]

APP_MENU = [('NEW', None), ('OPEN', None), ('QSAVE', None), ('SAVEAS', None), None,
            ('Exportar', ['EXPORTPDF', 'EXPORT', 'PUBLISH', 'ETRANSMIT', 'WBLOCK']),
            ('Imprimir', ['PLOT', 'PREVIEW', 'PAGESETUP', 'PLOTSTAMP']),
            ('Utilidades de dibujo', ['DWGPROPS', 'UNITS', 'STATUS', 'AUDIT', 'RECOVER', 'PURGE']),
            ('CLOSE', None), None]

QSS = """
QWidget#ribbonRoot { background: #2b3138; }
QWidget#ribbonHead { background: #22272d; }
QWidget#ribbonGrip { background: #22272d; }
QTabBar::tab { background: transparent; color: #b9c1ca; padding: 4px 11px; border: none; }
QTabBar::tab:selected { color: #ffffff; border-bottom: 2px solid #4aa3ff; }
QTabBar::tab:hover:!selected { color: #ffffff; background: #2f363e; }
QFrame#panel { background: transparent; border-right: 1px solid #3a424b; }
QToolButton { color: #e4e8ec; background: transparent; border: 1px solid transparent; border-radius: 3px; padding: 1px 2px; }
QToolButton:hover { background: #3a434d; border-color: #4a545f; }
QToolButton:pressed, QToolButton:checked { background: #2f6fb5; border-color: #3d82cc; }
QToolButton#panelTitle { color: #95a1ad; font-size: 8pt; padding: 0 3px; }
QToolButton#panelTitle:hover { color: #ffffff; }
QToolButton::menu-indicator { image: none; width: 0; }
QToolButton::menu-button { border: none; width: 11px; }
QToolButton#appButton { background: #2f6fb5; color: white; font-weight: bold; border-radius: 3px; padding: 2px 7px; }
QToolButton#appButton:hover { background: #3d82cc; }
QToolButton#ribbonFull { font-size: 11pt; padding: 0 5px; }
QToolButton#ribbonClose { font-size: 11pt; padding: 0 6px; }
QToolButton#ribbonClose:hover { background: #c42b1c; border-color: #c42b1c; color: white; }
QLineEdit#ribbonSearch { background: #1e2329; color: #e8e8e8; border: 1px solid #3d4550; border-radius: 9px; padding: 1px 8px; }
QComboBox { background: #1e2329; color: #e8e8e8; border: 1px solid #3d4550; border-radius: 2px; padding: 1px 4px; }
QComboBox QAbstractItemView { background: #1e2329; color: #e8e8e8; selection-background-color: #2f6fb5; }
QMenu { background: #2b3138; color: #e4e8ec; border: 1px solid #454e58; }
QMenu::item { padding: 4px 22px 4px 8px; }
QMenu::item:selected { background: #2f6fb5; }
QMenu::separator { height: 1px; background: #454e58; margin: 3px 6px; }
"""


def section_number(sec):
    m = re.match(r'\s*(\d+)\.', sec or '')
    return int(m.group(1)) if m else None


def _flat(items):
    out = []
    for it in items:
        out.extend(it) if isinstance(it, list) else out.append(it)
    return out


def _swatch(color):
    pm = QPixmap(12, 12)
    pm.fill(QColor(color))
    qp = QPainter(pm)
    qp.setPen(QColor('#111111'))
    qp.drawRect(0, 0, 11, 11)
    qp.end()
    return QIcon(pm)


class Commands:
    """Nombres, iconos, etiquetas, tooltips y ejecución de comandos para la cinta."""

    def __init__(self, ribbon):
        self.r = ribbon
        self.engine = ribbon.engine
        self.entry_of = {}
        for e in CAT.catalog()[0]:
            for c in e.commands:
                n = self.engine.resolve(c)
                if n and n not in self.entry_of:
                    self.entry_of[n] = e
        self.aliases_of = {}
        for a, c in self.engine.aliases.items():
            if a != c:
                self.aliases_of.setdefault(c, []).append(a)

    def exists(self, key):
        return key.split('>')[0] in self.engine.commands

    def cdef(self, key):
        return self.engine.commands[key.split('>')[0]]

    def label(self, key, variant=False):
        if variant and key in VARIANT_LABELS:
            return VARIANT_LABELS[key]
        base = key.split('>')[0]
        if base in LABELS:
            return LABELS[base]
        e = self.entry_of.get(base)
        if e:
            name = e.name.split('(')[0].strip()
            if name:
                return name[:1].upper() + name[1:]
        return (self.cdef(key).spanish or base).capitalize()

    def icon(self, key):
        base = key.split('>')[0]
        return IC.icon_for(key, self.cdef(key).status, IC.short_code(base, self.aliases_of.get(base, [])))

    def tooltip(self, key):
        """Información al pasar el ratón: para qué sirve, cómo se usa paso a paso y cómo escribirlo."""
        base = key.split('>')[0]
        c = self.cdef(key)
        e = self.entry_of.get(base)
        al = sorted(self.aliases_of.get(base, []), key=len)[:5]
        title = self.label(key)
        if key in VARIANT_LABELS:
            title = '%s: %s' % (self.label(key), VARIANT_LABELS[key].lower())
        short = min([base] + al, key=len)
        h = '<b style="font-size:10pt">%s</b>' % title
        h += HT.howto_html(key, c, e, short)
        h += '<hr><span style="color:#9aa7b8">Escriba</span> <b>%s</b>' % short
        others = [x for x in [base, c.spanish] + al[1:] if x and x != short]
        if others:
            h += '<span style="color:#9aa7b8"> o %s</span>' % ', '.join(dict.fromkeys(others))
        col = {FULL: '#5fd38d', PARTIAL: '#e0a030', QGIS: '#4a8fd9', INFO: '#9aa7b8'}.get(c.status, '#9aa7b8')
        h += '<br><span style="color:%s">● %s</span>' % (col, STATUS_LABEL.get(c.status, c.status))
        if c.note and c.status != FULL:
            h += ' <span style="color:#9aa7b8">— %s</span>' % c.note
        h += '<br><span style="color:#7d8894">F1 durante el comando: ayuda completa.</span>'
        return '<table width="360"><tr><td>%s</td></tr></table>' % h

    def run(self, key):
        eng = self.engine
        if eng.gen is not None:
            eng.cancel()
        base, _, opt = key.partition('>')
        eng.run_command(base)
        if opt and eng.gen is not None and eng.cmd_name == base:
            eng.input_text(opt)
        self.r.plugin.canvas.setFocus()

    def action(self, key, parent, variant=False):
        a = QAction(self.icon(key), self.label(key, variant), parent)
        a.setToolTip(self.tooltip(key))
        a.setData(key)
        a.triggered.connect(lambda _=False, k=key: self.run(k))
        return a

    def menu_for(self, keys, parent, variant=True):
        m = QMenu(parent)
        m.setToolTipsVisible(True)
        for k in keys:
            if self.exists(k):
                m.addAction(self.action(k, m, variant))
        return m


class RibbonPanel(QFrame):
    def __init__(self, ribbon, spec):
        super().__init__()
        self.setObjectName('panel')
        self.r = ribbon
        self.C = ribbon.cmds
        self.spec = spec
        self.large = [it for it in spec['large'] if self._ok(it)]
        self.small = [it for it in spec['small'] if self._ok(it)]
        self.slide = self._slideout_keys()
        self.mode = None
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(3, 2, 3, 1)
        self.root.setSpacing(0)
        self.modes = {}
        self.widths = {}
        for m in (LARGE, MEDIUM, SMALL, COLLAPSED):
            w = self._build(m)
            w.hide()
            self.root.addWidget(w)
            self.modes[m] = w
        self.title = QToolButton()
        self.title.setObjectName('panelTitle')
        self.title.setAutoRaise(True)
        self.title.setText(spec['title'] + ('  ▾' if self.slide else ''))
        self.title.setToolTip(('Más herramientas de %s' if self.slide else '%s') % spec['title'])
        if self.slide:
            self.title.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            self.title.setMenu(self._slide_menu())
        self.root.addWidget(self.title, 0, Qt.AlignmentFlag.AlignHCenter)
        self.set_mode(LARGE)

    def measure(self):
        """Anchos de cada modo, medidos con el estilo ya aplicado (se hace al primer ajuste)."""
        self.ensurePolished()
        tw = self.title.sizeHint().width()
        for m, w in self.modes.items():
            w.ensurePolished()
            w.layout().activate()
            self.widths[m] = max(w.sizeHint().width(), tw if m != COLLAPSED else 0) + 7

    def _ok(self, it):
        return any(self.C.exists(k) for k in it) if isinstance(it, list) else self.C.exists(it)

    def is_empty(self):
        return not (self.large or self.small or self.spec['kind'])

    # -- desplegable del título: lo que la guía tiene en esta área y no está a la vista
    def _slideout_keys(self):
        shown = set(k.split('>')[0] for k in _flat(self.large + self.small))
        groups, seen = [], set()
        for num, sub in self.spec['guide']:
            for e in CAT.catalog()[0]:
                if e.kind != 'command' or section_number(e.section) != num:
                    continue
                if sub and not (e.subsection or '').lower().startswith(sub.lower()):
                    continue
                n = next((self.r.engine.resolve(c) for c in e.commands if self.r.engine.resolve(c)), None)
                if n and n not in shown and n not in seen:
                    seen.add(n)
                    title = e.subsection or e.section.split('.', 1)[-1].strip()
                    if not groups or groups[-1][0] != title:
                        groups.append((title, []))
                    groups[-1][1].append(n)
        return groups

    def _slide_menu(self):
        m = QMenu(self)
        m.setToolTipsVisible(True)
        for title, keys in self.slide:
            if len(self.slide) > 1:
                m.addSection(title)
            for k in keys:
                m.addAction(self.C.action(k, m))
        return m

    def _fill_all(self, m):
        # clear() borra las acciones pero no los submenús hijos: se acumulaban cada vez que se abría el menú
        for sub in m.findChildren(QMenu):
            sub.deleteLater()
        m.clear()
        if self.spec['kind']:
            self.r.fill_kind_menu(self.spec['kind'], m)
            m.addSeparator()
        for it in self.large + self.small:
            if isinstance(it, list):
                sub = self.C.menu_for(it, m)
                sub.setTitle(FAMILY_LABELS.get(it[0], self.C.label(it[0])))
                sub.setIcon(self.C.icon(it[0]))
                m.addMenu(sub)
            else:
                m.addAction(self.C.action(it, m))
        for title, keys in self.slide:
            m.addSection(title)
            for k in keys:
                m.addAction(self.C.action(k, m))

    # -- botones
    def _button(self, it, size, text, under=False):
        b = QToolButton()
        b.setAutoRaise(True)
        split = isinstance(it, list)
        keys = [k for k in it if self.C.exists(k)] if split else [it]
        key = keys[0]
        b.setIcon(self.C.icon(key))
        b.setIconSize(QSize(size, size))
        label = FAMILY_LABELS.get(key, self.C.label(key)) if split else self.C.label(key)
        if text:
            if under and len(label) > 9 and ' ' in label:
                w = label.split()
                cut = max(1, len(w) // 2)
                label = ' '.join(w[:cut]) + '\n' + ' '.join(w[cut:])
            b.setText(label)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon if under
                                 else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        else:
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        b.setToolTip(self.C.tooltip(key))
        b.setProperty('qp_key', key)
        if split and len(keys) > 1:
            menu = self.C.menu_for(keys, b)
            b.setMenu(menu)
            b.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
            menu.triggered.connect(lambda a, b=b: self._remember(b, a))   # recuerda la última variante
        b.clicked.connect(lambda _=False, b=b: self.C.run(b.property('qp_key')))
        if under:
            b.setFixedHeight(LARGE_H)
            b.setMinimumWidth(46)
        else:
            b.setFixedHeight(ROW_H)
            if not text:
                b.setFixedWidth(ROW_H + (12 if split and len(keys) > 1 else 0))
        return b

    def _remember(self, b, a):
        b.setProperty('qp_key', a.data())
        b.setIcon(a.icon())
        b.setToolTip(a.toolTip())

    def _columns(self, items, text):
        g = QGridLayout()
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(1)
        g.setVerticalSpacing(1)
        for i, it in enumerate(items):
            g.addWidget(self._button(it, 16, text), i % 3, i // 3, Qt.AlignmentFlag.AlignLeft)
        return g

    def _build(self, mode):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(2)
        kind = self.spec['kind']
        if mode == COLLAPSED:
            b = QToolButton()
            b.setAutoRaise(True)
            b.setIcon(IC.icon_for(self.spec['glyph']))
            b.setIconSize(QSize(32, 32))
            words = self.spec['title'].split()
            b.setText(('\n'.join([words[0], ' '.join(words[1:])]) if len(words) > 1 else self.spec['title']) + ' ▾')
            b.setMaximumWidth(84)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            b.setFixedHeight(LARGE_H + 16)
            b.setToolTip('Herramientas de %s' % self.spec['title'])
            menu = QMenu(b)
            menu.setToolTipsVisible(True)
            menu.aboutToShow.connect(lambda m=menu: self._fill_all(m))
            b.setMenu(menu)
            h.addWidget(b)
            self.collapsed_button = b
            return w
        if kind:
            for it in self.large:
                h.addWidget(self._button(it, 32, True, under=True) if mode == LARGE else self._button(it, 16, False),
                            0, Qt.AlignmentFlag.AlignTop)
            col = QVBoxLayout()
            col.setSpacing(1)
            col.setContentsMargins(0, 0, 0, 0)
            slot = QWidget()
            slot.setFixedWidth(self.r.kind_width(kind, mode))
            sl = QVBoxLayout(slot)
            sl.setContentsMargins(0, 0, 0, 0)
            sl.setSpacing(1)
            col.addWidget(slot)
            if self.small:
                row = QHBoxLayout()
                row.setSpacing(0)
                per = max(1, self.r.kind_width(kind, mode) // (ROW_H + 1))
                for it in (self.small[:per] if kind == 'layers' else self.small):
                    row.addWidget(self._button(it, 16, kind == 'props' and mode != SMALL))
                row.addStretch()
                col.addLayout(row)
            col.addStretch()
            h.addLayout(col)
            w.slot = sl
            return w
        if mode == LARGE:
            for it in self.large:
                h.addWidget(self._button(it, 32, True, under=True), 0, Qt.AlignmentFlag.AlignTop)
            if self.small:
                h.addLayout(self._columns(self.small, not self.spec['icons_only']))
        else:
            h.addLayout(self._columns(self.large + self.small, mode == MEDIUM and not self.spec['icons_only']))
        h.addStretch()
        return w

    def set_mode(self, mode):
        if self.is_empty():
            mode = COLLAPSED
        if mode == self.mode:
            return
        self.mode = mode
        for m, w in self.modes.items():
            w.setVisible(m == mode)
        self.title.setVisible(mode != COLLAPSED)
        if self.spec['kind'] and mode != COLLAPSED:
            self.r.place_kind_widgets(self.spec['kind'], self.modes[mode].slot)

    def width_for(self, mode):
        if not self.widths:
            self.measure()
        return self.widths[COLLAPSED if self.is_empty() else mode]


class RibbonPage(QScrollArea):
    """Una pestaña: ajusta el tamaño de cada panel al ancho disponible."""

    def __init__(self, panels):
        super().__init__()
        self.panels = panels
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(10)
        inner = QWidget()
        inner.setObjectName('ribbonRoot')
        lay = QHBoxLayout(inner)
        lay.setContentsMargins(2, 1, 2, 0)
        lay.setSpacing(0)
        for p in panels:
            lay.addWidget(p, 0, Qt.AlignmentFlag.AlignTop)
        lay.addStretch()
        self.setWidget(inner)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.fit)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._timer.start(0)

    def plan(self, avail):
        modes = [LARGE] * len(self.panels)

        def total():
            return sum(p.width_for(m) for p, m in zip(self.panels, modes))
        for level in (MEDIUM, SMALL, COLLAPSED):       # de derecha a izquierda, un nivel cada vez
            for i in reversed(range(len(self.panels))):
                if total() <= avail:
                    return modes, total()
                p = self.panels[i]
                # solo baja de nivel si así ocupa menos (un modo intermedio puede ser más ancho)
                if level > modes[i] and p.width_for(level) < p.width_for(modes[i]):
                    modes[i] = level
        return modes, total()

    def fit(self, avail=None):
        avail = (self.viewport().width() - 6) if avail is None else avail
        modes, tot = self.plan(avail)
        for p, m in zip(self.panels, modes):
            p.set_mode(m)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded if tot > avail
                                          else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def modes(self):
        return [p.mode for p in self.panels]


class RibbonGrip(QWidget):
    """Tirador del borde inferior: arrastrarlo hacia arriba recoge la cinta y hacia abajo la despliega;
    al soltar queda abierta o recogida (lo más cercano). Doble clic alterna."""

    def __init__(self, ribbon):
        super().__init__()
        self.ribbon = ribbon
        self.setObjectName('ribbonGrip')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(GRIP_H)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setToolTip('Arrastre hacia arriba para recoger la cinta y ganar espacio, o hacia abajo para '
                        'desplegarla. Doble clic: recoger / desplegar.')
        self._y0 = None
        self._h0 = 0

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setPen(QColor('#6c7783'))
        cx, cy = self.width() // 2, self.height() // 2
        for dy in (-1, 1):
            p.drawLine(cx - 14, cy + dy, cx + 14, cy + dy)
        p.end()

    def _gy(self, ev):
        try:
            return ev.globalPosition().y()
        except AttributeError:
            return ev.globalPos().y()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._y0 = self._gy(ev)
            self._h0 = self.ribbon.content_height()
            ev.accept()

    def mouseMoveEvent(self, ev):
        if self._y0 is not None:
            self.ribbon.set_content_height(self._h0 + self._gy(ev) - self._y0)
            ev.accept()

    def mouseReleaseEvent(self, ev):
        if self._y0 is not None:
            moved = abs(self._gy(ev) - self._y0) > 2
            self._y0 = None
            if moved:
                self.ribbon.set_minimized(self.ribbon.content_height() < (CONTENT_H + 22) / 2)
            ev.accept()

    def mouseDoubleClickEvent(self, ev):
        self._y0 = None
        self.ribbon.toggle_minimized()
        ev.accept()


class Ribbon(QDockWidget):
    def __init__(self, plugin, engine, parent=None):
        super().__init__('Cinta de opciones', parent)
        self.setObjectName('QPlansCADRibbon')
        self.plugin = plugin
        self.engine = engine
        self.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable | QDockWidget.DockWidgetFeature.DockWidgetMovable)
        self.setTitleBarWidget(QWidget())        # sin barra de título
        try:
            from qgis.core import QgsSettings
            self.minimized = QgsSettings().value('qplans_cad/ribbon_minimized', False, type=bool)
        except Exception:
            self.minimized = False
        self._make_kind_widgets()
        root = QWidget()
        root.setObjectName('ribbonRoot')
        root.setStyleSheet(QSS)
        root.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        root.setMinimumWidth(10)
        v = QVBoxLayout(root)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        head = QWidget()
        head.setObjectName('ribbonHead')
        hh = QHBoxLayout(head)
        hh.setContentsMargins(3, 2, 4, 0)
        hh.setSpacing(4)
        self.app_btn = QToolButton()
        self.app_btn.setObjectName('appButton')
        self.app_btn.setText('QP ▾')
        self.app_btn.setToolTip('Menú de aplicación: archivo, todas las herramientas de la guía, opciones y ayuda')
        self.app_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        hh.addWidget(self.app_btn)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setDrawBase(False)
        self.tabs.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.tabs.setMinimumWidth(60)
        self.tabs.tabBarClicked.connect(self._tab_clicked)
        self.tabs.tabBarDoubleClicked.connect(lambda *_: self.toggle_minimized())
        hh.addWidget(self.tabs, 1)
        self.search = QLineEdit()
        self.search.setObjectName('ribbonSearch')
        self.search.setPlaceholderText('Buscar comando…')
        self.search.setMaximumWidth(190)
        self.search.setMinimumWidth(70)
        self.search.returnPressed.connect(self._search_run)
        hh.addWidget(self.search)
        self.min_btn = QToolButton()
        self.min_btn.setAutoRaise(True)
        self.min_btn.setToolTip('Recoger / desplegar la cinta (también doble clic en una pestaña, o arrastrar el '
                                'tirador de abajo)')
        self.min_btn.clicked.connect(self.toggle_minimized)
        hh.addWidget(self.min_btn)
        self.full_btn = QToolButton()
        self.full_btn.setObjectName('ribbonFull')
        self.full_btn.setAutoRaise(True)
        self.full_btn.setCheckable(True)
        self.full_btn.setText('⛶')
        self.full_btn.clicked.connect(lambda _=False: self.plugin.toggle_cad_fullscreen())
        hh.addWidget(self.full_btn)
        self.set_fullscreen_state(False)
        self.close_btn = QToolButton()
        self.close_btn.setObjectName('ribbonClose')
        self.close_btn.setAutoRaise(True)
        self.close_btn.setText('✕')
        self.close_btn.setToolTip('Cerrar QPlans-CAD y volver a QGIS. Los dibujos quedan guardados; '
                                  'el botón QPlans-CAD de la barra de herramientas lo abre de nuevo.')
        self.close_btn.clicked.connect(lambda _=False: self.plugin.close_cad())
        hh.addWidget(self.close_btn)
        v.addWidget(head)
        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.stack.setMinimumWidth(10)
        v.addWidget(self.stack)
        self.grip = RibbonGrip(self)
        v.addWidget(self.grip)
        self.setWidget(root)
        self.root = root
        self.pages = []
        self.tabs.currentChanged.connect(self._tab_changed)
        self.build()

    def set_fullscreen_state(self, on):
        self.full_btn.setChecked(bool(on))
        self.full_btn.setToolTip('Salir de la pantalla completa y volver a mostrar menús, barras y paneles de QGIS '
                                 '(Esc o Ctrl+Mayús+F)' if on else
                                 'Pantalla completa CAD: oculta menús, barras y paneles de QGIS para ganar espacio '
                                 'de dibujo (Ctrl+Mayús+F)')

    def build(self):
        self.cmds = Commands(self)
        cur = max(self.tabs.currentIndex(), 0)
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.removeTab(0)
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self.pages = []
        for title, panels in RIBBON:
            page = RibbonPage([RibbonPanel(self, spec) for spec in panels])
            page.setFixedHeight(CONTENT_H + 22)
            self.stack.addWidget(page)
            self.tabs.addTab(title)
            self.pages.append(page)
        self.tabs.blockSignals(False)
        self.tabs.setCurrentIndex(min(cur, self.tabs.count() - 1))
        self._tab_changed(self.tabs.currentIndex())
        self._build_app_menu()
        self._build_search()
        self._apply_height()
        self.refresh_props()

    def _apply_height(self, content=None):
        full = CONTENT_H + 22
        if content is None:
            content = 0 if self.minimized else full
        content = int(max(0, min(full, content)))
        self._content = content
        self.stack.setVisible(content > 0)
        self.stack.setFixedHeight(content)
        h = HEAD_H + content + GRIP_H
        self.root.setFixedHeight(h)
        self.setFixedHeight(h)
        self.min_btn.setText('▾' if self.minimized else '▴')

    def content_height(self):
        return getattr(self, '_content', 0 if self.minimized else CONTENT_H + 22)

    def set_content_height(self, h):
        """Mientras se arrastra el tirador: la cinta sigue al ratón."""
        self._apply_height(h)

    def set_minimized(self, value):
        self.minimized = bool(value)
        self._apply_height()
        try:
            from qgis.core import QgsSettings
            QgsSettings().setValue('qplans_cad/ribbon_minimized', self.minimized)
        except Exception:
            ignorado('ui.ribbon.set_minimized')

    def toggle_minimized(self):
        self.set_minimized(not self.minimized)

    def _tab_clicked(self, i):
        if self.minimized:
            self.toggle_minimized()

    def _tab_changed(self, i):
        if 0 <= i < self.stack.count():
            self.stack.setCurrentIndex(i)
            self.pages[i].fit()

    def page_modes(self, i=None):
        return self.pages[self.tabs.currentIndex() if i is None else i].modes()

    # -- menú de aplicación
    def _build_app_menu(self):
        m = QMenu(self.app_btn)
        m.setToolTipsVisible(True)
        for it in APP_MENU:
            if it is None:
                m.addSeparator()
            elif isinstance(it[1], list):
                sub = self.cmds.menu_for(it[1], m)
                sub.setTitle(it[0])
                m.addMenu(sub)
            elif self.cmds.exists(it[0]):
                m.addAction(self.cmds.action(it[0], m))
        m.addMenu(self._guide_menu(m))
        m.addSeparator()
        for k in ('OPTIONS', 'TUTORIAL', 'HELP', 'ABOUT'):
            if self.cmds.exists(k):
                m.addAction(self.cmds.action(k, m))
        self.app_btn.setMenu(m)

    def _guide_menu(self, parent):
        """Árbol completo de la guía: cada herramienta en su sección y subsección."""
        top = QMenu('Todas las herramientas (guía AutoCAD)', parent)
        top.setToolTipsVisible(True)
        tree, order = {}, []
        for e in CAT.catalog()[0]:
            if e.kind != 'command':
                continue
            n = next((self.engine.resolve(c) for c in e.commands if self.engine.resolve(c)), None)
            if not n:
                continue
            if e.section not in tree:
                tree[e.section] = {}
                order.append(e.section)
            lst = tree[e.section].setdefault(e.subsection or '', [])
            if n not in lst:
                lst.append(n)
        for sec in order:
            sm = top.addMenu(sec)
            sm.setToolTipsVisible(True)
            subs = tree[sec]
            if len(subs) == 1:
                for n in next(iter(subs.values())):
                    sm.addAction(self.cmds.action(n, sm))
            else:
                for sub, keys in subs.items():
                    ss = sm.addMenu(sub or sec)
                    ss.setToolTipsVisible(True)
                    for n in keys:
                        ss.addAction(self.cmds.action(n, ss))
        return top

    # -- buscador
    def _build_search(self):
        self._search_map = {}
        for n in sorted(self.engine.commands):
            if n != 'GRIPEDIT':
                self._search_map['%s — %s' % (n, self.cmds.label(n))] = n
        comp = QCompleter(QStringListModel(list(self._search_map), self), self)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)
        comp.setMaxVisibleItems(14)
        comp.activated.connect(self._search_pick)
        self.search.setCompleter(comp)

    def _search_pick(self, text):
        n = self._search_map.get(text)
        if n:
            QTimer.singleShot(0, lambda: (self.search.clear(), self.cmds.run(n)))

    def _search_run(self):
        t = self.search.text().strip()
        n = self._search_map.get(t) or (self.engine.resolve(t.split(' ')[0]) if t else None)
        if n:
            self.search.clear()
            self.cmds.run(n)
        elif t:
            self.plugin.show_help(t)

    # -- capa y propiedades actuales
    def _make_kind_widgets(self):
        self.layer_cb = QComboBox()
        self.layer_cb.setToolTip('Capa actual. Con objetos designados, los mueve a la capa elegida.')
        self.layer_cb.activated.connect(self._layer_chosen)
        self.color_cb = QComboBox()
        self.color_cb.setToolTip('Color actual (CECOLOR). Con objetos designados, les cambia el color.')
        self.lt_cb = QComboBox()
        self.lt_cb.setToolTip('Tipo de línea actual (CELTYPE). Con objetos designados, se lo cambia.')
        self.lw_cb = QComboBox()
        self.lw_cb.setToolTip('Grosor de línea actual (CELWEIGHT). Con objetos designados, se lo cambia.')
        for cb, var in ((self.color_cb, 'CECOLOR'), (self.lt_cb, 'CELTYPE'), (self.lw_cb, 'CELWEIGHT')):
            cb.activated.connect(lambda _i, v=var: self._prop_chosen(v))
        for cb in (self.layer_cb, self.color_cb, self.lt_cb, self.lw_cb):
            cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(6)
            cb.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            cb.setFixedHeight(ROW_H)

    def kind_width(self, kind, mode):
        if kind == 'layers':
            return {LARGE: 170, MEDIUM: 140}.get(mode, 112)
        return {LARGE: 150, MEDIUM: 120}.get(mode, 100)

    def place_kind_widgets(self, kind, slot):
        for cb in ([self.layer_cb] if kind == 'layers' else [self.color_cb, self.lt_cb, self.lw_cb]):
            slot.addWidget(cb)        # addWidget lo saca de su contenedor anterior
            cb.show()

    def fill_kind_menu(self, kind, m):
        """Panel plegado: capa / color / tipo / grosor como submenús."""
        lists = [('Capa actual', self.layer_cb)] if kind == 'layers' else \
            [('Color', self.color_cb), ('Tipo de línea', self.lt_cb), ('Grosor de línea', self.lw_cb)]
        for title, cb in lists:
            sub = m.addMenu(title)
            grp = QActionGroup(sub)
            for i in range(cb.count()):
                a = sub.addAction(cb.itemIcon(i), cb.itemText(i))
                a.setCheckable(True)
                a.setChecked(i == cb.currentIndex())
                grp.addAction(a)
                a.triggered.connect(lambda _=False, cb=cb, i=i: (cb.setCurrentIndex(i), cb.activated.emit(i)))

    def refresh_props(self):
        doc = self.engine.doc
        cbs = (self.layer_cb, self.color_cb, self.lt_cb, self.lw_cb)
        for cb in cbs:
            cb.blockSignals(True)
            cb.clear()
            cb.setEnabled(doc is not None)
        if doc is None:
            self.layer_cb.addItem('(sin dibujo)')
            for cb in cbs:
                cb.blockSignals(False)
            return
        from ..core.colors import aci_hex, describe, parse_color
        cur = doc.current_layer
        for l in doc.cad_layers():
            try:
                col = parse_color(str(l.get('color') or '7')) or '#ffffff'
            except Exception:
                col = '#ffffff'
            self.layer_cb.addItem(_swatch(col), l['nombre'], l['nombre'])
        self.layer_cb.setCurrentIndex(max(self.layer_cb.findData(cur), 0))
        for v in ['PorCapa', 'PorBloque'] + [aci_hex(i) for i in range(1, 10)]:
            if v.startswith('#'):
                self.color_cb.addItem(_swatch(v), describe(v), v)
            else:
                self.color_cb.addItem(describe(v), v)
        self.color_cb.addItem('Seleccionar color…', '__pick__')
        c = doc.var('CECOLOR', 'PorCapa')
        i = self.color_cb.findData(str(c))
        if i < 0:
            self.color_cb.insertItem(0, describe(c), str(c))
            i = 0
        self.color_cb.setCurrentIndex(i)
        for name in ['PorCapa', 'PorBloque'] + sorted((doc.meta.get('tipos_linea') or {}).keys() or ['Continuous']):
            self.lt_cb.addItem(name, name)
        self.lt_cb.setCurrentIndex(max(self.lt_cb.findData(doc.var('CELTYPE', 'PorCapa')), 0))
        from .dialogs import LineweightDialog
        for x in LineweightDialog.WEIGHTS:
            self.lw_cb.addItem('PorCapa' if x < 0 else ('Por defecto' if x == 0 else '%.2f mm' % x), x)
        self.lw_cb.setCurrentIndex(max(self.lw_cb.findData(float(doc.var('CELWEIGHT', -1.0))), 0))
        for cb in cbs:
            cb.blockSignals(False)

    def _layer_chosen(self, i):
        doc = self.engine.doc
        if doc is None:
            return
        name = self.layer_cb.itemData(i)
        sel = self.engine.selection
        if sel and self.engine.gen is None:
            with doc.transaction('CAPA'):            # como en AutoCAD: con objetos designados, cambia su capa
                for e in sel:
                    doc.update(e, None, capa=name)
            self.engine.set_selection([])
        else:
            doc.set_meta('capa_actual', name, undo=False)
        self.refresh_props()
        self.plugin.canvas.setFocus()

    def _prop_chosen(self, var):
        doc = self.engine.doc
        if doc is None:
            return
        cb = {'CECOLOR': self.color_cb, 'CELTYPE': self.lt_cb, 'CELWEIGHT': self.lw_cb}[var]
        v = cb.currentData()
        field = {'CECOLOR': 'color', 'CELTYPE': 'tipo_linea', 'CELWEIGHT': 'grosor'}[var]
        if v == '__pick__':
            from .colors import pick_color
            v = pick_color(self, doc.var('CECOLOR', 'PorCapa'))
            if v is None:
                self.refresh_props()
                return
        if var == 'CECOLOR' and str(v).isdigit():
            from ..core.colors import aci_hex
            v = aci_hex(int(v))
        sel = self.engine.selection
        if sel and self.engine.gen is None:
            with doc.transaction('PROPIEDADES'):
                for e in sel:
                    doc.update(e, None, **{field: v})
            self.engine.set_selection([])
        else:
            doc.set_var(var, v)
        self.refresh_props()
        self.plugin.canvas.setFocus()
