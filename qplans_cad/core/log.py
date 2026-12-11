"""Registro de errores tolerados.

Muchas llamadas a la API de QGIS son opcionales: existen en unas versiones y no en otras, o fallan
sin consecuencias (archivo de solo lectura, ventana ya cerrada...). En esos casos el complemento
sigue funcionando, pero el error no se descarta en silencio: queda en el registro de Python
(logger «qplans_cad», nivel DEBUG) para poder diagnosticarlo si hiciera falta.
"""
import logging

_log = logging.getLogger('qplans_cad')


def ignorado(contexto):
    """Registra la excepción en curso como tolerada. Llamar solo dentro de un bloque except."""
    _log.debug('Error tolerado en %s', contexto, exc_info=True)
