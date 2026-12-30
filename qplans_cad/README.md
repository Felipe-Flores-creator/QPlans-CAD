# QPlans-CAD

Dibujo técnico al estilo AutoCAD dentro de QGIS (3.34 a 4.x).

QPlans-CAD convierte el lienzo de QGIS en un espacio de dibujo que se maneja igual que AutoCAD:
línea de comandos, alias (`L`, `C`, `TR`, `O`, `F`...), referencias a objetos, orto, polar,
pinzamientos, ventanas de selección, capas, bloques, cotas, sombreados y trazado.

Tiene dos objetivos:

1. Que alguien que ya sabe AutoCAD trabaje sin aprender nada nuevo.
2. Que alguien que no sabe AutoCAD lo aprenda gratis. Los nombres, los alias, las opciones
   entre corchetes, las teclas y la organización de la cinta son los de AutoCAD. Así lo que se
   aprende aquí sirve después en AutoCAD.

La cinta y la ayuda (F1) se generan a partir de la guía de AutoCAD incluida
(`data/guia.txt` y `data/Guia_comandos_CAD.pdf`). Ninguna herramienta de la guía queda
fuera: cada una aparece con su estado real en QPlans-CAD.

| Estado | Cantidad | Qué significa |
|---|---|---|
| Completo | 278 | Funciona como en AutoCAD (en 2D). |
| Parcial | 72 | Funciona, con la limitación que indica su nota. |
| Equivalente QGIS | 26 | Abre la herramienta de QGIS que cumple esa función (vista 3D, composiciones, marcadores...). |
| Solo referencia | 164 | Explica qué hace en AutoCAD y cómo resolverlo; no dibuja nada. |

La lista completa, con alias, estado y nota de cada comando, está en [COMANDOS.md](COMANDOS.md).

## La cinta de opciones

- **Pestañas como en AutoCAD:** Inicio, Insertar, Anotar, Paramétrico, Vista, Administrar,
  Salida, 3D y Express Tools.
- **Paneles con iconos:** cada panel tiene botones grandes para lo más usado y pequeños para el
  resto. La información de cada botón muestra el comando, sus alias, su estado y la explicación
  de la guía.
- **Botones desplegables:** Círculo ▾, Arco ▾, Elipse ▾, Sombreado ▾, Cota ▾, Matriz ▾,
  Recortar/Alargar ▾, Empalme/Chaflán ▾, Zoom ▾... Cada uno recuerda la última variante usada.
- **Más herramientas (▾ en el título del panel):** despliega las demás herramientas de esa área
  de la guía.
- **Se adapta al ancho de QGIS:** al estrechar la ventana, los paneles de la derecha pasan a
  botones con texto, luego a solo iconos y por último a un único botón desplegable. La cinta,
  la línea de comandos y la barra de estado nunca obligan a ensanchar la ventana.
- **Botón QP ▾:** archivo, impresión, opciones, ayuda y *Todas las herramientas*, con la guía
  completa ordenada por sección.
- **Buscador de comandos** a la derecha, y botón ▴ (o doble clic en una pestaña) para
  minimizar la cinta. También se puede arrastrar el tirador de su borde inferior: hacia arriba
  la recoge para ganar espacio de dibujo y hacia abajo la despliega.
- **Suavizar (Inicio › Modificar):** convierte la esquina de una polilínea, o de dos líneas que
  se tocan, en una curva tangente. Se arrastra para dar la curvatura o se escribe el radio. La
  curva queda editable: su pinzamiento central la abre o la cierra, y volver a usar SUAVIZAR
  sobre ella cambia el radio (0 devuelve la esquina viva). La opción Todos suaviza toda la
  polilínea.
- **Capa, color, tipo y grosor de línea actuales** están en los paneles Capas y Propiedades de
  Inicio. Con objetos designados, cambian los de esos objetos.

## Instalación

**Con el script (Windows):** desde la carpeta del repositorio ejecute

```powershell
powershell -ExecutionPolicy Bypass -File instalar.ps1
```

El script copia `qplans_cad` en la carpeta de complementos del perfil de QGIS 4 (o QGIS 3).
Con `-Perfil Nombre` elige otro perfil y con `-Qgis 3` instala para QGIS 3.

**Con el zip:** en QGIS, abra *Complementos > Administrar e instalar complementos >
Instalar a partir de ZIP* y elija `QPlans-CAD.zip`.

Después active *QPlans-CAD* en la lista de complementos instalados.

## Primeros pasos

1. Pulse el botón **QPlans-CAD** de la barra de herramientas para activar el modo CAD.
   Aparecen la cinta arriba, la línea de comandos abajo, la mira en cruz y la barra de estado
   (REJILLA, ORTO, POLAR, REFENT, RASTREO, DIN...).

2. Escriba `NUEVO` (o `NEW`) para crear un dibujo, o `ABRE` para abrir un `.gpkg`, `.dxf` o `.dwg`.
   Use un SRC proyectado en metros (por ejemplo su UTM local): así 1 unidad equivale a 1 metro.
3. Dibuje: escriba `L`, pulse Intro, haga clic o escriba `0,0`, `@100,0`, `@50<90`...
4. Si es la primera vez, abra el menú *Complementos > QPlans-CAD > Tutorial* (o escriba `PRÁCTICA`).
   Tiene 45 lecciones en siete capítulos, elegibles en la lista de arriba:
   - **Lo básico** (1 a 10): línea de comandos, coordenadas, ayudas, selección, capas, textos,
     bloques y trazado.
   - **Ahorrar tiempo** (11 a 27): copiar, matrices rectangulares, polares y de trayectoria,
     repartir sobre una línea, áreas y perímetros, etiquetas de superficie, cuadro de superficies,
     numerar, parámetros, macros y guiones. Cada lección es una práctica guiada: el botón
     **Preparar ejercicio** dibuja la figura en una zona libre del dibujo y encuadra la vista;
     los pasos dicen exactamente qué escribir y qué debería verse. El tutorial recuerda la última
     lección abierta.
   - **Vivienda y estructura** (28 a 37): muros y tabiques, puertas y ventanas, recintos, artefactos y
     muebles, escaleras, instalaciones interiores, ejes y pilares, vigas, losas, fundaciones y enfierradura.
   - **Textos y materiales** (38 y 39): tomar y corregir un texto ya escrito; sombreado de ladrillo y piedra.
   - **Seleccionar** (40): elegir objetos con un lazo, un polígono o un círculo.
   - **Cotas** (41 a 43): cambiar el tamaño, el lugar o el giro del número sin tocar la cota; acotar una planta
     completa; ordenar cotas encimadas o que se cruzan.
   - **Láminas** (44 y 45): grosores de línea por capa; PDF con norte, escala gráfica y simbología.

No hace falta hacer clic en la línea de comandos: lo que se escribe sobre el dibujo va a ella.

## Cómo se maneja (igual que AutoCAD)

| Acción | Cómo |
|---|---|
| Terminar o confirmar | Intro, Espacio o clic derecho |
| Repetir el último comando | Intro o Espacio en `Comando:` |
| Cancelar | Esc |
| Elegir una opción `[Arco/Cerrar/...]` | Escribir las letras en mayúscula, o hacer clic sobre la opción en la línea de comandos. También valen las opciones en inglés (`R` = Rows, `X` = eXit, `W` = Width...) |
| Coordenadas | `x,y` absoluta · `@dx,dy` relativa · `@d<ángulo` polar · distancia directa en la dirección del cursor |
| Referencias de una sola vez | Escribir `FIN`, `MED`, `CEN`, `INT`, `PER`, `TAN`, `CER`... (o `END`, `MID`...) o Mayús + clic derecho |
| Desde / medio entre 2 puntos / rastreo temporal | `DESDE`, `M2P`, `TT` |
| Ventana de selección | De izquierda a derecha (azul, solo lo que queda dentro) |
| Captura | De derecha a izquierda (verde, todo lo que toca) |
| Forma del área | Botón **SEL** de la barra de estado, clic derecho › *Forma de selección* o `FORMASELECCION`: Rectángulo, Lazo, Polígono o Círculo. En «Designe objetos», escribir `LAZO`, `POLIGONO`, `CIRCULO` o `RECTANGULO` (lección 40) |
| Quitar de la selección | Mayús + clic |
| Pinzamientos | Seleccione sin comando y haga clic en un cuadro azul. Espacio cambia de modo: Estirar, Desplazar, Girar, Escala, Simetría. `C` activa la copia múltiple |
| Número de una cota | Clic en el número: se designa solo él. Sus cuadros azules lo mueven, lo agrandan o lo giran sin tocar líneas ni flechas; la altura exacta está en Propiedades (`Ctrl+1`). También valen DESPLAZA, GIRA, ESCALA y COLOR. Clic en la línea: la cota entera. Lección 41 |
| Botones que no caben | En pantallas chicas, la barra de estado muestra los más usados (REFENT, ORTO, POLAR...) y el resto queda en el botón `»`. Así la ventana de QGIS no se sale de la pantalla |
| Flechas de una cota | Clic en la línea de la cota y luego en el cuadro azul de la base de una flecha: al alejar o acercar el cursor a la punta cambian de tamaño las flechas de esa cota. También se puede escribir el tamaño, o cambiar `Tamaño flechas` en Propiedades (`Ctrl+1`). Para las cotas nuevas: ESTILOCOTA. Lección 41 |
| Editar | Doble clic en un texto (en cualquier parte de sus letras), un sombreado, un bloque o una polilínea |
| Zoom extensión | Doble clic con la rueda |
| Parámetros en cualquier número | Nombres de PARAMETERS, por ejemplo `ancho*2` |

### Teclas

| Tecla | Función | Tecla | Función |
|---|---|---|---|
| F1 | Ayuda con buscador | Ctrl+Z / Ctrl+Y | Deshacer / Rehacer |
| F2 | Historial ampliado | Ctrl+C / Ctrl+X / Ctrl+V | Portapapeles |
| F3 / Ctrl+F | Referencia a objetos | Ctrl+Mayús+C / Ctrl+Mayús+V | Copiar con punto base / pegar como bloque |
| F5 / Ctrl+E | Isoplano | Ctrl+A | Seleccionar todo |
| F7 / Ctrl+G | Rejilla | Ctrl+S / Ctrl+Mayús+S | Guardar / Guardar como |
| F8 / Ctrl+L | Orto (Mayús lo invierte mientras se mantiene) | Ctrl+O / Ctrl+N / Ctrl+P | Abrir / Nuevo / Trazar |
| F9 / Ctrl+B | Forzcursor | Ctrl+1 | Propiedades |
| F10 / Ctrl+U | Polar | Ctrl+8 | Calculadora rápida |
| F11 | Rastreo de referencias | Ctrl+9 / Ctrl+0 | Línea de comandos / Pantalla limpia |
| F12 | Entrada dinámica | Ctrl+Tab | Siguiente dibujo |
| | | Ctrl+Mayús+F / ⛶ | Pantalla completa CAD (oculta menús, barras y paneles de QGIS). Esc devuelve la ventana como estaba, también desde la pantalla completa de QGIS |
| Supr | Borrar la selección | Ctrl+W | Ciclo de selección |

Mientras el modo CAD está activo, estas teclas las recibe QPlans-CAD y no QGIS. Para usar las
herramientas de QGIS, elija otra herramienta de mapa: el modo CAD se desactiva solo.

### Alias en inglés o en español

En *Opciones (OP) > Preferencias de usuario > Alias de comandos* se elige entre inglés (acad.pgp),
español (AutoCAD en español) o ambos. Con *ambos*, si un alias significa cosas distintas en cada
idioma, gana el inglés: `POL` = POLYGON y `H` = HATCH. Con *español*, `POL` = POLILINEA y `H` = DESHACER.
Para añadir alias propios use `ALIASEDIT`.

## Ahorrar tiempo: clonar, matrices, áreas y automatización

Todo lo que evita repetir trabajo está explicado, con pasos y ejemplos probados, en
**[AUTOMATIZACION.md](AUTOMATIZACION.md)**. Para aprenderlo practicando, abra el **tutorial**
(`PRÁCTICA`) en el capítulo **Ahorrar tiempo**: 17 lecciones paso a paso, cada una con un botón
**Preparar ejercicio** que dibuja la práctica en una zona libre del dibujo. En resumen:

| Para… | Use |
|---|---|
| Copiar muchas veces | `COPIA` (`CO`): cada clic es una copia; opción **Matriz** para N copias en fila (**Ajustar** las reparte entre dos puntos). Pinzamiento + `C` deja copias al mover, girar o escalar. |
| Copias en filas y columnas | `MATRIZRECT` (`AR`) |
| Copias en círculo | `MATRIZPOLAR`: centro, número de elementos, ángulo de relleno y si giran |
| Copias a lo largo de una curva | `MATRIZTRAYECTORIA`, o `GRADUA` / `DIVIDE` con un bloque |
| Cambiar todas las copias de una vez | Las matrices son asociativas: `EDITARMATRIZ`, o modificar el objeto de origen |
| Paralelas | `DESFASE` (`O`) |
| Área y perímetro de un objeto | Seleccionarlo y Ctrl+1, o `AREA` › `O` |
| Medir muchos recintos | `MEDIRGEOM` (`MEA`) › **Rápido**: clic dentro de cada recinto, aunque esté cerrado por líneas sueltas |
| Sumar y restar superficies | `AREA` › `A` (añadir) / `R` (restar) |
| Sumar áreas | Seleccionar varios objetos y Ctrl+1: «Área total» |
| Etiquetas de superficie | `CAMPO` › Area: se actualiza sola al modificar el recinto |
| Cuadro de superficies | `CUADROSUPERFICIES`: etiqueta cada recinto y arma la tabla con el total |
| Contar y numerar | `CONTAR` (bloques, con tabla), `NUMERARTEXTO` (lotes, cámaras…) |
| Repetir secuencias | Guiones `.scr` (`GUION`), macros (`GRABARACCION` / `DETENERACCION` / `REPRODUCIRACCION`), `PARÁMETROS` y Python (`CONSOLA`, `CARGAAPL`) |

## Planos de vivienda y estructura

Las pestañas **Vivienda** y **Estructura** dibujan plantas de casas y departamentos: muros y tabiques que
se unen solos, puertas y ventanas que abren el muro y lo siguen, recintos con su superficie al día,
baños, cocinas y muebles, escaleras calculadas, instalaciones interiores, y ejes, pilares, vigas,
losas, fundaciones y enfierradura. Está explicado en **[VIVIENDA.md](VIVIENDA.md)** y se practica en las
lecciones 28 a 37 del tutorial.

## Láminas listas para entregar

| Para | Comando |
|---|---|
| Acotar una planta entera | `ACOTARPLANTA`: por cada fachada, una línea con puertas, ventanas y quiebres, otra con los ejes de los muros y otra con el total. Si cambia el plano, repítalo: reemplaza las cotas automáticas y respeta las hechas a mano. Lección 42 |
| Números de cota que se enciman | `ORDENARCOTAS` los reparte. Los que usted movió a mano se quedan donde están. Lección 43 |
| Cotas que se cruzan | `INTERRUPCIONCOTA` abre un hueco en cada cruce; *Quitar* lo cierra. Lección 43 |
| Número que no cabe / fondo detrás del número | Automático en las cotas nuevas. Variables `DIMFIT` y `DIMTFILL`: 1 = sí, 0 = no. También en `ESTILOCOTA` |
| Cuadro de puertas y ventanas | `CUADROVANOS`: se actualiza solo al agregar, cambiar o borrar vanos. Lección 30 |
| Grosores de impresión por capa | `PLANTILLACAPAS`: muros 0.50 mm, puertas y ventanas 0.20, muebles 0.13, cotas y ejes 0.10. Reconoce capas con otros nombres (muro, puerta, cota, eje...) y avisa las que no. No cambia colores. Lección 44 |
| Norte, escala gráfica y simbología | Casillas de `TRAZAR` y `CONFIGPAG`; vienen marcadas y ocupan una columna de 52 mm a la derecha. La simbología lista las capas con dibujo dentro de la lámina, con la *Descripción* de cada capa. Lección 45 |

Los dibujos que ya tenían guardada su configuración de página también salen con esa columna: si no la quiere,
desmárquela una vez y queda recordado.

## Escala de anotación (textos y cotas anotativos)

Los tamaños de anotación se piensan en **milímetros de papel**, como en AutoCAD. A 1:N, 1 mm de papel
ocupa N/1000 m del dibujo: un texto de 2.5 mm mide 1.25 m a 1:500 y 2.5 m a 1:1000.

- `ANOTATIVO` (o el botón de escala de la barra de estado) hace que los textos, cotas y directrices
  nuevos sean anotativos; la altura de texto se pide en mm de papel. Un estilo de texto marcado
  *Anotativo* también lo activa.
- `ESCALAANOTACION` (CANNOSCALE), o un clic en la escala de la barra de estado, cambia la escala:
  todos los objetos anotativos se reajustan en una sola operación (un deshacer). La cota sigue
  midiendo lo mismo; solo cambian texto, flechas y separaciones.
- `TRAZAR` a escala fija pone la escala de anotación igual a la del trazado, así cada impresión sale
  con los tamaños de papel correctos.
- `ESCALAOBJETO` (OBJECTSCALE) *Agregar / Quitar* convierte objetos existentes en anotativos o los
  deja fijos; `ACTUALIZARANOTATIVOS` los vuelve a ajustar a la escala actual.
- Cada objeto anotativo tiene una sola representación (la de la escala actual), no varias a la vez.

## Perfil del objeto (postes, semáforos y vegetación)

`PERFILOBJETO` (`POB`), el botón *Perfil* de la pestaña Urbano o un **doble clic** sobre un poste de
luminaria, poste eléctrico, semáforo, árbol, palmera o arbusto abre la paleta *Perfil del objeto*:
el objeto visto de lado, a escala, con regla de alturas y cota de la altura total.

- **Clic en una sección** (fundación, fuste, brazo, luminaria, cruceta, aisladores, tronco, cada
  rama, copa...) para ver y cambiar sus medidas, anotar su **estado** (Bueno / Revisar / Reparar /
  Reemplazar) o la **poda** que necesita, y una nota.
- Colores: amarillo = revisar, naranja = intervenir, rojo = retirar. Las podas anotadas se ven como
  una línea roja discontinua en el punto de corte (rebaje de copa, levantamiento, despeje lateral,
  acortamiento o retiro de una rama).
- **Aplicar poda** ejecuta las podas anotadas: cambia la altura, la altura libre, la copa o las
  ramas, y deja la intervención con fecha en el historial del árbol.
- En la vegetación el diámetro de la copa es el de la planta: cambiarlo en el perfil agranda o
  achica el símbolo, y el pinzamiento de la planta cambia el perfil.
- `DIBUJARPERFIL` (`DPF`) pone el perfil en el dibujo como detalle (capa `URB-PERFILES`; las podas
  pendientes en `URB-PODA`).
- Cada cambio se deshace con `U` / Ctrl+Z. La ficha se guarda en el dibujo.
- También bancas (patas, asiento, respaldo) y cámaras de inspección o eléctricas (tapa, cono, cuerpo,
  radier; la cota es la profundidad).
- **En la planta**, cada objeto con algo anotado lleva un anillo de color (discontinuo amarillo =
  revisar, naranja = intervenir, rojo con barra = retirar). Solo se ve en pantalla; `MARCASESTADO`
  lo apaga o enciende.
- `INFORMEMANTENCION` (`LMT`) exporta a CSV la lista de mantención: objeto, coordenadas, sección,
  prioridad, estado o poda, valor, nota y última intervención (*Pendientes* o *Todos*).

## Dónde se guardan los dibujos

Cada dibujo es un archivo **GeoPackage** (`.gpkg`) con tres tablas: polígonos, líneas y puntos.
Los ajustes del dibujo (capas CAD, bloques, estilos, variables, vistas, SCP, parámetros e
historial) van en la tabla `QP_Ajustes`. Las curvas se guardan además de forma exacta
(centro, radio, arqueamiento) para que EMPALME, DESFASE, cotas y DXF no pierdan precisión.

- Cada cambio se escribe en el archivo al momento. GUARDAR registra la fecha y el historial.
- El dibujo se ve en QGIS como un grupo de capas *QPlans-CAD: nombre*. Se puede usar en
  composiciones, análisis y otros proyectos como cualquier capa.
- Al abrir un proyecto QGIS que contiene dibujos, se vuelven a conectar solos.
- **DXF:** se lee y se escribe con código propio. Lectura: LINE, ARC, CIRCLE, (LW)POLYLINE,
  ELLIPSE, SPLINE, TEXT, MTEXT, INSERT con atributos, DIMENSION, HATCH, SOLID, LEADER. Escritura:
  DXF R12.
- **DWG:** necesita el programa gratuito *ODA File Converter* instalado. Su ruta se indica en
  *Opciones > Archivos*.

## Lo que no es igual a AutoCAD

Para que nadie se lleve una sorpresa:

- **Es 2D.** Los comandos de sólidos (CAJA, CILINDRO, EXTRUSION, UNION...) crean huellas en planta con
  altura (atributo `altura_3d`), que se ven en la vista 3D de QGIS. No hay modelado sólido real:
  REVOLUCION, BARRIDO, SOLEVACION, superficies y mallas son de referencia.
- **Presentaciones:** el espacio papel se sustituye por las composiciones de impresión de QGIS.
  TRAZAR, PUBLICAR y PRESENTACION las crean con cajetín, escala y monochrome.ctb.
- **Asociatividad:** las cotas son asociativas (DIMASSOC = 2): al mover, estirar, girar, escalar o
  editar con pinzamientos el objeto acotado, la cota se actualiza en la misma operación (un solo
  deshacer). Se asocian las lineales, alineadas, de coordenadas, radio, diámetro y longitud de arco;
  la angular entre dos líneas no. Mover la cota sola la disocia, como en AutoCAD; DISOCIARCOTA y
  REASOCIARCOTA lo controlan. Los sombreados también son asociativos (HPASSOC = 1): siguen a su
  contorno al moverlo, estirarlo, recortarlo o cambiarle el radio, ya sea que se hayan hecho con un
  punto interno o designando objetos; mover el sombreado solo, o abrir o borrar su contorno, lo
  disocia y conserva su forma. DISOCIARSOMBREADO lo hace a mano.
  Las matrices también son asociativas (ARRAYASSOCIATIVITY = 1): editar el objeto de origen
  (radio, pinzamientos, color, capa) rehace todas las copias; en las de trayectoria, editar o mover
  la curva reacomoda los elementos. Mover, girar o copiar la matriz entera conserva su definición,
  y EDITARMATRIZ cambia filas, columnas, elementos o el método (también en trayectoria).
- **Bloques dinámicos:** el editor de bloques (BEDIT) funciona para la geometría y los atributos.
  Los parámetros y acciones dinámicos son de referencia.
- **Restricciones:** las geométricas y dimensionales se aplican al ejecutarlas, y los parámetros
  se recalculan. No hay un solucionador que mantenga todas las restricciones a la vez al editar.
- **Patrones de sombreado:** SOLID, ANSI31 a ANSI38 y los más usados. Algunos son aproximados.
  Los materiales (césped, madera, adoquines, `LADRILLO`, `PEDREGOSO`…) se dibujan a su tamaño real en metros.
- **Unidades:** las longitudes se muestran en formato decimal. El tipo de unidad (UNIDADES) se
  guarda para exportar.

Cada caso concreto está anotado en el comando: en la ayuda (F1), en la información de cada botón
de la cinta y en [COMANDOS.md](COMANDOS.md).

## Pruebas

Se ejecutan sin pantalla con el Python de QGIS:

```powershell
$env:QT_QPA_PLATFORM="offscreen"
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\test_core.py      # núcleo: geometría, documento, DXF
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\test_plugin.py    # complemento completo con iface simulado
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\test_commands.py  # flujos escritos como en AutoCAD
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\test_smoke.py     # arranca todos los comandos
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\test_dwelling.py  # vivienda y estructura
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\test_lessons.py   # sigue las lecciones 28 a 37 y 41 a 45
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\test_planos.py    # acotado automático, cuadro al día, grosores y lámina
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\test_selshape.py  # lazo, polígono y círculo; lección 40
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\test_textedit.py  # tomar y editar textos, Esc, ladrillo y piedra
```

## Estructura

```
qplans_cad/
  plugin.py            complemento: modo CAD, docks, barra de estado, teclas, dibujos
  compat.py            compatibilidad Qt5/Qt6
  core/                documento GeoPackage, entidades, geometría, estilos, colores ACI, DXF, ajustes, guía
  engine/              motor de comandos, peticiones, entrada de coordenadas, selección, referencias,
                       herramienta de mapa (mira, rubber bands, pinzamientos)
  commands/            un módulo por área: draw, modify, annotate, dims, layers, blocks, inquiry, view,
                       files, output, settingscmds, param, solids, express, tools, grips, info,
                       urban y networks (elementos paramétricos y redes), walls y openings (encuentros,
                       puertas y ventanas), dwelling, dwelling_symbols y structure (vivienda y estructura)
  ui/                  línea de comandos, cinta, paletas (capas, propiedades, ayuda, bloques, calculadora,
                       tutorial), cuadros de diálogo y selector de color
  data/                guía de AutoCAD (texto y PDF)
  tests/
```

### Escribir un comando propio

Un comando es un generador de Python: cada `yield` es una pregunta en la línea de comandos.
Guarde el archivo y cárguelo con `APPLOAD`:

```python
@command('MARCO', ['MC'], note='Rectángulo con desfase interior')
def MARCO(ctx):
    p1 = yield GetPoint('Precise primera esquina')
    p2 = yield GetCorner('Precise esquina opuesta', base=p1)
    d = yield GetDist('Desfase', default=1.0)
    for a, b in ((p1, p2), ((p1[0] + d, p1[1] + d), (p2[0] - d, p2[1] - d))):
        ctx.add_pline([a, (b[0], a[1]), b, (a[0], b[1])], closed=True)
```

(`command`, `GetPoint`, `GetCorner` y `GetDist` ya están disponibles dentro del archivo cargado.)
