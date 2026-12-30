# Ahorrar tiempo en QPlans-CAD: clonar, matrices, áreas y automatización

Este capítulo del [manual](README.md) reúne todas las herramientas de QPlans-CAD que evitan
dibujar o medir lo mismo dos veces. Va de lo más sencillo a lo más avanzado: copiar objetos,
repetirlos en filas, en círculo o a lo largo de una curva, calcular áreas y perímetros sin
hacer cuentas, y grabar o escribir secuencias de comandos que se ejecutan solas.

Todos los ejemplos de guiones de este capítulo se han probado en QGIS 4.4.

> **¿Prefiere aprender practicando?** Abra el tutorial (menú *Complementos › QPlans-CAD › Tutorial*,
> o escriba `PRÁCTICA`) y elija el capítulo **Ahorrar tiempo** (lecciones 11 a 27). Cada lección
> explica un tema de este capítulo paso a paso, con exactamente lo que hay que escribir y lo que
> debería verse. El botón **Preparar ejercicio** dibuja la figura de práctica en una zona libre del
> dibujo, así que puede equivocarse y repetir sin miedo. Al final de cada sección de este capítulo
> se indica qué lección la practica.

**Contenido**

1. [Trucos que sirven en cualquier comando](#1-trucos-que-sirven-en-cualquier-comando)
2. [Clonar objetos](#2-clonar-objetos)
3. [Matrices: repetir en filas, en círculo o a lo largo de una curva](#3-matrices-repetir-en-filas-en-círculo-o-a-lo-largo-de-una-curva)
4. [Repartir objetos sobre una línea](#4-repartir-objetos-sobre-una-línea)
5. [Áreas y perímetros sin hacer cuentas](#5-áreas-y-perímetros-sin-hacer-cuentas)
6. [Contar, numerar y sacar listados](#6-contar-numerar-y-sacar-listados)
7. [Automatizar secuencias: guiones, macros, parámetros y Python](#7-automatizar-secuencias-guiones-macros-parámetros-y-python)
8. [Tabla rápida: «quiero… → uso…»](#8-tabla-rápida-quiero--uso)
9. [Límites que conviene conocer](#9-límites-que-conviene-conocer)

---

## 1. Trucos que sirven en cualquier comando

### Repetir el último comando

Pulse **Intro** o la **barra espaciadora** con la línea de comandos vacía: se repite el último
comando. Para dibujar diez círculos seguidos basta con escribir `C` una vez.

### Designar objetos sin hacer clic en cada uno

Cuando un comando pide «Designe objetos», además de hacer clic o dibujar una ventana se puede
escribir una opción:

| Escriba | Designa |
|---|---|
| `T` (Todo) | Todos los objetos del dibujo que no estén en capas bloqueadas. |
| `U` (Último) | El último objeto creado. |
| `P` (Previo) | La selección anterior. Muy útil para encadenar `COPIA` → `GIRA` → `ESCALA` sobre los mismos objetos. |
| `V` / `C` | Ventana o Captura, escribiendo las dos esquinas. |
| `G` | Un grupo con nombre (comando `GROUP`). |
| `R` / `A` | Pasar a quitar objetos de la selección o volver a añadir. |

Y sin estar dentro de un comando:

- **`FORMASELECCION`** (o el botón **SEL** de la barra de estado) cambia la forma del área que se dibuja con el
  ratón: rectángulo, lazo, polígono o círculo. Hacia la derecha toma solo lo de dentro; hacia la izquierda, todo lo
  que toca. *Practíquelo: lección 40 del tutorial.*
- **Ctrl+A** (`SELTODO`) selecciona todo.
- **`SELSIMILAR`** selecciona todo lo que se parece a lo designado: mismo tipo, capa, estilo y,
  si es un bloque, mismo nombre. Por ejemplo, haga clic en un árbol y obtendrá todos los árboles.
- **`SELECRAPIDA`** (`QSELECT`) abre un cuadro para filtrar por tipo de objeto, propiedad,
  operador y valor.
- **`FILTRO`** (`FILTER`) acepta una expresión de QGIS sobre los campos del dibujo
  (`entidad`, `capa`, `color`, `texto`…), por ejemplo `"entidad" = 'CIRCLE' AND "capa" = 'Muros'`.
  Recuerda la última expresión usada.

Con los objetos ya seleccionados (en rojo con pinzamientos), cualquier comando de
modificación los usa directamente, sin volver a preguntar.

### Escribir fórmulas en lugar de números

En cualquier distancia, número o coordenada se puede escribir una fórmula: `2*3.5`,
`(12-0.3)/4`, `sqrt(2)`, `@ancho*2,0`. Además:

- **`PARÁMETROS`** (`PARAMETERS`, `PAR`) guarda variables con nombre en el dibujo. Defina
  `ancho = 2.5` y después escriba `ancho`, `ancho*2` o `@ancho,0` en cualquier petición. Si cambia
  el valor del parámetro, las restricciones de cota que dependen de él se recalculan.
- **`'CAL`** dentro de otro comando (con el apóstrofo delante) abre la calculadora sin cerrar el
  comando; el resultado se usa como respuesta. Ejemplo: `CIRCULO`, punto central, `'CAL`, `2*3`
  → círculo de radio 6.
- **`CAL`** sola calcula expresiones en la línea de comandos y **Ctrl+8** (`CALCRAPIDA`) abre la
  calculadora con botones de distancia, ángulo, coordenadas, área y conversiones de unidades.

### Ganar espacio de dibujo

**Ctrl+Mayús+F** o el botón **⛶** de la cinta ponen QPlans-CAD a pantalla completa (**Esc** devuelve la ventana como estaba, también si se
usó la pantalla completa propia de QGIS), sin menús,
barras ni paneles de QGIS. **Ctrl+0** oculta además la cinta y las paletas.

---

## 2. Clonar objetos

| Herramienta | Comando (alias) | Para qué sirve |
|---|---|---|
| Copiar | `COPIA` (`CO`, `CP`) | Copia **varias veces seguidas** desde un punto base: cada clic es una copia nueva, hasta pulsar Intro. |
| Copiar en fila | `COPIA` › opción **Matriz** | Varias copias alineadas a intervalos iguales en un solo paso (ver más abajo). |
| Copiar con desplazamiento | `COPIA` › opción **Desplazamiento** | Copia una vez a una distancia escrita, por ejemplo `5,0`. |
| Pinzamientos | Seleccionar y hacer clic en un pinzamiento | Mover, girar, escalar o hacer simetría **dejando copias**: escriba `C` (o clic derecho › *Copiar (varias)*) y cada clic deja una copia. |
| Girar una copia | `GIRA` (`RO`) › opción **Copia** | Deja el original y crea una copia girada. |
| Escalar una copia | `ESCALA` (`SC`) › opción **Copia** | Deja el original y crea una copia a otra escala. Con **Referencia** se escala hasta una medida conocida. |
| Simetría | `SIMETRÍA` (`MI`) | Copia reflejada; puede conservar o borrar el original. Con `MIRRTEXT = 0` los textos siguen legibles. |
| Desfase (paralelas) | `DESFASE` (`O`, `EQDIST`) | Copia paralela a una distancia. Sigue pidiendo objetos hasta Intro: ideal para muros, veredas o curvas de nivel. Opciones **Punto a atravesar**, **Borrar** el original y **Capa** (copiar a la capa actual). |
| Mover, copiar, girar y escalar | `MOVCOPIAGIRAESCALA` (`MOCORO`) | Las cuatro operaciones en un solo comando, encadenadas sobre los mismos objetos. |
| Copiar a otra capa | `COPIARACAPA` (`COPYTOLAYER`) | Duplica los objetos en otra capa (por ejemplo, de «Proyecto» a «Existente»). |
| Portapapeles | **Ctrl+C**, **Ctrl+X**, **Ctrl+V** | Entre dibujos abiertos. **Ctrl+Mayús+C** copia con punto base y **Ctrl+Mayús+V** pega como bloque. |
| Copiar de dentro de un bloque | `COPIARANIDADO` (`NCOPY`) | Copia objetos de un bloque como objetos sueltos, sin descomponerlo. |
| Igualar propiedades | `IGUALARPROP` (`MA`) | Copia capa, color, tipo de línea y demás de un objeto a otros. No clona la geometría, pero ahorra reasignar propiedades. |

### COPIA › Matriz paso a paso

1. Escriba `CO`, designe los objetos y pulse Intro.
2. Haga clic en el punto base.
3. Escriba `M` (Matriz) e indique el **número de elementos**, contando el original.
4. Haga clic en el segundo punto:
   - Sin más, ese punto es la distancia entre **cada** copia: 6 elementos a 10 m ocupan 50 m.
   - Si antes escribe `A` (**Ajustar**), ese punto es donde queda **la última** copia y las demás
     se reparten entre medio: 5 elementos ajustados a 8 m quedan cada 2 m.

*Practíquelo: lecciones 11 (copiar), 12 (pinzamientos, girar y escalar con copia) y 13 (desfase) del tutorial.*

### Bloques: dibujar una vez, insertar muchas

Si un objeto se repite (una puerta, un poste, un árbol con su leyenda), conviértalo en bloque
con `BLOQUE` (`B`) e insértelo con `INSERTAR` (`I`) o desde la paleta de bloques (**Ctrl+3**).
Las ventajas frente a copiar líneas sueltas:

- Al redefinir el bloque cambian todas sus inserciones a la vez.
- `CONTAR` (`COUNT`) dice cuántos hay de cada uno e inserta la tabla de recuento.
- `REEMPLAZARBLOQUE` (`BLOCKREPLACE`) cambia todas las inserciones de un bloque por otro.
- Los atributos (`ATRDEF`) se rellenan al insertar y se exportan a Excel (ver la sección 6).

---

## 3. Matrices: repetir en filas, en círculo o a lo largo de una curva

| Tipo | Comando (alias) | Resultado |
|---|---|---|
| Rectangular | `MATRIZRECT` (`AR`, `ARRAYRECT`) | Filas y columnas: estacionamientos, pilares, butacas, baldosas. |
| Polar (circular) | `MATRIZPOLAR` (`ARRAYPOLAR`) | Alrededor de un centro: sillas alrededor de una mesa, pernos de una brida, rayos de una rotonda. |
| De trayectoria | `MATRIZTRAYECTORIA` (`ARRAYPATH`) | A lo largo de una línea, arco o polilínea: postes, árboles o soleras a lo largo de una calle curva. |
| Preguntar el tipo | `MATRIZ` (`ARRAY`) | Pregunta Rectangular / Trayectoria / Polar. |
| Con cuadro de diálogo | `MATRIZCLASICA` (`ARRAYCLASSIC`) | Rectangular (con ángulo de filas) o polar en un formulario; crea copias independientes. |

### Matriz rectangular

1. `AR`, designe los objetos, Intro.
2. Aparece una matriz de 4 columnas × 3 filas con un intervalo de 1,5 veces el tamaño del objeto.
3. Ajústela con las opciones y termine con **SALir** (o Intro):
   - `COL`: número de columnas y distancia entre columnas.
   - `F`: número de filas y distancia entre filas.
   - `I` (Intervalo): las dos distancias.
   - `REC` (Recuento): columnas y filas a la vez.

Las distancias pueden ser negativas para crecer hacia la izquierda o hacia abajo.

### Matriz polar (copias en círculo)

1. `MATRIZPOLAR`, designe los objetos, Intro.
2. Haga clic en el **punto central**.
3. Indique el **número de elementos**, contando el original.
4. Indique el **ángulo de relleno**: `360` para el círculo completo. Positivo gira en sentido
   antihorario y negativo, en sentido horario.
5. **¿Girar los elementos?** `Sí` los orienta hacia el centro (sillas mirando a la mesa); `No` los
   copia siempre en la misma orientación (por ejemplo, textos).

Reparto de los elementos:

- Con 360° quedan a intervalos iguales de 360/n: 8 sillas → una cada 45°.
- Con otro ángulo, el primero y el último quedan en los extremos: 5 elementos en 180° → uno
  cada 45° (0°, 45°, 90°, 135° y 180°).

### Matriz de trayectoria

1. `MATRIZTRAYECTORIA`, designe los objetos, Intro.
2. Designe la curva (línea, arco, círculo o polilínea).
3. **Método**:
   - `Medir`: una distancia fija entre elementos (postes cada 25 m). Lo que sobra al final queda
     sin elemento.
   - `Dividir`: un número de elementos repartidos de punta a punta.
4. **¿Alinear con la trayectoria?** `Sí` gira cada elemento según la dirección de la curva.

Atención: el objeto de origen **se traslada al inicio de la curva**, que es donde empieza la
matriz. Dibújelo donde quiera y no se preocupe por ponerlo encima de la línea.

### Matrices asociativas: editar todas las copias a la vez

Por defecto las matrices son **asociativas** (variable `ARRAYASSOCIATIVITY = 1`):

- Un clic sobre cualquier copia selecciona toda la matriz.
- **`EDITARMATRIZ`** (`ARRAYEDIT`) cambia filas, columnas, intervalos, número de elementos,
  ángulo de relleno o método, y la matriz se regenera.
- Si modifica el **objeto de origen**, todas las copias se actualizan solas. En las de trayectoria,
  si modifica la **curva**, las copias la siguen.
- **`DESCOMPONER`** (`EXPLODE`) separa la matriz en objetos independientes.

Con `MODIVAR ARRAYASSOCIATIVITY 0` las matrices nuevas se crean ya como copias independientes.

*Practíquelo: lecciones 14 (rectangular), 15 (polar), 16 (trayectoria) y 17 (editar matrices) del tutorial.*

---

## 4. Repartir objetos sobre una línea

| Herramienta | Comando (alias) | Qué hace |
|---|---|---|
| Dividir | `DIVIDE` (`DIV`) | Divide un objeto en **n partes iguales** y marca las divisiones con puntos o con un **bloque** (opción `B`). En curvas cerradas también marca el punto inicial. |
| Graduar | `GRADUA` (`ME`, `MEASURE`) | Marca un punto o un bloque **cada x metros**, empezando por el extremo más cercano a donde se hizo clic. |
| Árboles, palmeras, arbustos | `ARBOL`, `PALMERA`, `ARBUSTO` | Se colocan varios seguidos, clic tras clic. |

Ejemplo: postes de alumbrado cada 25 m a lo largo de una vereda curva.

1. Dibuje el poste y conviértalo en bloque `Poste` con `BLOQUE`.
2. `GRADUA`, haga clic en la vereda cerca del extremo donde debe empezar, escriba `B`, `Poste`
   y `25`. Los bloques quedan alineados con la vereda.

Con `DIVIDE` › `B` el programa pregunta además si alinear el bloque con el objeto.

Para que los puntos de `DIVIDE` y `GRADUA` se vean, elija un estilo de punto con `DDPTYPE`.

*Practíquelo: lección 18 del tutorial.*

---

## 5. Áreas y perímetros sin hacer cuentas

QPlans-CAD muestra las medidas en la unidad elegida en la barra de estado (botón de unidad, o
el comando `LENUNIT`); las áreas aparecen en la unidad cuadrada correspondiente (m², cm²…).

### Ver el área de un objeto al instante

- **Paleta Propiedades (Ctrl+1).** Con un solo objeto seleccionado muestra su **Área** y su
  **Longitud** (el perímetro, si es cerrado). En un círculo, también radio, diámetro y
  circunferencia. Con **varios** objetos seleccionados muestra el **Área total** de los cerrados y
  la **Longitud total**: seleccione todos los recintos de una capa con `SELSIMILAR` y lea la suma.
- **`LIST`** (`LI`) escribe en el historial (F2) todos los datos del objeto: área, perímetro,
  vértices…

### AREA: puntos, objetos, sumas y restas

`AREA` (`AA`) mide de tres maneras:

| Cómo | Qué escribir |
|---|---|
| Por puntos | Haga clic en las esquinas y pulse Intro: área y perímetro del polígono. |
| Un objeto | `O` y haga clic en el círculo, la polilínea cerrada, el sombreado o la región. |
| Sumar y restar | `A` (Añadir área) o `R` (Restar área), y después puntos u `O` (objetos). Con `O` puede hacer clic en **varios objetos seguidos**; Intro deja de designar. Tras cada uno se muestra el **área total** acumulada. Intro otra vez termina. |

Ejemplo: superficie útil de un departamento menos el patio de luz. `AREA`, `A`, `O`, clic en el
contorno exterior, Intro; `R`, `O`, clic en el patio, Intro; Intro. El último «Área total» es la
superficie neta.

El último resultado queda guardado en la variable `AREA`.

*Practíquelo: lecciones 19 (Propiedades) y 20 (sumar y restar) del tutorial.*

### Medición rápida haciendo clic dentro de un recinto

`MEDIRGEOM` (`MEA`) › **Rápido**: haga clic **dentro** de cualquier recinto cerrado y se
muestran su área y perímetro, con el contorno resaltado. El recinto **no necesita ser una
polilínea cerrada**: basta con que esté encerrado por líneas, arcos o polilíneas. Siga haciendo
clic en otros recintos; Intro termina. Es la forma más rápida de medir todas las piezas de una
planta.

Otras opciones de `MEDIRGEOM`: **Distancia**, **Radio**, **Ángulo**, **Área** (como `AREA`) y
**Volumen** (área por la altura de extrusión del objeto, o por una altura que se escribe).

*Practíquelo: lección 21 del tutorial.*

### Convertir un recinto en polilínea: CONTORNO

`CONTORNO` (`BO`, `BOUNDARY`): haga clic dentro de un recinto y se crea una **polilínea cerrada**
con su forma. Sirve para tener un objeto al que pedirle el área, ponerle un campo de área o
sombrearlo.

### Propiedades físicas: PROPFIS

`PROPFIS` (`MASSPROP`) da, para cada objeto cerrado designado: área, perímetro, cuadro
delimitador, centroide, momentos de inercia y, si tiene altura de extrusión, volumen.

### Etiquetas de área que se mantienen al día: CAMPO

`CAMPO` (`FIELD`) inserta un texto con el **área**, el **perímetro**, la **longitud** o las
**coordenadas** de un objeto, enlazado a él:

1. `CAMPO`, opción `Area` (o `Perimetro`, `Longitud`, `Coordenadas`).
2. Haga clic en el objeto (por ejemplo, la polilínea de un recinto).
3. Haga clic donde va el texto.
4. Escriba el texto que va delante (opcional), por ejemplo `Sup. = `.
5. ¿Mostrar la unidad? Intro (Sí) escribe `24 m²`; `N` escribe solo el número.

**Se actualiza sola:** si estira, escala o modifica el recinto de cualquier forma, la etiqueta se
recalcula en el mismo momento (y `U` deshace las dos cosas juntas). Si borra el recinto, la
etiqueta muestra `####`. `ACTUALIZARCAMPO` (`UPDATEFIELD`) solo hace falta para los campos de
fecha y hora. El número usa los decimales de `LUPREC` y la unidad activa del dibujo.

`CAMPO` también inserta fecha, hora, nombre del archivo, autor, título, número de objetos o
cualquier expresión de QGIS: útil para cajetines que se completan solos.

*Practíquelo: lección 22 del tutorial.*

### Cuadro de superficies automático: CUADROSUPERFICIES

`CUADROSUPERFICIES` (`CSUP`, `AREATABLE`; en la cinta, *Inicio › Utilidades › Cuadro de
superficies*) hace en un solo comando todo el cuadro de superficies de una planta:

1. Escriba `CUADROSUPERFICIES` y elija cómo designar los recintos:
   - Intro (**Objetos**): dibuje una ventana que encierre la planta; se toman las polilíneas
     cerradas, círculos y regiones. Los sombreados solo se usan si no hay otros contornos, para no
     contar dos veces el mismo recinto.
   - `I` (**Interior**): haga clic **dentro** de cada recinto, aunque esté cerrado por líneas
     sueltas; se crea su contorno como polilínea cerrada. Intro al terminar.
2. ¿Poner etiquetas? Intro (Sí): cada recinto recibe una etiqueta de superficie (un `CAMPO`, que se
   actualiza sola).
3. Haga clic donde va la tabla (Intro = sin tabla).

Resultado:

- La línea de comandos lista cada recinto con su superficie y perímetro, y el **TOTAL**.
- Si dentro de un recinto hay un texto (Dormitorio, Baño, Estar…), ese texto es su **nombre**, y
  la etiqueta se coloca debajo de él. Si no, se numera «Recinto 1», «Recinto 2»…
- La tabla «Cuadro de superficies» tiene las columnas N°, Recinto, Superficie y Perímetro, y una
  fila **TOTAL** que es una fórmula (`=SUM`). La letra toma el tamaño de los nombres de los
  recintos.

Las etiquetas se actualizan solas; la tabla no. Si cambia un recinto, borre la tabla y repita el
comando sin etiquetas, o corrija la celda con `EDITTABLA` (el TOTAL se recalcula).

*Practíquelo: lección 23 del tutorial.*

**A mano, con una tabla propia:** `TABLA` (`TB`) acepta fórmulas en las celdas: `=SUM(B2:B9)`,
`=A1+B2`, `AVERAGE`, `COUNT`. Se edita con `EDITTABLA` o con doble clic.

**En Excel u otra hoja de cálculo:**

1. `EXTRACCIONDATOS` (`DX`, `DATAEXTRACTION`).
2. Designe los objetos (o Intro para todo el dibujo).
3. Guarde el CSV. Contiene, por objeto: tipo, capa, color, **longitud**, **área**, coordenadas del
   centroide, texto, bloque y atributos.
4. Ábralo en Excel y use una tabla dinámica por capa: obtendrá la superficie por uso (Muros,
   Áreas verdes, Pavimentos…) y el metraje de cada red.

---

## 6. Contar, numerar y sacar listados

| Herramienta | Comando (alias) | Qué hace |
|---|---|---|
| Contar bloques | `CONTAR` (`COUNT`) | Cuenta las inserciones de cada bloque. Opciones: **Seleccionar** las de un bloque o insertar una **Tabla** de recuento. |
| Numerar textos | `NUMERARTEXTO` (`TCOUNT`) | Numera textos ordenados por X, por Y o por orden de selección, con número inicial e incremento (`1,1`, `101,1`, `10,10`). Como **prefijo**, **sufijo**, **sobrescribiendo** o **reemplazando** una marca. Ideal para numerar lotes, estacionamientos o cámaras. |
| Exportar atributos | `EXPORTARATRIBUTOS` (`ATTOUT`) | Escribe los atributos de los bloques en un archivo editable. |
| Importar atributos | `IMPORTARATRIBUTOS` (`ATTIN`) | Lee ese archivo ya corregido (en Excel, por ejemplo) y actualiza los bloques. |
| Extraer datos | `EXTRACCIONDATOS` (`DX`) | Exporta a CSV las propiedades de los objetos (ver la sección 5). |
| Listar todo | `LISTBD` (`DBLIST`) | Escribe en el historial los datos de todos los objetos del dibujo. |

Para numerar lotes rápidamente: escriba un texto `L` en cada lote (`COPIA` en modo múltiple
sirve), selecciónelos todos con `SELSIMILAR`, ejecute `NUMERARTEXTO`, ordene por `X` y elija
**Sobrescribir** o **Sufijo**.

*Practíquelo: lección 24 del tutorial.*

---

## 7. Automatizar secuencias: guiones, macros, parámetros y Python

### Guiones (.scr)

Un guion es un archivo de texto con lo mismo que escribiría en la línea de comandos. Se ejecuta
con `GUION` (`SCRIPT`, `SCR`). Las reglas son las de AutoCAD:

- **Cada espacio o salto de línea equivale a pulsar Intro.** Una línea vacía es un Intro: termina
  el comando en curso y, si no hay ninguno, **repite el último**. Cuente bien los Intro.
- Lo que va después de `;` es un comentario.
- Donde se pide un texto con espacios (el texto de `CAMPO`, de `TEXTO`…), el espacio no corta: se
  toma toda la línea.
- Los objetos se designan escribiendo `T` (todo), `U` (último), `P` (previo), una ventana
  (`V` y dos esquinas) o **un punto que esté sobre el objeto**. Esto último también vale donde se
  pide un solo objeto (`AREA` › `O`, `DIVIDE`, `DESFASE`, `CAMPO`…).
  Donde se pide un solo objeto también vale `U` (el último creado), salvo en los comandos en
  que `U` es la opción Deshacer, como `DESFASE`: allí use un punto.
- `RETARDO 500` (`DELAY`) espera medio segundo. `REPETIRGUION` (`RSCRIPT`) al final vuelve a
  empezar el guion (Esc lo detiene).
- Esc detiene el guion en cualquier momento. Cada comando se deshace por separado con `U`.

Guion de ejemplo, comentado (guárdelo como `mesas.scr`):

```
; mesa redonda con 8 sillas mirando al centro
CIRCULO 0,0 0.6
RECTANG 1,-0.2 1.4,0.2
MATRIZPOLAR U

0,0 8 360 S
; 15 estacionamientos de 2.5 x 5 m: 5 columnas y 3 filas
RECTANG 10,0 12.5,5
MATRIZRECT U

COL 5 2.5
F 3 5
SAL
; 6 postes en línea cada 10 m
CIRCULO 0,20 0.2
COPIA U

0,20 M 6 10,20
; área de un recinto, designado con un punto de su borde
RECTANG 0,50 4,53
AREA O 0,50
```

En `MATRIZPOLAR U` y `MATRIZRECT U`, la línea vacía de debajo es el Intro que termina la
designación.

### Grabadora de acciones (macros sin escribir nada)

1. `GRABARACCION` (`ACTRECORD`): en la barra de estado aparece la marca de grabación.
2. Trabaje normalmente: se graban los comandos, los valores escritos, los clics y las selecciones.
   Con `MENSAJEACCION` (`ACTUSERMESSAGE`) se añade una nota al guion.
3. `DETENERACCION` (`ACTSTOP`) termina y pide un nombre para la macro.
4. `REPRODUCIRACCION` (`ACTPLAY`):
   - **Reproducir**: la ejecuta de nuevo.
   - **Suprimir**: la borra.
   - **Exportar**: la guarda como archivo `.scr` para editarla o compartirla.

Las macros se guardan en los ajustes de QGIS del usuario y están disponibles en todos los
dibujos. Los clics se graban como coordenadas, así que la macro repite el trabajo **en los mismos
puntos**. Las selecciones con ventana o clic se graban por identificador de objeto y solo
funcionan en el mismo dibujo. Para una macro reutilizable, exporte el `.scr` y cambie esas
selecciones por `U`, `P` o `T`.

### Parámetros: un valor, muchos usos

Con `PARÁMETROS` › `Nuevo` defina, por ejemplo, `ancho = 2.5`, `largo = 5` y `pasillo = 6`. Úselos
al dibujar (`RECTANG 0,0 @ancho,largo`) y en las matrices (`COL 10 ancho`, `F 2 largo+pasillo`).
Para cambiar el módulo, edite el parámetro y vuelva a ejecutar el guion.

*Practíquelo: lecciones 25 (parámetros), 26 (macros) y 27 (guiones) del tutorial.*

### Alias propios

`EDITARALIAS` (`ALIASEDIT`) crea sus propios atajos de comando, como el `acad.pgp` de AutoCAD:
por ejemplo `MP` para `MATRIZPOLAR` o `ACF` para `ACTUALIZARCAMPO`. Se guardan en los ajustes de
QGIS del usuario.

### Python: automatización sin límites

AutoLISP y VBA se sustituyen por Python:

- `CONSOLA` (`PYTHON`, `VLISP`) abre la consola de Python de QGIS. Desde ella se manejan los
  comandos:

  ```python
  qpc = qgis.utils.plugins["qplans_cad"]
  # 20 círculos de radio 0.5 cada 3 m, como si se escribieran en la línea de comandos
  qpc.engine.run_script("".join("CIRCULO %d,0 0.5\n" % (i * 3) for i in range(20)))
  ```

- `CARGAAPL` (`APPLOAD`, `AP`) carga un archivo `.py` que puede definir **comandos nuevos** con el
  decorador `@command`, que luego se usan como cualquier otro (con alias, Intro para repetir,
  deshacer…). Vea [Escribir un comando propio](README.md#escribir-un-comando-propio).

---

## 8. Tabla rápida: «quiero… → uso…»

| Quiero… | Uso |
|---|---|
| Copiar algo muchas veces, haciendo clic | `CO` (cada clic, una copia) o pinzamiento + `C` |
| N copias en fila a la misma distancia | `CO` › `M`, o `AR` con 1 fila |
| N copias repartidas entre dos puntos | `CO` › `M` › `A` (Ajustar) |
| Una cuadrícula de copias | `AR` (`MATRIZRECT`) |
| Copias en círculo o en un arco | `MATRIZPOLAR` |
| Copias a lo largo de una calle curva | `MATRIZTRAYECTORIA` o `GRADUA` con bloque |
| Paralelas a una distancia | `O` (`DESFASE`) |
| Cambiar todas las copias de una vez | Matriz asociativa + `EDITARMATRIZ`, o bloque + redefinir |
| Ver el área de un objeto | Seleccionarlo y **Ctrl+1** |
| Medir muchos recintos rápido | `MEA` › `Rápido` y clic dentro de cada uno |
| Sumar y restar superficies | `AREA` › `A` / `R` |
| Sumar las áreas de lo seleccionado | Ctrl+1 con varios objetos seleccionados: «Área total» |
| Etiqueta de superficie en el plano | `CAMPO` › `Area` (se actualiza sola) |
| Cuadro de superficies | `CUADROSUPERFICIES`, o `DX` a Excel |
| Saber cuántos bloques hay | `CONTAR` › `Tabla` |
| Numerar lotes o cámaras | `NUMERARTEXTO` |
| Repetir un trabajo cada semana | `GRABARACCION` / `DETENERACCION` / `REPRODUCIRACCION`, o un `.scr` |
| Algo que ningún comando hace | Python: `CONSOLA` o `CARGAAPL` con `@command` |

---

## 9. Límites que conviene conocer

- La **tabla** de `CUADROSUPERFICIES` no se recalcula sola (las etiquetas sí): si cambia un
  recinto, vuelva a crearla o corrija la celda con `EDITTABLA`.
- `MATRIZPOLAR` pide número de elementos y ángulo de relleno. No tiene la opción «ángulo entre
  elementos»: para 10 elementos cada 15°, indique 10 elementos y un relleno de 135° (9 × 15°).
- `EDITARMATRIZ` en una matriz polar cambia el número de elementos y el ángulo de relleno, pero no
  la opción de girar los elementos. Para eso, descompóngala y vuelva a crearla.
- `FILTRO` trabaja sobre los campos del dibujo (`entidad`, `capa`, `color`, `texto`…), no sobre el
  área calculada.
- Las macros grabadas repiten los clics en las mismas coordenadas y las selecciones por
  identificador (ver la sección 7).
