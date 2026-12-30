"""Lecciones del tutorial (paleta Tutorial, comando PRÁCTICA).

Cada lección es un dict:
    title   título que se ve en el selector
    chapter capítulo (agrupa el selector)
    html    texto de la lección
    cmd     comando que lanza el botón «Probar»
    prep    (opcional) ejercicio de práctica: {'scr': guion, 'box': (x0, y0, x1, y1)} en coordenadas locales;
            el tutorial lo traslada a una zona libre a la derecha del dibujo, lo ejecuta y encuadra esa zona.
            Con 'file': (nombre, texto) además escribe ese guion de ejemplo en la carpeta de dibujos.
"""

KEY = '<b style="color:#6fb3ff">%s</b>'
TIP = '<p style="margin:6px 0 0 0"><b style="color:#ffd84a">💡 Consejo:</b> %s</p>'


def k(text):
    """Lo que el usuario escribe o pulsa, resaltado."""
    return KEY % text


def lesson(para, pasos, resultado='', variantes=None, consejo='', ejercicio=True):
    h = '<p style="margin:2px 0 6px 0"><b>Para qué sirve:</b> %s</p>' % para
    if ejercicio:
        h += ('<p style="margin:0 0 6px 0; color:#9fb0c0">Pulse <b>Preparar ejercicio</b>: se dibuja la práctica en '
              'una zona libre a la derecha de su dibujo y la vista se mueve hasta allí.</p>')
    h += '<b style="color:#6fb3ff">Paso a paso</b><ol style="margin:2px 0 4px -18px">%s</ol>' % \
         ''.join('<li style="margin-bottom:3px">%s</li>' % p for p in pasos)
    if resultado:
        h += '<p style="margin:4px 0 0 0"><b style="color:#7fd67f">✔ Debería ver:</b> %s</p>' % resultado
    for titulo, pv in (variantes or []):
        h += '<p style="margin:8px 0 0 0"><b style="color:#6fb3ff">%s</b></p><ol style="margin:2px 0 4px -18px">%s</ol>' % \
             (titulo, ''.join('<li style="margin-bottom:3px">%s</li>' % p for p in pv))
    if consejo:
        h += TIP % consejo
    h += ('<p style="margin:8px 0 0 0; color:#9fb0c0">Si algo sale mal: %s cancela lo que está haciendo y %s + %s '
          'deshace el último paso. Puede repetir el ejercicio las veces que quiera.</p>' % (k('Esc'), k('U'), k('Intro')))
    return h


I = k('Intro')   # se usa mucho

BASICS = [
    ('1. La línea de comandos',
     'Todo se puede hacer escribiendo, igual que en AutoCAD. Escriba <b>L</b> y pulse <b>Intro</b> (o Espacio) para '
     'LINEA. Haga clic en dos puntos. Pulse <b>Intro</b> para terminar. Pulse <b>Intro</b> otra vez en "Comando:" '
     'para repetir el último comando. <b>Esc</b> cancela.', 'LINE'),
    ('2. Coordenadas',
     'Mientras LINEA pide un punto escriba <b>0,0</b> Intro, luego <b>@100,0</b> (relativa) Intro, luego '
     '<b>@50&lt;90</b> (polar: distancia&lt;ángulo) Intro. Con la entrada dinámica (F12) basta mover el ratón en una '
     'dirección y escribir la distancia.', 'LINE'),
    ('3. Ayudas: orto, polar y referencias',
     '<b>F8</b> orto, <b>F10</b> polar, <b>F3</b> referencias a objetos, <b>F11</b> rastreo, <b>F9</b> forzcursor, '
     '<b>F7</b> rejilla. Mayús + clic derecho abre el menú de referencias de una sola vez (FIN, MED, CEN, INT...). '
     'También puede escribir FIN, MED, CEN... cuando se pide un punto.', 'DSETTINGS'),
    ('4. Seleccionar como en AutoCAD',
     'Clic sobre objetos. Ventana de izquierda a derecha (azul) = solo lo que queda dentro. De derecha a izquierda '
     '(verde, captura) = todo lo que toca. Mayús + clic quita de la selección. En "Designe objetos" puede escribir '
     'T (todo), U (último), P (previo), PV/PC (polígono), B (borde). El área también puede ser un lazo, un polígono o '
     'un círculo (lección 40).', 'SELECT'),
    ('5. Modificar',
     'Pruebe DESPLAZA (M), COPIA (CO), GIRA (RO), ESCALA (SC), SIMETRIA (MI), DESFASE (O), RECORTA (TR), ALARGA (EX), '
     'EMPALME (F), CHAFLAN (CHA), MATRIZ (AR). Con objetos seleccionados aparecen los pinzamientos azules: clic en uno '
     '(se vuelve rojo) y Espacio cambia entre Estirar, Desplazar, Girar, Escala y Simetría.', 'MOVE'),
    ('6. Capas',
     'CAPA (LA) abre el administrador de capas. La lista de la cinta cambia la capa actual o, con objetos '
     'seleccionados, mueve esos objetos a la capa elegida. Las propiedades "PorCapa" toman el color, tipo de línea y '
     'grosor de la capa.', 'LAYER'),
    ('7. Texto y cotas',
     'TEXTO (DT) y TEXTOM (T/MT). Cotas: COTA (DIM) detecta el tipo según el objeto; ACOTAL (DLI), ACOTALI (DAL), '
     'ACOTARADIO (DRA), ACOTAANG (DAN). Doble clic sobre un texto lo corrige (lección 38). El tamaño se controla con ESTILOCOTA (D) y DIMSCALE.', 'DIM'),
    ('8. Bloques',
     'BLOQUE (B) crea una definición; INSERT (I) la coloca; ATTDEF añade atributos; BEDIT edita la definición y '
     'actualiza todas las inserciones.', 'BLOCK'),
    ('9. Trazar',
     'TRAZAR (PLOT, Ctrl+P) genera PDF/PNG/SVG con escala, papel, cajetín, norte, escala gráfica, simbología y monochrome.ctb. PUBLICAR genera varias '
     'láminas en un PDF.', 'PLOT'),
    ('10. Dónde está cada cosa',
     'F1 abre esta ayuda con buscador: cada herramienta de la guía de AutoCAD aparece con su comando, su alias y el '
     'estado en QPlans-CAD (completo, parcial, equivalente QGIS o solo referencia).', 'HELP'),
]

_lotes = ''.join('RECTANG %d,0 %d,6\nTEXT %g,2.8 0.5 0 Lote #\n\n' % (i * 4, i * 4 + 4, i * 4 + 0.6) for i in range(6))

_MESAS = """; Guion de ejemplo de QPlans-CAD. Cada espacio o salto de línea es un Intro; lo que sigue a ; es un comentario.
; Una mesa redonda con 8 sillas mirando al centro
CIRCLE 0,0 0.6
RECTANG 1,-0.2 1.4,0.2
ARRAYPOLAR U

0,0 8 360 S
; Otra mesa igual 4 m a la derecha, copiando todo lo último que se dibujó
COPY V -1.5,-1.5 1.5,1.5

0,0 4,0

; Una fila de 15 estacionamientos de 2.5 x 5 m: 5 columnas y 3 filas
RECTANG 10,0 12.5,5
ARRAYRECT U

COL 5 2.5
F 3 5
SAL
"""

SAVE_TIME = [
    dict(title='11. Copiar muchas veces', cmd='COPY',
         prep={'scr': 'CIRCLE 0,0 0.4\nLINE 0,-1.5 30,-1.5\n\nLINE 0,-2 0,-1\n\nLINE 30,-2 30,-1\n\n',
               'box': (-3, -6, 33, 6)},
         html=lesson(
             'hacer muchas copias de algo (postes, árboles, sillas) sin volver a dibujarlo. En QPlans-CAD '
             '%s copia <b>siempre varias veces</b>: cada clic deja una copia nueva.' % k('COPIA'),
             ['Escriba %s y pulse %s.' % (k('CO'), I),
              'Haga clic en el <b>círculo</b> (el poste) y pulse %s para terminar de designar.' % I,
              'Le pide el <b>punto base</b>: escriba %s, pulse %s y haga clic en el borde del círculo. Así el punto base '
              'es su centro exacto.' % (k('CEN'), I),
              'Mueva el ratón: el círculo lo sigue. Haga clic en tres o cuatro lugares: cada clic es una copia.',
              'Pulse %s para terminar.' % I],
             'el poste original y una copia en cada lugar donde hizo clic.',
             [('Variante A: seis postes, uno cada 5 m (opción Matriz)',
               ['%s, clic en el círculo original, %s, %s %s y clic en su borde.' % (k('CO'), I, k('CEN'), I),
                'Escriba %s (Matriz) y %s.' % (k('M'), I),
                'Número de elementos: %s %s (cuenta el original).' % (k('6'), I),
                'Escriba %s y %s: es la distancia entre <b>cada</b> poste.' % (k('@5,0'), I)]),
              ('Variante B: seis postes repartidos en 30 m (opción Ajustar)',
               ['Igual que la variante A hasta el número de elementos (%s).' % k('6'),
                'Escriba %s (Ajustar) y %s.' % (k('A'), I),
                'Escriba %s y %s: el <b>último</b> poste queda 30 m a la derecha, a la altura de la marca final '
                'de la línea guía, y los demás se reparten a distancias iguales (cada 6 m).' % (k('@30,0'), I)])],
             'Pulse %s en «Comando:» y se repite el último comando. Para copiar a una distancia exacta sin hacer clic, '
             'escriba la distancia como %s (relativa) cuando pide el segundo punto.' % (I, k('@5,0')))),

    dict(title='12. Copiar al mover, girar o escalar', cmd='ROTATE',
         prep={'scr': 'RECTANG 0,0 1,0.6\n', 'box': (-4, -3, 6, 4)},
         html=lesson(
             'dejar copias mientras arrastra un objeto con sus pinzamientos (los cuadros azules), y girar o escalar '
             'una copia sin tocar el original.',
             ['Sin ningún comando activo, haga clic en el rectángulo (la silla): aparecen cuadros azules.',
              'Haga clic en uno de los cuadros azules: se vuelve rojo.',
              'Pulse %s varias veces hasta leer <b>** DESPLAZAR **</b> en la línea de comandos.' % k('Espacio'),
              'Escriba %s y pulse %s: ahora dice <b>(Varias copias)</b>.' % (k('C'), I),
              'Haga clic en tres lugares: cada clic deja una copia.',
              'Pulse %s dos veces para salir.' % k('Esc')],
             'la silla original y tres copias.',
             [('Girar una copia (GIRA › Copia)',
               ['Escriba %s %s, clic en una silla y %s.' % (k('RO'), I, I),
                'Punto base: %s %s y clic en una esquina de la silla.' % (k('FIN'), I),
                'Escriba %s (Copia) %s y luego %s %s (grados).' % (k('C'), I, k('90'), I)]),
              ('Escalar una copia (ESCALA › Copia)',
               ['%s %s, clic en una silla, %s, clic en una esquina, %s %s y %s %s: una copia al doble de tamaño.'
                % (k('SC'), I, I, k('C'), I, k('2'), I)])],
             'Con el clic derecho sobre un pinzamiento rojo aparece un menú con los modos y la opción «Copiar (varias)».')),

    dict(title='13. Paralelas a una distancia (DESFASE)', cmd='OFFSET',
         prep={'scr': 'PLINE 0,5 15,5 25,12 45,12\n\n', 'box': (-3, -2, 48, 19)},
         html=lesson(
             'dibujar paralelas a una distancia exacta: bordes de calle, muros, veredas, curvas de nivel.',
             ['Escriba %s y %s.' % (k('O'), I),
              'Distancia de desfase: %s %s.' % (k('3'), I),
              'Haga clic en la polilínea (el eje).',
              'Haga clic <b>por encima</b> de ella: aparece la paralela a 3 m.',
              'Vuelva a hacer clic en el eje y luego <b>por debajo</b>.',
              'Pulse %s para terminar.' % I],
             'una calle de 6 m de ancho: el eje y un borde a cada lado.',
             [('Paralela que pasa por un punto',
               ['%s %s, escriba %s (Punto a atravesar) %s.' % (k('O'), I, k('P'), I),
                'Clic en el eje y clic en el punto por donde debe pasar la paralela.'])],
             'La distancia queda guardada: la próxima vez basta con pulsar %s para aceptarla.' % I)),

    dict(title='14. Matriz rectangular: estacionamientos', cmd='ARRAYRECT',
         prep={'scr': 'RECTANG 0,0 2.5,5\n', 'box': (-3, -3, 30, 15)},
         html=lesson(
             'repetir un objeto en <b>filas y columnas</b> a distancias exactas: estacionamientos, pilares, butacas.',
             ['Escriba %s y %s.' % (k('AR'), I),
              'Haga clic en el rectángulo (un estacionamiento de 2,5 × 5 m) y %s. Aparece una vista previa de 4 × 3.' % I,
              'Escriba %s %s. Número de columnas: %s %s. Distancia entre columnas: %s %s.' % (
                  k('COL'), I, k('10'), I, k('2.5'), I),
              'Escriba %s %s. Número de filas: %s %s. Distancia entre filas: %s %s (5 m del estacionamiento + 6 m de '
              'pasillo).' % (k('F'), I, k('2'), I, k('11'), I),
              'Pulse %s para terminar.' % I],
             '20 estacionamientos en dos filas enfrentadas con un pasillo de 6 m. Haga clic en cualquiera: se '
             'selecciona toda la matriz, porque es <b>asociativa</b> (lección 17).',
             consejo='Las distancias negativas hacen crecer la matriz hacia la izquierda o hacia abajo.')),

    dict(title='15. Matriz polar: copias en círculo', cmd='ARRAYPOLAR',
         prep={'scr': 'CIRCLE 0,0 0.8\nRECTANG 1,-0.25 1.5,0.25\n', 'box': (-4, -4, 4, 4)},
         html=lesson(
             'repetir un objeto <b>alrededor de un centro</b>: sillas alrededor de una mesa, pernos de una brida, '
             'árboles en una rotonda.',
             ['Escriba %s y %s.' % (k('MATRIZPOLAR'), I),
              'Haga clic en el rectángulo pequeño (la silla) y %s.' % I,
              'Punto central: escriba %s, %s y haga clic en el borde de la mesa redonda.' % (k('CEN'), I),
              'Número de elementos: %s %s (cuenta la silla original).' % (k('8'), I),
              'Ángulo de relleno: pulse %s para aceptar 360 (el círculo completo).' % I,
              '¿Girar los elementos? Pulse %s (Sí): cada silla mira hacia la mesa.' % I],
             'ocho sillas, una cada 45°, alrededor de la mesa.',
             [('Variante: media mesa (5 sillas en 180°)',
               ['Pulse %s %s para deshacer la matriz.' % (k('U'), I),
                'Repita los pasos, pero con %s elementos y un ángulo de relleno de %s.' % (k('5'), k('180')),
                'La primera y la última silla quedan en los extremos del arco: una cada 45°.']),
              ('Variante: sin girar',
               ['Responda %s a «¿Girar los elementos?»: todas las copias conservan su orientación (útil con textos).'
                % k('N')])],
             'Ángulo positivo = sentido antihorario; negativo (%s) = horario.' % k('-180'))),

    dict(title='16. Matriz a lo largo de una curva', cmd='ARRAYPATH',
         prep={'scr': 'PLINE 0,0 15,0 30,8 45,8\n\nCIRCLE 0,10 1\n', 'box': (-3, -4, 48, 14)},
         html=lesson(
             'repartir objetos <b>siguiendo una línea o curva</b>: árboles o postes a lo largo de una calle.',
             ['Escriba %s y %s.' % (k('MATRIZTRAYECTORIA'), I),
              'Haga clic en el círculo (el árbol) y %s.' % I,
              'Haga clic en la polilínea (la calle).',
              'Método: pulse %s para aceptar <b>Medir</b> (una distancia fija entre elementos).' % I,
              'Distancia entre elementos: %s %s.' % (k('6'), I),
              '¿Alinear con la trayectoria? Pulse %s (Sí).' % I],
             'un árbol cada 6 m a lo largo de toda la calle. El árbol original se trasladó al <b>inicio</b> de la '
             'curva: es normal, la matriz empieza ahí.',
             [('Variante: un número fijo de árboles de punta a punta',
               ['%s %s para deshacer. Repita, y en Método escriba %s (Dividir) %s y luego %s %s.'
                % (k('U'), I, k('D'), I, k('8'), I)])],
             'Si después modifica la curva (por ejemplo, con sus pinzamientos), los árboles la siguen.')),

    dict(title='17. Cambiar todas las copias a la vez', cmd='ARRAYEDIT',
         prep={'scr': 'RECTANG 0,0 2.5,5\nARRAYRECT U\n\nCOL 5 2.5\nF 1 5\nSAL\n', 'box': (-3, -3, 25, 8)},
         html=lesson(
             'corregir una matriz entera sin borrarla: cambiar cuántas copias hay, sus distancias, o la forma de '
             'todas modificando solo el original.',
             ['Haga clic en cualquier estacionamiento: se selecciona la matriz completa. Pulse %s.' % k('Esc'),
              'Escriba %s %s y haga clic en la matriz.' % (k('EDITARMATRIZ'), I),
              'Columnas: %s %s. Filas: %s (acepta 1). Distancias: %s %s (acepta las actuales).' % (k('8'), I, I, I, I),
              'Ahora son 8. Haga clic en el estacionamiento de la <b>izquierda</b> (el original), luego en su '
              'pinzamiento de la esquina superior derecha, y súbalo un poco: <b>todas</b> las copias cambian igual.',
              'Pulse %s.' % k('Esc')],
             'ocho estacionamientos que cambiaron de forma todos juntos.',
             [('Separar la matriz en objetos sueltos',
               ['Escriba %s (Descomponer) %s, clic en la matriz y %s. Desde ahí cada copia es independiente.'
                % (k('X'), I, I)])],
             'Si prefiere que las matrices nuevas sean siempre copias sueltas, escriba %s.'
             % k('MODIVAR ARRAYASSOCIATIVITY 0'))),

    dict(title='18. Repartir marcas sobre una línea', cmd='DIVIDE',
         prep={'scr': 'LINE 0,0 50,0\n\nSETVAR PDMODE 3\n', 'box': (-3, -6, 53, 6)},
         html=lesson(
             'marcar una línea en partes iguales o cada cierta distancia, con puntos o con un bloque (postes, '
             'estacas, cámaras).',
             ['Escriba %s y %s, y haga clic en la línea (mide 50 m).' % (k('DIVIDE'), I),
              'Número de segmentos: %s %s.' % (k('5'), I),
              'Aparecen 4 marcas en X: la línea quedó en 5 tramos de 10 m.',
              'Ahora %s %s y haga clic en la línea <b>cerca de su extremo izquierdo</b> (desde ahí empieza a medir).'
              % (k('GRADUA'), I),
              'Longitud de segmento: %s %s.' % (k('12'), I)],
             'marcas cada 10 m (DIVIDE) y otras cada 12 m desde la izquierda (GRADUA).',
             [('Con un bloque en lugar de puntos',
               ['Si tiene un bloque (lección 8), en el número de segmentos o en la longitud escriba %s (Bloque) %s, '
                'el nombre del bloque y luego el número o la distancia. Cada marca es una inserción del bloque.'
                % (k('B'), I)])],
             'El aspecto de los puntos se cambia con %s.' % k('DDPTYPE'))),

    dict(title='19. Ver áreas al instante', cmd='PROPERTIES',
         prep={'scr': 'RECTANG 0,0 5,4\nRECTANG 5,0 8,4\n', 'box': (-2, -2, 10, 6)},
         html=lesson(
             'saber el área y el perímetro de algo sin ejecutar ningún comando de medición.',
             ['Pulse %s: se abre la paleta Propiedades.' % k('Ctrl+1'),
              'Haga clic en el rectángulo de la izquierda. En la paleta lea <b>Área</b> (20 m²) y <b>Longitud</b> '
              '(18 m: en un objeto cerrado es su perímetro).',
              'Sin soltar nada, haga clic también en el de la derecha. La paleta muestra <b>Área total (2 cerrados)</b>: '
              '32 m².',
              'Pulse %s.' % k('Esc'),
              'Escriba %s %s, haga clic en un rectángulo y %s: la ventana de historial muestra todos sus datos '
              '(vértices, área, perímetro, capa...).' % (k('LI'), I, I)],
             'el área de cada objeto y la suma de todos los seleccionados.',
             consejo='Para sumar todos los recintos de una capa: selecciónelos con %s y mire el total en la paleta.'
             % k('SELSIMILAR'))),

    dict(title='20. Sumar y restar superficies (AREA)', cmd='AREA',
         prep={'scr': 'RECTANG 0,0 12,8\nRECTANG 4,3 7,6\n', 'box': (-2, -2, 14, 10)},
         html=lesson(
             'calcular una superficie neta: por ejemplo, un departamento (12 × 8 m) menos su patio de luz (3 × 3 m).',
             ['Escriba %s y %s.' % (k('AREA'), I),
              'Escriba %s (Añadir área) %s. La línea de comandos dice (modo AÑADIR).' % (k('A'), I),
              'Escriba %s (Objeto) %s y haga clic en el rectángulo <b>grande</b>: «Área total = 96 m²».' % (k('O'), I),
              'Pulse %s para dejar de añadir objetos.' % I,
              'Escriba %s (Restar área) %s, luego %s %s y haga clic en el rectángulo <b>pequeño</b>.' % (
                  k('R'), I, k('O'), I),
              'Pulse %s dos veces para terminar.' % I],
             '«Área total = 87 m²» (96 − 9).',
             [('Medir haciendo clic en las esquinas',
               ['%s %s y haga clic en cada esquina de una superficie; %s al terminar. Sirve para zonas que no están '
                'dibujadas como un objeto cerrado.' % (k('AREA'), I, I)])],
             'Dentro del modo Añadir puede designar varios objetos seguidos: cada clic suma uno más.')),

    dict(title='21. Medir recintos con un clic', cmd='MEASUREGEOM',
         prep={'scr': 'LINE 0,0 10,0 10,6 0,6 C\nLINE 6,0 6,6\n\n', 'box': (-2, -2, 12, 8)},
         html=lesson(
             'medir habitaciones dibujadas con <b>líneas sueltas</b> (no polilíneas cerradas), solo haciendo clic '
             'dentro de ellas.',
             ['Escriba %s y %s.' % (k('MEA'), I),
              'Escriba %s (Rápido) %s, o haga clic en [Rápido] en la línea de comandos.' % (k('R'), I),
              'Haga clic <b>dentro</b> del recinto de la izquierda: se resalta y aparece «Área = 36 m², Perímetro = 24 m».',
              'Haga clic dentro del de la derecha: 24 m².',
              'Pulse %s para terminar.' % I],
             'el área y el perímetro de cada recinto, aunque esté formado por líneas sueltas.',
             [('Convertir el recinto en una polilínea cerrada',
               ['%s %s y clic dentro del recinto: se crea su contorno como polilínea cerrada, para etiquetarlo o '
                'sombrearlo.' % (k('CONTORNO'), I)])],
             'Es la manera más rápida de revisar todas las superficies de una planta.')),

    dict(title='22. Etiquetas de superficie que se actualizan solas', cmd='FIELD',
         prep={'scr': 'RECTANG 0,0 6,4\nTEXT 3,2.6 0.4 0 Estar\n\n', 'box': (-2, -2, 8, 6)},
         html=lesson(
             'escribir en el plano la superficie de un recinto, <b>enlazada</b> a él: si el recinto cambia, el texto '
             'cambia solo.',
             ['Escriba %s y %s.' % (k('CAMPO'), I),
              'Tipo de campo: escriba %s %s.' % (k('AREA'), I),
              'Haga clic en el borde del rectángulo.',
              'Haga clic debajo de la palabra «Estar»: ahí va la etiqueta.',
              'Texto antes del campo: escriba %s (con el espacio final) y %s.' % (k('Sup. = '), I),
              '¿Mostrar la unidad? Pulse %s (Sí).' % I],
             'el texto «Sup. = 24 m²».',
             [('Compruebe que se actualiza sola',
               ['Haga clic en el rectángulo, luego en su pinzamiento de la esquina superior derecha, y llévelo más '
                'arriba y a la derecha.',
                'La etiqueta cambia sola al soltar. Con %s %s vuelven juntos el recinto y la etiqueta.' % (k('U'), I)])],
             'Con %s también se insertan el perímetro, la longitud, la fecha o el nombre del archivo (útil en '
             'cajetines).' % k('CAMPO'))),

    dict(title='23. Cuadro de superficies automático', cmd='AREATABLE',
         prep={'scr': 'RECTANG 0,0 5,4\nRECTANG 5,0 8,4\nRECTANG 0,4 8,7\n'
                      'TEXT 1.6,2 0.35 0 Dormitorio\n\nTEXT 6,2 0.35 0 Baño\n\nTEXT 3.4,5.6 0.35 0 Estar\n\n',
               'box': (-2, -3, 26, 9)},
         html=lesson(
             'medir todos los recintos de una planta de una vez: cada uno recibe una etiqueta con su superficie y se '
             'arma la tabla con el total.',
             ['Escriba %s y %s (también está en la cinta: Inicio › Utilidades › Cuadro de superficies).'
              % (k('CUADROSUPERFICIES'), I),
              'Pulse %s para elegir <b>Objetos</b>.' % I,
              'Dibuje una ventana <b>de izquierda a derecha</b> que encierre toda la planta y pulse %s.' % I,
              '¿Poner etiquetas? Pulse %s (Sí).' % I,
              'Haga clic a la derecha de la planta: ahí va la tabla.'],
             'cada recinto con su superficie debajo de su nombre, y la tabla «Cuadro de superficies» con Dormitorio '
             '20 m², Baño 12 m², Estar 24 m² y TOTAL 56 m². Los nombres se toman de los textos que hay dentro de cada '
             'recinto.',
             [('Si la planta está dibujada con líneas sueltas',
               ['En el paso 2 escriba %s (Interior) %s y haga clic dentro de cada recinto; %s al terminar. Se crea el '
                'contorno de cada uno y el resto es igual.' % (k('I'), I, I)])],
             'Las etiquetas se actualizan solas. La tabla no: si cambia un recinto, bórrela y vuelva a crearla, o '
             'corrija la celda con %s (el TOTAL es una fórmula y se recalcula).' % k('EDITTABLA'))),

    dict(title='24. Numerar lotes, cámaras o estacionamientos', cmd='TCOUNT',
         prep={'scr': _lotes, 'box': (-2, -2, 26, 8)},
         html=lesson(
             'numerar muchos textos en orden de una sola vez, en lugar de escribir cada número.',
             ['Escriba %s y %s.' % (k('NUMERARTEXTO'), I),
              'Dibuje una ventana sobre los seis lotes y pulse %s (solo se toman los textos).' % I,
              'Ordenar por: escriba %s %s (de izquierda a derecha).' % (k('X'), I),
              'Número inicial, incremento: pulse %s para aceptar 1,1.' % I,
              'Colocar numeración: escriba %s (Buscar y reemplazar) %s.' % (k('B'), I),
              'Texto que se reemplaza: escriba %s y %s.' % (k('#'), I)],
             '«Lote 1», «Lote 2»... «Lote 6», de izquierda a derecha.',
             [('Contar bloques',
               ['%s %s lista cuántas inserciones hay de cada bloque; con la opción %s inserta la tabla de recuento.'
                % (k('CONTAR'), I, k('T'))])],
             'Para empezar en 101 de 1 en 1, responda %s en el número inicial.' % k('101,1'))),

    dict(title='25. Parámetros: medidas con nombre', cmd='PARAMETERS',
         html=lesson(
             'guardar medidas con nombre (ancho, largo, pasillo) y usarlas al dibujar, en vez de recordar números.',
             ['Escriba %s y %s.' % (k('PAR'), I),
              'Escriba %s (Nuevo) %s, el nombre %s %s y el valor %s %s.' % (k('N'), I, k('ancho'), I, k('2.5'), I),
              'Otra vez: %s %s, %s %s, %s %s. Pulse %s para salir.' % (k('N'), I, k('largo'), I, k('5'), I, I),
              'Escriba %s %s, haga clic en un punto vacío y escriba %s %s.' % (k('RECTANG'), I, k('@ancho,largo'), I)],
             'un rectángulo de 2,5 × 5 m dibujado con los nombres.',
             consejo='Los nombres sirven en cualquier número: %s en una matriz, %s en una distancia...'
             % (k('COL 10 ancho'), k('largo*2')), ejercicio=False)),

    dict(title='26. Grabar y repetir una secuencia (macro)', cmd='ACTRECORD',
         html=lesson(
             'grabar una serie de comandos mientras trabaja y repetirla después con un solo comando.',
             ['Escriba %s y %s: aparece la marca de grabación en la barra de estado.' % (k('GRABARACCION'), I),
              'Dibuje algo, por ejemplo: %s %s, clic en un punto, %s %s.' % (k('C'), I, k('1'), I),
              'Escriba %s %s y póngale nombre: %s %s.' % (k('DETENERACCION'), I, k('Circulo1'), I),
              'Para repetirla: %s %s, %s (Reproducir) y el nombre %s %s.' % (
                  k('REPRODUCIRACCION'), I, I, k('Circulo1'), I)],
             'el mismo círculo dibujado de nuevo, en el mismo lugar.',
             [('Guardarla como guion para editarla',
               ['%s %s, escriba %s (Exportar), el nombre, y elija dónde guardar el .scr.'
                % (k('REPRODUCIRACCION'), I, k('E'))])],
             'Los clics se graban como coordenadas: la macro repite el trabajo en los mismos puntos. Para que sirva en '
             'otro lugar, expórtela y cambie las coordenadas en el guion (lección 27).', ejercicio=False)),

    dict(title='27. Guiones: dibujar escribiendo un archivo', cmd='SCRIPT',
         prep={'scr': '', 'box': (-3, -3, 25, 17), 'file': ('ejemplo_mesas.scr', _MESAS)},
         html=lesson(
             'hacer trabajos repetitivos escribiéndolos una vez en un archivo de texto (.scr) que QPlans-CAD ejecuta '
             'solo, como en AutoCAD.',
             ['Pulse <b>Preparar ejercicio</b>: se guarda el guion de ejemplo <b>ejemplo_mesas.scr</b> en su carpeta '
              'de dibujos (la ruta aparece en la línea de comandos) y la vista se mueve a una zona libre.',
              'Escriba %s %s y elija <b>ejemplo_mesas.scr</b>.' % (k('GUION'), I),
              'Mire cómo se dibuja solo: dos mesas con 8 sillas y 15 estacionamientos.',
              'Abra el archivo con el Bloc de notas para ver cómo está escrito.'],
             'las mesas y los estacionamientos dibujados sin un solo clic.',
             [('Reglas para escribir un guion',
               ['Cada <b>espacio</b> o <b>salto de línea</b> es un %s. Una línea vacía es un %s: termina el comando '
                'o repite el último. Cuente bien los %s.' % (I, I, I),
                'Lo que va después de %s es un comentario.' % k(';'),
                'Los objetos se designan con %s (último), %s (todo), %s (previo), una ventana (%s y dos esquinas) o '
                'un punto sobre el objeto.' % (k('U'), k('T'), k('P'), k('V')),
                '%s detiene el guion. Más detalles en el capítulo AUTOMATIZACION.md del manual.' % k('Esc')])],
             'Python va más allá: %s abre la consola, y %s carga archivos .py con comandos nuevos.'
             % (k('CONSOLA'), k('CARGAAPL')))),
]

# ------------------------------------------------------------------ planos de vivienda y estructura
# Cada ejercicio fija el espesor y la justificación: así da lo mismo lo que el alumno haya usado antes.
_CASA = 'MURO E 0.15 J C 0,0 8,0 8,6 0,6 C\n'
_PLANTA = _CASA + 'TABIQUE E 0.1 J C 4,0 4,6\n\n'
_VANOS = (_PLANTA + 'PUERTA A 0.8 AL 2 T A 4,3 3,2.8 A 0.9 2,0 1.7,1\n\n'
          'VENTANA A 1.5 AL 1.2 AN 0.9 T C 0,3 8,3 A 1 6,6\n\n')
_ORTO = 'Si el tramo sale torcido, pulse %s (ORTO) y siga.' % k('F8')

DWELLING = [
    dict(title='28. Muros y tabiques que se unen solos', cmd='PARTITION',
         prep={'scr': _CASA, 'box': (-2, -2, 10, 8)},
         html=lesson(
             'levantar la planta de una vivienda: los encuentros en L, en T y en cruz quedan limpios sin recortar nada.',
             ['El ejercicio trae los muros exteriores: 8 × 6 m, de 15 cm. Escriba %s y %s.' % (k('TABIQUE'), I),
              'Haga clic sobre el <b>muro de arriba</b>, hacia la mitad.',
              'Haga clic sobre el <b>muro de abajo</b>, justo enfrente. ' + _ORTO,
              'Pulse %s: el tabique llega a la cara de los dos muros.' % I,
              'Escriba otra vez %s %s: clic sobre el tabique, a media altura, clic sobre el <b>muro de la derecha</b> y %s.'
              % (k('TABIQUE'), I, I)],
             'tres habitaciones separadas por tabiques de 10 cm, sin líneas que se crucen en los encuentros.',
             [('Corregir la planta',
               ['Escriba %s %s, clic en el segundo tabique, %s, clic en cualquier punto y escriba %s %s: sube un metro y los '
                'encuentros se rehacen solos.' % (k('DESPLAZA'), I, I, k('@0,1'), I),
                'El pinzamiento del centro de un tramo lo curva; los de las puntas lo alargan.',
                'Para cambiar un espesor, doble clic sobre el muro, %s %s, el valor nuevo %s y %s.' % (k('E'), I, I, I),
                'Si borra un tabique, el muro se cierra donde él llegaba.']),
              ('Planos hechos antes o importados',
               ['Escriba %s %s: une de una vez los encuentros de todos los muros que haya.' % (k('UNIRMUROS'), I)])],
             'Orden de los encuentros: el hormigón manda sobre el muro, y el muro sobre el tabique.')),

    dict(title='29. Puertas y ventanas en el muro', cmd='DOOR',
         prep={'scr': _PLANTA, 'box': (-2, -2, 10, 8)},
         html=lesson(
             'poner puertas y ventanas con un clic: toman el espesor del muro, lo abren y lo siguen cuando se mueve.',
             ['Escriba %s y %s.' % (k('PUERTA'), I),
              'Escriba %s %s y %s %s: ancho de 80 cm.' % (k('A'), I, k('0.8'), I),
              'Haga clic sobre el <b>tabique</b> del centro.',
              'Mueva el ratón: la hoja lo sigue. Haga clic <b>a la izquierda</b>, cerca de donde quiere la bisagra.',
              'Para la entrada: %s %s, %s %s, clic sobre el <b>muro de abajo</b> y clic hacia <b>adentro</b>. Pulse %s.'
              % (k('A'), I, k('0.9'), I, I),
              'Escriba %s %s, luego %s %s y %s %s.' % (k('VENTANA'), I, k('A'), I, k('1.5'), I),
              'Haga clic sobre el <b>muro de la izquierda</b> y sobre el <b>de la derecha</b>. Pulse %s.' % I],
             'dos puertas con su giro y dos ventanas; el muro queda abierto justo en cada una y el rótulo dice sus medidas.',
             [('Mover, cambiar y borrar',
               ['Haga clic en una puerta y arrastre el pinzamiento de su centro: se desliza por el muro.',
                'Doble clic sobre ella: %s cambia el ancho, %s el tipo, %s el lado y %s la bisagra.'
                % (k('A'), k('T'), k('L'), k('MA')),
                'Bórrela con %s: el muro se cierra solo.' % k('Supr')]),
              ('Otros tipos',
               ['Dentro de %s, %s %s ofrece Abatir, Doble hoja, Vaivén, Corredera, Embutida y Plegable.'
                % (k('PUERTA'), k('T'), I),
                'Dentro de %s: Corredera, Fija, Abatir y Proyectante.' % k('VENTANA'),
                '%s %s abre un paso sin puerta.' % (k('VANO'), I)])],
             'Si dice «No cabe», en ese tramo no queda muro libre: haga clic más lejos de la esquina o reduzca el ancho.')),

    dict(title='30. Cuadro de puertas y ventanas', cmd='OPENINGTABLE',
         prep={'scr': _VANOS, 'box': (-2, -2, 22, 8)},
         html=lesson(
             'marcar las puertas y ventanas del plano (P1, V1...) y armar el cuadro con sus medidas y cantidades.',
             ['Escriba %s y %s.' % (k('CUADROVANOS'), I),
              'Escriba %s (Designar) %s, dibuje una ventana <b>de izquierda a derecha</b> que encierre la planta y pulse %s.'
              % (k('D'), I, I),
              'Marcas: pulse %s (Conservar las puestas). Las que no tienen marca se numeran solas.' % I,
              'Haga clic a la derecha de la planta: ahí va el cuadro.'],
             'las marcas P1, P2, V1 y V2 en el plano, y el cuadro con P1 (0.8 × 2), P2 (0.9 × 2), V1 (1 × 1.2), '
             'V2 (1.5 × 1.2, cantidad 2) y TOTAL 5.',
             [('Poner usted la marca',
               ['Al colocar la puerta, o con doble clic sobre ella: %s %s, por ejemplo %s %s. El cuadro la respeta y '
                'se la pone también a las iguales.' % (k('M'), I, k('P10'), I)])],
             'Sin otras plantas en el dibujo basta %s en «Qué incluir». El cuadro se '
             'actualiza solo: agregue o borre una ventana y mire la cantidad y el total.' % I)),

    dict(title='31. Recintos con su superficie', cmd='ROOM',
         prep={'scr': _VANOS, 'box': (-2, -2, 22, 8)},
         html=lesson(
             'escribir el nombre y la superficie útil de cada recinto, medida entre las caras interiores de los muros.',
             ['Escriba %s y %s.' % (k('RECINTO'), I),
              'Haga clic dentro de la habitación de la izquierda, escriba %s y %s.' % (k('DORMITORIO'), I),
              'Haga clic dentro de la de la derecha, escriba %s y %s. Pulse %s para terminar.' % (k('ESTAR'), I, I),
              'Escriba %s %s, %s (Designar) %s, encierre la planta con una ventana de izquierda a derecha y pulse %s.'
              % (k('CUADRORECINTOS'), I, k('D'), I, I),
              'Haga clic a la derecha de la planta: ahí va el cuadro.'],
             'DORMITORIO 22.67 m² y ESTAR 22.67 m², y el cuadro con superficie, perímetro y TOTAL 45.34 m². '
             'Las puertas no interrumpen el recinto.',
             [('Compruebe que se actualiza sola',
               ['Escriba %s %s, clic en el tabique del centro, %s, clic en cualquier punto y escriba %s %s.'
                % (k('DESPLAZA'), I, I, k('@0.5,0'), I),
                'La puerta se va con él y las dos superficies cambian solas.'])],
             'Con %s %s agrega la terminación de piso bajo el nombre (por ejemplo Cerámica).' % (k('P'), I))),

    dict(title='32. Baño, cocina y muebles contra el muro', cmd='TOILET',
         prep={'scr': 'MURO E 0.15 J C 0,0 6,0 6,3 0,3 C\nTABIQUE E 0.1 J C 2.5,0 2.5,3\n\n', 'box': (-1.5, -1.5, 7.5, 4.5)},
         html=lesson(
             'amoblar la planta: cerca de un muro, cada artefacto se gira y se apoya solo contra él.',
             ['Baño (izquierda): escriba %s %s. Acerque el ratón al <b>muro de abajo</b>: el inodoro se apoya en él. Haga '
              'clic y pulse %s.' % (k('INODORO'), I, I),
              'Escriba %s %s, clic al lado del inodoro, y %s.' % (k('LAVAMANOS'), I, I),
              'Escriba %s %s, clic junto al <b>muro de arriba</b>, y %s.' % (k('DUCHA'), I, I),
              'Cocina (derecha): escriba %s %s, %s %s y %s %s.' % (k('MESON'), I, k('J'), I, k('I'), I),
              'Haga clic en la <b>esquina interior</b> de abajo a la derecha y luego en la de arriba a la derecha. '
              'Pulse %s.' % I,
              'Escriba %s %s, clic junto al muro de la derecha, sobre el mesón, y %s. Repita con %s.'
              % (k('LAVAPLATOS'), I, I, k('COCINA'))],
             'el baño con sus tres artefactos de espaldas al muro, y el mesón de 60 cm con lavaplatos y cocina. La línea '
             'de trazos del mesón es el mueble aéreo.',
             [('Muebles',
               ['Se colocan igual: %s, %s, %s, %s, %s, %s... Están en la cinta: Vivienda › Muebles.'
                % (k('CAMADOBLE'), k('CAMASIMPLE'), k('SOFA'), k('COMEDOR'), k('ESCRITORIO'), k('RACKTV')),
                '%s se dibuja como el mesón: dos clics sobre la cara del muro del fondo.' % k('CLOSET')])],
             '%s (Muro) desactiva el apoyo automático; entonces %s lo orienta a mano.' % (k('M'), k('G')))),

    dict(title='33. Escaleras que calculan sus peldaños', cmd='STAIR',
         prep={'scr': 'MURO E 0.15 J C -0.575,-1 1.675,-1 1.675,3.035 -0.575,3.035 C\nCIRCLE 0,0 0.1\n', 'box': (-2.5, -2, 4, 4.2)},
         html=lesson(
             'dibujar una escalera en U con sus peldaños, descanso, corte y flecha, a partir de la altura de piso a piso.',
             ['Escriba %s y %s.' % (k('ESCALERA'), I),
              'Forma: %s %s y %s %s.' % (k('F'), I, k('U'), I),
              'Altura de piso a piso: %s %s y %s %s.' % (k('AL'), I, k('2.6'), I),
              'Haga clic en el <b>centro del círculo</b>: es el centro del primer peldaño.',
              'Haga clic hacia <b>arriba</b>: por ahí sube. ' + _ORTO,
              'Haga clic a la <b>derecha</b>: hacia ahí gira.'],
             'la escalera en U ajustada a su caja, con el rótulo «SUBE 15 × 17.3 / 28» (15 contrahuellas de 17,3 cm y '
             'huellas de 28 cm), y en la línea de comandos el aviso de que es cómoda.',
             [('Otras formas y medidas',
               ['%s %s ofrece Recta, Ele, U y Caracol.' % (k('F'), I),
                '%s es el ancho, %s la huella y %s la contrahuella máxima.' % (k('A'), k('H'), k('CO')),
                'Ya dibujada, se cambia con doble clic.']),
              ('Ascensor',
               ['%s %s: clic en una esquina del frente, clic en la dirección del frente y clic hacia el fondo.'
                % (k('ASCENSOR'), I)])],
             'Es cómoda cuando dos contrahuellas más una huella suman entre 60 y 65 cm.')),

    dict(title='34. Luz, agua y desagüe de un recinto', cmd='CONDUIT',
         prep={'scr': 'MURO E 0.15 J C 0,0 4,0 4,3 0,3 C\nPUERTA A 0.8 AL 2 T A 0.7,0 0.4,0.5\n\n'
                      'LAVAMANOS 2,2.8\n\nINODORO 3.2,2.8\n\n', 'box': (-1.5, -1.5, 5.5, 4.5)},
         html=lesson(
             'dibujar las instalaciones interiores sobre la planta, cada una en su capa y con su rótulo.',
             ['Escriba %s %s, clic en el <b>centro</b> del recinto, y %s.' % (k('CENTROLUZ'), I, I),
              'Escriba %s %s, clic en el muro de abajo, a la derecha de la puerta, y %s.' % (k('INTERRUPTOR'), I, I),
              'Escriba %s %s, clic en el interruptor, clic en la luz, y %s.' % (k('CANALIZACION'), I, I),
              'Escriba %s %s, clic en la esquina de arriba a la izquierda, clic en el lavamanos, y %s.'
              % (k('AGUAFRIA'), I, I),
              'Escriba %s %s, clic en el inodoro, clic en el muro de la derecha, y %s.' % (k('DESAGUE'), I, I)],
             'los rótulos «C1 3 cond. Ø20», «AF PPR Ø20» y «PVC Ø110 i=2%», con la flecha del desagüe hacia donde escurre.',
             [('Las demás redes',
               ['%s, %s, %s, %s y %s se usan igual. Están en la cinta: Vivienda.'
                % (k('AGUACALIENTE'), k('CANERIAGAS'), k('ENCHUFE'), k('CONMUTADOR'), k('APLIQUE')),
                '%s %s cambia el diámetro y %s el circuito (C1, C2...) o el material.' % (k('DI'), I, k('M'))])],
             'Cada red tiene su capa (VIV-AGUA-FRIA, VIV-DESAGUE...): apáguelas para imprimir un plano por especialidad.')),

    dict(title='35. Ejes y pilares de una vez', cmd='AXISGRID',
         prep={'scr': '', 'box': (-3, -3, 14, 10.5)},
         html=lesson(
             'empezar el plano de estructura: todos los ejes con su círculo, y un pilar en cada cruce.',
             ['Escriba %s y %s.' % (k('MALLAEJES'), I),
              'Separaciones entre ejes verticales: escriba %s y %s.' % (k('4 4 3'), I),
              'Separaciones entre ejes horizontales: escriba %s y %s.' % (k('3 4'), I),
              'Ejes verticales con: pulse %s (Números).' % I,
              '¿Colocar pilares?: escriba %s (Sí) y %s.' % (k('S'), I),
              'Haga clic abajo a la izquierda de la zona libre: ahí se cruzan los primeros ejes.'],
             'cuatro ejes verticales (1 a 4), tres horizontales (A, B y C) y doce pilares con su marca y medida '
             '(«P1 30/30»).',
             [('Distancias repetidas', ['%s son tres separaciones de 4 m; %s mezcla distintas.' % (k('3x4'), k('2x4 3.5'))]),
              ('Cambiar un pilar',
               ['Doble clic sobre él: %s es la forma (Rectangular, Circular, Ele), %s el ancho y %s el largo.'
                % (k('F'), k('A'), k('L'))])],
             'Para un eje suelto use %s; para un pilar suelto, %s.' % (k('EJEESTRUCTURAL'), k('PILAR')))),

    dict(title='36. Muros de hormigón, vigas y losas', cmd='BEAM',
         prep={'scr': 'PILAR F R A 0.3 L 0.3 0,0 6,0 6,4 0,4\n\n', 'box': (-2, -2, 8.5, 6)},
         html=lesson(
             'dibujar la planta de estructura: muros de hormigón armado, vigas con su sección y losas con su armado.',
             ['Escriba %s %s, clic en el pilar de abajo a la izquierda, clic en el de arriba a la izquierda, y %s.'
              % (k('MUROHORMIGON'), I, I),
              'Escriba %s %s, clic en el pilar de arriba a la izquierda, clic en el de arriba a la derecha, y %s.'
              % (k('VIGA'), I, I),
              'Pulse %s para repetir VIGA: clic en los dos pilares de abajo, y %s.' % (I, I),
              'Escriba %s %s, luego %s (Rectángulo) %s.' % (k('LOSA'), I, k('R'), I),
              'Haga clic en el pilar de abajo a la izquierda y en el de arriba a la derecha.'],
             'el muro relleno, que se corta en los pilares; las dos vigas en trazos con su marca y medida («V1 20/50»); y la '
             'losa «e=15» con la flecha en la luz menor. Las marcas avanzan solas.',
             [('Medidas y tipos',
               ['En %s: %s ancho, %s alto y %s tipo (Viga, Invertida, Cadena, Dintel).' % (k('VIGA'), k('A'), k('AL'), k('T')),
                'En %s: %s espesor y %s sentido (una o dos direcciones).' % (k('LOSA'), k('E'), k('SE'))]),
              ('Pasadas en la losa',
               ['%s %s, %s %s y dos esquinas: shaft, hueco de escalera o patio.' % (k('VACIO'), I, k('R'), I)])],
             'Los rótulos van en centímetros, como en los planos de estructura: 20/50 es 20 de ancho por 50 de alto.')),

    dict(title='37. Fundaciones y enfierradura', cmd='FOOTING',
         prep={'scr': 'PILAR F R A 0.3 L 0.3 0,0 5,0\n\nMUROHORMIGON E 0.2 J C 0,4 5,4\n\n', 'box': (-2, -2, 9, 6)},
         html=lesson(
             'dibujar zapatas y cimientos, y detallar las barras de acero con su rótulo.',
             ['Escriba %s %s, clic en el centro de cada uno de los dos pilares, y %s.' % (k('ZAPATA'), I, I),
              'Escriba %s %s, clic en un extremo del muro de arriba, clic en el otro, y %s.' % (k('CIMIENTO'), I, I),
              'Escriba %s %s. Diámetro: %s %s %s %s. Cantidad: %s %s %s %s.'
              % (k('ENFIERRADURA'), I, k('DI'), I, k('12'), I, k('CA'), I, k('4'), I),
              'Haga clic a media altura a la izquierda, escriba %s moviendo el ratón hacia la derecha, %s, y otra vez %s.'
              % (k('3.2'), I, I),
              'Escriba %s %s, clic en la zona libre de la derecha, y %s.' % (k('SECCIONHA'), I, I)],
             'las zapatas en trazos («Z1 120×120×40»), el cimiento corrido («C.C. 50×60») con su sobrecimiento, la barra '
             '«4Ø12 L=320» y la sección 20/50 con estribo y barras.',
             [('Barras repartidas',
               ['En %s, %s %s y %s %s: el rótulo pasa a «Ø12@20», es decir, una barra cada 20 cm.'
                % (k('ENFIERRADURA'), k('P'), I, k('0.2'), I),
                '%s agrega ganchos en los extremos; el largo ya los suma.' % k('G')])],
             'La sección se dibuja a tamaño real. Con doble clic cambia medidas, barras y estribos.')),
]

TEXTS = [
    dict(title='38. Tomar y corregir un texto ya escrito', cmd='TEXTEDIT',
         prep={'scr': 'RECTANG 0,0 12,6\nTEXT 1,2.5 0.8 0 Dormitorio 1\n\n', 'box': (-2, -2, 14, 8)},
         html=lesson(
             'cambiar lo que dice un texto, su tamaño, su giro o su lugar sin borrarlo y escribirlo de nuevo.',
             ['Si está en medio de un comando, pulse %s: arriba debe decir «Comando:».' % k('Esc'),
              'Haga <b>doble clic sobre las letras</b>, en cualquier parte del texto.',
              'Se abre un cuadro con el texto ya marcado: escriba %s.' % k('Cocina'),
              'En Altura escriba %s y pulse <b>Aceptar</b>.' % k('1.2'),
              'Ahora haga <b>un clic</b> sobre el texto: aparecen tres cuadritos azules (pinzamientos).',
              'Clic en el cuadrito del comienzo del texto y otro clic donde lo quiera: el texto se traslada.',
              'Pulse %s para soltarlo.' % k('Esc')],
             'el texto «Cocina», más grande y en el lugar que eligió.',
             [('Girar o agrandar con el ratón',
               ['El cuadrito que está pasado el final del texto lo <b>gira</b>.',
                'El de la esquina más lejana lo <b>agranda o achica</b>.'])],
             'También puede hacer clic en el texto, clic derecho y <b>Editar texto</b>, o escribir %s.' % k('EDITTEXTO'))),

    dict(title='39. Sombreado de ladrillo y de piedra', cmd='HATCH',
         prep={'scr': 'RECTANG 0,0 3,2.4\nRECTANG 4,0 7,2.4\n', 'box': (-1, -1, 8, 3.4)},
         html=lesson(
             'rellenar un muro o un suelo con el dibujo del material, a su tamaño real en metros.',
             ['Escriba %s y %s.' % (k('SOMBREA'), I),
              'Escriba %s (Patrón) %s y luego %s %s.' % (k('P'), I, k('LADRILLO'), I),
              'Haga clic <b>dentro</b> del rectángulo izquierdo y pulse %s.' % I,
              'Repita %s, pero con el patrón %s, y haga clic dentro del rectángulo derecho. Termine con %s.'
              % (k('SOMBREA'), k('PEDREGOSO'), I)],
             'un muro de ladrillos trabados y otro de piedras irregulares.',
             [('Elegirlo viendo la miniatura',
               ['Dentro de %s escriba %s (Configuración) %s: la lista muestra un dibujo de cada material.'
                % (k('SOMBREA'), k('C'), I)]),
              ('Cambiarlo después', ['Doble clic sobre el sombreado: cambie patrón, escala o ángulo.'])],
             'Si el sombreado sale muy apretado o se ve como una mancha, acerque la vista: los ladrillos miden 29 × 7 cm.')),
]

SELECTING = [
    dict(title='40. Seleccionar con lazo, polígono o círculo', cmd='SELECTSHAPE',
         prep={'scr': 'RECTANG 3,3 8,7\n' + ''.join('CIRCLE %s 0.5\n' % c for c in ('0,0', '0,3', '0,6', '3,0', '6,0')),
               'box': (-3, -3, 10, 10)},
         html=lesson(
             'tomar justo los objetos que quiere cuando un rectángulo tomaría de más. Aquí hay cinco árboles en L '
             'alrededor de una casa: queremos los árboles, pero no la casa.',
             ['Escriba %s %s, y luego %s (Polígono) %s.' % (k('FORMASELECCION'), I, k('P'), I),
              'Haga clic en un lugar vacío, <b>abajo a la izquierda</b> de todos los árboles.',
              'Siga con un clic por esquina, rodeando la L: abajo a la <b>derecha</b> del último árbol; sobre ese árbol; '
              'en el hueco entre los árboles y la esquina de la casa; arriba del árbol más alto, a su derecha; y a su '
              'izquierda. El área se ve azul.',
              'Pulse %s (o clic derecho) para cerrar el polígono.' % I],
             'los cinco árboles seleccionados y la casa no. Ya puede moverlos, copiarlos o borrarlos.',
             [('Lazo: a mano alzada',
               ['Pulse %s para soltar la selección. En la barra de abajo haga clic en <b>SEL</b> y elija <b>Lazo</b>.' % k('Esc'),
                'Pulse el botón del ratón en un lugar vacío y, <b>sin soltarlo</b>, rodee los árboles. Al soltar, se cierra.']),
              ('Círculo',
               ['En <b>SEL</b> elija <b>Círculo</b>: un clic en el centro y otro en el borde.']),
              ('Dentro de un comando',
               ['En «Designe objetos» escriba %s, %s, %s o %s y pulse %s: cambia la forma sin salir del comando.'
                % (k('LAZO'), k('POLIGONO'), k('CIRCULO'), k('RECTANGULO'), I),
                'Puede sumar varias áreas, una tras otra. Con %s al cerrarla, el área <b>quita</b> objetos.' % k('Mayús')])],
             'Si empieza hacia la <b>derecha</b> (azul) toma solo lo que queda entero dentro; hacia la <b>izquierda</b> '
             '(verde), también lo que toca. La forma elegida se recuerda: para volver a la de siempre, <b>SEL</b> › Rectángulo.')),
]

DIMS = [
    dict(title='41. Cambiar el número y las flechas de una cota', cmd='DIM',
         prep={'scr': 'RECTANG 0,0 60,40\nDIMLINEAR 0,0 60,0 30,-8\n', 'box': (-8, -16, 68, 48)},
         html=lesson(
             'agrandar, achicar, mover o girar el número de una cota sin tocar sus líneas ni sus flechas. '
             'Aquí hay un sitio de 60 × 40 m con su frente acotado.',
             ['Haga <b>un clic sobre el número</b> 60.00: se marca solo el número, con tres cuadritos azules.',
              'Haga clic en el cuadrito de la <b>esquina de arriba</b> del número.',
              'Aleje el ratón del número para agrandarlo, o acérquelo para achicarlo, y haga otro clic.',
              'Pulse %s para soltarlo.' % k('Esc')],
             'el número con otro tamaño; la línea de cota, las flechas y la medida siguen iguales.',
             [('Dar un tamaño exacto',
               ['Clic en el número, abra Propiedades con %s y cambie <b>Altura texto</b>.' % k('Ctrl+1'),
                'Para varias cotas a la vez, selecciónelas con una ventana y cambie el mismo dato.']),
              ('Mover o girar el número',
               ['El cuadrito del centro, bajo el número, lo <b>mueve</b>; el que está pasado el final lo <b>gira</b>.',
                'Para devolverlo a su lugar: %s %s, opción <b>Inicio</b>.' % (k('EDITCOTA'), I)]),
              ('Tomar la cota completa',
               ['Haga clic en la <b>línea</b> de la cota, no en el número.']),
              ('Agrandar o achicar las flechas',
               ['Haga clic en la <b>línea</b> de la cota: cada flecha muestra un cuadrito azul en su base.',
                'Acerque la vista con la rueda del ratón si la flecha se ve muy chica.',
                'Haga clic en ese cuadrito, aleje el ratón de la punta para agrandar o acérquelo para achicar, y haga '
                'otro clic. Cambian las dos flechas de esa cota; el número queda igual.',
                'Para un tamaño exacto, escriba por ejemplo %s y %s en lugar del segundo clic, o cambie '
                '<b>Tamaño flechas</b> en Propiedades (%s).' % (k('2'), I, k('Ctrl+1'))])],
             'El tamaño elegido se conserva aunque después estire la cota o el objeto. Borrar o copiar con solo el número '
             'marcado actúa sobre la cota entera.')),

    dict(title='42. Acotar una planta completa', cmd='AUTODIM',
         prep={'scr': _VANOS, 'box': (-4, -4, 12, 10)},
         html=lesson(
             'poner de una vez las cotas de una planta, como en un plano de arquitectura: en cada fachada, una línea con '
             'puertas y ventanas, otra con los ejes de los muros y otra con el total.',
             ['Escriba %s y %s.' % (k('ACOTARPLANTA'), I),
              'Escriba %s (Designar) %s, dibuje una ventana <b>de izquierda a derecha</b> que encierre la planta y pulse %s.'
              % (k('D'), I, I),
              'Fachadas: pulse %s (Todas).' % I,
              'Escala del plano: escriba %s y %s.' % (k('1:50'), I)],
             'la planta con sus líneas de cota alrededor. La de más afuera es el total. Donde no hay puertas ni ventanas '
             'salen solo ejes y total.',
             [('Cambió el plano',
               ['Mueva un muro o agregue una ventana y repita %s: las cotas automáticas anteriores se reemplazan. '
                'Las que hizo usted a mano no se tocan.' % k('ACOTARPLANTA')]),
              ('Solo dos fachadas', ['En «Fachadas» escriba %s (Inferior e izquierda) %s.' % (k('I'), I)])],
             'La escala fija el tamaño de los números, y vale también para las cotas que haga después. Use la misma con la '
             'que va a imprimir.')),

    dict(title='43. Cotas que no se enciman ni se cruzan', cmd='DIMTIDY',
         prep={'scr': 'CANNOSCALE 1:50\n' + ''.join('DIMLINEAR %g,3 %g,3 1,2.6\n' % (i * 0.15, (i + 1) * 0.15) for i in range(6))
               + 'DIMLINEAR 0,1 3,1 1.5,-0.6\nDIMLINEAR -0.5,0.5 3.5,0.5 1,0.2\n', 'box': (-1.5, -1.5, 4.5, 4)},
         html=lesson(
             'dejar legibles las cotas muy juntas y limpiar los cruces. Arriba hay seis cotas de 15 cm con los números '
             'encimados; abajo, dos cotas que se cruzan.',
             ['Escriba %s y %s.' % (k('ORDENARCOTAS'), I),
              'Encierre las cotas de arriba con una ventana y pulse %s: los números se reparten en varias alturas.' % I,
              'Escriba %s y %s; pulse %s otra vez (Automática).' % (k('INTERRUPCIONCOTA'), I, I),
              'Encierre las dos cotas de abajo y pulse %s: se abre un hueco en cada cruce.' % I],
             'seis números 0.15 que se leen todos, y las dos cotas de abajo sin líneas que se atraviesen.',
             [('Volver atrás', ['%s %s, %s (Quitar) %s: las líneas quedan enteras.' % (k('INTERRUPCIONCOTA'), I, k('Q'), I)]),
              ('Ponerlo usted', ['Un clic en el número y arrastre su cuadrito del centro. %s ya no lo moverá.'
                                 % k('ORDENARCOTAS')])],
             'En las cotas nuevas, el número sale solo a un costado si no cabe, y lleva un fondo que tapa lo que pasa por '
             'detrás. Se activan o desactivan con las variables %s y %s (1 = sí, 0 = no). Preparar este ejercicio pone la '
             'escala de anotación en 1:50.' % (k('DIMFIT'), k('DIMTFILL')))),
]

SHEETS = [
    dict(title='44. Grosores de línea por capa', cmd='LAYERTEMPLATE',
         prep={'scr': _VANOS, 'box': (-2, -2, 10, 8)},
         html=lesson(
             'que el plano impreso se entienda de un vistazo: los muros cortados gruesos, los muebles finos y las cotas muy '
             'finas.',
             ['Escriba %s y %s.' % (k('PLANTILLACAPAS'), I),
              'Escriba %s (Vivienda) y %s.' % (k('V'), I),
              'Pulse %s para ver la lista de capas con su grosor.' % k('F2'),
              'Escriba %s %s: la columna Grosor muestra lo mismo, y ahí puede cambiar cualquiera.' % (k('CAPA'), I)],
             'la capa URB-MUROS con 0.50 mm, VIV-MUEBLES con 0.13 y VIV-COTAS con 0.10. Los colores no cambian.',
             [('Un dibujo suyo o que le enviaron',
               ['%s %s y de nuevo %s (Dibujo): reconoce las capas por palabras de su nombre (muro, puerta, cota, eje...) y '
                'dice cuáles no reconoció.' % (k('PLANTILLACAPAS'), I, I)])],
             'En pantalla las líneas finas se ven todas parecidas: la diferencia se aprecia al trazar, con '
             '<b>Trazar grosores de línea</b> marcado.')),

    dict(title='45. Lámina con norte, escala gráfica y simbología', cmd='PLOT',
         prep={'scr': _VANOS, 'box': (-2, -2, 10, 8)},
         html=lesson(
             'sacar un PDF listo para entregar: cajetín abajo y, a la derecha, el norte, la escala gráfica y la simbología.',
             ['Escriba %s y %s (o %s).' % (k('TRAZAR'), I, k('Ctrl+P')),
              'Tamaño de papel: <b>A3</b>. Orientación: <b>Horizontal</b>. Área de trazado: <b>Ventana</b>. Escala: <b>1:50</b>.',
              'Deje marcados <b>Cajetín</b>, <b>Norte</b>, <b>Escala gráfica</b> y <b>Simbología</b>.',
              'Pulse <b>Aceptar</b>, marque dos esquinas opuestas que encierren la planta y elija dónde guardar el PDF.'],
             'un PDF con la planta a 1:50 y, en la columna derecha, el norte, una regla en metros y las capas Muros, '
             'Tabiques, Puertas y Ventanas con su línea.',
             [('Cambiar un nombre de la simbología',
               ['Abra %s y escriba la <b>Descripción</b> de la capa: es el texto que sale en la lámina.' % k('CAPA')]),
              ('Quitar una capa de la simbología', ['En %s apáguela o márquela como no trazable.' % k('CAPA')])],
             'Solo aparecen las capas que tienen dibujo dentro de la lámina. Si el dibujo no cabe a esa escala, el programa '
             'avisa.')),
]

LESSONS = [dict(title=t, chapter='Lo básico', html=h, cmd=c) for t, h, c in BASICS] + \
          [dict(d, chapter='Ahorrar tiempo') for d in SAVE_TIME] + \
          [dict(d, chapter='Vivienda y estructura') for d in DWELLING] + \
          [dict(d, chapter='Textos y materiales') for d in TEXTS] + \
          [dict(d, chapter='Seleccionar') for d in SELECTING] + \
          [dict(d, chapter='Cotas') for d in DIMS] + \
          [dict(d, chapter='Láminas') for d in SHEETS]
