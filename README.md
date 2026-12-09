# QPlaner-CAD

Complemento de QGIS (3.34 a 4.x) para dibujo técnico al estilo CAD: línea de comandos con
alias (`L`, `C`, `TR`, `O`, `F`...), referencias a objetos, orto, polar, pinzamientos, capas,
bloques, cotas, sombreados con patrones de materiales, textos, tablas, importación y
exportación DXF y trazado a PDF. Incluye además elementos paramétricos urbanos, hidráulicos y
eléctricos (muros, calles, veredas, soleras, tuberías, tendidos eléctricos, árboles...).

La interfaz y la ayuda están en español. Los dibujos se guardan como GeoPackage (`.gpkg`).

## Instalación

- **Desde QGIS:** *Complementos > Administrar e instalar complementos*, buscar **QPlaner-CAD**.
- **Con el zip:** descargue `QPlaner-CAD.zip` desde
  [Releases](https://github.com/Felipe-Flores-creator/QPlaner-CAD/releases) y use
  *Complementos > Administrar e instalar complementos > Instalar a partir de ZIP*.
- **Desde el código (Windows):**
  `powershell -ExecutionPolicy Bypass -File instalar.ps1` (agregue `-Qgis 3` para QGIS 3).

## Documentación

- [Manual del complemento](qplaner_cad/README.md)
- [Lista completa de comandos](qplaner_cad/COMANDOS.md)

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `qplaner_cad/` | El complemento (es la carpeta que va dentro del zip). |
| `qplaner_cad/tests/` | Pruebas; se ejecutan con el Python de QGIS. |
| `empaquetar.py` | Arma `QPlaner-CAD.zip` listo para plugins.qgis.org. |
| `instalar.ps1` | Copia el complemento al perfil de QGIS del usuario. |

## Errores y sugerencias

En [Issues](https://github.com/Felipe-Flores-creator/QPlaner-CAD/issues).

## Licencia

GNU GPL v2. Ver [qplaner_cad/LICENSE](qplaner_cad/LICENSE).

AutoCAD es una marca registrada de Autodesk, Inc. QPlaner-CAD es un proyecto independiente, sin
relación con Autodesk ni respaldo de su parte.
