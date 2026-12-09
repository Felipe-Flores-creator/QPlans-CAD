"""Cómo se usa cada herramienta, explicado paso a paso para quien está aprendiendo.

HOWTO[COMANDO] = (para qué sirve, [pasos], consejo)

Los pasos siguen exactamente los mensajes que muestra la línea de comandos de
QPlaner-CAD (los mismos de AutoCAD). Para los comandos que no están aquí, `howto()`
arma una guía a partir del primer mensaje real del comando y de la guía de AutoCAD.
"""
import json
import os
import re

SEL = 'Designe los objetos: clic sobre cada uno, o arrastre una ventana. Pulse Enter para terminar de designar.'
END = 'Pulse Enter para terminar o Esc para cancelar.'
OPT = 'Las palabras entre [corchetes] son opciones: haga clic en ellas o escriba la letra en mayúscula y Enter.'

HOWTO = {
    # ------------------------------------------------------------------ Dibujo
    'LINE': ('Dibuja líneas rectas, un segmento tras otro.',
             ['Haga clic donde empieza la línea (o escriba coordenadas, por ejemplo 0,0 y Enter).',
              'Haga clic en el punto siguiente. Puede seguir encadenando segmentos.',
              'Escriba C y Enter para cerrar la figura, o pulse Enter para terminar.'],
             'Para una medida exacta, mueva el ratón en la dirección, escriba la longitud (ej. 5) y Enter. '
             'Con ORTO (F8) solo dibuja horizontal o vertical.'),
    'PLINE': ('Dibuja una polilínea: varios tramos rectos o curvos que forman un solo objeto.',
              ['Haga clic en el punto inicial.',
               'Haga clic en cada punto siguiente. Escriba A para pasar a tramos en arco y L para volver a rectos.',
               'Escriba C para cerrarla o pulse Enter para terminar.'],
              'Al ser un solo objeto, puede medir su área o desfasarla de una vez (útil para muros y lotes).'),
    'CIRCLE': ('Dibuja un círculo.',
               ['Haga clic en el centro.',
                'Mueva el ratón y haga clic, o escriba el radio y Enter (escriba D para dar el diámetro).'],
               'Con el botón ▾ elige otras formas: por 2 puntos, por 3 puntos o tangente a dos objetos.'),
    'CIRCLE>2P': ('Dibuja un círculo a partir de los dos extremos de su diámetro.',
                  ['Haga clic en el primer extremo del diámetro.', 'Haga clic en el segundo extremo.'], ''),
    'CIRCLE>3P': ('Dibuja un círculo que pasa por tres puntos.',
                  ['Haga clic en el primer punto.', 'Haga clic en el segundo.', 'Haga clic en el tercero.'], ''),
    'CIRCLE>T': ('Dibuja un círculo tangente a dos objetos, con el radio que usted indique.',
                 ['Haga clic sobre el primer objeto (línea, círculo o arco).', 'Haga clic sobre el segundo objeto.',
                  'Escriba el radio y Enter.'], 'Haga clic cerca del lado donde quiere que quede el círculo.'),
    'CIRCLE>TTT': ('Dibuja un círculo tangente a tres objetos (por ejemplo, inscrito en un triángulo).',
                   ['Haga clic sobre el primer objeto.', 'Haga clic sobre el segundo.', 'Haga clic sobre el tercero.'], ''),
    'ARC': ('Dibuja un arco que pasa por tres puntos.',
            ['Haga clic en el punto inicial del arco.', 'Haga clic en un punto por donde pasa.',
             'Haga clic en el punto final.'],
            'Con ▾ puede empezar por el centro (Centro, inicio, fin). El arco se dibuja en sentido antihorario.'),
    'ARC>CE': ('Dibuja un arco empezando por su centro.',
               ['Haga clic en el centro.', 'Haga clic en el punto inicial (define el radio).',
                'Haga clic en el punto final (el arco va en sentido antihorario).'], ''),
    'RECTANG': ('Dibuja un rectángulo dando dos esquinas opuestas.',
                ['Haga clic en la primera esquina.',
                 'Haga clic en la esquina opuesta, o escriba C (Cotas) para dar largo y ancho exactos.'],
                'También puede escribir la esquina opuesta como distancia relativa: @10,5 = 10 de largo y 5 de alto.'),
    'POLYGON': ('Dibuja un polígono regular (todos los lados iguales).',
                ['Escriba el número de lados y Enter (ej. 6).', 'Haga clic en el centro.',
                 'Elija I (inscrito: las esquinas tocan el círculo) o C (circunscrito: los lados lo tocan).',
                 'Haga clic o escriba el radio.'],
                'Escriba L en el segundo paso para dibujarlo dando un lado.'),
    'ELLIPSE': ('Dibuja una elipse.',
                ['Haga clic en un extremo del primer eje.', 'Haga clic en el otro extremo de ese eje.',
                 'Mueva el ratón y haga clic para dar la mitad del otro eje.'],
                'Con ▾ puede empezar por el centro o dibujar solo un arco de elipse.'),
    'ELLIPSE>C': ('Dibuja una elipse empezando por su centro.',
                  ['Haga clic en el centro.', 'Haga clic en el extremo de un eje.', 'Haga clic para dar el otro semieje.'], ''),
    'ELLIPSE>A': ('Dibuja un arco de elipse.',
                  ['Dibuje la elipse como siempre (dos extremos de eje y el otro semieje).',
                   'Indique el ángulo inicial y el final del arco.'], ''),
    'HATCH': ('Rellena un área cerrada con un patrón (tramado) o color sólido.',
              ['Haga clic dentro de un área cerrada (el contorno se detecta solo).',
               'Puede hacer clic en más áreas. Escriba P para cambiar el patrón o E para la escala.',
               'Pulse Enter para aplicar.'],
              'Si no encuentra el contorno, el área no está bien cerrada: revise que las líneas se toquen.'),
    'GRADIENT': ('Rellena un área cerrada con un degradado de color.',
                 ['Haga clic dentro del área cerrada.', 'Elija los colores en el cuadro de diálogo.', 'Pulse Enter.'], ''),
    'BOUNDARY': ('Crea una polilínea cerrada siguiendo el borde de un área.',
                 ['Haga clic dentro del área cerrada.', 'Pulse Enter.'],
                 'Útil para obtener el contorno de un recinto y luego medir su área con AREA.'),
    'SPLINE': ('Dibuja una curva suave que pasa por los puntos que indique.',
               ['Haga clic en el primer punto.', 'Haga clic en los puntos siguientes.',
                'Pulse Enter para terminar (escriba C para cerrarla).'], ''),
    'XLINE': ('Dibuja una línea de construcción infinita en ambos sentidos, para guiarse.',
              ['Haga clic en un punto por donde pasa (o escriba H horizontal / V vertical).',
               'Haga clic en un segundo punto de paso. Puede seguir creando más.', 'Pulse Enter para terminar.'],
              'Póngalas en una capa propia para apagarlas al terminar.'),
    'RAY': ('Dibuja una línea que empieza en un punto y sigue hasta el infinito.',
            ['Haga clic en el punto de inicio.', 'Haga clic en un punto que dé la dirección.', 'Pulse Enter para terminar.'], ''),
    'POINT': ('Coloca un punto (por ejemplo, un vértice topográfico).',
              ['Haga clic donde va el punto, o escriba sus coordenadas.', 'Puede seguir colocando. Pulse Esc para terminar.'],
              'Si no lo ve, cambie su forma con PTYPE (Estilo de punto).'),
    'DIVIDE': ('Pone marcas que dividen un objeto en partes iguales.',
               ['Haga clic sobre la línea, arco o polilínea.', 'Escriba en cuántas partes dividirlo y Enter.'],
               'Las marcas son puntos: use la referencia NOD (Punto) para engancharse a ellas.'),
    'MEASURE': ('Pone marcas a lo largo de un objeto cada cierta distancia.',
                ['Haga clic sobre el objeto cerca del extremo desde donde quiere medir.',
                 'Escriba la distancia entre marcas y Enter.'], ''),
    'REVCLOUD': ('Dibuja una nube de revisión para señalar un cambio en el plano.',
                 ['Haga clic en el primer punto.', 'Mueva el ratón alrededor de la zona: la nube se va dibujando.',
                  'Vuelva cerca del inicio para cerrarla.'], 'Escriba R para hacerla rectangular.'),
    'DONUT': ('Dibuja un anillo relleno (círculo con grosor).',
              ['Escriba el diámetro interior y Enter.', 'Escriba el diámetro exterior y Enter.',
               'Haga clic donde colocarlo. Pulse Enter para terminar.'], 'Con diámetro interior 0 obtiene un círculo relleno.'),
    'WIPEOUT': ('Crea un área que tapa lo que hay debajo (para limpiar detrás de un texto).',
                ['Haga clic en los vértices del área.', 'Pulse Enter para cerrarla.'], ''),
    'REGION': ('Convierte una figura cerrada en una región (una superficie con área).',
               [SEL], ''),
    # ------------------------------------------------------------------ Modificar
    'MOVE': ('Desplaza objetos a otro lugar.',
             [SEL, 'Haga clic en el punto base (el punto desde donde lo "toma").',
              'Haga clic en el punto de destino, o escriba la distancia en la dirección del ratón.'],
             'Use un punto característico como base (una esquina, un centro) con la referencia a objetos (F3).'),
    'COPY': ('Copia objetos a otro lugar; puede hacer varias copias seguidas.',
             [SEL, 'Haga clic en el punto base.', 'Haga clic en cada lugar donde quiera una copia.', END],
             'Escriba M (Matriz) en el tercer paso para hacer varias copias en fila de una vez.'),
    'ROTATE': ('Gira objetos alrededor de un punto.',
               [SEL, 'Haga clic en el punto alrededor del cual girar.',
                'Escriba el ángulo y Enter (positivo = antihorario), o gire con el ratón y haga clic.'],
               'Escriba C antes del ángulo para girar una copia y dejar el original.'),
    'MIRROR': ('Crea una copia en espejo de los objetos.',
               [SEL, 'Haga clic en el primer punto del eje de simetría.', 'Haga clic en el segundo punto del eje.',
                'Responda N para conservar el original o S para borrarlo.'],
               'Con ORTO (F8) el eje queda perfectamente vertical u horizontal.'),
    'SCALE': ('Agranda o achica objetos.',
              [SEL, 'Haga clic en el punto base (el que queda fijo).',
               'Escriba el factor y Enter: 2 = el doble, 0.5 = la mitad.'],
              'Escriba R (Referencia) para escalar sabiendo una medida actual y la medida que debe tener.'),
    'STRETCH': ('Estira objetos moviendo solo una parte de ellos.',
                ['Haga clic en una esquina y luego en la opuesta, de modo que el recuadro abarque solo la parte a estirar.',
                 'Haga clic en el punto base.', 'Haga clic en el destino, o escriba la distancia.'],
                'Los vértices dentro de la ventana se mueven; los de fuera se quedan quietos.'),
    'TRIM': ('Recorta la parte de un objeto que sobrepasa a otro.',
             ['Haga clic sobre el TROZO que quiere eliminar. Se corta hasta el objeto más cercano que lo cruza.',
              'Siga haciendo clic en otros trozos.', 'Pulse Enter para terminar.'],
             'Si el trozo no cruza con nada, se borra entero. Pulse U para deshacer el último recorte.'),
    'EXTEND': ('Alarga un objeto hasta tocar otro.',
               ['Haga clic sobre el objeto que quiere alargar, cerca del extremo que debe crecer.',
                'Siga con otros objetos.', 'Pulse Enter para terminar.'],
               'El objeto crece hasta el primer objeto que encuentre en esa dirección.'),
    'FILLET': ('Une dos líneas con un arco (esquina redondeada) o en esquina viva.',
               ['Escriba R, Enter y el radio (con radio 0 hace una esquina viva).', 'Haga clic en la primera línea.',
                'Haga clic en la segunda línea.'],
               'Radio 0 es muy útil para cerrar esquinas de muros que no se tocan.'),
    'CHAMFER': ('Corta una esquina en diagonal (chaflán).',
                ['Escriba D, Enter y las dos distancias del corte.', 'Haga clic en la primera línea.',
                 'Haga clic en la segunda línea.'], ''),
    'BLEND': ('Crea una curva suave que une el extremo de dos objetos.',
              ['Haga clic en el primer objeto, cerca del extremo a unir.', 'Haga clic en el segundo objeto.'], ''),
    'OFFSET': ('Crea una copia paralela a una distancia fija (muros, bordes, veredas).',
               ['Escriba la distancia y Enter.', 'Haga clic sobre el objeto a desfasar.',
                'Haga clic en el lado hacia donde va la copia. Puede repetir con otros objetos.', END],
               'Para un muro de 15 cm: dibuje un eje y desfáselo 0.075 a cada lado.'),
    'ARRAYRECT': ('Repite objetos en filas y columnas (como una grilla).',
                  [SEL, 'Aparece una vista previa de 3 x 4. Escriba COL para columnas o F para filas, e indique '
                        'cuántas y a qué distancia.', 'Pulse Enter para aceptar.'],
                  'Ideal para pilares, estacionamientos o luminarias.'),
    'ARRAYPOLAR': ('Repite objetos alrededor de un centro (como las sillas de una mesa redonda).',
                   [SEL, 'Haga clic en el centro de la matriz.', 'Indique el número de elementos y el ángulo a rellenar.',
                    'Pulse Enter para aceptar.'], ''),
    'ARRAYPATH': ('Repite objetos a lo largo de una línea o curva (postes en un camino).',
                  [SEL, 'Haga clic en la trayectoria.', 'Elija Medir (cada cierta distancia) o Dividir (n elementos).',
                   'Pulse Enter para aceptar.'], ''),
    'ERASE': ('Borra objetos.', [SEL], 'También puede designar los objetos primero y pulsar Supr.'),
    'EXPLODE': ('Descompone un objeto compuesto (bloque, polilínea, cota) en sus piezas.', [SEL],
                'Una polilínea descompuesta queda como líneas y arcos sueltos.'),
    'JOIN': ('Une varios objetos en uno solo (por ejemplo líneas que se tocan en una polilínea).', [SEL], ''),
    'BREAK': ('Corta un objeto en dos quitando un trozo entre dos puntos.',
              ['Haga clic sobre el objeto (ese es el primer punto de corte).', 'Haga clic en el segundo punto de corte.'],
              'Escriba P para indicar otro primer punto distinto del clic de selección.'),
    'JUSTCUT': ('Traza una línea de corte: cada objeto que atraviesa queda en dos objetos con su medida exacta '
                '(una casa cortada por la mitad queda como dos casas).',
                ['Haga clic en un punto a un lado del objeto.', 'Haga clic en un punto al otro lado: el objeto queda partido.',
                 'Siga trazando cortes o pulse Intro para terminar.'],
                'Con un corte paralelo a un lado, una casa o edificio queda como dos casas paramétricas; '
                'muros, veredas y calles quedan como dos elementos con las mismas medidas.'),
    'BREAKATPOINT': ('Parte un objeto en dos en un punto, sin quitar nada.',
                     ['Haga clic sobre el objeto.', 'Haga clic en el punto donde partirlo.'], ''),
    'LENGTHEN': ('Cambia la longitud de líneas y arcos.',
                 ['Escriba DI (incremento) o T (total) e indique la medida.',
                  'Haga clic sobre el objeto, cerca del extremo que debe cambiar.'], ''),
    'ALIGN': ('Mueve, gira y opcionalmente escala objetos para alinearlos con otros.',
              [SEL, 'Haga clic en el primer punto de origen y luego en su destino.',
               'Haga clic en el segundo punto de origen y su destino. Pulse Enter.'], ''),
    'PEDIT': ('Edita polilíneas: unir tramos, cerrar, cambiar grosor, suavizar.',
              ['Haga clic sobre la polilínea (si es una línea, acepte convertirla).',
               'Elija una opción: C cerrar, U unir, G grosor, A ajustar curva...', END], ''),
    'MATCHPROP': ('Copia las propiedades (capa, color, tipo de línea...) de un objeto a otros.',
                  ['Haga clic sobre el objeto que tiene las propiedades buenas.',
                   'Haga clic sobre los objetos que deben quedar igual.', 'Pulse Enter para terminar.'],
                  'Es la "brocha" de AutoCAD: muy útil para ordenar capas rápidamente.'),
    'DRAWORDER': ('Cambia qué objeto se ve encima de otro.',
                  [SEL, 'Elija Delante o Detrás (o encima/debajo de un objeto concreto).'], ''),
    'OVERKILL': ('Borra objetos duplicados o superpuestos.', [SEL, 'Acepte las opciones del cuadro.'], ''),
    # ------------------------------------------------------------------ Anotación
    'MTEXT': ('Escribe un texto de varias líneas dentro de un recuadro.',
              ['Haga clic en la primera esquina del recuadro.', 'Haga clic en la esquina opuesta.',
               'Escriba el texto en el editor y pulse Aceptar.'],
              'Antes de la segunda esquina puede escribir A para cambiar la altura de letra.'),
    'TEXT': ('Escribe un texto de una línea.',
             ['Haga clic donde empieza el texto.', 'Escriba la altura y Enter.', 'Escriba el ángulo (0 = horizontal) y Enter.',
              'Escriba el texto y Enter. Para terminar, pulse Enter en una línea vacía.'],
             '%%c escribe Ø, %%d escribe ° y %%p escribe ±.'),
    'DIM': ('Acota cualquier cosa: el tipo de cota se elige según lo que señale.',
            ['Pase el ratón sobre un objeto: verá la cota propuesta. Haga clic para aceptarlo,'
             ' o haga clic en dos puntos.', 'Haga clic donde colocar la línea de cota.',
             'Siga acotando. Pulse Enter para terminar.'], ''),
    'DIMLINEAR': ('Acota una distancia horizontal o vertical.',
                  ['Haga clic en el primer punto a medir.', 'Haga clic en el segundo punto.',
                   'Mueva el ratón y haga clic donde va la línea de cota.'],
                  'Active la referencia a objetos (F3) para engancharse a los extremos exactos.'),
    'DIMALIGNED': ('Acota una distancia inclinada, paralela a la línea medida.',
                   ['Haga clic en el primer punto.', 'Haga clic en el segundo punto.', 'Haga clic donde va la cota.'], ''),
    'DIMANGULAR': ('Acota el ángulo entre dos líneas.',
                   ['Haga clic en la primera línea.', 'Haga clic en la segunda línea.', 'Haga clic donde va el arco de cota.'], ''),
    'DIMRADIUS': ('Acota el radio de un círculo o arco.',
                  ['Haga clic sobre el círculo o arco.', 'Haga clic donde va el texto.'], ''),
    'DIMDIAMETER': ('Acota el diámetro de un círculo.',
                    ['Haga clic sobre el círculo.', 'Haga clic donde va el texto.'], ''),
    'DIMARC': ('Acota la longitud de un arco.', ['Haga clic sobre el arco.', 'Haga clic donde va la cota.'], ''),
    'DIMCONTINUE': ('Encadena cotas una tras otra, a partir de la última.',
                    ['Haga clic en el siguiente punto a medir.', 'Siga con los demás puntos.', 'Pulse Enter dos veces para terminar.'],
                    'Primero haga una cota lineal: CONTINUA sigue desde ella.'),
    'DIMBASELINE': ('Hace cotas que parten todas del mismo origen.',
                    ['Haga clic en el siguiente punto a medir.', 'Siga con los demás.', 'Pulse Enter dos veces para terminar.'], ''),
    'QDIM': ('Acota varios objetos de una vez.', [SEL, 'Haga clic donde va la línea de cotas.'], ''),
    'DIMSTYLE': ('Configura cómo se ven las cotas: tamaño de texto, flechas, decimales.',
                 ['Elija un estilo y pulse Modificar.', 'Cambie los valores y pulse Aceptar.'],
                 'Si las cotas se ven diminutas o enormes, ajuste aquí la escala global.'),
    'MLEADER': ('Dibuja una flecha con un texto (directriz) para rotular elementos.',
                ['Haga clic donde apunta la flecha.', 'Haga clic donde va el texto.', 'Escriba el texto y pulse Aceptar.'], ''),
    'TABLE': ('Inserta una tabla con filas y columnas.',
              ['Indique columnas y filas en el cuadro.', 'Haga clic donde va la esquina superior izquierda.',
               'Escriba en las celdas.'], ''),
    'STYLE': ('Crea o cambia estilos de texto (fuente y altura).', ['Elija o cree un estilo, ajuste y pulse Aceptar.'], ''),
    'FIND': ('Busca (y reemplaza) palabras en los textos del dibujo.', ['Escriba lo que busca y pulse Buscar.'], ''),
    # ------------------------------------------------------------------ Capas
    'LAYER': ('Abre el administrador de capas: crear, renombrar, colorear, apagar o bloquear capas.',
              ['Pulse "Nueva" para crear una capa.', 'Haga clic en el color, tipo o grosor para cambiarlos.',
               'Elija una capa y pulse "Actual": lo que dibuje desde ahora irá en ella.'],
              'Una capa por tipo de elemento (muros, cotas, textos, ejes) facilita todo el trabajo.'),
    'LAYMCUR': ('Hace actual la capa del objeto que señale.', ['Haga clic sobre un objeto.'], ''),
    'LAYMCH': ('Pasa objetos a la capa de otro objeto.',
               [SEL, 'Haga clic sobre un objeto que esté en la capa de destino.'], ''),
    'LAYISO': ('Deja visibles solo las capas de los objetos que designe (aísla).', [SEL],
               'Use "Desaislar capa" para volver a ver todo.'),
    'LAYUNISO': ('Vuelve a mostrar las capas ocultadas por "Aislar capa".', ['Solo pulse el botón.'], ''),
    'LAYOFF': ('Apaga (oculta) la capa del objeto que señale.', ['Haga clic sobre un objeto de la capa a apagar.'], ''),
    'LAYFRZ': ('Inutiliza (congela) la capa del objeto que señale.', ['Haga clic sobre un objeto de esa capa.'], ''),
    'LAYLCK': ('Bloquea la capa del objeto: se ve pero no se puede modificar.', ['Haga clic sobre un objeto de esa capa.'], ''),
    'LAYON': ('Enciende todas las capas.', ['Solo pulse el botón.'], ''),
    'LAYTHW': ('Reutiliza (descongela) todas las capas.', ['Solo pulse el botón.'], ''),
    'LAYERP': ('Deshace el último cambio hecho en las capas.', ['Solo pulse el botón.'], ''),
    'LAYWALK': ('Recorre las capas una a una para ver qué contiene cada una.', ['Haga clic en cada capa de la lista.'], ''),
    'LAYMRG': ('Junta capas en una sola.', ['Haga clic en un objeto de cada capa a fusionar y Enter.',
                                           'Haga clic en un objeto de la capa de destino.'], ''),
    'LAYDEL': ('Borra una capa y todo lo que contiene.', ['Haga clic en un objeto de la capa.', 'Confirme con S.'], ''),
    # ------------------------------------------------------------------ Bloques
    'BLOCK': ('Agrupa varios objetos en un bloque (una pieza reutilizable: puerta, árbol, mueble).',
              ['Escriba el nombre del bloque y Enter.', 'Haga clic en el punto base (por donde lo tomará al insertarlo).',
               SEL],
              'Dibuje el bloque en la capa 0 para que tome el color de la capa donde se inserte.'),
    'INSERT': ('Coloca un bloque en el dibujo.',
               ['Elija el bloque en la lista.', 'Haga clic donde colocarlo.',
                'Indique escala y rotación (Enter acepta los valores propuestos).'], ''),
    'BEDIT': ('Abre un bloque para editarlo; todas sus copias se actualizan.',
              ['Elija el bloque.', 'Modifíquelo.', 'Escriba BCLOSE para guardar y salir.'], ''),
    'ATTDEF': ('Define un atributo: un dato variable dentro de un bloque (n.º de lote, nombre de recinto).',
               ['Complete etiqueta, mensaje y valor por defecto.', 'Haga clic donde va el texto.',
                'Luego incluya el atributo al crear el bloque.'], ''),
    'EATTEDIT': ('Cambia los valores de atributos de un bloque insertado.', ['Haga clic sobre el bloque.',
                                                                              'Cambie los valores y Aceptar.'], ''),
    'WBLOCK': ('Guarda objetos o un bloque como un dibujo aparte.', [SEL, 'Indique el archivo de destino.'], ''),
    # ------------------------------------------------------------------ Grupos, utilidades, propiedades
    'GROUP': ('Agrupa objetos para designarlos juntos (sin crear un bloque).', [SEL], ''),
    'UNGROUP': ('Deshace un grupo.', ['Haga clic sobre el grupo.'], ''),
    'LIST': ('Muestra todos los datos de un objeto (capa, longitud, área, coordenadas).',
             [SEL, 'Lea el resultado en la línea de comandos (F2 la amplía).'], ''),
    'MEASUREGEOM': ('Mide distancias, radios, ángulos y áreas.',
                    ['Elija qué medir haciendo clic en la opción: Distancia, Radio, Ángulo o Área.', 'Haga clic en los puntos u objeto.',
                     'Lea el resultado abajo. Pulse Esc para salir.'], ''),
    'DIST': ('Mide la distancia entre dos puntos.',
             ['Haga clic en el primer punto.', 'Haga clic en el segundo.', 'Lea la distancia y el ángulo en la línea de comandos.'],
             'Active la referencia a objetos (F3) para medir de extremo a extremo exactos.'),
    'AREA': ('Calcula el área y el perímetro.',
             ['Haga clic en cada vértice del área y pulse Enter,', 'o escriba O y haga clic sobre una polilínea cerrada.'],
             'Con A (Añadir) y S (Sustraer) suma o resta varias áreas.'),
    'ID': ('Muestra las coordenadas de un punto.', ['Haga clic en el punto.'], ''),
    'MASSPROP': ('Muestra área, perímetro, centroide y momentos de inercia de una región.', [SEL], ''),
    'QSELECT': ('Selecciona objetos por sus propiedades (todos los de una capa, color o tipo).',
                ['Elija el tipo de objeto, la propiedad y el valor.', 'Pulse Aceptar: quedan designados.'], ''),
    'SELECTALL': ('Selecciona todos los objetos visibles.', ['Solo pulse el botón (o Ctrl+A).'], ''),
    'SELECTSIMILAR': ('Selecciona todos los objetos parecidos al que señale (misma capa y tipo).', [SEL], ''),
    'QUICKCALC': ('Abre una calculadora que puede tomar medidas del dibujo.', ['Escriba la operación y pulse ='], ''),
    'COUNT': ('Cuenta cuántas veces aparece un bloque.', ['Haga clic sobre un bloque.'], ''),
    'PROPERTIES': ('Muestra la paleta de propiedades del objeto designado, donde puede cambiarlas.',
                   ['Designe un objeto.', 'Cambie el valor en la paleta.'], 'Atajo: Ctrl+1.'),
    'COLOR': ('Elige el color con que se dibujarán los objetos nuevos.', ['Elija el color y pulse Aceptar.'],
              'Lo recomendable es dejar "PorCapa" y dar el color a la capa.'),
    'LINETYPE': ('Carga y elige tipos de línea (trazos, ejes, ocultas).', ['Cargue el tipo y márquelo como actual.'], ''),
    'LWEIGHT': ('Elige el grosor de línea para los objetos nuevos.', ['Elija el grosor y Aceptar.'],
                'Active GLN en la barra de estado para ver los grosores en pantalla.'),
    # ------------------------------------------------------------------ Portapapeles
    'COPYCLIP': ('Copia los objetos designados al portapapeles.', [SEL], 'Atajo: Ctrl+C.'),
    'CUTCLIP': ('Corta los objetos designados al portapapeles.', [SEL], 'Atajo: Ctrl+X.'),
    'PASTECLIP': ('Pega lo que hay en el portapapeles.', ['Haga clic donde colocarlo.'], 'Atajo: Ctrl+V.'),
    'COPYBASE': ('Copia al portapapeles con un punto base elegido por usted.',
                 ['Haga clic en el punto base.', SEL], 'Al pegar, ese punto queda bajo el cursor.'),
    'PASTEORIG': ('Pega en las mismas coordenadas que tenían los objetos copiados.', ['Solo pulse el botón.'], ''),
    'PASTEBLOCK': ('Pega lo copiado como un bloque.', ['Haga clic donde colocarlo.'], ''),
    # ------------------------------------------------------------------ Vista
    'ZOOM': ('Acerca o aleja la vista.', ['Elija una opción: E extensión, V ventana, P previo...'],
             'La rueda del ratón también hace zoom; doble clic en la rueda = ver todo el dibujo.'),
    'ZOOM>E': ('Muestra todo el dibujo en la pantalla.', ['Solo pulse el botón.'], 'Doble clic con la rueda hace lo mismo.'),
    'ZOOM>V': ('Acerca la vista a la zona que encierre con una ventana.', ['Haga clic en una esquina.', 'Haga clic en la opuesta.'], ''),
    'ZOOM>P': ('Vuelve a la vista anterior.', ['Solo pulse el botón.'], ''),
    'ZOOM>T': ('Muestra todo el dibujo y los límites.', ['Solo pulse el botón.'], ''),
    'ZOOM>O': ('Acerca la vista a los objetos que designe.', [SEL], ''),
    'ZOOM>C': ('Centra la vista en un punto.', ['Haga clic en el centro.', 'Indique la altura de la vista.'], ''),
    'ZOOM>D': ('Zoom dinámico: mueva y ajuste un recuadro.', ['Mueva el recuadro y haga clic.'], ''),
    'PAN': ('Desplaza la vista sin cambiar el zoom.', ['Arrastre con el ratón. Esc para salir.'],
            'Más rápido: mantenga pulsada la rueda del ratón y arrastre.'),
    'ISOLATEOBJECTS': ('Deja visibles solo los objetos designados.', [SEL], 'Use "Mostrar todo" para volver.'),
    'HIDEOBJECTS': ('Oculta temporalmente los objetos designados.', [SEL], ''),
    'UNISOLATEOBJECTS': ('Vuelve a mostrar los objetos aislados u ocultos.', ['Solo pulse el botón.'], ''),
    'UCS': ('Cambia el sistema de coordenadas (origen y orientación de los ejes).',
            ['Haga clic en el nuevo origen.', 'Haga clic en un punto del eje X. Enter.'], 'Escriba U (Universal) y Enter para volver al original.'),
    'REGEN': ('Redibuja la pantalla.', ['Solo pulse el botón.'], ''),
    # ------------------------------------------------------------------ Salida y archivo
    'PLOT': ('Imprime o exporta el dibujo a PDF.', ['Elija formato, escala y área.', 'Pulse Aceptar.'], 'Atajo: Ctrl+P.'),
    'EXPORTPDF': ('Exporta el dibujo a PDF.', ['Elija el área y el archivo.'], ''),
    'NEW': ('Crea un dibujo nuevo.', ['Elija dónde guardarlo y el sistema de coordenadas.'],
            'Use un SRC en metros (su UTM local) para que 1 unidad = 1 metro.'),
    'OPEN': ('Abre un dibujo (.gpkg, .dxf o .dwg).', ['Elija el archivo.'], ''),
    'QSAVE': ('Guarda el dibujo.', ['Solo pulse el botón (o Ctrl+S).'], ''),
    'U': ('Deshace la última acción.', ['Pulse el botón o Ctrl+Z.'], ''),
    'UNDO': ('Deshace una o varias acciones.', ['Escriba cuántas acciones deshacer y Enter.'], 'Para deshacer solo una: Ctrl+Z.'),
    'REDO': ('Rehace lo último que deshizo.', ['Pulse el botón o Ctrl+Y.'], ''),
    'OPTIONS': ('Configura QPlaner-CAD: colores, tamaño del cursor, guardado automático.', ['Cambie y pulse Aceptar.'], ''),
    'DSETTINGS': ('Configura las ayudas de dibujo: rejilla, forzado, polar y referencias a objetos.',
                  ['Marque las opciones y pulse Aceptar.'], 'Clic derecho en los botones de la barra de estado abre lo mismo.'),
    'UNITS': ('Define las unidades y la precisión (decimales) del dibujo.', ['Elija y pulse Aceptar.'], ''),
    # ------------------------------------------------------------------ 3D
    'EXTRUDE': ('Da altura a una figura 2D cerrada para convertirla en un volumen.',
                [SEL, 'Escriba la altura y Enter.'], 'Se ve en la vista 3D de QGIS.'),
    'BOX': ('Crea una caja 3D.', ['Haga clic en una esquina.', 'Haga clic en la esquina opuesta.', 'Escriba la altura.'], ''),
}

_FIRST = None


def _first_steps():
    """Primer mensaje real de cada comando (generado de las fuentes en data/primer_paso.json)."""
    global _FIRST
    if _FIRST is None:
        p = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'primer_paso.json')
        try:
            with open(p, encoding='utf-8') as f:
                _FIRST = json.load(f)
        except (OSError, ValueError):
            _FIRST = {}
    return _FIRST


def _first_sentence(text):
    text = re.sub(r'\s+', ' ', text or '').strip()
    m = re.match(r'(.{20,220}?[.!?])(\s|$)', text)
    return m.group(1) if m else text[:200]


def howto(key, cdef=None, entry=None, alias=None):
    """Devuelve (para qué sirve, pasos, consejo) para un comando o 'COMANDO>OPCIÓN'."""
    base = key.split('>')[0]
    if key in HOWTO:
        return HOWTO[key]
    if base in HOWTO and '>' not in key:
        return HOWTO[base]
    what = _first_sentence(entry.text) if entry is not None and entry.text else ''
    status = getattr(cdef, 'status', 'completo')
    typed = alias or base
    if status == 'info':
        return (what, ['Pulse el botón: la línea de comandos explica qué hace en AutoCAD y cómo lograrlo aquí.'],
                'En QPlaner-CAD esta herramienta es solo de referencia: no dibuja.')
    if status == 'qgis':
        return (what, ['Pulse el botón: se abre la herramienta de QGIS que cumple esta función.'], '')
    steps = ['Pulse el botón o escriba %s y Enter.' % typed]
    first = _first_steps().get(base)
    if first:
        txt, opts = first
        s = SEL if txt == 'Designe objetos' and not opts else 'Abajo le pedirá: «%s».' % txt
        if opts:
            s += ' Opciones: %s.' % ', '.join(opts[:6])
        steps.append(s)
    steps.append('Siga los mensajes de la línea de comandos. ' + END)
    return what, steps, (OPT if first and first[1] else '')


def howto_html(key, cdef=None, entry=None, alias=None):
    what, steps, tip = howto(key, cdef, entry, alias)
    h = ''
    if what:
        h += '<p style="margin:2px 0 4px 0">%s</p>' % what
    h += '<b style="color:#6fb3ff">Cómo se usa</b><ol style="margin:2px 0 2px -22px">%s</ol>' % \
         ''.join('<li>%s</li>' % s for s in steps)
    if tip:
        h += '<p style="margin:3px 0 0 0"><span style="color:#ffd84a">💡</span> <i>%s</i></p>' % tip
    return h
