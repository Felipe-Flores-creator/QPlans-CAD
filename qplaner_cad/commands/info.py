"""Comandos de referencia generados desde la guía.

Todo comando de la guía de AutoCAD que no tenga implementación propia se
registra aquí: al escribirlo, QPlaner-CAD explica qué hace en AutoCAD (texto
de la guía) y cómo conseguir lo mismo en QPlaner-CAD o en QGIS. Así ningún
comando de la guía da "Comando desconocido" y escribirlo sigue enseñando.
Los alias de la guía (UNITS (UN), LAYER (LA)...) se enlazan además con los
comandos implementados.
"""
from . import COMMANDS, CommandDef, INFO, QGIS
from ..core.catalog import catalog

# Equivalencias escritas a mano para comandos sin implementación propia
EQUIV = {
    'MENUBAR': 'QGIS tiene siempre su barra de menús; los comandos de QPlaner-CAD están en el menú Complementos > QPlaner-CAD y en la cinta.',
    'FILETABCLOSE': 'Use DRAWINGS para cambiar de dibujo.',
    'LAYOUTTAB': 'Las presentaciones son composiciones de QGIS: LAYOUT.',
    'PARTIALOPEN': 'Abra el dibujo con OPEN y apague capas con LAYER; QGIS solo dibuja lo visible en pantalla.',
    'EXPORTLAYOUT': 'Exporte la composición a PDF o imagen con PLOT.',
    'DIGITALSIGN': 'Firme el PDF o el ZIP de ETRANSMIT con una herramienta de firma externa.',
    'SECURITYOPTIONS': 'Proteja el archivo .gpkg con los permisos del sistema operativo.',
    'RECOVERALL': 'Use RECOVER en cada dibujo.',
    'GRAPHICSCONFIG': 'QGIS: Configuración > Opciones > Representación (aceleración y suavizado).',
    'QPMODE': 'La paleta PROPERTIES (Ctrl+1) muestra las propiedades de la selección.',
    'QUICKPROPERTIES': 'La paleta PROPERTIES (Ctrl+1) muestra las propiedades de la selección.',
    'ANNOMONITOR': 'Las cotas asociativas (DIMASSOC = 2) se actualizan solas; DIMREASSOCIATE vuelve a asociar una cota suelta.',
    '3DOSNAP': 'Las referencias 3D no existen: QPlaner-CAD dibuja en planta.',
    'UCSDETECT': 'Use UCS Objeto o UCS 3 puntos para alinear el SCP.',
    'POINTCLOUD': 'Adjunte nubes de puntos .las/.laz con ATTACH (capa de nube de puntos de QGIS).',
    'GEOMAPIMAGE': 'GEOGRAPHICLOCATION > Mapa base añade OpenStreetMap.',
    'MARKUP': 'Use REVCLOUD y textos en una capa "Revisiones".',
    'COMPARE': 'Use COMPARE.',
    'SHARE': 'Comparta el .gpkg o el ZIP de ETRANSMIT; QGIS puede publicar en QGIS Cloud o GeoServer.',
    'PUSHTODOCSOPEN': 'Use ETRANSMIT y súbalo al servicio de su elección.',
    'TRACE': 'Las capas de revisión se hacen con una capa CAD aparte (LAYER) y transparencia.',
    'COUNTLIST': 'Use COUNT.',
    'SMARTBLOCKREPLACE': 'Use BLOCKREPLACE o BCONVERT.',
    'BLOCKSUGGESTIONS': 'Use BCONVERT para encontrar copias de un mismo dibujo y convertirlas en bloque.',
    'AUTODESKASSISTANT': 'Pulse F1 o escriba AYUDA seguido de una palabra.',
    'SMARTMEASURE': 'Use MEASUREGEOM Rápido.',
    'ACTBASEPOINT': 'Precise los puntos durante la grabación; las macros repiten las coordenadas grabadas.',
    'CUSTOMIZE': 'QGIS: Configuración > Personalización de la interfaz.',
    'CUIIMPORT': 'QGIS: Configuración > Personalización de la interfaz > Cargar.',
    'CUIEXPORT': 'QGIS: Configuración > Personalización de la interfaz > Guardar.',
    'CUILOAD': 'QGIS: Configuración > Personalización de la interfaz > Cargar.',
    'TOOLPALETTES': 'Use TOOLPALETTES.',
    'PROFILE': 'QGIS: Configuración > Perfiles de usuario.',
    'APPAUTOLOADER': 'Coloque sus .py en la carpeta de complementos de QGIS o cárguelos con APPLOAD.',
    'APPS': 'QGIS: Complementos > Administrar e instalar complementos.',
    'CERTIFICATE': 'No aplica.',
    'SYSVARMONITOR': 'Use SYSVDLG para ver las variables.',
    'DESIGNFEED': 'Use comentarios en el ZIP de ETRANSMIT o un texto en el dibujo.',
    'PLOTTERMANAGER': 'Las impresoras se gestionan en el sistema; QGIS imprime desde la composición.',
    'SEEK': 'Busque bloques en la paleta de bloques (BLOCKSPALETTE).',
    'VIEWBASE': 'Las vistas de dibujo de modelos 3D no están disponibles. Use FLATSHOT para contornos en planta.',
    'VIEWSECTION': 'No disponible: dibuje la sección a partir de la planta.',
    'VIEWDETAIL': 'Haga una segunda ventana gráfica en la composición (MVIEW) con escala mayor.',
    'SOLVIEW': 'No disponible: use MVIEW en una composición.',
    'SOLDRAW': 'No disponible: use FLATSHOT.',
    'SOLPROF': 'No disponible: use FLATSHOT.',
    'MSPACE': 'Doble clic en la ventana de la composición de QGIS para mover su contenido.',
    'PSPACE': 'La composición de QGIS es el espacio papel.',
    'VPMAX': 'En el diseñador de composiciones, use "Mover el contenido del elemento".',
    'VPMIN': 'En el diseñador de composiciones, use "Mover el contenido del elemento".',
    'VPCLIP': 'En la composición: propiedades del mapa > Recorte por elemento.',
    'CHSPACE': 'No hay espacio papel en el dibujo; los textos de la hoja se añaden en la composición.',
    'NAVSMOTION': 'Use VIEW para vistas con nombre o el controlador de animación de la vista 3D de QGIS.',
    'ANIPATH': 'Vista 3D de QGIS > Animación.',
    'UPLOADTOREVIT': 'Exporte DXF con EXPORT.',
}


def _make(name, entry, text):
    def _f(ctx):
        ctx.msg('%s — %s' % (entry.name, entry.text))
        ctx.msg('En QPlaner-CAD: %s' % text)
    return _f


def register():
    entries = catalog()[0]
    taken = set(COMMANDS)
    for c in list(COMMANDS.values()):
        taken.update(a.upper() for a in c.aliases)
    # 1) alias de la guía para comandos implementados
    for e in entries:
        if e.kind not in ('command', 'option', 'key') or not e.commands:
            continue
        target = next((c for c in e.commands if c in COMMANDS), None)
        if not target:
            continue
        for a in e.aliases:
            if a not in taken and len(a) <= 12:
                COMMANDS[target].aliases.append(a)
                taken.add(a)
    # 2) comandos de la guía sin implementación -> referencia
    for e in entries:
        if e.kind not in ('command', 'option'):
            continue
        for name in e.commands:
            if name in taken or name.startswith('-') and name[1:] in taken:
                continue
            text = EQUIV.get(name, 'esta herramienta no está implementada. Use F1 / AYUDA %s para ver alternativas '
                                   'en QPlaner-CAD y QGIS.' % name)
            status = QGIS if name in EQUIV and ('QGIS' in text) else INFO
            als = [x for x in e.aliases if x not in taken]
            COMMANDS[name] = CommandDef(name, _make(name, e, text), als, status, text, False, False, False, '')
            taken.add(name)
            taken.update(als)


register()
