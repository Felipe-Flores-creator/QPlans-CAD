# Planos de vivienda y estructura

Este capítulo del [manual](README.md) explica las pestañas **Vivienda** y **Estructura**: todo lo
necesario para la planta de una casa o un departamento, sus instalaciones interiores y su plano de
estructura. Las medidas de los ejemplos suponen un dibujo en metros.

> **¿Prefiere aprender practicando?** Abra el tutorial (`PRÁCTICA`) y elija el capítulo **Vivienda y
> estructura** (lecciones 28 a 37). El botón **Preparar ejercicio** dibuja la práctica en una zona libre.

Todo lo que se dibuja aquí es **paramétrico**: se cambia con doble clic (o `EDITARURBANO`) y con sus
pinzamientos, y cada cambio se deshace con `U`.

## 1. Muros y tabiques

| Comando | Qué dibuja | Medida inicial |
|---|---|---|
| `MURO` | Muro por su eje | 15 cm |
| `TABIQUE` | Tabique interior | 10 cm |
| `MUROHORMIGON` | Muro de hormigón armado | 20 cm |
| `BARANDA` | Baranda con postes | 5 cm, un poste por metro |

- **Los encuentros se resuelven solos**, en L, en T y en cruz, al dibujar, mover, estirar o borrar.
  Manda el hormigón sobre el muro, y el muro sobre el tabique: el de menor jerarquía llega a la cara
  del otro. Los pilares cortan los muros.
- Opciones: **E**spesor, **J**ustificación (a qué lado del eje queda), **R**adio de curvas y relleno.
- `UNIRMUROS` limpia de una vez los encuentros de un plano hecho antes.
- El pinzamiento del centro de un tramo lo **curva**. Para mover un muro use `DESPLAZA`.

*Practíquelo: lección 28 del tutorial.*

## 2. Puertas, ventanas y vanos

`PUERTA`, `VENTANA` y `VANO` se colocan con un clic sobre un muro. Toman su espesor, lo abren y lo
siguen si se mueve, gira o copia. Si se borran, el muro se cierra.

- **Puerta:** tipos Abatir, Doble hoja, Vaivén, Corredera, Embutida y Plegable. El segundo clic
  indica hacia dónde abre y de qué lado está la bisagra.
- **Ventana:** tipos Corredera, Fija, Abatir y Proyectante, con ancho, alto y antepecho. El rótulo
  `1.5×1.2 a=0.9` es ancho × alto y antepecho.
- No se pueden poner encima de una esquina, un pilar u otro vano: se corren al lugar libre más
  cercano, o avisan «No cabe».
- `CUADROVANOS` numera las iguales con la misma marca (P1, V1...), la escribe en el plano y arma el
  cuadro con cantidades, de todo el dibujo o de la planta que se designe. El cuadro se actualiza solo al
  agregar, cambiar o borrar puertas y ventanas, y marca las nuevas. Si se hizo designando, sigue solo
  a las que se designaron.

*Practíquelo: lecciones 29 (puertas y ventanas) y 30 (cuadro).*

## 3. Recintos y superficies

`RECINTO`: un clic dentro de cada espacio y su nombre. Escribe la superficie útil, medida entre las
caras interiores de los muros. **Se recalcula sola** al mover los muros; las puertas no la interrumpen.
Si los muros no cierran el espacio, use la opción *Dibujar contorno*.

`CUADRORECINTOS` arma el cuadro con piso, superficie, perímetro y total.

*Practíquelo: lección 31.*

## 4. Baño, cocina y muebles

Los artefactos y muebles se dibujan a tamaño real. Cerca de un muro se giran y se **apoyan solos**
contra él; la opción **M**uro desactiva ese apoyo.

| Grupo | Comandos |
|---|---|
| Baño | `INODORO` `BIDE` `LAVAMANOS` `VANITORIO` `TINA` `DUCHA` `RADIADOR` |
| Cocina y lavadero | `MESON` `LAVAPLATOS` `COCINA` `REFRIGERADOR` `LAVAVAJILLAS` `LAVADORA` `LAVADERO` `CALEFONT` |
| Dormitorio | `CAMADOBLE` `CAMASIMPLE` `VELADOR` `CLOSET` `ESCRITORIO` `ESTANTE` |
| Estar y comedor | `SOFA` `SILLON` `MESACENTRO` `RACKTV` `COMEDOR` `COMEDOR4` `SILLA` |

`MESON` y `CLOSET` se dibujan con clics sobre la cara del muro. Si salen hacia el lado contrario,
cambie la **J**ustificación.

*Practíquelo: lección 32.*

## 5. Escaleras, ascensor, niveles y cortes

- `ESCALERA`: Recta, Ele, U o Caracol. Con la altura de piso a piso calcula las contrahuellas y dice si
  es cómoda (dos contrahuellas más una huella, entre 60 y 65 cm). Dibuja la línea de corte y la flecha.
- `ASCENSOR`: caja con cabina y puerta.
- `COTANIVEL`: N.P.T., N.O.G. o N.T.N.
- `MARCACORTE`: línea de corte A-A, con los triángulos hacia donde se mira.

*Practíquelo: lección 33.*

## 6. Instalaciones interiores

| Red | Comandos |
|---|---|
| Agua | `AGUAFRIA` `AGUACALIENTE` `PUNTOAGUA` |
| Desagüe | `DESAGUE` (en el sentido en que escurre) `PILETA` |
| Gas | `CANERIAGAS` `PUNTOGAS` |
| Electricidad | `CANALIZACION` `ENCHUFE` `ENCHUFEDOBLE` `INTERRUPTOR` `INTERRUPTORDOBLE` `CONMUTADOR` `CENTROLUZ` `APLIQUE` `TUBOLED` |
| Corrientes débiles | `PUNTODATOS` `CITOFONO` `DETECTORHUMO` |

Cada red va en su capa (`VIV-AGUA-FRIA`, `VIV-DESAGUE`, `VIV-ELECTRICIDAD`...). Apagando las demás se
imprime un plano por especialidad sobre la misma planta.

*Practíquelo: lección 34.*

## 7. Plano de estructura

- `MALLAEJES` dibuja todos los ejes a partir de sus separaciones (`4 3.5 2x3`), con pilares en los
  cruces si se quiere. `EJEESTRUCTURAL` agrega uno suelto.
- `PILAR`: rectangular, circular o en L. Tiene referencia a su **centro**, así que vigas, ejes y zapatas
  calzan con él.
- `VIGA`: rótulo `V1 20/50` en centímetros. Tipos Viga, Invertida, Cadena y Dintel.
- `LOSA`: por vértices, rectángulo o clic dentro de un recinto; la flecha va en la luz menor.
  `VACIO` marca shafts y pasadas.
- `CIMIENTO` (corrido, con sobrecimiento) y `ZAPATA` (aislada).
- `ENFIERRADURA`: barras con rótulo `4Ø12 L=320`, o `Ø10@20 L=320` si se indica el paso.
- `SECCIONHA`: sección de viga o pilar con estribo y barras, a tamaño real.

Las marcas (P1, V1, L1, Z1...) avanzan solas.

*Practíquelo: lecciones 35 (ejes y pilares), 36 (muros, vigas y losas) y 37 (fundaciones y enfierradura).*

## 8. Cotas, grosores y lámina

- `ACOTARPLANTA` acota la planta: por cada fachada, vanos y quiebres, ejes de los muros y total. Pide la
  escala del plano, que fija el tamaño de los números. Al repetirlo reemplaza sus cotas anteriores.
- `ORDENARCOTAS` separa los números encimados e `INTERRUPCIONCOTA` abre los cruces.
- `PLANTILLACAPAS` pone el grosor de impresión de cada capa. Las capas nuevas ya nacen con él.
- `TRAZAR` agrega norte, escala gráfica y simbología a la derecha de la lámina.

*Practíquelo: lecciones 42 (acotar), 43 (ordenar cotas), 44 (grosores) y 45 (lámina).*

## 9. Límites que conviene conocer

- Son herramientas de **dibujo**: no calculan ni verifican estructuras, caudales ni circuitos. Las
  medidas iniciales son valores corrientes, no un diseño.
- `ACOTARPLANTA` no sigue sola a los muros: si el plano cambia, repítalo. No acota muros curvos ni el
  interior de la planta.
- `CUADRORECINTOS` y los `CUADROVANOS` de versiones anteriores son una foto del momento: si el plano
  cambia, bórrelos y repítalos.
  Los rótulos de los recintos sí se actualizan solos.
- Las puertas y ventanas van en `MURO`, `TABIQUE` y `MUROHORMIGON`, no en líneas sueltas.
