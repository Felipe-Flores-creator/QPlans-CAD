"""QPlaner-CAD: dibujo técnico al estilo AutoCAD dentro de QGIS."""


def classFactory(iface):  # noqa: N802 (nombre exigido por QGIS)
    from .plugin import QPlanerCadPlugin
    return QPlanerCadPlugin(iface)
