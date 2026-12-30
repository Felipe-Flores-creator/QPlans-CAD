# QPlans-CAD

Complemento de QGIS (3.34 a 4.x) para dibujo técnico al estilo CAD: línea de comandos con
alias (`L`, `C`, `TR`, `O`, `F`...), referencias a objetos, orto, polar, pinzamientos, capas,
bloques, cotas, sombreados con patrones de materiales, textos, tablas, importación y
exportación DXF y trazado a PDF. Incluye además elementos paramétricos urbanos, hidráulicos y
eléctricos (muros, calles, veredas, soleras, tuberías, tendidos eléctricos, árboles...).

La interfaz y la ayuda están en español. Los dibujos se guardan como GeoPackage (`.gpkg`).

## Instalación

- **Desde QGIS:** *Complementos > Administrar e instalar complementos*, buscar **QPlans-CAD**.
- **Con el zip:** descargue `QPlans-CAD.zip` desde
  [Releases](https://github.com/Felipe-Flores-creator/QPlans-CAD/releases) y use
  *Complementos > Administrar e instalar complementos > Instalar a partir de ZIP*.
- **Desde el código (Windows):**
  `powershell -ExecutionPolicy Bypass -File instalar.ps1` (agregue `-Qgis 3` para QGIS 3).

## Documentación

- [Manual del complemento](qplans_cad/README.md)
- [Ahorrar tiempo: clonar, matrices, áreas y automatización](qplans_cad/AUTOMATIZACION.md)
- [Planos de vivienda y estructura](qplans_cad/VIVIENDA.md)
- [Lista completa de comandos](qplans_cad/COMANDOS.md)

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `qplans_cad/` | El complemento (es la carpeta que va dentro del zip). |
| `qplans_cad/tests/` | Pruebas; se ejecutan con el Python de QGIS. |
| `empaquetar.py` | Arma `QPlans-CAD.zip` listo para plugins.qgis.org. |
| `instalar.ps1` | Copia el complemento al perfil de QGIS del usuario. |

## Errores y sugerencias

En [Issues](https://github.com/Felipe-Flores-creator/QPlans-CAD/issues).

## Licencia

GNU GPL v2. Ver [qplans_cad/LICENSE](qplans_cad/LICENSE).

AutoCAD es una marca registrada de Autodesk, Inc. QPlans-CAD es un proyecto independiente, sin
relación con Autodesk ni respaldo de su parte.
