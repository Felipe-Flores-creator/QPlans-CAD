# Comandos de QPlans-CAD

Tabla generada a partir del registro de comandos. Estado:

- **Completo**: funciona como en AutoCAD (en 2D).
- **Parcial**: funciona, con las limitaciones indicadas en la nota.
- **Equivalente QGIS**: abre la herramienta de QGIS que cumple esa función.
- **Solo referencia**: muestra qué hace en AutoCAD (texto de la guía) y cómo resolverlo; no dibuja.

Totales: 673 comandos — 412 completos, 72 parciales, 26 equivalentes QGIS, 163 de referencia.

## 1. Interfaz general

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `CADFULLSCREEN` | PANTALLACOMPLETA | ESPACIOCAD, PANTALLACOMPLETA, PCOMPLETA | Completo | Ctrl+Mayús+F o el botón ⛶ de la cinta; Esc para volver. Oculta menús, barras y paneles de QGIS. |
| `CLEANSCREENON` | PANTALLALIMPIA | PANTALLALIMPIA | Completo | Ctrl+0 |
| `COMMANDLINE` | LÍNEACOMANDOS | COMMANDLINEHIDE, LINEACOMANDOS, LÍNEACOMANDOS | Completo | Ctrl+9 |
| `FILETABCLOSE` |  |  | Solo referencia | Use DRAWINGS para cambiar de dibujo. |
| `HELP` | AYUDA | ?, APRENDER, AYUDA | Completo | F1. Busca en la guía de AutoCAD (la del PDF) y dice cómo se hace cada cosa en QPlans-CAD. |
| `LAYOUTTAB` |  |  | Equivalente QGIS | Las presentaciones son composiciones de QGIS: LAYOUT. |
| `MENUBAR` |  |  | Equivalente QGIS | QGIS tiene siempre su barra de menús; los comandos de QPlans-CAD están en el menú Complementos > QPlans-CAD y en la cinta. |
| `NAVBAR` | BARRANAV | BARRANAV | Equivalente QGIS | Las herramientas de navegación de QGIS (Desplazar, Zoom) están en la barra Navegación de mapas. |
| `RIBBON` | CINTA | CINTA, RIBBONCLOSE | Completo | Muestra u oculta la cinta de opciones. |
| `TEXTSCR` | HISTORIAL | COMMANDHISTORY, HISTORIAL | Completo | F2 |

## 2. Archivos (menú de aplicación)

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `AUDIT` | REVISIÓN | REVISION, REVISIÓN | Completo | Busca y corrige geometrías no válidas, entidades sin capa y referencias huérfanas. |
| `CLOSE` | CERRAR | CERRAR | Completo | Quita el dibujo actual del proyecto de QGIS (el archivo se conserva). |
| `CLOSEALL` | CERRARTODO | CERRARTODO | Completo |  |
| `DIGITALSIGN` |  |  | Solo referencia | Firme el PDF o el ZIP de ETRANSMIT con una herramienta de firma externa. |
| `DWGPROPS` | PROPSDIB | PROPSDIB | Completo | Título, asunto, autor, palabras clave y comentarios. |
| `ETRANSMIT` | ETRANSMITIR | ETRANSMITIR | Completo | Empaqueta en un ZIP el dibujo, su DXF, las referencias externas y las imágenes adjuntas. |
| `EXPORT` | EXPORTAR | DXFOUT, EXP, EXPORTAR | Completo | DXF (AutoCAD), DWG (con ODA), PDF/PNG/SVG (como TRAZAR), Shapefile, GeoJSON o KML de las entidades. |
| `EXPORTLAYOUT` |  |  | Solo referencia | Exporte la composición a PDF o imagen con PLOT. |
| `IMPORT` | IMPORTAR | DWGIN, DXFIN, IMPORTAR | Completo | Inserta un DXF/DWG en el dibujo actual (capas, bloques, textos, cotas), o capas vectoriales de QGIS. |
| `NEW` | NUEVO | NUEVO, QNEW, RNUEVO | Completo | Crea un dibujo (GeoPackage) eligiendo el sistema de referencia y, opcionalmente, una plantilla (.gpkg). |
| `OPEN` | ABRE | ABRE, ABRIR, FILEOPEN | Completo | Abre dibujos .gpkg de QPlans-CAD; los .dxf (y .dwg con ODA File Converter) se convierten a un dibujo nuevo. |
| `PARTIALOPEN` |  |  | Equivalente QGIS | Abra el dibujo con OPEN y apague capas con LAYER; QGIS solo dibuja lo visible en pantalla. |
| `PLOT` | TRAZAR | IMPRIMIR, PLOTTERMANAGER, PRINT, TRAZAR | Completo | Papel, orientación, área (Extensión, Pantalla, Ventana, Límites), escala, monocromo (estilo de trazado monochrome.ctb), grosores, cajetín, norte, escala gráfica, simbología y sello. Salida PDF, PNG, SVG o composición de QGIS para imprimir. |
| `PUBLISH` | PUBLICAR | BATCHPLOT, PUBLICAR | Completo | Un PDF de varias hojas: una por cada vista guardada (VIEW) o por cada composición del proyecto. |
| `PURGE` | LIMPIA | LIMPIA, LIMPIAR, PU | Completo | Elimina capas, bloques, tipos de línea, estilos de texto y grupos que no se usan. |
| `QSAVE` | GUARDARR | GUARDAR, GUARDARR, SAVE | Completo | Los cambios ya se escriben en el GeoPackage al hacerlos; GUARDAR además registra la fecha y el historial. |
| `QUIT` | SALIR | EXIT, FIN, SALIR | Equivalente QGIS | Guarda los dibujos; cierre QGIS con su menú Proyecto > Salir. |
| `RECOVER` | RECUPERAR | DRAWINGRECOVERY, RECUPERAR | Completo | Abre un dibujo y ejecuta REVISIÓN corrigiendo errores. |
| `RECOVERALL` |  |  | Solo referencia | Use RECOVER en cada dibujo. |
| `SAVEALL` | GUARDARTODO | GUARDARTODO | Completo |  |
| `SAVEAS` | GUARDARCOMO | GCOMO, GUARDARCOMO | Completo | Copia a otro .gpkg, o guarda como DXF R12 / DWG (con ODA File Converter). |
| `SECURITYOPTIONS` |  |  | Solo referencia | Proteja el archivo .gpkg con los permisos del sistema operativo. |
| `STATUS` | ESTADO | ESTADO | Completo |  |
| `UNITS` | UNIDADES | DDUNITS, UN, UNIDADES | Completo | Tipo y precisión de longitudes y ángulos, dirección de 0°, sentido horario y unidades de inserción. |

## 3. Pestaña Inicio

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `3DPOLY` | 3DPOL | 3DPOL, 3P | Parcial | Se dibuja como polilínea 2D sin arcos; la elevación se guarda en la propiedad Elevación. |
| `ALIGN` | ALINEAR | AL, ALINEAR | Completo | Uno o dos pares de puntos, con escala opcional. |
| `ARC` | ARCO | A, ARCO | Completo | Los 11 métodos: 3 puntos; Inicio-Centro-Fin/Ángulo/Longitud; Inicio-Fin-Ángulo/Dirección/Radio; Centro-Inicio-Fin/Ángulo/Longitud y Continuar (Intro en el primer punto). |
| `AREA` | AREA | AA | Completo | Añadir/Restar con varios objetos seguidos. |
| `AREATABLE` | CUADROSUPERFICIES | CSUP, CUADROAREAS, CUADROSUPERFICIES, CUADROÁREAS, SUPERFICIES, TABLASUPERFICIES | Completo | Mide de una vez varios recintos (objetos cerrados, o clic dentro de zonas cerradas por líneas), pone en cada uno una etiqueta de superficie que se actualiza sola y arma la tabla con el total. |
| `ARRAYCLASSIC` | MATRIZCLASICA | MATRIZCLASICA | Parcial | Cuadro de diálogo simplificado; crea copias independientes (no asociativas). |
| `ARRAYEDIT` | EDITARMATRIZ | EDITARMATRIZ | Completo | Cambia filas, columnas, intervalos, número de elementos o método y regenera la matriz (también las de trayectoria). Editar el objeto de origen o la curva actualiza la matriz sola. |
| `ARRAYPATH` | MATRIZTRAYECTORIA | MATRIZTRAYECTORIA | Completo |  |
| `ARRAYPOLAR` | MATRIZPOLAR | MATRIZPOLAR | Completo |  |
| `ARRAYRECT` | MATRIZRECT | AR, ARRAY, MATRIZ, MATRIZRECT | Completo | Matriz asociativa: las copias se seleccionan juntas, se editan con ARRAYEDIT y siguen al objeto de origen al modificarlo. ARRAYASSOCIATIVITY = 0 crea copias independientes. |
| `ATTDEF` | ATRDEF | ATRDEF, ATT, DDATTDEF | Completo | Etiqueta, mensaje, valor por defecto y modo Constante. |
| `ATTSYNC` | SINCATR | SINCATR | Completo |  |
| `BATTMAN` | ADMINATR | ADMINATR | Parcial | Cambia mensaje y valor por defecto de los atributos de un bloque. |
| `BEDIT` | EDITARBLOQUE | BE, EDITARBLOQUE | Completo | El contenido del bloque se coloca en el punto base (0,0). Edítelo y escriba BCLOSE para guardar. |
| `BLEND` | FUSIONCURVAS | FUSIONAR, FUSIONCURVAS | Completo | Crea una spline cúbica tangente a los dos extremos designados (continuidad Tangente). |
| `BLOCK` | BLOQUE | -BLOCK, B, BLOQUE | Completo | Nombre, punto base, objetos y Retener / Convertir en bloque / Suprimir. |
| `BOUNDARY` | CONTORNO | BO, CONTORNO | Completo |  |
| `BREAK` | PARTE | BR, PARTE | Completo |  |
| `BREAKATPOINT` | PARTEENPUNTO | PARTEENPUNTO | Completo |  |
| `CHAMFER` | CHAFLÁN | CHA, CHAFLAN, CHAFLÁN | Completo | Por distancias o por distancia y ángulo; Polilínea. |
| `CHSPACE` | CAMBIAESPACIO | CAMBIAESPACIO | Solo referencia | QPlans-CAD solo tiene espacio modelo: las presentaciones son composiciones de impresión de QGIS. |
| `CIRCLE` | CÍRCULO | C, CIRCULO, CÍRCULO | Completo | Centro-Radio, Centro-Diámetro, 2P, 3P, Ttr y Tan-Tan-Tan (TTT para tres líneas). |
| `CLASSICGROUP` | GRUPOCLÁSICO | GRUPOCLASICO, GRUPOCLÁSICO | Completo |  |
| `COLOR` | COLOR | COL, COLOUR, DDCOLOR | Completo | Sin selección cambia el color actual (CECOLOR); con objetos seleccionados, su color. |
| `COPY` | COPIA | CO, COPIA, CP | Completo | Modo Múltiple, Desplazamiento y Matriz. |
| `COPYBASE` | COPIABASE | COPIABASE | Completo | Ctrl+Mayús+C |
| `COPYCLIP` | COPIARPP | COPIARPP | Completo | Ctrl+C |
| `COPYTOLAYER` | COPIARACAPA | COPIARACAPA | Completo |  |
| `COUNT` | CONTAR | CONTAR | Completo | Cuenta las inserciones de cada bloque; permite seleccionarlas e insertar una tabla. |
| `CUTCLIP` | CORTARPP | CORTARPP | Completo | Ctrl+X |
| `DIM` | ACOTAR | ACOTAR | Completo | Cota inteligente: designe una línea (alineada), un arco (radio) o un círculo (diámetro), o precise dos puntos (lineal). Opciones Línea base y Continua. |
| `DIST` | DIST | DI, DISTANCIA | Completo |  |
| `DIVIDE` | DIVIDE | DIV | Completo |  |
| `DONUT` | ARANDELA | ARANDELA, DO | Completo |  |
| `DRAWORDER` | ORDENAOBJETOS | DR, ORDENAOBJETOS | Completo |  |
| `EATTEDIT` | EDITATR | ATE, ATTEDIT, DDATTE, EDITATR | Completo |  |
| `ELLIPSE` | ELIPSE | EL, ELIPSE | Completo |  |
| `ERASE` | BORRA | BORRA, BORRAR, E | Completo |  |
| `EXPLODE` | DESCOMP | DESCOMP, X | Completo | Bloques, matrices, cotas, tablas y grupos de líneas múltiples; polilíneas en líneas y arcos; sombreados y regiones en polilíneas; textos múltiples en textos. |
| `EXTEND` | ALARGA | ALARGA, EX | Completo | Líneas, arcos y polilíneas abiertas. |
| `FILLET` | EMPALME | EMPALME, F | Completo | Líneas y tramos rectos de polilínea (radio 0 = esquina), opción Polilínea para todos los vértices, Recortar/No recortar y Múltiple. Arco-línea aún no está disponible. |
| `GRADIENT` | DEGRADADO | DEGRADADO, GD | Parcial | Degradado lineal de un color al color de fondo; el ángulo se controla con Ángulo. |
| `GROUP` | GRUPO | G, GRUPO | Completo |  |
| `GROUPEDIT` | EDITARGRUPO | EDITARGRUPO | Completo | Añadir objetos, Eliminar objetos y Cambiar nombre. |
| `HATCH` | SOMBREA | BH, H, SB, SOMBREA | Completo | Detección de contornos por punto interno (con islas) o por objetos. Los patrones ANSI y los más usados se dibujan con simbología QGIS; algunos son aproximados. Es asociativo (HPASSOC = 1): sigue a su contorno al moverlo, estirarlo o editarlo. |
| `HATCHEDIT` | EDITSOMB | EDITSOMB, HE | Completo |  |
| `HELIX` | HÉLICE | HELICE, HÉLICE | Parcial | Se dibuja la proyección en planta (espiral). La altura se guarda en los datos de la entidad. |
| `ID` | ID | IDENTIFICAR | Completo |  |
| `INSERT` | INSERTAR | -INSERT, CLASSICINSERT, DDINSERT, I, INSERTAR | Completo | Paleta de bloques del dibujo o de otro archivo, escala, rotación, atributos y Descomponer. |
| `JOIN` | UNIR | J, JUNTA, UNIR | Completo | Une por extremos coincidentes líneas, arcos y polilíneas; un arco solo puede cerrarse en círculo. |
| `LAYDEL` | SUPRIMIRCAPA | SUPRIMIRCAPA | Completo |  |
| `LAYER` | CAPA | CAPA, DDLMODES, LA, LAYERPALETTE | Completo | Abre el administrador de capas: crear, renombrar, suprimir, actual, activar, inutilizar, bloquear, trazar, color, tipo de línea, grosor, transparencia y descripción. |
| `LAYERP` | CAPAP | CAPAP | Completo | Deshace el último cambio en la configuración de capas. |
| `LAYERSTATE` | ESTADOCAPA | ESTADOCAPA, LAS | Completo | Guardar, Restaurar, Suprimir y listar estados de capa. |
| `LAYERTEMPLATE` | PLANTILLACAPAS | GROSORESCAPAS, PLANTILLACAPAS | Completo | Pone a cada capa el grosor de impresión que le toca: muros cortados gruesos, muebles finos, cotas y ejes muy finos. «Dibujo» ajusta las capas que ya hay; Vivienda, Estructura, Urbano o Redes además crean las que falten. No cambia los colores. |
| `LAYFRZ` | INUTILIZARCAPA | INUTILIZARCAPA | Completo |  |
| `LAYISO` | AISLARCAPA | AISLARCAPA | Completo | Desactiva las demás capas (opción Bloquear y atenuar no disponible). |
| `LAYLCK` | BLOQUEARCAPA | BLOQUEARCAPA | Completo |  |
| `LAYMCH` | IGUALARCAPA | IGUALARCAPA | Completo |  |
| `LAYMCUR` | CAPAACT | AI_MOLC, CAPAACT | Completo |  |
| `LAYMRG` | FUSIONARCAPAS | FUSIONARCAPAS | Completo |  |
| `LAYOFF` | DESACTIVARCAPA | DESACTIVARCAPA | Completo |  |
| `LAYON` | ACTIVARCAPAS | ACTIVARCAPAS | Completo |  |
| `LAYTHW` | REUTILIZARCAPAS | REUTILIZARCAPAS | Completo |  |
| `LAYULK` | DESBLOQUEARCAPA | DESBLOQUEARCAPA | Completo |  |
| `LAYUNISO` | DESAISLARCAPA | DESAISLARCAPA | Completo |  |
| `LAYWALK` | RECORRERCAPAS | RECORRERCAPAS | Completo |  |
| `LENGTHEN` | LONGITUD | LEN, LONGITUD | Completo | Incremento, Porcentaje, Total y Dinámico en líneas, arcos y polilíneas abiertas. |
| `LINE` | LÍNEA | L, LINEA, LÍNEA | Completo |  |
| `LINETYPE` | TIPOLIN | DDLTYPE, LT, LTYPE, TIPOLIN | Completo | Cargar, definir y establecer el tipo de línea actual; escala global y de objeto. |
| `LIST` | LIST | LI, LISTA, LS | Completo |  |
| `LWEIGHT` | GROSORLIN | GROSORLIN, LINEWEIGHT, LW | Completo | Grosor actual (CELWEIGHT) y LWDISPLAY. |
| `MASSPROP` | PROPFIS | PROPFIS | Completo | Propiedades de superficie (área, perímetro, centroide, momentos) de regiones y contornos cerrados. |
| `MATCHPROP` | IGUALARPROP | IGUALARPROP, MA, PAINTER | Completo |  |
| `MEASURE` | GRADUA | GRADUA, ME | Completo |  |
| `MEASUREGEOM` | MEDIRGEOM | MEA, MEDIRGEOM | Completo | Distancia, Radio, Ángulo, Área, Volumen y Rápido. |
| `MIRROR` | SIMETRÍA | MI, SIMETRIA, SIMETRÍA | Completo | MIRRTEXT=0 mantiene el texto legible. |
| `MLEADER` | DIRECTRIZM | DIRECTRIZM, MLD | Completo | Punta de flecha, punto de apoyo y texto. Opciones Primero contenido. |
| `MLINE` | LINEAM | LINEAM, ML | Parcial | Crea dos líneas paralelas agrupadas (estilo STANDARD). Justificación Superior/Cero/Inferior y Escala. MLEDIT no está disponible: use RECORTA y EMPALME sobre las líneas. |
| `MOVE` | DESPLAZA | DESPLAZA, M | Completo |  |
| `MTEXT` | TEXTOM | MT, T, TEXTOM | Completo | Editor de texto de varias líneas con símbolos (%%c diámetro, %%d grados, %%p más/menos). |
| `OFFSET` | DESFASE | DESFASE, EQDIST, O | Completo | Líneas, arcos y círculos exactos; polilíneas rectas con esquinas vivas; curvas con arcos se aproximan. |
| `OVERKILL` | ELIMDUPLICADOS | ELIMDUPLICADOS | Parcial | Borra duplicados exactos (misma geometría y tipo) y líneas colineales contenidas en otra. |
| `PASTEBLOCK` | PEGARBLOQUE | PEGARBLOQUE | Completo | Ctrl+Mayús+V: pega como bloque con nombre automático. |
| `PASTECLIP` | PEGARPP | PEGARPP | Completo | Ctrl+V |
| `PASTEORIG` | PEGARORIG | PEGARORIG | Completo |  |
| `PASTESPEC` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA PASTESPEC para ver alternativas en QPlans-CAD y QGIS. |
| `PEDIT` | EDITPOL | EDITPOL, PE | Completo | Cerrar, Abrir, Juntar, Grosor, Ajustar, Spline, Curvar (deshace el ajuste), Invertir y Múltiple. Editar vértice se hace con los pinzamientos. |
| `PICKSTYLE` | SELGRUPO | SELGRUPO | Completo | Activa o desactiva la selección de grupos (Ctrl+Mayús+A). |
| `PLINE` | POL | PL, POLILINEA | Completo | Admite tramos rectos y de arco, grosor constante, Longitud, Cerrar y Deshacer. El grosor inicial y final distinto se guarda como grosor constante. |
| `POINT` | PUNTO | PO, PUNTO | Completo | Repite hasta pulsar Intro o Esc (Punto múltiple de la cinta). |
| `POLYGON` | POLÍGONO | POL, POLIGONO, POLÍGONO | Completo |  |
| `PTYPE` | DDPTYPE | DDPTYPE, ESTILOPUNTO | Completo |  |
| `QSELECT` | SELECRÁPIDA | SELECRAPIDA, SELECRÁPIDA | Completo | Por tipo de objeto, propiedad, operador y valor. |
| `SELECTSHAPE` | FORMASELECCIÓN | FORMASELECCION, FORMASELECCIÓN | Completo | Forma del área para seleccionar con el ratón: Rectángulo, Lazo (a mano alzada), Polígono o Círculo. Hacia la derecha = solo lo de dentro; hacia la izquierda = todo lo que toca. |
| `QUICKCALC` | CALCRÁPIDA | CALCRAPIDA, CALCRÁPIDA, QC | Completo |  |
| `RAY` | RAYO | RAYO | Completo | Se dibuja como una línea de 1 000 000 unidades. |
| `RECTANG` | RECTANG | REC, RECTANGLE | Completo | Chaflán, Empalme, Elevación, Grosor, Área, Cotas y Rotación. "Altura de objeto" crea un sólido extruido. |
| `REFEDIT` | EDITREF | EDITREF | Parcial | Abre el bloque designado en el editor de bloques. |
| `REGION` | REGION | REG | Completo |  |
| `REVCLOUD` | NUBEREV | NUBEREV | Completo | Rectangular, Poligonal, Mano alzada y Objeto; Longitud de arco. |
| `REVERSE` | INVERTIR | INVERTIR | Completo |  |
| `ROTATE` | GIRA | GIRA, RO | Completo | Opciones Copia y Referencia. |
| `SCALE` | ESCALA | ESCALA, SC | Completo | Opciones Copia y Referencia. |
| `SELECTALL` | SELTODO | AI_SELALL, SELTODO | Completo | Ctrl+A |
| `SELECTSIMILAR` | SELSIMILAR | SELSIMILAR | Completo | Mismo tipo, capa y (para bloques) mismo nombre. |
| `SKETCH` | BOCETO | BOCETO | Completo | Haga clic para bajar o levantar la pluma; Intro para terminar. Tipo Polilínea, incremento SKETCHINC. |
| `SPLINE` | SPLINE | SPL | Completo | Método Ajuste (pasa por los puntos) y Vértices de control (CV). |
| `SPLINEDIT` | EDITSPLINE | EDITSPLINE, SPE | Parcial | Cerrar, Abrir, Invertir y convertir a Polilínea. Los puntos se mueven con pinzamientos. |
| `STRETCH` | ESTIRA | ESTIRA, S | Completo | Use una ventana de captura (de derecha a izquierda). Mueve los vértices que quedan dentro. |
| `TABLE` | TABLA | TABLA, TB | Completo | Filas, columnas, título y celdas con fórmulas (=A1+B2, =SUM(A2:A5), AVERAGE, COUNT). Se edita con TABLEDIT (o doble clic). |
| `TEXT` | TEXTO | DT, DTEXT, TEXTO | Completo | Justificaciones SI..ID, Centro, Medio, Derecha; Alinear calcula la altura a partir de dos puntos. |
| `TRIM` | RECORTA | RECORTA, TR | Completo | Modo Rápido (todo es arista de corte; sin intersecciones borra el objeto) y Estándar; opción Borde. |
| `UNGROUP` | DESAGRUPAR | DESAGRUPAR | Completo |  |
| `VIEWBASE` |  |  | Solo referencia | Las vistas de dibujo de modelos 3D no están disponibles. Use FLATSHOT para contornos en planta. |
| `VPLAYER` | CAPAVENTANA | CAPAVENTANA | Equivalente QGIS | En QGIS cada ventana de una composición puede tener su propio "tema de mapa" (capas visibles). |
| `WBLOCK` | BLOQUEDISC | BLOQUEDISC, W | Completo | Guarda un bloque, una selección o todo el dibujo como un dibujo nuevo (.gpkg). |
| `WIPEOUT` | COBERTURA | COBERTURA | Completo | Por puntos o a partir de una polilínea cerrada. |
| `XLINE` | LINEAX | LINEAX, XL | Completo | Se dibuja como una línea muy larga (±1 000 000 unidades). Opciones Hor, Ver, Ang, Bisect y Desplazamiento. |

## 4. Pestaña Insertar

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `ADCENTER` | CENTRODISEÑO | ADC, CENTRODISEÑO, CENTRODISEÑO, DC, DESIGNCENTER | Parcial | Trae capas, bloques, estilos de texto y tipos de línea de otro dibujo .gpkg. |
| `ADJUST` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ADJUST para ver alternativas en QPlans-CAD y QGIS. |
| `ATTACH` | ADJUNTAR | ADJUNTAR, DGNATTACH, DWFATTACH, IM, IMAGE, IMAGEATTACH, PDFATTACH, POINTCLOUDATTACH | Equivalente QGIS | Añade al proyecto de QGIS una imagen, PDF georreferenciado, nube de puntos, capa vectorial u otro dibujo. |
| `BCONVERT` | CONVERTIRBLOQUE | CONVERTIRBLOQUE | Parcial | Busca geometría idéntica (solo desplazada, sin giro) a la seleccionada y la convierte en inserciones de bloque. |
| `BIND` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA BIND para ver alternativas en QPlans-CAD y QGIS. |
| `BLOCKREPLACE` | REEMPLAZARBLOQUE | REEMPLAZARBLOQUE | Completo |  |
| `BLOCKSPALETTE` | PALETABLOQUES | PALETABLOQUES | Completo |  |
| `CLIP` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CLIP para ver alternativas en QPlans-CAD y QGIS. |
| `DATAEXTRACTION` | EXTRACCIÓNDATOS | DX, EATTEXT, EXTRACCIONDATOS, EXTRACCIÓNDATOS | Parcial | Exporta a CSV las propiedades de los objetos (tipo, capa, longitud, área, texto, bloque y atributos). |
| `DATALINK` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA DATALINK para ver alternativas en QPlans-CAD y QGIS. |
| `DGNLAYERS` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA DGNLAYERS para ver alternativas en QPlans-CAD y QGIS. |
| `FIELD` | CAMPO | CAMPO | Completo | Fecha, hora, archivo, autor, título, área/longitud/perímetro de un objeto, número de objetos o una expresión de QGIS. Los de área, longitud y perímetro se actualizan solos al modificar el objeto. |
| `FRAME` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA FRAME para ver alternativas en QPlans-CAD y QGIS. |
| `GEOGRAPHICLOCATION` | UBICACIÓNGEOGRÁFICA | GEO, GEOMAP, UBICACIONGEOGRAFICA, UBICACIÓNGEOGRÁFICA | Equivalente QGIS | El dibujo ya está georreferenciado por su SRC. Este comando cambia el SRC del dibujo o añade un mapa base OpenStreetMap. |
| `GEOMAPIMAGE` |  |  | Solo referencia | GEOGRAPHICLOCATION > Mapa base añade OpenStreetMap. |
| `GEOMARKPOINT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA GEOMARKPOINT para ver alternativas en QPlans-CAD y QGIS. |
| `GEOMARKPOSITION` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA GEOMARKPOSITION para ver alternativas en QPlans-CAD y QGIS. |
| `HYPERLINK` | HIPERVÍNCULO | HIPERVINCULO, HIPERVÍNCULO | Completo | Ctrl+K. Abrir con Ctrl+clic o con el comando HYPERLINKOPEN. |
| `IMAGEADJUST` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA IMAGEADJUST para ver alternativas en QPlans-CAD y QGIS. |
| `IMAGEFRAME` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA IMAGEFRAME para ver alternativas en QPlans-CAD y QGIS. |
| `IMAGEQUALITY` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA IMAGEQUALITY para ver alternativas en QPlans-CAD y QGIS. |
| `INSERTOBJ` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA INSERTOBJ para ver alternativas en QPlans-CAD y QGIS. |
| `MARKUPIMPORT` | IMPORTARMARCAS | IMPORTARMARCAS, MARKUP, MARKUPASSIST | Solo referencia | Adjunte el PDF o la imagen con marcas (ATTACH) y dibuje encima en una capa "Revisiones". |
| `PDFIMPORT` | IMPORTARPDF | IMPORTARPDF | Parcial | Si el PDF es vectorial y GDAL lo lee como vector se importa su geometría; si no, se adjunta como imagen. |
| `PDFLAYERS` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA PDFLAYERS para ver alternativas en QPlans-CAD y QGIS. |
| `POINTCLOUDCROP` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA POINTCLOUDCROP para ver alternativas en QPlans-CAD y QGIS. |
| `UPDATEFIELD` | ACTUALIZARCAMPO | ACTUALIZARCAMPO | Completo |  |
| `XCLIPFRAME` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA XCLIPFRAME para ver alternativas en QPlans-CAD y QGIS. |
| `XDWGFADECTL` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA XDWGFADECTL para ver alternativas en QPlans-CAD y QGIS. |

## 5. Pestaña Anotar

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `ANNOALLVISIBLE` |  |  | Solo referencia | Cada objeto anotativo tiene una sola representación (la de la escala actual): siempre está visible. |
| `ANNOAUTOSCALE` |  |  | Solo referencia | No hace falta: al cambiar CANNOSCALE, todos los objetos anotativos se reajustan solos. |
| `ANNORESET` | ACTUALIZARANOTATIVOS | ACTUALIZARANOTATIVOS, ANNOUPDATE | Parcial | Vuelve a ajustar todos los objetos anotativos a la escala de anotación actual (textos de cota a su posición inicial). |
| `CANNOSCALE` | ESCALAANOTACIÓN | ESCALAANOTACION, ESCALAANOTACIÓN | Completo | Escala de anotación (1:50, 1:500...). Los textos, cotas y directrices anotativos se reajustan para medir lo mismo en el papel (2.5 mm a 1:500 = 1.25 m). También fija DIMSCALE para las cotas no anotativas. Un solo deshacer. |
| `CENTERLINE` | EJE | CL, EJE | Completo |  |
| `CENTERMARK` | MARCACENTRO | CM, MARCACENTRO | Completo |  |
| `DIMALIGNED` | ACOALINEADA | ACOALINEADA, DAL, DIMALI | Completo |  |
| `DIMANGULAR` | ACOÁNGULO | ACOANGULO, ACOÁNGULO, DAN, DIMANG | Completo | Entre dos líneas, de un arco, de un círculo con dos puntos o por tres puntos (Intro). |
| `DIMARC` | ACOARCO | ACOARCO, DAR | Completo |  |
| `DIMBASELINE` | ACOLINEABASE | ACOLINEABASE, DBA | Completo |  |
| `DIMBREAK` | INTERRUPCIÓNCOTA | CORTARCOTAS, INTERRUPCIONCOTA, INTERRUPCIÓNCOTA | Completo | Abre un hueco en las líneas de referencia de las cotas designadas donde cruzan otras cotas. Quitar las vuelve a dejar enteras. Para cotas lineales y alineadas. |
| `DIMCONTINUE` | ACOCONTINUA | ACOCONTINUA, DCO | Completo |  |
| `DIMDIAMETER` | ACODIÁMETRO | ACODIAMETRO, ACODIÁMETRO, DDI, DIMDIA | Completo |  |
| `DIMDISASSOCIATE` | DISOCIARCOTA | DDA, DISOCIARCOTA | Completo | Quita la asociación de las cotas designadas: dejan de seguir a sus objetos. |
| `DIMEDIT` | EDITCOTA | DED, EDITCOTA | Completo | Inicio, Nuevo, Girar y Oblicuo (este último no se dibuja). |
| `DIMINSPECT` | INSPECCIÓNCOTA | INSPECCIONCOTA, INSPECCIÓNCOTA | Parcial | Enmarca el texto de la cota. |
| `DIMJOGGED` | ACORADIOQUEBRADO | ACORADIOQUEBRADO, DJO, JOG | Completo |  |
| `DIMJOGLINE` | LÍNEARECODOCOTA | LINEARECODOCOTA, LÍNEARECODOCOTA | Parcial | Añade el símbolo de recodo como texto "≈" junto a la medida. |
| `DIMLAYER` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA DIMLAYER para ver alternativas en QPlans-CAD y QGIS. |
| `DIMLINEAR` | ACOLINEAL | ACOLINEAL, DIMLIN, DLI | Completo |  |
| `DIMORDINATE` | ACOCOORDENADA | ACOCOORDENADA, DOR | Completo | Coordenadas X o Y respecto al origen del SCP actual. |
| `DIMRADIUS` | ACORADIO | ACORADIO, DIMRAD, DRA | Completo |  |
| `DIMREASSOCIATE` | REASOCIARCOTA | DRE, REASOCIARCOTA | Completo | Vuelve a asociar una cota: indique de nuevo sus puntos sobre los objetos. Intro conserva el punto actual. |
| `DIMSPACE` | ESPACIOACOTACIÓN | ESPACIOACOTACION, ESPACIOACOTACIÓN | Completo |  |
| `DIMTIDY` | ORDENARCOTAS | DESPEJARCOTAS, ORDENARCOTAS | Completo | Reacomoda los números de las cotas lineales designadas que se enciman o no caben. No mueve los que se pusieron a mano, ni cambia las medidas. |
| `DIMTEDIT` | EDITTEXTOCOTA | DIMTED, EDITTEXTOCOTA | Completo | Nueva ubicación del texto, Inicio y Ángulo. |
| `FIND` | BUSCAR | BUSCAR | Completo | Buscar y reemplazar en textos, atributos y textos de cota. |
| `HPGAPTOL` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA HPGAPTOL para ver alternativas en QPlans-CAD y QGIS. |
| `JUSTIFYTEXT` | JUSTIFICATEXTO | JUSTIFICATEXTO | Completo |  |
| `MLEADERALIGN` | ALINEARDIRECTRIZM | ALINEARDIRECTRIZM, MLA | Parcial | Alinea verticalmente los textos de las directrices con el de la directriz de referencia. |
| `MLEADERCOLLECT` | RECOPILARDIRECTRIZM | MLC, RECOPILARDIRECTRIZM | Solo referencia | Las directrices con bloques no existen en QPlans-CAD; use una directriz con texto de varias líneas. |
| `MLEADEREDIT` | EDITDIRECTRIZM | EDITDIRECTRIZM, MLE | Parcial | Añadir y Eliminar directrices. |
| `MLEADERSTYLE` | ESTILODIRECTRIZM | ESTILODIRECTRIZM, MLS | Parcial | El tamaño de flecha y la altura del texto se toman del estilo de cota (DIMSTYLE). |
| `OBJECTSCALE` | ESCALAOBJETO | ESCALAOBJETO | Parcial | Agregar hace anotativos los textos, cotas y directrices designados (a la escala actual); Quitar los deja con tamaño fijo. Cada objeto tiene una sola representación: la de la escala actual. |
| `ONLINESHARE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ONLINESHARE para ver alternativas en QPlans-CAD y QGIS. |
| `QDIM` | ACOTARRÁPIDO | ACOTARRAPIDO, ACOTARRÁPIDO | Parcial | Cotas Continuas o en Línea base (horizontales o verticales) entre todos los extremos de los objetos. |
| `QLEADER` | DIRECTRIZM | LE | Parcial | Se crea como directriz múltiple. |
| `SCALELISTEDIT` | EDITARLISTAESCALAS | EDITARLISTAESCALAS | Completo |  |
| `SCALETEXT` | ESCALATEXTO | ESCALATEXTO | Completo |  |
| `SPELL` | ORTOGRAFÍA | ORTOGRAFIA, ORTOGRAFÍA, SP | Parcial | Lista las palabras dudosas comparando con un vocabulario básico en español y las palabras de AYUDA. No incluye un diccionario completo. |
| `STYLE` | ESTILO | ESTILO, ST | Completo | Fuente, altura fija, factor de anchura y oblicuidad (estos dos se guardan pero no se dibujan). |
| `TABLEEXPORT` | EXPORTARTABLA | EXPORTARTABLA | Completo |  |
| `TABLESTYLE` | ESTILOTABLA | ESTILOTABLA, TS | Parcial | El tamaño de celdas y la altura de texto se eligen al crear cada tabla. |
| `TEXTALIGN` | ALINEARTEXTO | ALINEARTEXTO | Parcial | Alinea los textos con el de referencia a lo largo de la dirección indicada (opción Distribuir para espaciado uniforme). |
| `TOLERANCE` | TOLERANCIA | TOL, TOLERANCIA | Parcial | Cuadro de control con símbolo y valores escritos (⌖ posición, ⏥ planitud, ⟂ perpendicularidad, ∥ paralelismo, ○ redondez...). |
| `TXT2MTXT` | TEXTOAMTEXTO | TEXTOAMTEXTO | Completo |  |

## 6. Pestaña Paramétrico

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `AUTOCONSTRAIN` | AUTORESTRINGIR | AUTORESTRINGIR | Parcial | Endereza las líneas casi horizontales o casi verticales (tolerancia de 1°) y une extremos casi coincidentes. |
| `CONSTRAINTBAR` | BARRARESTRICCIÓN | BARRARESTRICCION, BARRARESTRICCIÓN, CBAR, CONSTRAINTSETTINGS, CSETTINGS | Solo referencia | Las restricciones geométricas no quedan guardadas: no hay barras que mostrar. Las de cota se ven y editan con PARAMETERS. |
| `DCALIGNED` | RCALINEADA | DCA, RCALINEADA | Parcial |  |
| `DCANGULAR` | RCANGULAR | DCAN, RCANGULAR | Parcial | Gira la segunda línea alrededor de su extremo más cercano a la primera. |
| `DCCONVERT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA DCCONVERT para ver alternativas en QPlans-CAD y QGIS. |
| `DCDIAMETER` | RCDIÁMETRO | DCD, RCDIAMETRO, RCDIÁMETRO | Parcial |  |
| `DCDISPLAY` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA DCDISPLAY para ver alternativas en QPlans-CAD y QGIS. |
| `DCHORIZONTAL` | RCHORIZONTAL | RCHORIZONTAL | Parcial |  |
| `DCLINEAR` | RCLINEAL | DCL, RCLINEAL | Parcial |  |
| `DCRADIUS` | RCRADIO | DCR, RCRADIO | Parcial |  |
| `DCVERTICAL` | RCVERTICAL | RCVERTICAL | Parcial |  |
| `DELCONSTRAINT` | SUPRESTRICCIÓN | DELCON, SUPRESTRICCION, SUPRESTRICCIÓN | Completo |  |
| `GCCOINCIDENT` | RGCOINCIDENTE | GCCOI, RGCOINCIDENTE | Parcial | Lleva el extremo más cercano del segundo objeto al punto precisado del primero (alargando o acortando). |
| `GCCOLLINEAR` | RGCOLINEAL | GCCOL, RGCOLINEAL | Parcial |  |
| `GCCONCENTRIC` | RGCONCÉNTRICA | GCCON, RGCONCENTRICA, RGCONCÉNTRICA | Parcial |  |
| `GCEQUAL` | RGIGUAL | RGIGUAL | Parcial | Iguala longitudes de líneas o radios de arcos y círculos. |
| `GCFIX` | RGFIJA | GCF, RGFIJA | Parcial | Bloquea el objeto frente a las demás restricciones (no frente a MOVE). |
| `GCHORIZONTAL` | RGHORIZONTAL | GCH, RGHORIZONTAL | Parcial | Gira la línea alrededor del extremo más cercano al punto designado. |
| `GCPARALLEL` | RGPARALELA | GCPA, RGPARALELA | Parcial |  |
| `GCPERPENDICULAR` | RGPERPENDICULAR | GCPE, RGPERPENDICULAR | Parcial |  |
| `GCSMOOTH` | RGSUAVE | RGSUAVE | Solo referencia | Para unir con continuidad de curvatura use BLEND (curva de enlace). |
| `GCSYMMETRIC` | RGSIMÉTRICO | GCSY, RGSIMETRICO, RGSIMÉTRICO | Parcial | Coloca el segundo objeto como simétrico del primero respecto a la línea de simetría. |
| `GCTANGENT` | RGTANGENTE | GCT, RGTANGENTE | Parcial | Desplaza el círculo o arco hasta que sea tangente a la línea. |
| `GCVERTICAL` | RGVERTICAL | GCV, RGVERTICAL | Parcial |  |
| `PARAMETERS` | PARÁMETROS | -PARAMETERS, PAR, PARAMETROS, PARÁMETROS | Completo | Lista y edita parámetros (variables de usuario y restricciones de cota). Los nombres se pueden usar en cualquier valor numérico que se escriba, por ejemplo  @ancho,0  o  ancho*2. |

## 7. Pestaña Vista

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `3DORBIT` | ÓRBITA3D | 3DCORBIT, 3DFLY, 3DFORBIT, 3DO, 3DWALK, NAVSWHEEL, NAVVCUBE, ORBIT, ORBITA3D, VIEWCUBE | Equivalente QGIS | Abre la vista 3D de QGIS con los objetos que tienen altura de extrusión (EXTRUDE, BOX...). Botón central + Mayús o arrastre con el botón izquierdo para orbitar. |
| `ACTIVITYINSIGHTS` | ACTIVIDAD | ACTIVIDAD | Completo | Muestra el historial de comandos guardado en el dibujo. |
| `COMPARE` | COMPARAR | COMPARAR, DWGCOMPARE | Completo | Compara el dibujo actual con otro archivo .gpkg y resalta objetos añadidos, borrados y modificados. |
| `NAVSMOTION` |  |  | Equivalente QGIS | Use VIEW para vistas con nombre o el controlador de animación de la vista 3D de QGIS. |
| `PAN` | ENCUADRE | -PAN, ENCUADRE, P | Completo | Arrastre con el botón central (rueda) o indique dos puntos. |
| `PROPERTIES` | PROPIEDADES | CH, DDMODIFY, MO, PR, PROPIEDADES, PROPS | Completo | Paleta Propiedades (Ctrl+1). |
| `REGEN` | REGENERAR | R, RA, RE, REA, REDRAW, REDRAWALL, REGENALL, REGENERAR | Completo | Vuelve a leer el dibujo y aplicar estilos (REDRAW y REGENALL hacen lo mismo). |
| `TOOLPALETTES` | PALETASHERRAMIENTAS | PALETAS, PALETASHERRAMIENTAS, TP | Completo | Paleta de bloques y comandos favoritos. |
| `UCS` | SCP | DDUCS, SCP | Completo | Origen, Universal, Objeto, Previo, Vista, 3 puntos, Z (girar), Guardar, Restituir, Suprimir. Solo 2D (rotación en el plano). |
| `UCSDETECT` |  |  | Solo referencia | Use UCS Objeto o UCS 3 puntos para alinear el SCP. |
| `UCSICON` | ICONOSCP | ICONOSCP | Completo | Act, Des, Todo, No origen, ORigen. |
| `UCSMAN` | ADMINSCP | ADMINSCP, DDUCSP, UC | Parcial | Lista y restituye los SCP guardados. |
| `VIEW` | VISTA | -VIEW, DDVIEW, V, VISTA | Completo | Guardar, Restaurar, Suprimir y listar vistas con nombre (también como marcadores espaciales de QGIS). |
| `VPORTS` | VENTANAS | -VPORTS, VENTANAS | Equivalente QGIS | Abre una vista de mapa adicional de QGIS (Ver > Nueva vista de mapa 2D). |
| `ZOOM` | ZOOM | Z | Completo | Todo, Centro, Dinámico, Extensión, Previo, Escala (nX), Ventana, Objeto y tiempo real (rueda del ratón). |

## 8. Pestaña Administrar

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `ACTBASEPOINT` |  |  | Solo referencia | Precise los puntos durante la grabación; las macros repiten las coordenadas grabadas. |
| `ACTRECORD` | GRABARACCIÓN | GRABARACCION, GRABARACCIÓN | Completo | Graba comandos, puntos y valores. ACTSTOP termina y guarda la macro con nombre. |
| `ACTSTOP` | DETENERACCIÓN | DETENERACCION, DETENERACCIÓN | Completo |  |
| `ACTUSERINPUT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ACTUSERINPUT para ver alternativas en QPlans-CAD y QGIS. |
| `ACTUSERMESSAGE` | MENSAJEACCIÓN | MENSAJEACCION, MENSAJEACCIÓN | Completo |  |
| `ALIASEDIT` | EDITARALIAS | ACAD.PGP, EDITARALIAS | Completo | Alias propios (como acad.pgp). Se guardan en los ajustes de QGIS del usuario. |
| `APPLOAD` | CARGAAPL | AP, CARGAAPL | Completo | Carga un archivo Python (.py). Puede registrar comandos nuevos con el decorador @command de QPlans-CAD. |
| `ARX` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ARX para ver alternativas en QPlans-CAD y QGIS. |
| `CHECKSTANDARDS` | COMPROBARNORMAS | COMPROBARNORMAS | Completo | Compara capas (color, tipo de línea, grosor), estilos de texto y tipos de línea con las normas; ofrece corregir. |
| `CUI` | IUP | CUSTOMIZE, IUP, MENU, PERSONALIZAR, TOOLBAR, WORKSPACE, WSCURRENT, WSSAVE | Equivalente QGIS | En QGIS: Configuración > Personalización de la interfaz y Ver > Barras de herramientas. Los atajos con Configuración > Atajos de teclado. QPlans-CAD guarda la posición de sus paneles con QGIS. |
| `CUIEXPORT` |  |  | Equivalente QGIS | QGIS: Configuración > Personalización de la interfaz > Guardar. |
| `CUIIMPORT` |  |  | Equivalente QGIS | QGIS: Configuración > Personalización de la interfaz > Cargar. |
| `CUILOAD` |  |  | Equivalente QGIS | QGIS: Configuración > Personalización de la interfaz > Cargar. |
| `DWGCONVERT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA DWGCONVERT para ver alternativas en QPlans-CAD y QGIS. |
| `LAYTRANS` | TRADUCTORCAPAS | TRADUCTORCAPAS | Completo | Traduce capas a otras (por ejemplo de la norma de un cliente a la propia): pares origen=destino. |
| `SCRIPT` | GUIÓN | GUION, GUIÓN, SCR | Completo | Ejecuta un archivo .scr: cada espacio o salto de línea es un Intro, como en AutoCAD. ";" inicia un comentario. |
| `STANDARDS` | NORMAS | NORMAS | Completo | Asocia un dibujo de normas (.gpkg) con capas, estilos y tipos de línea de referencia. |
| `VLISP` | CONSOLA | CONSOLA, NETLOAD, PYTHON, VBAIDE, VBAMAN, VBARUN, VLIDE | Equivalente QGIS | AutoLISP, VBA y .NET se sustituyen por Python: abre la consola de Python de QGIS. Desde ella: qpc = qgis.utils.plugins["qplans_cad"]; qpc.engine.run_command("LINE"). |

## 9. Pestaña Salida (impresión y publicación)

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `3DPRINT` |  |  | Solo referencia | Impresión 3D: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `3DPRINTSERVICE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA 3DPRINTSERVICE para ver alternativas en QPlans-CAD y QGIS. |
| `EXPORTDWF` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA EXPORTDWF para ver alternativas en QPlans-CAD y QGIS. |
| `EXPORTDWFX` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA EXPORTDWFX para ver alternativas en QPlans-CAD y QGIS. |
| `EXPORTPDF` | EXPORTARPDF | EXPORTARPDF | Completo |  |
| `PAGESETUP` | CONFIGPAG | CONFIGPAG, PAGESETUPMANAGER | Completo | Guarda la configuración de página usada por TRAZAR. |
| `PLOTSTAMP` | SELLOTRAZADO | SELLOTRAZADO | Completo | Activa o desactiva el sello (archivo, fecha, usuario) en los trazados. |
| `PREVIEW` | PRELIMINAR | PRE, PRELIMINAR | Completo | Abre la composición en el diseñador de QGIS. |

## 10. Colaborar y compartir

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `PUSHTOAUTODESKDOCS` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA PUSHTOAUTODESKDOCS para ver alternativas en QPlans-CAD y QGIS. |
| `SHARE` |  |  | Equivalente QGIS | Comparta el .gpkg o el ZIP de ETRANSMIT; QGIS puede publicar en QGIS Cloud o GeoServer. |
| `SHEETSET` | CONJUNTOPLANOS | CONJUNTOPLANOS, SHEETSETMANAGER, SSM | Equivalente QGIS | El administrador de composiciones de QGIS reúne todas las hojas del proyecto; PUBLISH las exporta juntas. |
| `TRACE` |  |  | Solo referencia | Las capas de revisión se hacen con una capa CAD aparte (LAYER) y transparencia. |

## 11. Presentaciones y ventanas gráficas

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `LAYOUT` | PRESENTACIÓN | LAYOUTWIZARD, LO, PRESENTACION, PRESENTACIÓN | Equivalente QGIS | Las presentaciones son composiciones de QGIS: Nueva, Lista, Abrir, Eliminar. |
| `MSLTSCALE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MSLTSCALE para ver alternativas en QPlans-CAD y QGIS. |
| `MVIEW` | VMULT | MV, VMULT, VPORTSLAYOUT | Equivalente QGIS | En una composición de QGIS: Añadir elemento > Mapa crea otra ventana gráfica; su escala se fija en sus propiedades. |
| `MVSETUP` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MVSETUP para ver alternativas en QPlans-CAD y QGIS. |
| `PSLTSCALE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA PSLTSCALE para ver alternativas en QPlans-CAD y QGIS. |
| `VIEWDETAIL` |  |  | Solo referencia | Haga una segunda ventana gráfica en la composición (MVIEW) con escala mayor. |
| `VIEWEDIT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA VIEWEDIT para ver alternativas en QPlans-CAD y QGIS. |
| `VIEWPROJ` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA VIEWPROJ para ver alternativas en QPlans-CAD y QGIS. |
| `VIEWSECTION` |  |  | Solo referencia | No disponible: dibuje la sección a partir de la planta. |
| `VIEWSTD` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA VIEWSTD para ver alternativas en QPlans-CAD y QGIS. |
| `VIEWUPDATE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA VIEWUPDATE para ver alternativas en QPlans-CAD y QGIS. |
| `VPCLIP` |  |  | Solo referencia | En la composición: propiedades del mapa > Recorte por elemento. |
| `VPLOCK` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA VPLOCK para ver alternativas en QPlans-CAD y QGIS. |
| `VPMAX` |  |  | Solo referencia | En el diseñador de composiciones, use "Mover el contenido del elemento". |
| `VPMIN` |  |  | Solo referencia | En el diseñador de composiciones, use "Mover el contenido del elemento". |
| `VPSYNC` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA VPSYNC para ver alternativas en QPlans-CAD y QGIS. |

## 12. Ayudas de dibujo (barra de estado)

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `3DOSNAP` |  |  | Solo referencia | Las referencias 3D no existen: QPlans-CAD dibuja en planta. |
| `ANNOMONITOR` |  |  | Solo referencia | Las cotas asociativas (DIMASSOC = 2) se actualizan solas; DIMREASSOCIATE vuelve a asociar una cota suelta. |
| `DSETTINGS` | PARAMSDIB | DDOSNAP, DDRMODES, DS, OS, OSNAP, PARAMSDIB, REFENT, SE | Completo | Resolución y rejilla, rastreo polar, referencia a objetos, entrada dinámica y ciclo de selección. |
| `DYNMODE` | ENTRADADINÁMICA | DYNINPUT, ENTRADADINAMICA, ENTRADADINÁMICA | Completo | F12 |
| `GRAPHICSCONFIG` |  |  | Equivalente QGIS | QGIS: Configuración > Opciones > Representación (aceleración y suavizado). |
| `GRID` | REJILLA | GRIDMODE, REJILLA | Completo | F7. Act/Des, separación, Mayores, Límites. |
| `HIDEOBJECTS` | OCULTAROBJETOS | HIDE, OCULTAROBJETOS | Completo |  |
| `ISODRAFT` | ISODIBUJO | ISODIBUJO, ISOPLANE, ISOPLANO | Completo | F5 cambia de isoplano (Izquierda, Superior, Derecha); en modo isométrico Orto sigue los ejes a 30°, 90° y 150°. |
| `ISOLATEOBJECTS` | AISLAROBJETOS | AISLAROBJETOS, ISOLATE | Completo |  |
| `LWDISPLAY` | MOSTRARGROSOR | LWT, MOSTRARGROSOR | Completo | Mostrar u ocultar grosores de línea. |
| `POLAR` | RASTREOPOLAR | POLARMODE, RASTREOPOLAR | Completo | F10 activa o desactiva; este comando también fija el ángulo incremental. |
| `QPMODE` |  |  | Solo referencia | La paleta PROPERTIES (Ctrl+1) muestra las propiedades de la selección. |
| `SELECTIONCYCLING` | CICLOSELECCIÓN | CICLOSELECCION, CICLOSELECCIÓN | Completo | Ctrl+W |
| `SNAP` | FORZCURSOR | FORZC, FORZCURSOR, SN | Completo | F9. Intervalo, Act/Des, Aspecto, Estilo (estándar/isométrico), Tipo (rejilla/polar). |
| `UNISOLATEOBJECTS` | DESAISLAROBJETOS | DESAISLAROBJETOS, UNHIDE, UNISOLATE | Completo |  |

## 13. Selección de objetos

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `FILTER` | FILTRO | FI, FILTRO | Completo | Filtro con expresión de QGIS sobre los campos (entidad, capa, color, texto...). |
| `PICKADD` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA PICKADD para ver alternativas en QPlans-CAD y QGIS. |
| `PICKBOX` | CUADROSEL | CUADROSEL | Completo |  |
| `PICKDRAG` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA PICKDRAG para ver alternativas en QPlans-CAD y QGIS. |
| `PICKFIRST` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA PICKFIRST para ver alternativas en QPlans-CAD y QGIS. |

## 14. Configuración del dibujo

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `CECOLOR` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CECOLOR para ver alternativas en QPlans-CAD y QGIS. |
| `CELTYPE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CELTYPE para ver alternativas en QPlans-CAD y QGIS. |
| `CELWEIGHT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CELWEIGHT para ver alternativas en QPlans-CAD y QGIS. |
| `CETRANSPARENCY` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CETRANSPARENCY para ver alternativas en QPlans-CAD y QGIS. |
| `CLAYER` | CAPAACTUAL | CAPAACTUAL | Completo |  |
| `LIMITS` | LÍMITES | LIMITES, LÍMITES | Completo | Esquinas inferior izquierda y superior derecha; ZOOM Todo y la rejilla las usan. |
| `LTSCALE` | ESCALATL | ESCALATL, LTS | Completo |  |

## 15. Cuadro Opciones (OPTIONS, OP)

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `APERTURE` | APERTURA | APERTURA | Completo |  |
| `CURSORSIZE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CURSORSIZE para ver alternativas en QPlans-CAD y QGIS. |
| `DIMASSOC` | ASOCCOTA | ASOCCOTA | Completo | 2 = las cotas nuevas se asocian a los objetos y se actualizan al modificarlos (por defecto); 0 o 1 = independientes. |
| `FILLMODE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA FILLMODE para ver alternativas en QPlans-CAD y QGIS. |
| `GRIPSIZE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA GRIPSIZE para ver alternativas en QPlans-CAD y QGIS. |
| `ISAVEBAK` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ISAVEBAK para ver alternativas en QPlans-CAD y QGIS. |
| `ISAVEPERCENT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ISAVEPERCENT para ver alternativas en QPlans-CAD y QGIS. |
| `ISOLINES` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ISOLINES para ver alternativas en QPlans-CAD y QGIS. |
| `QTEXTMODE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA QTEXTMODE para ver alternativas en QPlans-CAD y QGIS. |
| `SAVETIME` | TIEMPOGUARDADO | TIEMPOGUARDADO | Completo | Minutos entre guardados automáticos (los cambios ya se escriben al momento; esto guarda historial y fecha). |
| `TRUSTEDPATHS` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA TRUSTEDPATHS para ver alternativas en QPlans-CAD y QGIS. |
| `VIEWRES` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA VIEWRES para ver alternativas en QPlans-CAD y QGIS. |
| `VISRETAIN` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA VISRETAIN para ver alternativas en QPlans-CAD y QGIS. |
| `XLOADCTL` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA XLOADCTL para ver alternativas en QPlans-CAD y QGIS. |

## 16. Modelado 3D

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `3DALIGN` | ALINEAR |  | Parcial | Alineación en planta con dos pares de puntos. |
| `3DARRAY` | MATRIZRECT |  | Parcial | Matriz en planta; los niveles (Z) no se crean. |
| `3DCLIP` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA 3DCLIP para ver alternativas en QPlans-CAD y QGIS. |
| `3DEDITBAR` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA 3DEDITBAR para ver alternativas en QPlans-CAD y QGIS. |
| `3DFACE` |  |  | Solo referencia | Cara 3D: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `3DMOVE` | DESPLAZA |  | Parcial | Desplaza en planta (XY); la elevación se cambia en Propiedades. |
| `3DROTATE` | GIRA |  | Parcial | Gira alrededor del eje Z (en planta). |
| `3DSCALE` | ESCALA |  | Parcial | Escala en planta; la altura de extrusión no cambia. |
| `ANALYSISCURVATURE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ANALYSISCURVATURE para ver alternativas en QPlans-CAD y QGIS. |
| `ANALYSISDRAFT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ANALYSISDRAFT para ver alternativas en QPlans-CAD y QGIS. |
| `ANALYSISZEBRA` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ANALYSISZEBRA para ver alternativas en QPlans-CAD y QGIS. |
| `ANIPATH` |  |  | Solo referencia | Animación: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `BOX` | PRISMARECT | CAJA, PRISMARECT | Completo | Esquinas, Cubo, Longitud; centro con la opción Centro. |
| `CAMERA` |  |  | Solo referencia | Cámara: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `CHAMFEREDGE` |  |  | Solo referencia | Chaflán de aristas: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `CONE` | CONO | CONO | Parcial |  |
| `CONVTONURBS` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CONVTONURBS para ver alternativas en QPlans-CAD y QGIS. |
| `CONVTOSOLID` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CONVTOSOLID para ver alternativas en QPlans-CAD y QGIS. |
| `CONVTOSURFACE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CONVTOSURFACE para ver alternativas en QPlans-CAD y QGIS. |
| `CVADD` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CVADD para ver alternativas en QPlans-CAD y QGIS. |
| `CVHIDE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CVHIDE para ver alternativas en QPlans-CAD y QGIS. |
| `CVREBUILD` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CVREBUILD para ver alternativas en QPlans-CAD y QGIS. |
| `CVREMOVE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CVREMOVE para ver alternativas en QPlans-CAD y QGIS. |
| `CVSHOW` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA CVSHOW para ver alternativas en QPlans-CAD y QGIS. |
| `CYLINDER` | CILINDRO | CIL, CILINDRO, CYL | Completo |  |
| `DISTANTLIGHT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA DISTANTLIGHT para ver alternativas en QPlans-CAD y QGIS. |
| `EDGESURF` |  |  | Solo referencia | Superficie de aristas: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `EXTRUDE` | EXTRUSIÓN | EXT, EXTRUSION, EXTRUSIÓN | Completo | Contornos cerrados (polilíneas, círculos, regiones, sombreados) con altura. Ángulo de inclinación y Trayectoria no se admiten. |
| `FILLETEDGE` |  |  | Solo referencia | Empalme de aristas: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `FLATSHOT` | EXTRAERARISTAS |  | Parcial | En planta, la vista plana coincide con los contornos de los sólidos. |
| `IMPRINT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA IMPRINT para ver alternativas en QPlans-CAD y QGIS. |
| `INTERFERE` | INTERFERENCIA | INF, INTERFERENCIA | Completo | Detecta y opcionalmente crea los volúmenes de interferencia (en planta y altura). |
| `INTERSECT` | INTERSEC | IN, INTERSEC | Completo |  |
| `LIGHTLIST` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA LIGHTLIST para ver alternativas en QPlans-CAD y QGIS. |
| `LOFT` |  |  | Solo referencia | Solevación: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `MATEDITOROPEN` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MATEDITOROPEN para ver alternativas en QPlans-CAD y QGIS. |
| `MATERIALMAP` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MATERIALMAP para ver alternativas en QPlans-CAD y QGIS. |
| `MESH` |  |  | Solo referencia | Malla: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `MESHCAP` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHCAP para ver alternativas en QPlans-CAD y QGIS. |
| `MESHCREASE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHCREASE para ver alternativas en QPlans-CAD y QGIS. |
| `MESHEXTRUDE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHEXTRUDE para ver alternativas en QPlans-CAD y QGIS. |
| `MESHMERGE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHMERGE para ver alternativas en QPlans-CAD y QGIS. |
| `MESHOPTIONS` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHOPTIONS para ver alternativas en QPlans-CAD y QGIS. |
| `MESHPRIMITIVEOPTIONS` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHPRIMITIVEOPTIONS para ver alternativas en QPlans-CAD y QGIS. |
| `MESHREFINE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHREFINE para ver alternativas en QPlans-CAD y QGIS. |
| `MESHSMOOTH` |  |  | Solo referencia | Suavizar malla: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `MESHSMOOTHLESS` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHSMOOTHLESS para ver alternativas en QPlans-CAD y QGIS. |
| `MESHSMOOTHMORE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHSMOOTHMORE para ver alternativas en QPlans-CAD y QGIS. |
| `MESHSPIN` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHSPIN para ver alternativas en QPlans-CAD y QGIS. |
| `MESHSPLIT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHSPLIT para ver alternativas en QPlans-CAD y QGIS. |
| `MESHUNCREASE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA MESHUNCREASE para ver alternativas en QPlans-CAD y QGIS. |
| `MIRROR3D` | SIMETRÍA |  | Parcial | En QPlans-CAD la simetría 3D se hace en planta (plano XY). |
| `PERSPECTIVE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA PERSPECTIVE para ver alternativas en QPlans-CAD y QGIS. |
| `PLANESURF` |  |  | Solo referencia | Superficie plana: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `POINTLIGHT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA POINTLIGHT para ver alternativas en QPlans-CAD y QGIS. |
| `POLYSOLID` | POLISÓLIDO | POLISOLIDO, POLISÓLIDO, PSOLID | Completo | Muros: altura, anchura y justificación; o desde un objeto. |
| `PRESSPULL` | PRESIONARTIRAR | PRESIONARTIRAR | Completo | Ctrl+Mayús+E. Haga clic dentro de un área cerrada o sobre un sólido. |
| `PROJECTGEOMETRY` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA PROJECTGEOMETRY para ver alternativas en QPlans-CAD y QGIS. |
| `PYRAMID` | PIRÁMIDE | PIRAMIDE, PIRÁMIDE, PYR | Parcial |  |
| `RENDER` | MODIZAR | MODIZAR, RENDERPRESETS, RENDERWINDOW, RR | Equivalente QGIS | Abre la vista 3D de QGIS (luces, sombras y exportación de imagen o animación). |
| `RENDERENVIRONMENT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA RENDERENVIRONMENT para ver alternativas en QPlans-CAD y QGIS. |
| `RENDEREXPOSURE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA RENDEREXPOSURE para ver alternativas en QPlans-CAD y QGIS. |
| `REVOLVE` |  | REV | Solo referencia | Revolución: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `REVSURF` |  |  | Solo referencia | Superficie de revolución: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `RULESURF` |  |  | Solo referencia | Superficie reglada: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `SECTIONPLANE` |  |  | Solo referencia | Plano de sección: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `SLICE` | CORTE | CORTE, SL | Parcial | Corta sólidos y regiones con una línea vertical (plano perpendicular a la planta). |
| `SOLIDEDIT` | EDITSÓLIDO | EDITSOLIDO, EDITSÓLIDO | Parcial | Cara > Extruir/Desfasar (cambia altura o contorno), Cuerpo > Separar. |
| `SOLIDHIST` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA SOLIDHIST para ver alternativas en QPlans-CAD y QGIS. |
| `SPHERE` | ESFERA | ESFERA | Parcial |  |
| `SPOTLIGHT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA SPOTLIGHT para ver alternativas en QPlans-CAD y QGIS. |
| `SUBTRACT` | DIFERENCIA | DIFERENCIA, SU | Completo |  |
| `SUNPROPERTIES` |  |  | Solo referencia | Sol: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `SURFBLEND` |  |  | Solo referencia | Fusión de superficies: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `SURFEXTEND` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA SURFEXTEND para ver alternativas en QPlans-CAD y QGIS. |
| `SURFFILLET` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA SURFFILLET para ver alternativas en QPlans-CAD y QGIS. |
| `SURFNETWORK` |  |  | Solo referencia | Red de superficies: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `SURFOFFSET` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA SURFOFFSET para ver alternativas en QPlans-CAD y QGIS. |
| `SURFPATCH` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA SURFPATCH para ver alternativas en QPlans-CAD y QGIS. |
| `SURFSCULPT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA SURFSCULPT para ver alternativas en QPlans-CAD y QGIS. |
| `SURFTRIM` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA SURFTRIM para ver alternativas en QPlans-CAD y QGIS. |
| `SURFUNTRIM` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA SURFUNTRIM para ver alternativas en QPlans-CAD y QGIS. |
| `SWEEP` |  |  | Solo referencia | Barrido: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `TABSURF` |  |  | Solo referencia | Superficie tabulada: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `THICKEN` |  |  | Solo referencia | Engrosar: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `TORUS` | TOROIDE | TOR, TOROIDE | Parcial |  |
| `UNION` | UNIÓN | UNI, UNIÓN | Completo | En planta; la altura del resultado es la mayor. |
| `WEBLIGHT` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA WEBLIGHT para ver alternativas en QPlans-CAD y QGIS. |
| `WEDGE` | CUÑA | CUNA, CUÑA, CUÑA, WE | Parcial |  |
| `XEDGES` | EXTRAERARISTAS | EXTRAERARISTAS | Completo | Crea polilíneas con los contornos de sólidos, regiones y sombreados. |

## 17. Bloques dinámicos (Editor de bloques, BEDIT)

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `BATTORDER` | ORDENATR | ORDENATR | Parcial | Ordena las definiciones de atributo del bloque en edición. |
| `BAUTHORPALETTE` |  |  | Solo referencia | QPlans-CAD no tiene bloques dinámicos. Alternativa: cree un bloque por variante (Puerta80, Puerta90) o use BLOCKREPLACE para cambiar de variante. |
| `BCLOSE` | CERRARBLOQUE | CERRARBLOQUE, REFCLOSE | Completo |  |
| `BSAVE` | GUARDARBLOQUE | GUARDARBLOQUE | Completo |  |
| `BSAVEAS` | GUARDARBLOQUECOMO | GUARDARBLOQUECOMO | Completo |  |
| `BTABLE` |  |  | Solo referencia | QPlans-CAD no tiene bloques dinámicos. Alternativa: cree un bloque por variante (Puerta80, Puerta90) o use BLOCKREPLACE para cambiar de variante. |
| `BTESTBLOCK` | PROBARBLOQUE | PROBARBLOQUE | Solo referencia | Sin parámetros dinámicos no hay nada que probar: inserte el bloque con INSERT para verlo. |
| `BVSTATE` |  |  | Solo referencia | QPlans-CAD no tiene bloques dinámicos. Alternativa: cree un bloque por variante (Puerta80, Puerta90) o use BLOCKREPLACE para cambiar de variante. |

## 18. Consulta y análisis

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `DBLIST` | LISTBD | LISTBD | Completo |  |
| `SETVAR` | MODIVAR | MODIVAR, SET | Completo | Variables de sistema del dibujo y del programa. ? lista todas. También escribiendo el nombre directamente. |
| `SYSVARMONITOR` |  |  | Solo referencia | Use SYSVDLG para ver las variables. |
| `TIME` | TIME | HORA, TIEMPO | Completo |  |

## 20. Personalización y programación

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `DELAY` | RETARDO | RETARDO | Completo |  |
| `RSCRIPT` | REPETIRGUIÓN | REPETIRGUION, REPETIRGUIÓN | Completo | Escrito al final de un guion, lo vuelve a empezar (Esc para detenerlo). |

## 21. Express Tools

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `ALIGNSPACE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA ALIGNSPACE para ver alternativas en QPlans-CAD y QGIS. |
| `ARCTEXT` | TEXTOARCO | TEXTOARCO | Completo | Coloca un texto letra a letra a lo largo de un arco. |
| `ATTIN` | IMPORTARATRIBUTOS | IMPORTARATRIBUTOS | Completo |  |
| `ATTOUT` | EXPORTARATRIBUTOS | EXPORTARATRIBUTOS | Completo | Exporta los atributos a un archivo CSV/TXT editable. |
| `BREAKLINE` | LÍNEAQUIEBRE | LINEAQUIEBRE, LÍNEAQUIEBRE | Completo | Línea con el símbolo de quiebre en el centro. |
| `BURST` | DESCOMPONERATRIBUTOS | DESCOMPONERATRIBUTOS | Completo | Descompone bloques convirtiendo los atributos en textos con su valor. |
| `CHURLS` | CAMBIARURL | CAMBIARURL | Completo |  |
| `DIMEX` | EXPORTARESTILOCOTA | EXPORTARESTILOCOTA | Completo |  |
| `DIMIM` | IMPORTARESTILOCOTA | IMPORTARESTILOCOTA | Completo |  |
| `EXTRIM` | EXTRIM |  | Parcial | Recorta todo lo que cruza un contorno cerrado, por el lado indicado. |
| `FLATTEN` | APLANAR | APLANAR | Completo | Pone elevación y altura 3D a cero. |
| `LAYOUTMERGE` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA LAYOUTMERGE para ver alternativas en QPlans-CAD y QGIS. |
| `MOCORO` | MOVCOPIAGIRAESCALA | MOVCOPIAGIRAESCALA | Completo | Desplazar, Copiar, Girar y Escala en un solo comando. |
| `MPEDIT` | EDITPOL |  | Completo | Use la opción Múltiple de PEDIT. |
| `MSTRETCH` | ESTIRA |  | Parcial | Estira con una ventana de captura (MSTRETCH de Express Tools admite varias). |
| `NCOPY` | COPIARANIDADO | COPIARANIDADO | Completo | Copia objetos de un bloque como objetos independientes. |
| `REDIR` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA REDIR para ver alternativas en QPlans-CAD y QGIS. |
| `SHOWURLS` | MOSTRARURL | MOSTRARURL | Completo |  |
| `SUPERHATCH` | SUPERSOMBREADO | SUPERSOMBREADO | Solo referencia | Use ARRAYRECT de un bloque recortado por un contorno con TRIM. |
| `SYSVDLG` | DIÁLOGOVARIABLES | DIALOGOVARIABLES, DIÁLOGOVARIABLES | Completo | Lista de variables de sistema editable. |
| `TCASE` | CAMBIARMAYÚSCULAS | CAMBIARMAYUSCULAS, CAMBIARMAYÚSCULAS | Completo | Oración, minúsculas, MAYÚSCULAS, Título, iNVERTIR. |
| `TCIRCLE` | CÍRCULOTEXTO | CIRCULOTEXTO, CÍRCULOTEXTO | Completo | Encierra textos en círculos, ranuras o rectángulos. |
| `TCOUNT` | NUMERARTEXTO | NUMERARTEXTO | Completo | Numera textos (prefijo, sufijo, reemplazar) en orden X, Y o de selección. |
| `TEXTFIT` | AJUSTARTEXTO | AJUSTARTEXTO | Completo | Ajusta la altura de un texto para que ocupe entre dos puntos. |
| `TEXTMASK` | MÁSCARATEXTO | MASCARATEXTO, MÁSCARATEXTO | Completo | Crea una cobertura detrás de cada texto (deja ver el texto sobre sombreados). |
| `TEXTUNMASK` | QUITARMÁSCARA | QUITARMASCARA, QUITARMÁSCARA | Completo |  |
| `TORIENT` | ORIENTARTEXTO | ORIENTARTEXTO | Completo | Gira los textos para que sean legibles (o a un ángulo dado). |
| `TXTEXP` |  |  | Solo referencia | esta herramienta no está implementada. Use F1 / AYUDA TXTEXP para ver alternativas en QPlans-CAD y QGIS. |
| `XLIST` | LISTARANIDADO | LISTARANIDADO | Completo | Propiedades de un objeto dentro de un bloque. |

## 24. Atajos de teclado

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `ORTHO` | ORTO | ORTHOMODE, ORTO | Completo | F8 o Ctrl+L |

## Pestaña Urbano

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `WALL` | MURO | MURO, MUROS, PARED, WALLADD | Completo | Como el muro de AutoCAD Architecture: espesor (0.15 m), justificación, radio de curvas, tramos en arco y relleno. Paramétrico: pinzamientos para engrosar y alargar; doble clic para editar. |
| `SIDEWALK` | VEREDA | ACERA, VEREDA, VEREDAS | Completo | Vereda de 2 m con juntas de paños y curvas (Radio o Arco). Paramétrica: pinzamientos y doble clic. |
| `CURB` | SOLERA | BORDILLO, SOLERA, SOLERAS | Completo | Solera de 0.15 m con curvas (Radio o Arco). Paramétrica: pinzamientos y doble clic. |
| `ROAD` | CALLE | CALLE, CALZADA, CAMINO, CARRETERA, VIA | Completo | Calzada por donde circulan los autos, sobre su eje: 7 m y 2 pistas con su eje central, con curvas (Radio o Arco). Solo la calzada: Solera, PLatabanda y Vereda se agregan con sus opciones (0 = no). Paramétrica: pinzamientos de ancho y uno en el centro de cada tramo para curvarlo; doble clic para editar. |
| `BRIDGE` | PUENTE | PASARELA, PUENTE | Completo | Tablero de 8 m sobre el eje, barandas y aletas de estribos, con curvas. Paramétrico. |
| `HOUSE` | CASA | CASA, VIVIENDA | Completo | Vivienda: dos esquinas de la fachada y el fondo (10 m). Techo a elegir: Cuatro aguas, Dos aguas, Una agua, Mansarda, Mariposa o Plano (opción Techo, o doble clic después). Opciones Polígono (planta libre con relleno y achurado) y Objeto (convierte un contorno cerrado). Paramétrica. |
| `BUILDING` | EDIFICIO | EDIFICACION, EDIFICACIÓN, EDIFICIO | Completo | Edificio: dos puntos de fachada y el fondo (15 m); techo plano con antepecho por defecto, u otro diseño con la opción Techo. Polígono para una planta libre. Paramétrico. |
| `URBEDIT` | EDITARURBANO | EDITARURBANO, EDURB | Completo | Cambia las medidas de un elemento ya dibujado: muro, calle, casa, cañería, puerta, ventana, escalera, pilar, viga, losa... (ancho, largo, radio de curvas, pistas, tipo de hoja). También con doble clic sobre el elemento. |
| `TREE` | ÁRBOL | ARBOL, ARBOLES, ÁRBOL | Completo | Árbol (copa de 4 m). Se colocan varios seguidos. |
| `PALM` | PALMERA | PALMA, PALMERA | Completo | Palmera (5 m). Se colocan varias seguidas. |
| `SHRUB` | ARBUSTO | ARBUSTO, SETO | Completo | Arbusto (1.5 m). Se colocan varios seguidos. |
| `BENCH` | BANCA | BANCA, BANCO, ESCAÑO | Completo | Banca (1.8 × 0.55 m). Alinear la orienta con la vereda. |
| `STREETLIGHT` | POSTE | FAROL, LUMINARIA, POSTE | Completo | Poste de luminaria. |
| `TRAFFICLIGHT` | SEMÁFORO | SEMAFORO, SEMAFOROS, SEMÁFORO | Completo | Semáforo (brazo de 3 m sobre la calzada). Girar o Alinear orienta el brazo hacia la calzada. |
| `TRASHBIN` | BASURERO | BASURERO, PAPELERO | Completo | Basurero (Ø 0.6 m). |
| `CAR` | AUTO | AUTO, AUTOMOVIL, VEHICULO | Completo | Automóvil (4.5 × 1.8 m). |
| `OBJPROFILE` | PERFILOBJETO | PERFILOBJ, PERFILOBJETO, POB, VERPERFIL | Completo | Abre la paleta Perfil del objeto: el poste o árbol visto de lado, con secciones que se designan con un clic para cambiar sus medidas y anotar su estado o la poda. También con doble clic sobre el objeto. |
| `DRAWPROFILE` | DIBUJARPERFIL | DIBUJARPERFIL, DPF, PERFILADIBUJO | Completo | Dibuja el perfil del poste, semáforo o árbol designado como detalle (capa URB-PERFILES; las podas pendientes en URB-PODA). El punto que se indica es el pie del objeto, a nivel del suelo. |
| `MAINTMARKS` | MARCASESTADO | MARCASESTADO, MARCASMANTENCION | Completo | Activa o desactiva los anillos de estado alrededor de postes y árboles con algo anotado en su perfil (amarillo = revisar, naranja = intervenir, rojo = retirar). Solo se ven en pantalla; no se imprimen. |
| `MAINTREPORT` | INFORMEMANTENCION | INFORMEMANTENCION, LISTAMANTENCION, LMT | Completo | Exporta a CSV (Excel) la lista de mantención de postes, semáforos y vegetación: cada sección con estado o poda anotada en su perfil, con coordenadas, notas y la última intervención. |

## Pestaña Hidráulica

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `WATERPIPE` | AGUAPOTABLE | AGUAPOTABLE, CANERIA, CAÑERIA, MATRIZAGUA | Completo | Cañería de agua potable por su eje: diámetro (mm), material y rótulo "AP PVC Ø110". Paramétrica: pinzamientos para curvar o alargar, doble clic para editar. AN = ángulos rectos. |
| `SEWER` | ALCANTARILLADO | AGUASSERVIDAS, ALCANTARILLADO, COLECTOR | Completo | Colector de aguas servidas: diámetro, material y pendiente (%), con flechas de escurrimiento. Se dibuja aguas abajo; EDITARURBANO > Invertir cambia el sentido. |
| `STORMPIPE` | AGUASLLUVIA | AGUASLLUVIA, COLECTORALL | Completo | Colector de aguas lluvia (línea de trazos): diámetro, material y pendiente, con flechas. |
| `SUBDRAIN` | DREN | DREN, DRENAJE | Completo | Dren subterráneo (tubo perforado): diámetro, material y pendiente, con flechas. |
| `DITCH` | CANAL | CANAL, CUNETA, ZANJA | Completo | Canal o cuneta abierta: ancho, revestimiento y pendiente, con relleno de agua y flechas. |
| `MANHOLE` | CÁMARA | CAMARA, CAMARAINSPECCION | Completo | Cámara de inspección (Ø 1.2 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `STORMINLET` | SUMIDERO | SUMIDERO | Completo | Sumidero de aguas lluvia (1.0 × 0.5 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `HYDRANT` | GRIFO | GRIFO, HIDRANTE | Completo | Grifo contra incendios. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `VALVE` | VÁLVULA | LLAVE, VALVULA, VÁLVULA | Completo | Válvula. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `WATERMETER` | MEDIDORAGUA | MEDIDORAGUA | Completo | Medidor de agua (MAP). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `WATERTANK` | ESTANQUE | ESTANQUE, TANQUE | Completo | Estanque de agua (Ø 5 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `PUMP` | BOMBA | BOMBA | Completo | Bomba / planta elevadora. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `WELL` | POZO | NORIA, POZO | Completo | Pozo o captación de agua (Ø 1.2 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `SEPTICTANK` | FOSASÉPTICA | FOSA, FOSASEPTICA | Completo | Fosa séptica (3 × 1.5 m). Se colocan varios seguidos; Girar o Alinear los orienta. |

## Pestaña Eléctrica

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `POWERLINE` | LINEAAEREA | CABLEADO, LINEAAEREA, TENDIDO | Completo | Tendido eléctrico aéreo: tensión (BT, MT, AT, cada una en su capa), número de conductores y, con Vano, postes cada cierta distancia. |
| `UGCABLE` | LINEASUBTERRANEA | CABLESUBTERRANEO, LINEASUBTERRANEA | Completo | Línea eléctrica subterránea (trazos): tensión, conductores y diámetro del ducto. |
| `SERVICEDROP` | ACOMETIDA | ACOMETIDA | Completo | Acometida: cable desde el poste o la cámara hasta el medidor de la casa. |
| `EPOLE` | POSTEELÉCTRICO | POSTEELEC, POSTEELECTRICO | Completo | Poste eléctrico con cruceta. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `TRANSFORMER` | TRANSFORMADOR | TRAFO, TRANSFORMADOR | Completo | Transformador. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `GENERATOR` | GENERADOR | GENERADOR, GRUPOELECTROGENO | Completo | Generador / grupo electrógeno (1.5 × 1.3 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `POWERSOURCE` | FUENTE | BATERIA, FUENTE, FUENTEPODER | Completo | Fuente de energía (empalme, batería). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `ELPANEL` | TABLERO | TABLERO, TABLEROELECTRICO | Completo | Tablero eléctrico. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `ELMETER` | MEDIDORLUZ | MEDIDORELECTRICO, MEDIDORLUZ | Completo | Medidor eléctrico. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `SUBSTATION` | SUBESTACIÓN | SSEE, SUBESTACION | Completo | Subestación eléctrica (6 × 4 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `SOLARPANEL` | PANELSOLAR | FOTOVOLTAICO, PANELSOLAR | Completo | Panel solar (2 × 1 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `GROUNDING` | TIERRA | MALLATIERRA, PUESTATIERRA, TIERRA | Completo | Puesta a tierra. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `ELBOX` | CÁMARAELÉCTRICA | CAMARAELEC, CAMARAELECTRICA | Completo | Cámara eléctrica (0.8 × 0.8 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `GUYWIRE` | TENSOR | RIENDA, TENSOR | Completo | Tensor o rienda de poste (2 m). Se colocan varios seguidos; Girar o Alinear los orienta. |

## Pestaña Vivienda

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `WALLJOIN` | UNIRMUROS | ENCUENTROS, LIMPIARMUROS, UNIRMUROS | Completo | 1 = los encuentros entre muros, tabiques y pilares se limpian solos (por defecto); 0 = cada muro con su contorno completo. Al responder se rehacen los muros del dibujo: sirve también para limpiar uno antiguo. |
| `DOOR` | PUERTA | PUERTA, PUERTAS | Completo | Clic sobre un muro y luego hacia donde abre. Toma el espesor del muro y lo abre; si el muro se mueve o se estira, lo sigue. Tipos: Abatir, Doble hoja, Vaivén, Corredera, Embutida y Plegable. |
| `WINDOW` | VENTANA | VENTANA | Completo | Clic sobre un muro: ancho, alto y antepecho. Tipos: Corredera, Fija, Abatir y Proyectante. El muro se abre solo y se cierra si se borra. |
| `OPENING` | VANO | PASO, VANO, VANOS | Completo | Abertura sin puerta en un muro, con la proyección del dintel en trazos. |
| `OPENINGTABLE` | CUADROVANOS | CUADROPUERTAS, CUADROVANOS, CUADROVENTANAS | Completo | Numera puertas, ventanas y vanos iguales con la misma marca (P1, V1...), la escribe en el plano y arma el cuadro con tipo, ancho, alto, antepecho y cantidad. De todo el dibujo o de lo que se designe. El cuadro se actualiza solo. |
| `AUTODIM` | ACOTARPLANTA | ACOTARPLANTA, COTASPLANTA | Completo | Acota una planta hecha con MURO, TABIQUE o MUROHORMIGÓN: por cada fachada, una línea con puertas, ventanas y quiebres, otra con los ejes de los muros y otra con el total. Al repetirlo reemplaza las cotas automáticas anteriores. |
| `ROOM` | RECINTO | HABITACION, RECINTO, RECINTOS | Completo | Clic dentro de un espacio cerrado por muros: nombre y superficie útil entre caras interiores. Se recalcula solo al mover los muros; las puertas no lo interrumpen. |
| `ROOMTABLE` | CUADRORECINTOS | CUADRORECINTOS | Completo | Cuadro con el nombre, la terminación de piso, la superficie y el perímetro de cada RECINTO, y el total. De todo el dibujo o de lo que se designe. |
| `PARTITION` | TABIQUE | TABIQUE, TABIQUERIA, TABIQUES | Completo | Tabique interior por su eje (10 cm). Llega a la cara de los muros y pilares y se une a los demás tabiques. Acepta PUERTA, VENTANA y VANO. |
| `COUNTER` | MESÓN | ENCIMERA, MESON, MUEBLECOCINA | Completo | Mesón de cocina o baño por la cara del muro, con el mueble aéreo en trazos. |
| `CLOSET` | CLÓSET | ARMARIO, CLOSETS, ROPERO | Completo | Clóset por su fondo, con barra, colgadores y puertas correderas. |
| `RAILING` | BARANDA | BARANDA, BARANDAS, PASAMANOS | Completo | Baranda o pasamanos de terraza, balcón o escalera, con postes cada cierta distancia (Vano). |
| `COLDWATER` | AGUAFRÍA | AGUAFRIA | Completo | Cañería interior de agua fría con rótulo «AF PPR Ø20». |
| `HOTWATER` | AGUACALIENTE | AGUACALIENTE | Completo | Cañería interior de agua caliente (trazos) con rótulo «AC PPR Ø20». |
| `WASTEPIPE` | DESAGÜE | DESAGUE, DESAGUES, DESCARGA | Completo | Desagüe interior con diámetro, material, pendiente y flechas de escurrimiento. |
| `GASPIPE` | CAÑERÍAGAS | CANERIAGAS, REDGAS | Completo | Cañería interior de gas con rótulo «GAS Cobre Ø20». |
| `CONDUIT` | CANALIZACIÓN | CANALIZACION, CIRCUITO | Completo | Canalización eléctrica entre cajas, con circuito (C1), conductores y diámetro del ducto. Arco la curva. |
| `STAIR` | ESCALERA | ESCALERA, ESCALERAS | Completo | Escalera recta, en L, en U o caracol: calcula las contrahuellas según la altura de piso a piso, avisa si es cómoda (2 contrahuellas + huella entre 60 y 65 cm) y dibuja corte y flecha de subida. |
| `ELEVATOR` | ASCENSOR | ASCENSOR, ELEVADOR | Completo | Caja de ascensor con cabina y puerta: esquina del frente, dirección del frente y hacia dónde queda. |
| `LEVELMARK` | COTANIVEL | COTANIVEL, NPT | Completo | Cota de nivel en planta: N.P.T. (piso terminado), N.O.G. (obra gruesa) o N.T.N. (terreno natural). |
| `SECTIONMARK` | MARCACORTE | LINEACORTE, MARCACORTE | Completo | Línea de corte A-A en planta, con círculos, marca y triángulos hacia donde se mira. |
| `TOILET` | INODORO | EXCUSADO, INODORO, WC | Completo | Inodoro (0.38 × 0.67 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `BIDET` | BIDÉ | BIDE | Completo | Bidé (0.36 × 0.56 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `BASIN` | LAVAMANOS | LAVAMANOS, LAVATORIO | Completo | Lavamanos (0.55 × 0.45 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `VANITY` | VANITORIO | VANITORIO | Completo | Vanitorio (0.90 × 0.50 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `BATHTUB` | TINA | BANERA, BAÑERA, TINA | Completo | Tina (1.50 × 0.70 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `SHOWER` | DUCHA | DUCHA, RECEPTACULO | Completo | Receptáculo de ducha (0.80 × 0.80 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `RADIATOR` | RADIADOR | RADIADOR | Completo | Radiador de calefacción (1.00 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `KITCHENSINK` | LAVAPLATOS | FREGADERO, LAVAPLATOS | Completo | Lavaplatos con secador (1.00 × 0.50 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `COOKTOP` | COCINA | COCINA | Completo | Cocina de cuatro platos (0.60 × 0.60 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `FRIDGE` | REFRIGERADOR | NEVERA, REFRIGERADOR | Completo | Refrigerador (0.70 × 0.70 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `DISHWASHER` | LAVAVAJILLAS | LAVAVAJILLAS | Completo | Lavavajillas (0.60 × 0.60 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `WASHER` | LAVADORA | LAVADORA, SECADORA | Completo | Lavadora o secadora (0.60 × 0.60 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `LAUNDRYTUB` | LAVADERO | LAVADERO | Completo | Lavadero (0.60 × 0.50 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `WATERHEATER` | CALEFONT | CALEFON, CALEFONT, TERMO | Completo | Calefont o termo (0.40 × 0.25 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `DOUBLEBED` | CAMADOBLE | CAMA, CAMA2PLAZAS, CAMADOBLE | Completo | Cama de dos plazas (1.50 × 2.00 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `SINGLEBED` | CAMASIMPLE | CAMA1PLAZA, CAMASIMPLE | Completo | Cama de una plaza (1.00 × 2.00 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `NIGHTSTAND` | VELADOR | VELADOR | Completo | Velador (0.44 × 0.40 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `SOFA` | SOFÁ | SOFA3 | Completo | Sofá de tres cuerpos (2.10 × 0.90 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `ARMCHAIR` | SILLÓN | POLTRONA, SILLON | Completo | Sillón (0.95 × 0.90 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `COFFEETABLE` | MESACENTRO | MESACENTRO | Completo | Mesa de centro (1.00 × 0.60 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `DININGTABLE` | COMEDOR | COMEDOR, COMEDOR6 | Completo | Comedor de seis sillas (mesa de 1.60 × 0.90 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `DININGTABLE4` | COMEDOR4 | COMEDOR4 | Completo | Comedor de cuatro sillas (mesa de 1.20 × 0.80 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `CHAIR` | SILLA | SILLA | Completo | Silla (0.42 × 0.40 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `DESK` | ESCRITORIO | ESCRITORIO | Completo | Escritorio con silla (1.20 × 0.60 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `TVUNIT` | RACKTV | RACKTV, TELEVISOR | Completo | Mueble y televisor (1.60 × 0.40 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `BOOKCASE` | ESTANTE | ESTANTE, LIBRERO | Completo | Estante o librero (0.80 × 0.30 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `OUTLET` | ENCHUFE | ENCHUFE, TOMACORRIENTE | Completo | Enchufe. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `OUTLET2` | ENCHUFEDOBLE | ENCHUFEDOBLE | Completo | Enchufe doble. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `LIGHTSWITCH` | INTERRUPTOR | INTERRUPTOR | Completo | Interruptor simple (9/12). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `LIGHTSWITCH2` | INTERRUPTORDOBLE | INTERRUPTORDOBLE | Completo | Interruptor doble (9/15). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `TWOWAYSWITCH` | CONMUTADOR | CONMUTADOR | Completo | Interruptor de combinación (9/24). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `CEILINGLIGHT` | CENTROLUZ | CENTROLUZ, LUZCENTRO | Completo | Centro de luz. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `WALLLIGHT` | APLIQUE | APLIQUE | Completo | Aplique de muro. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `FLUORESCENT` | TUBOLED | TUBOLED | Completo | Equipo lineal LED o fluorescente (1.20 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `DATAOUTLET` | PUNTODATOS | PUNTODATOS, PUNTOTV | Completo | Punto de TV, teléfono o datos. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `INTERCOM` | CITÓFONO | CITOFONO | Completo | Citófono. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `SMOKEDETECTOR` | DETECTORHUMO | DETECTORHUMO | Completo | Detector de humo. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `FLOORDRAIN` | PILETA | DESAGUEPISO, PILETA | Completo | Pileta o desagüe de piso (0.16 × 0.16 m). Se colocan varios seguidos; Girar o Alinear los orienta. |
| `WATERTAP` | PUNTOAGUA | LLAVEAGUA, PUNTOAGUA | Completo | Punto o llave de agua. Se colocan varios seguidos; Girar o Alinear los orienta. |
| `GASTAP` | PUNTOGAS | LLAVEGAS, PUNTOGAS | Completo | Punto o llave de gas. Se colocan varios seguidos; Girar o Alinear los orienta. |

## Pestaña Estructura

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `RCWALL` | MUROHORMIGÓN | MUROESTRUCTURAL, MUROHA, MUROHORMIGON | Completo | Muro de hormigón armado por su eje. En los encuentros manda sobre MURO y TABIQUE, que llegan a su cara. Acepta PUERTA, VENTANA y VANO. |
| `COLUMN` | PILAR | COLUMNA, PILAR, PILARES | Completo | Pilar rectangular, circular o en L; un clic por pilar, con marca que avanza sola. Corta los muros que lo tocan. |
| `BEAM` | VIGA | VIGA, VIGAS | Completo | Viga por su eje con rótulo «V1 20/50» (ancho/alto en cm). Tipo: Viga (en trazos), Invertida (continua), Cadena y Dintel. La marca avanza sola. |
| `SLAB` | LOSA | LOSA, LOSAS | Completo | Losa por vértices, rectángulo o clic dentro de un recinto: marca, espesor y sentido de trabajo (la flecha va en la luz menor). |
| `SHAFT` | VACÍO | PASADALOSA, VACIO | Completo | Vacío, shaft o pasada de losa: contorno con diagonales y nombre. |
| `STRIPFOOTING` | CIMIENTO | CIMIENTO, CIMIENTOS, ZAPATACORRIDA | Completo | Cimiento corrido por su eje, con el sobrecimiento encima y rótulo ancho×alto en cm. |
| `FOOTING` | ZAPATA | ZAPATA, ZAPATAS | Completo | Zapata aislada: un clic en el centro del pilar. Rótulo «Z1 120×120×40» en cm; la marca avanza sola. |
| `GRIDLINE` | EJEESTRUCTURAL | EJECONSTRUCTIVO, EJEESTRUCTURAL | Completo | Eje del plano con su círculo y marca (1, 2, 3... o A, B, C...): dos puntos por eje; la marca avanza sola. |
| `REBAR` | ENFIERRADURA | ARMADURA, ENFIERRADURA, FIERRO | Completo | Barra de acero por su recorrido, con rótulo «4Ø12 L=320» o, con Paso, «Ø10@20 L=320» (largo en cm, con ganchos incluidos). |
| `RCSECTION` | SECCIÓNHA | DETALLEPILAR, DETALLEVIGA, SECCIONHA | Completo | Sección de viga o pilar a tamaño real: estribo, barras superiores e inferiores y rótulos. |
| `AXISGRID` | MALLAEJES | GRILLAEJES, MALLAEJES | Completo | Malla de ejes 1, 2, 3... y A, B, C... a partir de las separaciones («4 3.5 2x3»), con pilares en las intersecciones si se quiere. |

## Otros

| Comando | Español | Alias | Estado | Nota |
|---|---|---|---|---|
| `-LAYER` | -CAPA | -CAPA, -LA | Completo | Versión de línea de comandos (para guiones). Mismo orden que AutoCAD: opción, valor y luego capas. |
| `-OSNAP` | -REFENT | -OS, -REFENT | Completo | Escriba los modos separados por comas: FIN,MED,CEN,INT... o NIN para ninguno. |
| `ABOUT` | ACERCADE | ACERCADE | Completo |  |
| `ACTPLAY` | REPRODUCIRACCIÓN | ACTMANAGER, REPRODUCIRACCION, REPRODUCIRACCIÓN | Completo | Ejecuta una macro grabada. Opción Suprimir y Exportar a .scr. |
| `AIOBJECTSCALEADD` | AGREGARESCALAOBJETO | AGREGARESCALAOBJETO | Parcial | Hace anotativos los objetos designados a la escala de anotación actual. |
| `AIOBJECTSCALEREMOVE` | QUITARESCALAOBJETO | QUITARESCALAOBJETO | Parcial | Quita la condición de anotativo a los objetos designados (quedan con su tamaño actual). |
| `ANNOTATIVE` | ANOTATIVO | ANNOTATIVEDWG, ANOTATIVO | Completo | Activa o desactiva la creación de textos, cotas y directrices anotativos. Con ANOTATIVO, la altura de texto se indica en milímetros de papel. |
| `BACTION` |  |  | Solo referencia | QPlans-CAD no tiene bloques dinámicos. Alternativa: cree un bloque por variante (Puerta80, Puerta90) o use BLOCKREPLACE para cambiar de variante. |
| `BPARAMETER` |  |  | Solo referencia | QPlans-CAD no tiene bloques dinámicos. Alternativa: cree un bloque por variante (Puerta80, Puerta90) o use BLOCKREPLACE para cambiar de variante. |
| `CAL` | CAL | CALCULAR | Completo | Expresiones con + - * / ^, sqrt, sin (grados con d2r), pi... También dentro de otro comando: escriba 'CAL. |
| `CHPROP` | CAMBIAPROP | -CH, CAMBIAPROP, CHANGE | Completo |  |
| `COMMANDLIST` | COMANDOS | COMANDOS, LISTACOMANDOS | Completo | Lista los comandos de QPlans-CAD con su grado de equivalencia con AutoCAD. |
| `CONVTOMESH` | CONVERTIRAMALLA | CONVERTIRAMALLA | Solo referencia | No hay mallas 3D en QPlans-CAD. |
| `DIMCONSTRAINT` | RESTRICCIÓNCOTA | DCON, RESTRICCIONCOTA, RESTRICCIÓNCOTA | Parcial |  |
| `DIMSTYLE` | ESTILOCOTA | D, DDIM, DST, ESTILOCOTA | Completo | Líneas, flechas o trazos oblicuos, texto, ajuste (DIMSCALE), unidades (decimales, sufijo, factor). Los cambios afectan a las cotas nuevas. |
| `DRAWINGS` | DIBUJOS | DIBUJOS, FILETAB | Completo | Lista los dibujos abiertos y cambia el dibujo actual (como las fichas de archivo de AutoCAD). |
| `EXPLAN` | PLANEXPRESS | PLANEXPRESS | Parcial |  |
| `FILL` | RELLENAR | RELLENAR | Completo |  |
| `GRIDTOGGLE` | REJILLAACT | REJILLAACT | Completo | F7 o Ctrl+G |
| `GRIPEDIT` | PINZAMIENTO |  | Completo | Interno: edición con pinzamientos. |
| `HATCHDISASSOCIATE` | DISOCIARSOMBREADO | DISOCIARSOMBREADO | Completo | Quita la asociación de los sombreados designados: dejan de seguir a su contorno. |
| `HATCHTOBACK` | SOMBREADOATRAS | SOMBREADOATRAS | Completo |  |
| `HIDE3D` | OCULTA | OCULTA | Equivalente QGIS | La eliminación de líneas ocultas se ve en la vista 3D. |
| `HPASSOC` | SOMBREADOASOCIATIVO | SOMBREADOASOCIATIVO | Completo | 1 = los sombreados nuevos siguen a su contorno al modificarlo (por defecto); 0 = independientes. |
| `HYPERLINKOPEN` | ABRIRHIPERVÍNCULO | ABRIRHIPERVINCULO, ABRIRHIPERVÍNCULO | Completo |  |
| `JUSTCUT` | RECORTEJUSTO | CORTEJUSTO, RECORTEJUSTO, RJ | Completo | Trace una línea de corte: cada objeto que atraviesa queda partido en dos objetos independientes con su medida exacta (una casa cortada por la mitad queda como dos casas). |
| `LEADER` | DIRECTRIZM |  | Parcial | Se crea como directriz múltiple. |
| `LENUNIT` | UNIDADLONGITUD | UNIDADLARGO, UNIDADLONGITUD, UNIDADMEDIDA | Completo | Unidad en que se muestran y escriben las longitudes: milímetros, centímetros, metros (por defecto), kilómetros, pies o pulgadas. También se puede escribir la unidad junto al número: 2km, 15cm, 500m. |
| `LIGHT` |  |  | Solo referencia | Luces: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `LSP` | LISTALISP | LISTALISP | Solo referencia | Las rutinas AutoLISP no se ejecutan; ver APPLOAD (Python). |
| `MATERIALS` | MATERIALES | MAT, MATBROWSEROPEN, MATERIALATTACH, MATERIALES | Equivalente QGIS | El material 3D se define en Propiedades de la capa "Sombreados y regiones" > Vista 3D. |
| `MLSTYLE` | ESTILOLM | ESTILOLM | Parcial | Solo existe el estilo STANDARD; la separación se controla con la Escala de MLINE. |
| `MODEL` | MODELO | MODELO | Equivalente QGIS | El espacio modelo es la vista de mapa de QGIS. |
| `MOVETOOBJECT` | DESPLAZARAOBJETO | DESPLAZAOBJETO, DESPLAZARAOBJETO, JUNTARAOBJETO | Completo | Lleva la selección junto al objeto más cercano (lo toca y, si están casi alineados, queda paralela). |
| `MREDO` | REHACERM | REHACERM | Completo |  |
| `OOPS` | UPS | UPS | Completo | Recupera lo último que se borró con BORRA. |
| `OPTIONS` | OPCIONES | CONFIG, OP, OPCIONES, PREFERENCES | Completo | Visualización (colores, mira, fondo), Abrir y guardar, Selección (cuadro, pinzamientos), Dibujo (AutoSnap), Perfil (alias en español, inglés o ambos) y ruta de ODA File Converter. |
| `OSNAPTOGGLE` | REFENTACT | REFENTACT | Completo | F3 |
| `OTRACK` | RASTREOREF | AUTOTRACK, RASTREOREF | Completo | F11 |
| `PDFGUIDE` | GUÍAPDF | GUIAPDF, GUÍAPDF, MANUAL | Completo | Abre la guía explicada de AutoCAD en PDF incluida con el complemento. |
| `PLAN` | PLANTA | PLANTA | Completo | Gira la vista para que el SCP actual quede horizontal. |
| `PLOTMONO` | MONOCROMO | CONVERTCTB, CONVERTPSTYLES, MONOCROMO, STYLESMANAGER | Parcial | Equivale al estilo de trazado monochrome.ctb: todo en negro. Los .ctb/.stb no se leen. |
| `PTLINE` | LÍNEAPUNTOS | LINEAPUNTOS, LP, LÍNEAPUNTOS, PUNTOSEGMENTO, PUNTOSLINEA | Completo | Cada clic deja un punto y lo une con un segmento al punto anterior (puntos y segmentos independientes, como PUNTO + LÍNEA). Deshacer quita el último punto y su segmento; Cerrar une con el primero. |
| `QTEXT` | TEXTORÁPIDO | TEXTORAPIDO, TEXTORÁPIDO | Completo | Muestra los textos como rectángulos (acelera dibujos grandes). |
| `REDO` | REHACER | REHACER | Completo |  |
| `REINIT` | REINICIAR | REINICIAR | Completo | Vuelve a cargar alias y ajustes. |
| `REPURLS` | REEMPLAZARURL | REEMPLAZARURL | Completo |  |
| `RESUME` | REANUDAR | REANUDAR | Completo |  |
| `SELECT` | DESIGNA | DESIGNA | Completo |  |
| `SHELL` |  |  | Solo referencia | Vaciado: modelado 3D completo no disponible. QPlans-CAD trabaja con plantas extruidas; luces, cámara, sol y animación están en la vista 3D de QGIS. |
| `SMOOTHVERTEX` | SUAVIZAR | SUAVIZAR, SUAVIZARVERTICE, SUV | Completo | Convierte la esquina de una polilínea (o de dos líneas que se tocan) en una curva tangente. Se arrastra para dar la curvatura o se escribe el radio; la curva queda editable con su pinzamiento central o volviendo a usar SUAVIZAR sobre ella (radio 0 = esquina viva). Opción Todos: toda la polilínea. |
| `SNAPTOGGLE` | FORZCURSORACT | FORZCURSORACT | Completo | F9 o Ctrl+B |
| `SNAPTOL` | TOLSNAP | TOLERANCIASNAP, TOLREFENT, TOLSNAP | Completo | Activa el snap (referencia a objetos, F3) y fija su tolerancia: en píxeles de pantalla o como distancia real (por ejemplo 0.5 m). Mostrar dibuja el círculo de alcance junto al cursor; Apagar desactiva el snap. |
| `STATUSBAR` | BARRAESTADO | BARRAESTADO | Completo |  |
| `TABLEDIT` | EDITTABLA | EDITTABLA | Completo |  |
| `TEXTEDIT` | EDITTEXTO | DDEDIT, ED, EDITARTEXTO, EDITTEXTO | Completo | También con doble clic sobre el texto, o clic derecho › Editar texto. Cambia contenido, altura y rotación. |
| `TEXTTOFRONT` | TEXTODELANTE | TEXTODELANTE | Completo |  |
| `TRANSPARENCYDISPLAY` | MOSTRARTRANSPARENCIA | MOSTRARTRANSPARENCIA | Completo |  |
| `TUTORIAL` | PRÁCTICA | EJERCICIOS, PRACTICA, PRÁCTICA | Completo | Ejercicios guiados que se resuelven igual que en AutoCAD. |
| `U` | DESHACER |  | Completo | Deshace comandos completos (hasta 200). U deshace uno; UNDO pide cuántos. |
| `UNDO` | DESHACER | DESHACER, U | Completo | Deshace comandos completos (hasta 200). U deshace uno; UNDO pide cuántos. |
| `VPSCALE` | ESCALAVENTANA | ESCALAVENTANA | Equivalente QGIS | La escala de una ventana gráfica se ve y se cambia en las propiedades del elemento de mapa. |
| `VSCURRENT` | ESTILOVISUAL | ESTILOSVISUALES, ESTILOVISUAL, SHADE, SHADEMODE, VISUALSTYLES, VS | Parcial | Estructura alámbrica (sin rellenos) o Realista/Sombreado (con rellenos). Los estilos 3D están en la vista 3D de QGIS. |
| `XATTACH` | REFEXTERNAS | CLASSICXREF, EXTERNALREFERENCES, REFEXTERNAS, REFX, XA, XBIND, XCLIP, XOPEN, XR, XREF | Parcial | Enlaza otro dibujo (.gpkg/.dxf/.dwg) como capas de solo lectura; lista, recarga, desenlaza o abre las referencias. |
