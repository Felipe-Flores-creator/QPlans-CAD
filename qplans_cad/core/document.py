"""Documento de dibujo (el equivalente a un archivo DWG).

Un dibujo es un GeoPackage con:
    QP_Poligonos, QP_Lineas, QP_Puntos : las entidades
    QP_Ajustes                         : tabla clave/valor (JSON) con capas CAD,
                                         bloques, estilos, variables, vistas...
Todos los cambios pasan por add/update/delete para poder deshacerlos.
"""
import contextlib
import copy
import datetime
import getpass
import json
import os
import uuid

from qgis.PyQt.QtCore import QObject, pyqtSignal
from qgis.core import (Qgis, QgsCoordinateReferenceSystem, QgsFeature, QgsFeatureRequest, QgsField,
                       QgsFields, QgsGeometry, QgsProject, QgsRectangle, QgsVectorFileWriter,
                       QgsVectorLayer, QgsLayerTreeGroup, QgsExpression)

from . import entities as E
from .log import ignorado

try:
    from qgis.PyQt.QtCore import QMetaType
    _T = {'s': QMetaType.Type.QString, 'd': QMetaType.Type.Double, 'i': QMetaType.Type.Int}
except Exception:  # QGIS 3 antiguo
    from qgis.PyQt.QtCore import QVariant
    _T = {'s': QVariant.String, 'd': QVariant.Double, 'i': QVariant.Int}

TABLES = {'pol': 'QP_Poligonos', 'lin': 'QP_Lineas', 'pto': 'QP_Puntos'}
TABLE_TITLES = {'pol': 'Sombreados y regiones', 'lin': 'Líneas y curvas', 'pto': 'Puntos y textos'}
GEOM = {'pol': 'MultiPolygon', 'lin': 'MultiLineString', 'pto': 'Point'}
META_TABLE = 'QP_Ajustes'

DEFAULT_VARS = {
    'LTSCALE': 1.0, 'CELTSCALE': 1.0, 'PSLTSCALE': 1, 'MSLTSCALE': 1,
    'MIRRTEXT': 0, 'PEDITACCEPT': 0, 'DIMSCALE': 1.0, 'DIMASSOC': 2,
    'TEXTSIZE': 2.5, 'TEXTSTYLE': 'Standard', 'DIMSTYLE': 'ISO-25', 'DIMLAYER': '',
    'CECOLOR': 'PorCapa', 'CELTYPE': 'PorCapa', 'CELWEIGHT': -1.0, 'CETRANSPARENCY': -1,
    'PDMODE': 0, 'PDSIZE': 0.0, 'FILLETRAD': 0.0, 'CHAMFERA': 0.0, 'CHAMFERB': 0.0,
    'OFFSETDIST': 1.0, 'LUNITS': 2, 'LUPREC': 4, 'AUNITS': 0, 'AUPREC': 0, 'ANGBASE': 0.0,
    'ANGDIR': 0, 'INSUNITS': 6, 'MEASUREMENT': 1, 'LIMMIN': [0.0, 0.0], 'LIMMAX': [420.0, 297.0],
    'GRIDUNIT': 10.0, 'SNAPUNIT': 10.0, 'HPNAME': 'ANSI31', 'HPSCALE': 1.0, 'HPANG': 0.0,
    'HPGAPTOL': 0.0, 'HPASSOC': 1, 'PLINEWID': 0.0, 'TRACEWID': 1.0, 'POLYSIDES': 4,
    'DONUTID': 0.5, 'DONUTOD': 1.0, 'REVCLOUDARC': 5.0, 'ELEVATION': 0.0, 'THICKNESS': 0.0,
    'CANNOSCALE': '1:1', 'LWDISPLAY': 1, 'FILLMODE': 1, 'QTEXTMODE': 0, 'TEXTFILL': 1,
    'ISOLINES': 4, 'PICKSTYLE': 1, 'ATTDIA': 0, 'ATTREQ': 1, 'TRIMEXTENDMODE': 1,
    'LAYLOCKFADECTL': 50, 'XDWGFADECTL': 50, 'MLINESCALE': 0.15, 'LENUNIT': 'm', 'MLINEJUST': 0,
    'SKETCHINC': 1.0, 'ARRAYASSOCIATIVITY': 1, 'DIMTXT': 2.5, 'DIMASZ': 2.5, 'DIMEXO': 0.625,
    'DIMEXE': 1.25, 'DIMGAP': 0.625, 'DIMDEC': 2, 'DIMPOST': '', 'DIMLFAC': 1.0, 'DIMTSZ': 0.0,
    'DIMCLRD': 'PorCapa', 'DIMCEN': 2.5, 'DIMDLI': 3.75, 'DIMTFILL': 1, 'DIMFIT': 1, 'BACKGROUND': '#212830',
}

DEFAULT_LINETYPES = {
    # nombre: (descripción, patrón en unidades de dibujo: trazo, hueco, ...)
    'Continuous': ('Continua ________', []),
    'DASHED': ('Trazos __ __ __', [6.0, 3.0]),
    'DASHED2': ('Trazos (x0.5) _ _ _', [3.0, 1.5]),
    'HIDDEN': ('Oculta - - - -', [3.0, 1.5]),
    'CENTER': ('Eje ____ _ ____', [16.0, 3.0, 3.0, 3.0]),
    'DASHDOT': ('Trazo y punto __ . __', [6.0, 3.0, 0.3, 3.0]),
    'PHANTOM': ('Fantasma ___ _ _ ___', [16.0, 3.0, 3.0, 3.0, 3.0, 3.0]),
    'DOT': ('Puntos . . . .', [0.3, 2.0]),
    'BORDER': ('Contorno __ __ . __', [6.0, 3.0, 6.0, 3.0, 0.3, 3.0]),
    'DIVIDE': ('División __ . . __', [6.0, 3.0, 0.3, 3.0, 0.3, 3.0]),
}


def _attr(v, default):
    if v is None:
        return default
    try:
        if hasattr(v, 'isNull') and v.isNull():
            return default
    except Exception:
        ignorado('core.document._attr')
    return v


def new_uid():
    return uuid.uuid4().hex[:16]


class CadDocument(QObject):
    changed = pyqtSignal()            # entidades
    metaChanged = pyqtSignal(str)     # clave de ajustes

    def __init__(self, path, name=None):
        super().__init__()
        self.path = path
        self.name = name or os.path.splitext(os.path.basename(path))[0]
        self.layers = {}
        self.meta_layer = None
        self.meta = {}
        self._meta_fid = {}
        self._fid = {k: {} for k in TABLES}
        self._text_box = None      # fid -> caja que ocupa cada texto (se arma al primer uso)
        self.undo_stack = []
        self.redo_stack = []
        self._tx = None
        self._tx_depth = 0
        self.group = None
        self.isolated = None       # uids visibles (AISLAR)
        self.hidden = set()        # uids ocultos (OCULTAR)
        self.max_order = 0
        self.dirty_style = True

    # ------------------------------------------------------------ creación
    @staticmethod
    def fields():
        flds = QgsFields()
        for name, t, _ in E.FIELDS:
            flds.append(QgsField(name, _T[t]))
        return flds

    @classmethod
    def create(cls, path, crs, template=None):
        if os.path.exists(path):
            os.remove(path)
        ctx = QgsProject.instance().transformContext()
        first = True
        for key in ('pol', 'lin', 'pto'):
            uri = '%s?crs=%s' % (GEOM[key], crs.authid() or 'EPSG:3857')
            mem = QgsVectorLayer(uri, TABLES[key], 'memory')
            mem.dataProvider().addAttributes(cls.fields().toList())
            mem.updateFields()
            cls._write(mem, path, TABLES[key], first, ctx)
            first = False
        mem = QgsVectorLayer('None', META_TABLE, 'memory')
        mem.dataProvider().addAttributes([QgsField('clave', _T['s']), QgsField('valor', _T['s'])])
        mem.updateFields()
        cls._write(mem, path, META_TABLE, False, ctx)
        doc = cls(path)
        doc.load()
        base = template.meta if template else None
        doc._init_meta(crs, base)
        return doc

    @staticmethod
    def _write(layer, path, name, first, ctx):
        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = 'GPKG'
        opts.layerName = name
        opts.fileEncoding = 'UTF-8'
        if not first:
            opts.actionOnExistingFile = QgsVectorFileWriter.ActionOnExistingFile.CreateOrOverwriteLayer
        res = QgsVectorFileWriter.writeAsVectorFormatV3(layer, path, ctx, opts)
        if res[0] != QgsVectorFileWriter.WriterError.NoError:
            raise IOError('No se pudo crear %s en %s: %s' % (name, path, res[1]))

    def _init_meta(self, crs, base=None):
        if base:
            for k, v in base.items():
                if k not in ('historial',):
                    self.set_meta(k, copy.deepcopy(v), undo=False)
        defaults = {
            'capas': [self.layer_template('0', '#ffffff')],
            'capa_actual': '0',
            'vars': dict(DEFAULT_VARS),
            'tipos_linea': {k: list(v) for k, v in DEFAULT_LINETYPES.items()},
            'bloques': {},
            'estilos_texto': {'Standard': {'fuente': 'Arial', 'altura': 0.0, 'ancho': 1.0, 'oblicuo': 0.0,
                                           'anotativo': False}},
            'estilos_cota': {'ISO-25': {}},
            'vistas': {}, 'scps': {}, 'estados_capa': {}, 'grupos': {},
            'props': {'titulo': self.name, 'autor': getpass.getuser(), 'creado': _now()},
            'crs': crs.authid(), 'historial': [], 'escalas': ['1:1', '1:2', '1:5', '1:10', '1:20', '1:50',
                                                              '1:100', '1:200', '1:500', '1:1000', '2:1'],
            'parametros': {}, 'normas': '', 'pagina': {},
        }
        for k, v in defaults.items():
            if k not in self.meta:
                self.set_meta(k, v, undo=False)
        varz = dict(DEFAULT_VARS)
        varz.update(self.meta.get('vars', {}))
        self.set_meta('vars', varz, undo=False)

    @staticmethod
    def layer_template(name, color='#ffffff'):
        return {'nombre': name, 'color': color, 'tipo_linea': 'Continuous', 'grosor': 0.25,
                'transparencia': 0, 'activada': True, 'inutilizada': False, 'bloqueada': False,
                'trazar': True, 'descripcion': ''}

    # ------------------------------------------------------------ carga
    def load(self, write=True):
        for key, table in TABLES.items():
            lyr = QgsVectorLayer('%s|layername=%s' % (self.path, table), '%s' % TABLE_TITLES[key], 'ogr')
            if not lyr.isValid():
                raise IOError('El archivo no es un dibujo de QPlans-CAD: falta la tabla %s' % table)
            lyr.setCustomProperty('qplaner/role', key)
            lyr.setCustomProperty('qplaner/doc', self.path)
            self.layers[key] = lyr
        if write:
            self._ensure_indexes()
        self.meta_layer = QgsVectorLayer('%s|layername=%s' % (self.path, META_TABLE), META_TABLE, 'ogr')
        if not self.meta_layer.isValid():
            raise IOError('Falta la tabla de ajustes %s' % META_TABLE)
        self.meta = {}
        for f in self.meta_layer.getFeatures():
            k = f['clave']
            try:
                self.meta[k] = json.loads(f['valor'])
            except Exception:
                self.meta[k] = f['valor']
            self._meta_fid[k] = f.id()
        self.rebuild_index()

    @classmethod
    def open(cls, path):
        doc = cls(path)
        doc.load()
        crs = QgsCoordinateReferenceSystem(doc.meta.get('crs') or doc.layers['lin'].crs().authid())
        doc._init_meta(crs)
        doc.prune_records()
        return doc

    def used_insts(self):
        """Valores de "inst" presentes en el dibujo (solo se lee ese campo, sin geometrías)."""
        out = set()
        for lyr in self.layers.values():
            req = QgsFeatureRequest().setFlags(QgsFeatureRequest.Flag.NoGeometry)
            req.setSubsetOfAttributes(['inst'], lyr.fields())
            req.setFilterExpression('"inst" IS NOT NULL AND "inst" <> \'\'')
            for f in lyr.dataProvider().getFeatures(req):
                out.add(f['inst'])
        return out

    def prune_records(self):
        """Quita los registros de elementos urbanos e inserciones cuyo objeto ya no existe. Se acumulaban al
        borrar y cada cambio volvía a escribirlos todos, así que el dibujo se ponía más lento con el uso.
        Se hace al abrir, cuando aún no hay nada que deshacer que pudiera necesitarlos."""
        if self.undo_stack or self.redo_stack:
            return 0
        try:
            used = self.used_insts()
        except Exception:
            return 0
        n = 0
        for key in ('urbanos', 'inserciones', 'perfiles'):
            recs = self.meta.get(key)
            if not isinstance(recs, dict) or not recs:
                continue
            keep = {k: v for k, v in recs.items() if k in used}
            if len(keep) != len(recs):
                n += len(recs) - len(keep)
                self.set_meta(key, keep, undo=False)
        return n

    @classmethod
    @contextlib.contextmanager
    def reading(cls, path):
        """Abre otro dibujo solo para leerlo y lo cierra al terminar. CadDocument.open le escribía los ajustes
        por defecto (fallaba con archivos de solo lectura) y sus capas dejaban el GeoPackage abierto."""
        doc = cls(path)
        try:
            doc.load(write=False)
            yield doc
        finally:
            doc.close()

    def close(self):
        """Suelta las conexiones al archivo de un dibujo que no está en el proyecto."""
        prj = QgsProject.instance()
        for lyr in list(self.layers.values()) + [self.meta_layer]:
            if lyr is not None and not prj.mapLayer(lyr.id()):
                lyr.deleteLater()
        self.layers = {}
        self.meta_layer = None

    def _ensure_indexes(self):
        """Índices de atributos en el GeoPackage: buscar las piezas de un muro, bloque o grupo
        (\"inst\", \"grupo\") o una entidad por \"uid\" deja de recorrer la tabla entera."""
        try:
            from qgis.core import QgsProviderRegistry
            conn = QgsProviderRegistry.instance().providerMetadata('ogr').createConnection(self.path, {})
            for table in TABLES.values():
                for col in ('uid', 'inst', 'grupo'):
                    conn.executeSql('CREATE INDEX IF NOT EXISTS "idx_%s_%s" ON "%s" ("%s")' % (table, col, table, col))
        except Exception:
            ignorado('core.document._ensure_indexes')        # archivo de solo lectura u otro motor: funciona igual, solo más lento

    def rebuild_index(self):
        self.max_order = 0
        self._text_box = None
        self.patterns = set()       # patrones de sombreado usados (para armar solo esas reglas de dibujo)
        for key, lyr in self.layers.items():
            m = {}
            req = QgsFeatureRequest().setFlags(QgsFeatureRequest.Flag.NoGeometry)
            req.setSubsetOfAttributes(['uid', 'orden'] + (['patron'] if key == 'pol' else []), lyr.fields())
            prov = lyr.dataProvider()
            for f in prov.getFeatures(req):
                m[f['uid']] = f.id()
                if key == 'pol':
                    pat = _attr(f['patron'], '')
                    if pat:
                        self.patterns.add(pat)
                o = _attr(f['orden'], 0)
                if o > self.max_order:
                    self.max_order = o
            self._fid[key] = m

    @property
    def crs(self):
        return self.layers['lin'].crs()

    # ------------------------------------------------------------ ajustes
    def set_meta(self, key, value, undo=True):
        log = undo and self._tx is not None
        prev_i = None
        if log:
            # misma clave ya cambiada en esta transacción (p. ej. 'urbanos' al colocar varios elementos en un
            # comando): se conserva el "antes" original y solo se actualiza el "después". Antes cada cambio
            # guardaba dos copias completas del diccionario y la memoria crecía con cada elemento colocado.
            prev_i = self._tx.setdefault('meta_at', {}).get(key)
        before = copy.deepcopy(self.meta.get(key)) if log and prev_i is None else None
        self.meta[key] = value
        if key == 'estilos_texto':
            self._text_box = None       # otra fuente: los textos ocupan otro espacio
        txt = json.dumps(value, ensure_ascii=False)
        prov = self.meta_layer.dataProvider()
        if key in self._meta_fid:
            idx = self.meta_layer.fields().indexOf('valor')
            prov.changeAttributeValues({self._meta_fid[key]: {idx: txt}})
        else:
            f = QgsFeature(self.meta_layer.fields())
            f.setAttribute('clave', key)
            f.setAttribute('valor', txt)
            ok, out = prov.addFeatures([f])
            if ok and out:
                self._meta_fid[key] = out[0].id()
        if log:
            ops = self._tx['ops']
            if prev_i is not None:
                ops[prev_i] = ('meta', key, ops[prev_i][2], copy.deepcopy(value))
            else:
                self._tx['meta_at'][key] = len(ops)
                ops.append(('meta', key, before, copy.deepcopy(value)))
        self.metaChanged.emit(key)

    def var(self, name, default=None):
        return self.meta.get('vars', {}).get(name.upper(), DEFAULT_VARS.get(name.upper(), default))

    def set_var(self, name, value):
        v = dict(self.meta.get('vars', {}))
        v[name.upper()] = value
        self.set_meta('vars', v, undo=False)
        if name.upper() == 'DIMTFILL':
            self.dirty_style = True         # el fondo de los números es parte de la simbología

    # ------------------------------------------------------------ capas CAD
    def cad_layers(self):
        return self.meta.get('capas', [])

    def cad_layer(self, name):
        for l in self.cad_layers():
            if l['nombre'].lower() == (name or '').lower():
                return l
        return None

    def ensure_layer(self, name, color='#ffffff'):
        if not self.cad_layer(name):
            caps = copy.deepcopy(self.cad_layers())
            caps.append(self.layer_template(name, color))
            self.set_meta('capas', caps)
            self.dirty_style = True     # la capa nueva necesita su color en la simbología
        return self.cad_layer(name)

    def update_layer(self, name, **changes):
        caps = copy.deepcopy(self.cad_layers())
        for l in caps:
            if l['nombre'].lower() == name.lower():
                l.update(changes)
        self.set_meta('capas', caps)
        self.dirty_style = True

    @property
    def current_layer(self):
        n = self.meta.get('capa_actual', '0')
        return n if self.cad_layer(n) else '0'

    def locked_layers(self):
        return {l['nombre'] for l in self.cad_layers() if l.get('bloqueada')}

    def hidden_layers(self):
        return {l['nombre'] for l in self.cad_layers() if not l.get('activada', True) or l.get('inutilizada')}

    # ------------------------------------------------------------ transacciones
    def begin(self, name):
        self._tx_depth += 1
        if self._tx is None:
            self._tx = {'name': name, 'ops': []}

    # funciones (documento, operaciones) que se llaman al cerrar cada operación, todavía dentro de ella:
    # lo que hagan se deshace junto con la operación (cotas asociativas)
    commit_hooks = []

    def end(self):
        self._tx_depth = max(0, self._tx_depth - 1)
        if self._tx_depth == 0 and self._tx is not None and self._tx['ops'] and self.commit_hooks \
                and not getattr(self, '_in_hook', False):
            self._in_hook = True
            self._tx_depth = 1
            try:
                for hook in self.commit_hooks:
                    try:
                        hook(self, list(self._tx['ops']))
                    except Exception as e:      # un gancho con error nunca deja la operación abierta
                        from qgis.core import Qgis, QgsMessageLog
                        QgsMessageLog.logMessage('Al cerrar la operación: %s' % e, 'QPlans-CAD', Qgis.MessageLevel.Warning)
            finally:
                self._tx_depth = 0
                self._in_hook = False
        if self._tx_depth == 0 and self._tx is not None:
            tx = self._tx
            self._tx = None
            if tx['ops']:
                self.undo_stack.append(tx)
                if len(self.undo_stack) > 200:
                    self.undo_stack.pop(0)
                self.redo_stack = []
            self.refresh()

    @contextlib.contextmanager
    def transaction(self, name):
        """with doc.transaction('NOMBRE'): ...  La transacción se cierra aunque haya un error: abierta para
        siempre, todo lo que se hiciera después se acumularía en ella (memoria creciente, deshacer roto)."""
        self.begin(name)
        try:
            yield self
        finally:
            self.end()

    def undo(self):
        if self._tx is not None:
            self.end()
        if not self.undo_stack:
            return None
        tx = self.undo_stack.pop()
        for op in reversed(tx['ops']):
            self._apply_op(op, reverse=True)
        self.redo_stack.append(tx)
        self._sync_block_edit(tx)
        self.refresh()
        return tx['name']

    def redo(self):
        if not self.redo_stack:
            return None
        tx = self.redo_stack.pop()
        for op in tx['ops']:
            self._apply_op(op, reverse=False)
        self.undo_stack.append(tx)
        self._sync_block_edit(tx)
        self.refresh()
        return tx['name']

    def _sync_block_edit(self, tx):
        """Deshacer o rehacer la apertura o el cierre del editor de bloques también debe mostrar u ocultar
        el resto del dibujo; si no, el dibujo quedaba oculto (o el bloque a la vista) después de deshacer."""
        if not any(op[0] == 'meta' and op[1] == 'bedit' for op in tx['ops']):
            return
        st = self.meta.get('bedit')
        if not st:
            self.isolated = None
            return
        tag = 'BEDIT:' + st.get('name', '')
        order = st.get('order', 10 ** 12)
        self.isolated = {e.uid for e in self.entities(visible_only=False)
                         if e.a.get('grupo') == tag or (e.a.get('orden', 0) > order and not e.a.get('inst'))}

    def _apply_op(self, op, reverse):
        kind = op[0]
        if kind == 'meta':
            _, key, before, after = op
            self.set_meta(key, copy.deepcopy(before if reverse else after), undo=False)
            self.dirty_style = True
            return
        if kind == 'add':
            _, key, uid, g, attrs = op
            if reverse:
                self._raw_delete(key, [uid])
            else:
                self._raw_add(key, [(g, attrs)])
        elif kind == 'del':
            _, key, uid, g, attrs = op
            if reverse:
                self._raw_add(key, [(g, attrs)])
            else:
                self._raw_delete(key, [uid])
        elif kind == 'upd':
            _, key, uid, before, after = op
            g, attrs = before if reverse else after
            self._raw_update(key, uid, g, attrs)

    def _log(self, op):
        if self._tx is not None:
            self._tx['ops'].append(op)

    # ------------------------------------------------------------ escritura
    def new_attrs(self, kind, **attrs):
        a = dict(E.DEFAULTS)
        a['entidad'] = kind
        a['capa'] = self.current_layer
        a['color'] = self.var('CECOLOR') or 'PorCapa'
        a['tipo_linea'] = self.var('CELTYPE') or 'PorCapa'
        a['grosor'] = float(self.var('CELWEIGHT', -1.0))
        a['transparencia'] = int(self.var('CETRANSPARENCY', -1))
        a['escala_tl'] = float(self.var('CELTSCALE', 1.0))
        a['elev'] = float(self.var('ELEVATION', 0.0))
        self.max_order += 1
        a['orden'] = self.max_order
        a.update(attrs)
        a['uid'] = a.get('uid') or new_uid()
        if isinstance(a.get('datos'), dict):
            a['datos'] = json.dumps(a['datos']) if a['datos'] else ''
        return a

    def add(self, kind, geom, **attrs):
        return self.add_many([(kind, geom, attrs)])[0]

    def add_many(self, items):
        """items: lista de (entidad, geometría, atributos)."""
        by_key = {}
        result = []
        for kind, g, attrs in items:
            key = attrs.pop('_key', None) or E.KIND_LAYER.get(kind, 'lin')
            a = self.new_attrs(kind, **attrs)
            by_key.setdefault(key, []).append((g, a))
        for key, lst in by_key.items():
            ents = self._raw_add(key, lst)
            for ent in ents:
                self._log(('add', key, ent.uid, QgsGeometry(ent.geom), dict(ent.a)))
            result.extend(ents)
        if self.isolated is not None:
            # con objetos aislados (AISLAROBJETOS, editor de bloques) lo que se dibuja debe verse: antes quedaba
            # oculto porque no estaba en la lista de aislados
            self.isolated |= {e.uid for e in result}
        return result

    def _raw_add(self, key, lst):
        lyr = self.layers[key]
        flds = lyr.fields()
        feats = []
        if key == 'pol':
            self._note_patterns(a for _g, a in lst)
        for g, a in lst:
            f = QgsFeature(flds)
            f.setGeometry(self._fix_geom(key, g))
            for name in E.FIELD_NAMES:
                f.setAttribute(name, a.get(name, E.DEFAULTS[name]))
            feats.append(f)
        ok, out = lyr.dataProvider().addFeatures(feats)
        if not ok:
            raise IOError('No se pudieron guardar las entidades: %s' % lyr.dataProvider().lastError())
        ents = []
        for f, (g, a) in zip(out, lst):
            self._fid[key][a['uid']] = f.id()
            ents.append(E.Entity(key, f.id(), f.geometry(), dict(a)))
            self._note_text(ents[-1])
        lyr.updateExtents()
        self.dirty_entities = True
        return ents

    @staticmethod
    def _fix_geom(key, g):
        g = QgsGeometry(g)
        if key == 'lin' and not g.isMultipart():
            g.convertToMultiType()
        if key == 'pol' and not g.isMultipart():
            g.convertToMultiType()
        if key == 'pto' and g.isMultipart():
            g = QgsGeometry.fromPointXY(g.asMultiPoint()[0])
        return g

    def update(self, ent, geom=None, **changes):
        """Modifica una entidad (geometría y/o atributos)."""
        key = ent.key
        before = (QgsGeometry(ent.geom), dict(ent.a))
        a = dict(ent.a)
        for k, v in changes.items():
            if k == 'datos' and isinstance(v, dict):
                v = json.dumps(v) if v else ''
            a[k] = v
        g = QgsGeometry(geom) if geom is not None else QgsGeometry(ent.geom)
        self._raw_update(key, ent.uid, g, a)
        self._log(('upd', key, ent.uid, before, (QgsGeometry(g), dict(a))))
        ent.geom = self._fix_geom(key, g)
        ent.a = a
        ent._d = None
        return ent

    def _note_patterns(self, attrs):
        if not hasattr(self, 'patterns'):
            self.patterns = set()
        for a in attrs:
            if a.get('patron'):
                self.patterns.add(a['patron'])

    def _raw_update(self, key, uid, g, a):
        if key == 'pol':
            self._note_patterns([a])
        lyr = self.layers[key]
        fid = self.fid_of(key, uid)
        if fid is None:
            return
        prov = lyr.dataProvider()
        g = self._fix_geom(key, g)
        prov.changeGeometryValues({fid: g})
        self._note_text(E.Entity(key, fid, g, a))
        flds = lyr.fields()
        prov.changeAttributeValues({fid: {flds.indexOf(n): a.get(n, E.DEFAULTS[n]) for n in E.FIELD_NAMES}})
        self.dirty_entities = True

    def delete(self, ents):
        by_key = {}
        for e in ents:
            self._log(('del', e.key, e.uid, QgsGeometry(e.geom), dict(e.a)))
            by_key.setdefault(e.key, []).append(e.uid)
        for key, uids in by_key.items():
            self._raw_delete(key, uids)

    def _raw_delete(self, key, uids):
        fids = [self.fid_of(key, u) for u in uids]
        fids = [f for f in fids if f is not None]
        if fids:
            self.layers[key].dataProvider().deleteFeatures(fids)
            if key == 'pto' and self._text_box is not None:
                for f in fids:
                    self._text_box.pop(f, None)
        for u in uids:
            self._fid[key].pop(u, None)
        self.dirty_entities = True

    # ------------------------------------------------------------ lectura
    def fid_of(self, key, uid):
        fid = self._fid[key].get(uid)
        if fid is None:
            req = QgsFeatureRequest().setFilterExpression('"uid" = %s' % QgsExpression.quotedValue(uid))
            for f in self.layers[key].dataProvider().getFeatures(req):
                fid = f.id()
                self._fid[key][uid] = fid
        return fid

    def _field_map(self, key, f):
        """(nombre, posición, valor por defecto) de cada campo; se calcula una vez por capa, no por objeto."""
        cache = self.__dict__.setdefault('_fmap', {})
        n = len(f.fields())
        hit = cache.get(key)
        if hit is None or hit[0] != n:
            flds = f.fields()
            hit = (n, [(name, flds.indexOf(name), E.DEFAULTS[name]) for name in E.FIELD_NAMES])
            cache[key] = hit
        return hit[1]

    def _to_entity(self, key, f):
        # se lee la fila completa de una vez (f[nombre] busca el campo por nombre en cada llamada)
        vals = f.attributes()
        a = {}
        for name, i, dflt in self._field_map(key, f):
            v = vals[i] if i >= 0 else None
            a[name] = dflt if v is None or (v.__class__ is not str and _attr(v, None) is None) else v
        return E.Entity(key, f.id(), f.geometry(), a)

    def get(self, key, uid):
        fid = self.fid_of(key, uid)
        if fid is None:
            return None
        for f in self.layers[key].dataProvider().getFeatures(QgsFeatureRequest(fid)):
            return self._to_entity(key, f)
        return None

    def get_many(self, ents):
        """Versión actual de varias entidades (una consulta por tabla); omite las que ya no existen."""
        by_key = {}
        for e in ents:
            by_key.setdefault(e.key, []).append(e.uid)
        found = {}
        for key, uids in by_key.items():
            fids = [f for f in (self.fid_of(key, u) for u in uids) if f is not None]
            if not fids:
                continue
            for f in self.layers[key].dataProvider().getFeatures(QgsFeatureRequest().setFilterFids(fids)):
                ent = self._to_entity(key, f)
                found[(key, ent.uid)] = ent
        return [found[(e.key, e.uid)] for e in ents if (e.key, e.uid) in found]

    def by_attr(self, field, value, visible_only=False):
        """Entidades con field = value (inst, grupo, bloque...). La consulta usa el índice del GeoPackage:
        antes se leía el dibujo entero con sus geometrías para encontrar las piezas de una cota o un bloque."""
        if value in (None, ''):
            return []
        return list(self.entities(expr='"%s" = %s' % (field, QgsExpression.quotedValue(value)),
                                  visible_only=visible_only))

    def layer_counts(self):
        """Número de objetos por capa CAD, leyendo solo el campo "capa" (sin geometrías)."""
        counts = {}
        for key in TABLES:
            lyr = self.layers[key]
            req = QgsFeatureRequest().setFlags(QgsFeatureRequest.Flag.NoGeometry)
            req.setSubsetOfAttributes(['capa'], lyr.fields())
            for f in lyr.dataProvider().getFeatures(req):
                c = _attr(f['capa'], '0')
                counts[c] = counts.get(c, 0) + 1
        return counts

    def undo_in_command(self, name):
        """Opción Deshacer dentro de un comando (RECORTA, EMPALME...): deshace solo lo hecho en el comando
        en curso, nunca un comando anterior. True si había algo que deshacer."""
        if self._tx is None or not self._tx['ops']:
            return False
        depth = self._tx_depth
        self._tx_depth = 1
        self.end()
        self.undo()
        self.begin(name)
        self._tx_depth = depth
        return True

    def entities(self, rect=None, keys=E.LAYER_KEYS, expr=None, visible_only=True, fids=None):
        """Itera las entidades (por defecto solo las de capas visibles)."""
        hidden = self.hidden_layers() if visible_only else set()
        for key in keys:
            lyr = self.layers[key]
            req = QgsFeatureRequest()
            if rect is not None:
                req.setFilterRect(rect)
            if expr:
                req.setFilterExpression(expr)
            if fids is not None:
                req.setFilterFids(fids)
            for f in lyr.dataProvider().getFeatures(req):
                ent = self._to_entity(key, f)
                if visible_only:
                    if ent.a['capa'] in hidden or ent.uid in self.hidden:
                        continue
                    if self.isolated is not None and ent.uid not in self.isolated:
                        continue
                yield ent

    def _note_text(self, ent):
        """Mantiene al día la caja de un texto recién creado o modificado."""
        if self._text_box is None or ent.key != 'pto':
            return
        if ent.kind not in E.TEXT_KINDS:
            self._text_box.pop(ent.fid, None)
            return
        st = (self.meta.get('estilos_texto') or {}).get(ent.a.get('estilo') or 'Standard') or {}
        box = E.text_box(ent, st.get('fuente') or 'Arial')
        xs, ys = [q[0] for q in box], [q[1] for q in box]
        self._text_box[ent.fid] = (min(xs), min(ys), max(xs), max(ys))

    def touching(self, rect, keys=E.LAYER_KEYS):
        """Como entities(rect), pero los textos cuentan por todo el espacio que ocupan sus letras. En la capa un
        texto es solo su punto de inserción: con entities(rect) había que hacer clic justo en ese punto."""
        seen = set()
        for ent in self.entities(rect=rect, keys=keys):
            if ent.key == 'pto':
                seen.add(ent.fid)
            yield ent
        if 'pto' not in keys:
            return
        if self._text_box is None:
            self._text_box = {}
            for ent in self.entities(keys=('pto',), visible_only=False):
                self._note_text(ent)
        x0, y0, x1, y1 = rect.xMinimum(), rect.yMinimum(), rect.xMaximum(), rect.yMaximum()
        fids = [f for f, b in self._text_box.items()
                if b[0] <= x1 and b[2] >= x0 and b[1] <= y1 and b[3] >= y0 and f not in seen]
        if fids:
            yield from self.entities(keys=('pto',), fids=fids)

    def count(self):
        # índice en memoria (uid -> fid): evita un COUNT(*) a OGR en cada consulta
        return sum(len(m) for m in self._fid.values())

    def extent(self):
        r = QgsRectangle()
        r.setNull()
        for key, lyr in self.layers.items():
            if not self._fid.get(key):
                continue
            lyr.updateExtents()
            e = lyr.extent()
            if not e.isNull():
                if r.isNull():
                    r = QgsRectangle(e)
                else:
                    r.combineExtentWith(e)
        return r

    def related(self, ent):
        """Entidades que forman un todo con ent (bloque, cota, tabla, grupo)."""
        out = []
        if ent.a.get('inst'):
            out.extend(self.entities(expr='"inst" = %s' % QgsExpression.quotedValue(ent.a['inst']),
                                     visible_only=False))
        if ent.a.get('grupo') and int(self.var('PICKSTYLE', 1)) in (1, 3):
            for e in self.entities(expr='"grupo" = %s' % QgsExpression.quotedValue(ent.a['grupo']),
                                   visible_only=False):
                if all(e.uid != o.uid for o in out):
                    out.append(e)
        return out or [ent]

    # ------------------------------------------------------------ historial
    def log_activity(self, command):
        h = self.meta.get('historial', [])
        h.append({'t': _now(), 'u': getpass.getuser(), 'c': command})
        if len(h) > 3000:
            h = h[-3000:]
        self.meta['historial'] = h
        self._dirty_hist = True

    def flush_activity(self):
        if getattr(self, '_dirty_hist', False):
            self.set_meta('historial', self.meta['historial'], undo=False)
            self._dirty_hist = False

    # ------------------------------------------------------------ visual
    def refresh(self):
        from . import styling
        if not self.dirty_style and getattr(self, 'dirty_entities', False):
            self.dirty_entities = False
            if int(self.var('FILLMODE', 1)) and styling.patterns_outdated(self):
                self.dirty_style = True     # apareció un patrón de sombreado nuevo: se agrega su regla
        if self.dirty_style:
            styling.apply(self)
            self.dirty_style = False
        styling.apply_filters(self)
        for lyr in self.layers.values():
            lyr.triggerRepaint()
        self.changed.emit()

    def add_to_project(self, project=None):
        project = project or QgsProject.instance()
        root = project.layerTreeRoot()
        title = 'QPlans-CAD: %s' % self.name
        grp = root.findGroup(title)
        old = root.findGroup('QPlaner-CAD: %s' % self.name)     # proyectos guardados con el nombre anterior
        if grp is None and old is not None:
            old.setName(title)
            grp = old
        if grp is None:
            grp = root.insertGroup(0, title)
        grp.setCustomProperty('qplaner/doc', self.path)
        for key in ('pto', 'lin', 'pol'):
            existing = [l for l in project.mapLayers().values()
                        if l.customProperty('qplaner/doc') == self.path and l.customProperty('qplaner/role') == key]
            if existing:
                self.layers[key] = existing[0]
            else:
                project.addMapLayer(self.layers[key], False)
                grp.addLayer(self.layers[key])
        self.group = grp
        self.dirty_style = True
        self.refresh()

    def remove_from_project(self, project=None):
        project = project or QgsProject.instance()
        self.flush_activity()
        for lyr in list(self.layers.values()):
            if project.mapLayer(lyr.id()):
                project.removeMapLayer(lyr.id())
        root = project.layerTreeRoot()
        for title in ('QPlans-CAD: %s' % self.name, 'QPlaner-CAD: %s' % self.name):
            grp = root.findGroup(title)
            if grp:
                root.removeChildNode(grp)


def _now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
