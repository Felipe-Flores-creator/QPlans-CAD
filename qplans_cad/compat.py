"""Compatibilidad entre QGIS 3 (Qt5) y QGIS 4 (Qt6).

Se usan siempre nombres de enumeraciones completamente calificados
(Qt.Key.Key_Return), que funcionan en PyQt5 5.15 y en PyQt6.
"""
from qgis.PyQt import QtCore, QtGui, QtWidgets

try:  # Qt6
    QAction = QtGui.QAction
    QActionGroup = QtGui.QActionGroup
    QShortcut = QtGui.QShortcut
except AttributeError:  # Qt5
    QAction = QtWidgets.QAction
    QActionGroup = QtWidgets.QActionGroup
    QShortcut = QtWidgets.QShortcut

Qt = QtCore.Qt


def exec_dialog(dlg):
    """Ejecuta un diálogo modal en Qt5 o Qt6."""
    if hasattr(dlg, "exec"):
        return dlg.exec()
    return dlg.exec_()


def accepted(result):
    return result == QtWidgets.QDialog.DialogCode.Accepted or result == 1


def event_pos(e):
    """Posición de un evento de ratón como QPoint."""
    if hasattr(e, "position"):
        return e.position().toPoint()
    return e.pos()
