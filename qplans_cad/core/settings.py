"""Ajustes del programa (no del dibujo), guardados en QgsSettings.

Son las variables de sistema de AutoCAD que pertenecen al usuario: modos de
dibujo (rejilla, forzcursor, orto, polar, referencias a objetos), tamaño de
la mira y del cuadro de selección, colores de la interfaz, alias...
"""
import json

from qgis.PyQt.QtCore import QObject, pyqtSignal
from qgis.core import QgsSettings
from .log import ignorado

PREFIX = 'qplans_cad/'
OLD_PREFIX = 'qplaner_cad/'      # nombre anterior del complemento (QPlaner-CAD)


def migrate_old_settings(s=None):
    """Copia una sola vez los ajustes guardados con el nombre anterior del complemento."""
    s = s or QgsSettings()
    new_keys = [k for k in s.allKeys() if k.startswith(PREFIX)]
    if new_keys:
        return 0
    old_keys = [k for k in s.allKeys() if k.startswith(OLD_PREFIX)]
    for k in old_keys:
        s.setValue(PREFIX + k[len(OLD_PREFIX):], s.value(k))
    return len(old_keys)

# Referencias a objetos (bits de OSMODE, iguales que en AutoCAD)
OSNAP_BITS = [('END', 1, 'Punto final'), ('MID', 2, 'Punto medio'), ('CEN', 4, 'Centro'), ('NOD', 8, 'Punto'),
              ('QUA', 16, 'Cuadrante'), ('INT', 32, 'Intersección'), ('INS', 64, 'Inserción'),
              ('PER', 128, 'Perpendicular'), ('TAN', 256, 'Tangente'), ('NEA', 512, 'Cercano'),
              ('GCE', 1024, 'Centro geométrico'), ('APP', 2048, 'Intersección ficticia'),
              ('EXT', 4096, 'Extensión'), ('PAR', 8192, 'Paralelo')]

DEFAULTS = {
    # modos de la barra de estado
    'GRIDMODE': False, 'SNAPMODE': False, 'ORTHOMODE': False, 'POLARMODE': True, 'OSMODE_ON': True,
    'OTRACK': True, 'DYNMODE': True, 'ISODRAFT': False, 'ISOPLANE': 0, 'SELECTIONCYCLING': False, 'TRANSPARENCYDISPLAY': True,
    'OSMODE': 1 | 2 | 4 | 32 | 4096,
    # rejilla y forzcursor
    'GRIDUNIT_X': 10.0, 'GRIDUNIT_Y': 10.0, 'GRIDMAJOR': 5, 'SNAPUNIT_X': 10.0, 'SNAPUNIT_Y': 10.0,
    'SNAPTYPE': 0, 'SNAPANG': 0.0, 'GRIDDISPLAY': 1,
    # polar
    'POLARANG': 15.0, 'POLARADDANG': '', 'POLARDIST': 0.0, 'POLARMODE_ABS': 0,
    # cursor y selección
    'PICKBOX': 6, 'APERTURE': 10, 'SNAPTOLMODE': 'px', 'SNAPTOLDIST': 0.5, 'APBOX': True, 'CURSORSIZE': 100, 'PICKFIRST': True, 'PICKADD': 1, 'PICKAUTO': 1,
    'PICKDRAG': 0, 'SELSHAPE': 'RECT', 'GRIPS': 1, 'GRIPSIZE': 5, 'SELECTIONPREVIEW': 3, 'AUTOSNAP': 63,
    'DBLCLKEDIT': True, 'SHORTCUTMENU': 11, 'ZOOMFACTOR': 60, 'ZOOMWHEEL': 0, 'MBUTTONPAN': 1,
    # interfaz
    'COMMANDLINE': True, 'CLIPROMPTLINES': 3, 'INPUTSEARCHOPTIONS': True, 'AUTOCOMPLETE': True,
    'RIBBON': True, 'STATUSBAR': True, 'UCSICON': True, 'UCSICONORIGIN': True, 'TOOLTIPS': True,
    'CROSSHAIRCOLOR': '#ffffff', 'BACKGROUND_UI': 'cad', 'LANG_ALIASES': 'ambos', 'SAVETIME': 10,
    'FILEDIA': 1, 'CMDECHO': 1, 'NOMUTT': 0, 'EXPERT': 0, 'MENUBAR': 0, 'STARTUP': 1,
    'TEMPLATE': '', 'DEFAULT_FOLDER': '', 'ODA_PATH': '', 'LASTPOINT_SHOW': 0,
}


class Settings(QObject):
    changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.s = QgsSettings()
        try:
            migrate_old_settings(self.s)
        except Exception:
            ignorado('core.settings.__init__')
        self._cache = {}

    def var_names(self):
        return set(DEFAULTS)

    def all_vars(self):
        return {k: self.get(k) for k in DEFAULTS}

    def get(self, name, default=None):
        name = name.upper()
        if name in self._cache:
            return self._cache[name]
        d = DEFAULTS.get(name, default)
        raw = self.s.value(PREFIX + name, None)
        if raw is None:
            v = d
        elif isinstance(d, bool):
            v = raw in (True, 'true', 'True', '1', 1)
        elif isinstance(d, int):
            try:
                v = int(raw)
            except (TypeError, ValueError):
                v = d
        elif isinstance(d, float):
            try:
                v = float(raw)
            except (TypeError, ValueError):
                v = d
        else:
            v = raw
        self._cache[name] = v
        return v

    def set(self, name, value):
        name = name.upper()
        self._cache[name] = value
        self.s.setValue(PREFIX + name, value)
        self.changed.emit(name)

    def toggle(self, name):
        v = not bool(self.get(name))
        self.set(name, v)
        return v

    # alias definidos por el usuario (ALIASEDIT), además de los del programa
    def user_aliases(self):
        try:
            return json.loads(self.s.value(PREFIX + 'ALIASES', '{}') or '{}')
        except ValueError:
            return {}

    def set_user_aliases(self, d):
        self.s.setValue(PREFIX + 'ALIASES', json.dumps(d))
        self.changed.emit('ALIASES')

    def osnap_enabled(self, code):
        bit = dict((c, b) for c, b, _ in OSNAP_BITS).get(code, 0)
        return bool(int(self.get('OSMODE')) & bit)
