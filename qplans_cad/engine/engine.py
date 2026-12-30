"""Motor de comandos: ejecuta los comandos-generador y reparte la entrada.

La línea de comandos, la herramienta de mapa y la cinta de opciones solo
hablan con este motor. Él decide qué significa lo que el usuario escribe
o pulsa según la petición actual del comando en curso.
"""
import collections
import inspect
import math
import traceback

from qgis.PyQt.QtCore import QObject, QTimer, pyqtSignal
from qgis.core import QgsGeometry, QgsPointXY, QgsMessageLog, Qgis

from . import inputparse as IP
from . import selection as SEL
from .requests import (GetAngle, GetCorner, GetDist, GetEntity, GetKeyword, GetNumber, GetPoint, GetString, Kw,
                       SelectRaw, Wait, match_option, abbrev)
from ..core import entities as E
from ..core import geom as G
from ..core import units as U
from ..core.log import ignorado


class CommandError(Exception):
    """Error que se muestra al usuario sin traza (p. ej. 'Objeto no válido')."""


# con solo el número de una cota designado, estos comandos actúan sobre él; los demás, sobre la cota entera
NUMBER_COMMANDS = ('MOVE', 'ROTATE', 'SCALE', 'SCALETEXT', 'COLOR')


class CommandContext:
    """Lo que un comando ve del programa."""

    def __init__(self, engine, name):
        self.engine = engine
        self.name = name
        self._pickfirst_used = False
        self.args = ''

    # -- accesos
    @property
    def doc(self):
        return self.engine.doc

    @property
    def iface(self):
        return self.engine.iface

    @property
    def canvas(self):
        return self.engine.canvas

    @property
    def settings(self):
        return self.engine.settings

    @property
    def ucs(self):
        return self.engine.ucs

    @property
    def last_point(self):
        return self.engine.last_point

    def msg(self, text):
        self.engine.message.emit(text)

    def var(self, name, default=None):
        return self.doc.var(name, default) if self.doc else default

    def set_var(self, name, value):
        self.doc.set_var(name, value)

    def fmt(self, v):
        return G.fmt(v, int(self.var('LUPREC', 4)))

    def fmt_len(self, v):
        """Longitud (unidades del mapa) en la unidad activa con su abreviatura: '12.5 m', '0.0125 km'."""
        return U.fmt_len(v, self.doc)

    def fmt_area(self, a):
        return U.fmt_area(a, self.doc)

    def fmt_pt(self, p):
        q = self.ucs.to_ucs(p)
        return '%s, %s' % (self.fmt(q[0]), self.fmt(q[1]))

    def fmt_ang(self, rad):
        return G.fmt(math.degrees(rad - self.ucs.angle) % 360.0, max(int(self.var('AUPREC', 0)), 2))

    def tol(self):
        return self.engine.pick_tolerance()

    # -- escritura
    def add(self, kind, geom, **attrs):
        ent = self.doc.add(kind, geom, **attrs)
        self.engine.last_entity = ent.uid
        return ent

    def add_many(self, items):
        ents = self.doc.add_many(items)
        if ents:
            self.engine.last_entity = ents[-1].uid
        return ents

    def update(self, ent, geom=None, **ch):
        if getattr(ent, 'is_axis', False):          # eje de un elemento urbano: se regenera el elemento
            return ent.apply(self, ch)
        return self.doc.update(ent, geom, **ch)

    def delete(self, ents):
        ents = list(ents)
        for e in ents:
            if getattr(e, 'is_axis', False):
                e.erase(self)
        self.doc.delete([e for e in ents if not getattr(e, 'is_axis', False)])

    def add_curve(self, kind, data, **attrs):
        return self.add(kind, E.curve_geom(kind, data), datos=data, **attrs)

    def add_segs(self, segs, **attrs):
        kind, data, g = E.segs_to_entity_data(segs)
        if data:
            attrs['datos'] = data
        return self.add(kind, g, **attrs)

    def add_line(self, p0, p1, **attrs):
        return self.add('LINE', E.geom_from_points([p0, p1]), **attrs)

    def add_pline(self, verts, closed=False, kind='PLINE', **attrs):
        data = {'v': [list(v) if len(v) == 3 else [v[0], v[1], 0.0] for v in verts], 'closed': closed}
        if 'datos_extra' in attrs:
            data.update(attrs.pop('datos_extra'))
        return self.add(kind, E.curve_geom('PLINE', data), datos=data, **attrs)

    def add_text(self, pt, text, height=None, rot=0.0, just='BL', kind='TEXT', **attrs):
        h = height if height is not None else float(self.var('TEXTSIZE', 2.5))
        attrs.setdefault('estilo', self.var('TEXTSTYLE', 'Standard'))
        if kind in ('TEXT', 'MTEXT') and text and '%%' in text:
            from ..commands.annotate import substitute_symbols
            text = substitute_symbols(text)     # %%c -> Ø, %%d -> °, %%p -> ±, como en AutoCAD
        return self.add(kind, QgsGeometry.fromPointXY(QgsPointXY(*pt)), texto=text, altura=h, rotacion=rot,
                        justif=just, **attrs)

    # -- interacción
    def select(self, prompt='Designe objetos', single=False, filt=None, pickfirst=True, keys=None):
        """Generador: devuelve una lista de entidades designadas."""
        eng = self.engine
        doc = self.doc
        locked = doc.locked_layers()

        def ok(e):
            if keys and e.key not in keys:
                return False
            return filt(e) if filt else True

        if pickfirst and eng.selection and not self._pickfirst_used:
            self._pickfirst_used = True
            ents = eng.take_selection()
            if eng.cmd_name not in NUMBER_COMMANDS:
                ents = SEL.whole_dims(doc, ents)      # borrar, copiar... actúan sobre la cota entera
            ents = [e for e in ents if ok(e)]
            nlock = len([e for e in ents if e.a['capa'] in locked])
            ents = [e for e in ents if e.a['capa'] not in locked]
            if nlock:
                self.msg('%d en una capa bloqueada.' % nlock)
            if ents:
                eng.prev_selection = list(ents)
                return ents
        self._pickfirst_used = True
        picked = collections.OrderedDict()
        removing = False

        def add_ents(ents, remove=False):
            ents = SEL.expand(doc, ents)
            ents = [e for e in ents if ok(e)]
            nlock = len([e for e in ents if e.a['capa'] in locked])
            ents = [e for e in ents if e.a['capa'] not in locked]
            n = 0
            for e in ents:
                if remove:
                    if picked.pop(e.uid, None) is not None:
                        n += 1
                elif e.uid not in picked:
                    picked[e.uid] = e
                    n += 1
            txt = '%d encontrado(s)' % len(ents)
            if remove:
                txt += ', %d eliminado(s)' % n
            if nlock:
                txt += ', %d en una capa bloqueada' % nlock
            self.msg('%s, %d total' % (txt, len(picked)))
            eng.set_highlight(list(picked.values()))

        while True:
            r = yield SelectRaw('Eliminar objetos' if removing else prompt, single=single)
            if r is None:
                break
            if isinstance(r, tuple):
                _, ents, shift = r
                add_ents(ents, remove=removing or shift)
                if single and picked:
                    break
                continue
            t = str(r).strip().upper()
            if t in ('T', 'TODO', 'ALL'):
                add_ents(list(doc.entities()))
            elif t in ('U', 'ULTIMO', 'ÚLTIMO', 'L', 'LAST'):
                ent = eng.last_entity and (doc.get('lin', eng.last_entity) or doc.get('pol', eng.last_entity)
                                           or doc.get('pto', eng.last_entity))
                add_ents([ent] if ent else [])
            elif t in ('P', 'PREVIO', 'PREVIOUS'):
                prev = [doc.get(e.key, e.uid) for e in eng.prev_selection]
                add_ents([e for e in prev if e])
            elif t in ('R', 'ELIMINAR', 'REMOVE', 'E'):
                removing = True
            elif t in ('A', 'AÑADIR', 'ANADIR', 'ADD'):
                removing = False
            elif t in ('V', 'VENTANA', 'W', 'WINDOW', 'C', 'CAPTURA', 'CROSSING', 'CU', 'CUADRO', 'BOX'):
                p1 = yield GetPoint('Precise primera esquina', rubber=False)
                if p1 is None:
                    continue
                p2 = yield GetCorner('Precise esquina opuesta', base=p1)
                if p2 is None:
                    continue
                crossing = t in ('C', 'CAPTURA', 'CROSSING') or (t in ('CU', 'CUADRO', 'BOX') and p2[0] < p1[0])
                add_ents(SEL.window_select(doc, p1, p2, crossing), removing)
            elif t in ('B', 'BORDE', 'F', 'FENCE', 'PV', 'WP', 'PC', 'CP'):
                pts = []
                while True:
                    p = yield GetPoint('Precise punto %s' % ('de borde' if t in ('B', 'BORDE', 'F', 'FENCE') else 'del polígono'),
                                       base=pts[-1] if pts else None, allow_none=True)
                    if p is None:
                        break
                    pts.append(p)
                if t in ('B', 'BORDE', 'F', 'FENCE'):
                    add_ents(SEL.fence_select(doc, pts), removing)
                else:
                    add_ents(SEL.polygon_select(doc, pts, t in ('PC', 'CP')), removing)
            elif t in SEL.SHAPE_WORDS:
                eng.settings.set('SELSHAPE', SEL.SHAPE_WORDS[t])
                self.msg(SEL.shape_message(SEL.SHAPE_WORDS[t]))
            elif t in ('G', 'GRUPO', 'GROUP'):
                name = yield GetString('Indique nombre de grupo')
                gid = (doc.meta.get('grupos') or {}).get(name or '', {}).get('id')
                add_ents([e for e in doc.entities() if gid and e.a.get('grupo') == gid])
            elif t.startswith('#SEL'):
                uids = t[4:].strip().lower().split(',')
                add_ents([e for e in doc.entities() if e.uid in uids])
            elif t in ('M', 'MULTIPLE', 'AU', 'AUTO', 'UN', 'UNICO', 'SINGLE'):
                if t in ('UN', 'UNICO', 'SINGLE'):
                    single = True
            elif t == '?':
                self.msg('Opciones: Ventana(V), Último(U), Captura(C), Cuadro(CU), TODO(T), Borde(B), '
                         'PolígonoV(PV), PolígonoC(PC), Grupo(G), Añadir(A), Eliminar(R), Previo(P). '
                         'Forma del área con el ratón: REctángulo, LAzo, POlígono, CÍrculo')
            else:
                self.msg('*Opción no válida*  (escriba ? para ver las opciones)')
        eng.set_highlight([])
        ents = list(picked.values())
        if ents:
            eng.prev_selection = list(ents)
        return ents

    def entity(self, prompt, filt=None, keys=None, options=None, allow_none=False, axis=False):
        """Generador: designa una entidad. Devuelve (ent, punto) o Kw o None.

        axis=True: si se designa un muro, calle, cañería u otro elemento urbano lineal, devuelve su EJE
        editable, para que la herramienta lo modifique sin que el elemento pierda su apariencia."""
        while True:
            r = yield GetEntity(prompt, options=options, filt=filt, allow_none=allow_none, keys=keys)
            if r is None or isinstance(r, Kw):
                return r
            ent, pt = r
            if ent is None:
                self.msg('No se ha designado ningún objeto.')
                continue
            if ent.a['capa'] in self.doc.locked_layers():
                self.msg('El objeto está en una capa bloqueada.')
                continue
            if axis:
                from ..commands import urban
                ent = urban.axis_of(self.doc, ent) or ent
            return ent, pt

    def dialog_parent(self):
        return self.iface.mainWindow() if self.iface else None


class CommandEngine(QObject):
    message = pyqtSignal(str)
    promptChanged = pyqtSignal(str)
    requestChanged = pyqtSignal(object)
    commandStarted = pyqtSignal(str)
    commandEnded = pyqtSignal(str)
    selectionChanged = pyqtSignal()
    highlightChanged = pyqtSignal()
    docChanged = pyqtSignal(object)

    def __init__(self, plugin, iface, settings):
        super().__init__()
        self.plugin = plugin
        self.iface = iface
        self.settings = settings
        self.doc = None
        self.gen = None
        self.req = None
        self.ctx = None
        self.cmd_name = None
        self.last_cmd = None
        self.selection = []
        self.prev_selection = []
        self.highlight = []
        self.last_point = None
        self.last_entity = None
        self.cursor = None
        self.snap_override = None
        self._from_state = None
        self._m2p = None
        self._dist_first = None
        self.last_rebuilt = None     # entidades regeneradas por la última edición paramétrica
        U.set_active(lambda: self.doc)
        self.ucs = IP.Ucs()
        self.script = None
        self.recording = None
        self.grip_request = None
        self.last_erased = []
        self.clipboard = None
        self.commands = {}
        self.aliases = {}

    # ------------------------------------------------------------ utilidades
    @property
    def canvas(self):
        return self.iface.mapCanvas() if self.iface else None

    def pick_tolerance(self):
        px = int(self.settings.get('PICKBOX', 6))
        c = self.canvas
        mupp = c.mapUnitsPerPixel() if c else 1.0
        return max(px, 2) * mupp

    def _length(self, text, names=None):
        return U.parse_length(text, IP.parse_number, names, self.doc)

    def set_doc(self, doc):
        if self.gen is not None:
            if inspect.getgeneratorstate(self.gen) == inspect.GEN_RUNNING:
                # un comando (DIBUJOS, ABRE...) cambia de dibujo mientras se ejecuta: no se puede cerrar un
                # generador en marcha; se cierra la transacción en el dibujo anterior y el comando sigue
                self._close_tx()
            else:
                self.cancel()
        self.doc = doc
        self.selection = []
        self.highlight = []
        self.prev_selection = []
        if doc:
            u = (doc.meta.get('scp_actual') or {})
            self.ucs = IP.Ucs(tuple(u.get('o', (0, 0))), u.get('a', 0.0))
        self.docChanged.emit(doc)
        self.selectionChanged.emit()

    def set_highlight(self, ents):
        self.highlight = list(ents)
        self.highlightChanged.emit()

    def take_selection(self):
        ents = [self.doc.get(e.key, e.uid) for e in self.selection]
        self.selection = []
        self.selectionChanged.emit()
        return [e for e in ents if e]

    def _revalidate_selection(self):
        """Relee del dibujo los objetos designados; quita los que ya no existen."""
        if not self.selection:
            return
        if self.doc is None:
            self.selection = []
            self.selectionChanged.emit()
            return
        try:
            fresh = self.doc.get_many(self.selection)
        except Exception:
            fresh = []
        self.selection = self._with_rebuilt(fresh)
        self.selectionChanged.emit()

    def _with_rebuilt(self, fresh):
        """Un muro rehecho al cerrar la operación (se abrió una puerta, se limpió un encuentro) puede quedar con
        otras piezas: si estaba designado, sigue designado completo."""
        urb = self.doc.meta.get('urbanos') or {}
        kept = {e.uid for e in fresh}
        # una cota editada se vuelve a crear: sigue designado lo mismo que antes (solo el número, o entera)
        dims = {}
        for e in self.selection:
            if e.uid not in kept and e.kind in SEL.DIM_KINDS and e.a.get('inst'):
                dims.setdefault(e.a['inst'], set()).add(e.kind)
        for inst, kinds in dims.items():
            new = [e for e in self.doc.by_attr('inst', inst, visible_only=True) if e.kind in kinds and e.uid not in kept]
            fresh = fresh + new
            kept |= {e.uid for e in new}
        lost = {e.a.get('inst') for e in self.selection if e.uid not in kept and e.a.get('inst') in urb}
        if not lost:
            return fresh
        try:
            return fresh + [e for i in lost for e in self.doc.by_attr('inst', i, visible_only=True) if e.uid not in kept]
        except Exception:
            return fresh

    def set_selection(self, ents):
        self.selection = list(ents)
        self.selectionChanged.emit()

    def resolve(self, name):
        n = (name or '').strip().upper().lstrip('_').lstrip("'")
        if n in self.commands:
            return n
        if n in self.aliases:
            return self.aliases[n]
        if n.startswith('-'):
            # versión de línea de comandos sin equivalente propio: se usa la normal
            return self.resolve(n[1:])
        return None

    def names_for_completion(self):
        return sorted(set(self.commands) | set(self.aliases))

    # ------------------------------------------------------------ comandos
    def run_command(self, text):
        raw = (text or '').strip()
        if not raw:
            return
        parts = raw.split(None, 1)
        name = self.resolve(parts[0])
        if name is None:
            if self.doc and parts[0].upper() in self.doc.meta.get('vars', {}):
                return self._run('SETVAR', parts[0].upper())
            if parts[0].upper() in self.settings.var_names():
                return self._run('SETVAR', parts[0].upper())
            self.message.emit('Comando desconocido "%s". Pulse F1 para la ayuda o escriba AYUDA.' % parts[0].upper())
            return
        self._run(name, parts[1] if len(parts) > 1 else '')

    def _run(self, name, args=''):
        if self.gen:
            self.cancel()
        cdef = self.commands[name]
        if cdef.needs_doc and self.doc is None:
            self.plugin.ensure_document()
            if self.doc is None:
                self.message.emit('Abra o cree un dibujo primero (NUEVO o ABRE).')
                return
        if cdef.repeatable:
            self.last_cmd = name
        if self.recording is not None and name not in ('ACTSTOP', 'ACTRECORD'):
            self.recording.append(('cmd', name))
        self.message.emit('Comando: %s' % name)
        if self.doc:
            self.doc.log_activity(name)
        self.cmd_name = name
        ctx = CommandContext(self, name)
        ctx.args = args
        self.ctx = ctx
        self._painted_ops = 0
        self.commandStarted.emit(name)
        # la transacción se abre antes de llamar: así los comandos sin preguntas también se deshacen
        # se recuerda en qué dibujo se abrió: si el comando cambia de dibujo, se cierra en ese mismo
        self._tx_doc = self.doc if (self.doc is not None and cdef.undo) else None
        if self._tx_doc is not None:
            self._tx_doc.begin(name)
        try:
            res = cdef.func(ctx)
        except CommandError as e:
            self.message.emit(str(e))
            self._finish()
            return
        except Exception:
            self._error()
            self._finish()
            return
        if inspect.isgenerator(res):
            self.gen = res
            self._advance(None)
        else:
            self._finish()

    def _advance(self, value):
        try:
            req = self.gen.send(value)
        except StopIteration:
            self._finish()
            return
        except CommandError as e:
            self.message.emit(str(e))
            self._finish()
            return
        except Exception:
            self._error()
            self._finish()
            return
        if isinstance(req, Wait):
            self.req = req
            QTimer.singleShot(int(req.ms), lambda: self._advance(None) if self.req is req else None)
            return
        self._repaint_pending()
        self.req = req
        self._dist_first = None
        self.requestChanged.emit(req)
        self.promptChanged.emit(req.prompt_text())
        self._feed_script()

    def _repaint_pending(self):
        """Muestra al momento lo que el comando ya creó (árboles, postes...) aunque el comando siga abierto.
        Sin esto, lo agregado en un comando que repite (colocar varios símbolos) solo aparecía al terminarlo."""
        doc = self.doc
        tx = getattr(doc, '_tx', None) if doc is not None else None
        n = len(tx['ops']) if tx else 0
        if n and n != getattr(self, '_painted_ops', 0):
            self._painted_ops = n
            doc.refresh()

    def _error(self):
        tb = traceback.format_exc()
        QgsMessageLog.logMessage(tb, 'QPlans-CAD', Qgis.MessageLevel.Critical)
        last = tb.strip().splitlines()[-1]
        self.message.emit('Error en %s: %s (detalle en el registro de mensajes de QGIS)' % (self.cmd_name, last))

    def _close_tx(self):
        """Cierra la transacción de deshacer del comando en el dibujo donde se abrió. True si había una."""
        tx_doc = getattr(self, '_tx_doc', None)
        self._tx_doc = None
        if tx_doc is None:
            return False
        try:
            tx_doc.end()
        except Exception:
            self._error()
        return True

    def _finish(self):
        name = self.cmd_name
        self.gen = None
        self.req = None
        self.ctx = None
        self.cmd_name = None
        self.snap_override = None
        self._from_state = None
        self._m2p = None
        self._dist_first = None
        self.highlight = []
        if not self._close_tx() and self.doc is not None:
            self.doc.refresh()
        # la selección guarda copias de los objetos: tras deshacer, mover o borrar quedarían
        # pinzamientos y contornos "pegados" en la posición vieja; se releen del dibujo
        self._revalidate_selection()
        self.highlightChanged.emit()
        self.requestChanged.emit(None)
        self.promptChanged.emit('Comando:')
        self.commandEnded.emit(name or '')
        self._feed_script()

    def cancel(self):
        if self.script:
            self.script = None
        if self.gen is not None:
            g = self.gen
            self.gen = None
            try:
                g.close()
            except Exception:
                ignorado('engine.engine.cancel')
            self.message.emit('*Cancelar*')
            self._finish()
        else:
            if self.selection:
                self.selection = []
                self.selectionChanged.emit()

    def enter(self):
        self.input_text('')

    # ------------------------------------------------------------ entrada de texto
    def input_text(self, text):
        if self.recording is not None and self.gen is not None:
            self.recording.append(('txt', text))
        if self.gen is None:
            if not text.strip():
                if self.last_cmd:
                    self._run(self.last_cmd)
                return
            self.run_command(text)
            return
        req = self.req
        t = text.strip()
        names = self._param_names()
        if req is None:
            return
        # opciones (palabras clave) válidas para cualquier petición
        if t and req.options:
            kw = match_option(t, req.options)
            if kw is not None and req.kind not in ('string',):
                return self._send(Kw(kw))
        k = req.kind
        if k in ('point', 'corner'):
            return self._text_point(req, t, names)
        if k in ('dist', 'angle'):
            if not t:
                return self._send_default(req)
            if k == 'angle':
                v = IP.parse_angle(t, names)
                if v is not None:
                    return self._send(math.radians(v) + self.ucs.angle)
            else:
                v = U.parse_length(t, IP.parse_number, names, self.doc)
                if v is not None:
                    return self._send(v)
            p = IP.parse_point(t, self.last_point, self.ucs, self.cursor, names, length=self._length)
            if p is not None:
                return self.input_point(p)
            return self._invalid('Se requiere un valor numérico o un punto.')
        if k == 'number':
            if not t:
                return self._send_default(req)
            v = IP.parse_number(t, names)
            if v is None:
                return self._invalid('Se requiere un número.')
            if req.integer:
                if abs(v - round(v)) > 1e-9:
                    return self._invalid('Se requiere un número entero.')
                v = int(round(v))
            if req.minimum is not None and v < req.minimum:
                return self._invalid('El valor debe ser mayor o igual que %s.' % req.minimum)
            return self._send(v)
        if k == 'string':
            if not text and req.default is not None:
                return self._send(req.default)
            return self._send(text)
        if k == 'keyword':
            if not t:
                return self._send_default(req)
            return self._invalid('*Opción no válida*')
        if k == 'select':
            return self._send(None if not t else Kw(t))
        if k == 'entity':
            if not t:
                if req.allow_none:
                    return self._send(None)
                return self._invalid('Designe un objeto.')
            # como en AutoCAD, también se designa escribiendo un punto sobre el objeto (útil en guiones)
            # o U / Último para el último objeto creado
            if t.upper() in ('U', 'ULTIMO', 'ÚLTIMO', 'L', 'LAST') and self.doc is not None and self.last_entity:
                ent = next((e for e in (self.doc.get(key, self.last_entity) for key in (req.keys or E.LAYER_KEYS))
                            if e is not None), None)
                if ent is not None and (req.filt is None or req.filt(ent)):
                    pts = E.entity_segs(ent) if ent.key == 'lin' else []
                    return self._send((ent, G.seg_start(pts[0]) if pts else E.point_of(ent.geom.centroid())))
                return self._invalid('El último objeto no sirve para esta petición.')
            p = IP.parse_point(t, self.last_point, self.ucs, self.cursor, names, length=self._length)
            if p is not None:
                return self.input_entity_at(p)
            return self._invalid('*Opción no válida*')
        if k == 'wait':
            return

    def _param_names(self):
        if not self.doc:
            return {}
        from ..commands.param import evaluate_all
        return evaluate_all(self.doc)

    def _text_point(self, req, t, names):
        if not t:
            if self._from_state or self._m2p is not None:
                return
            return self._send_default(req)
        u = t.upper()
        if u in IP.OSNAP_WORDS:
            self.snap_override = IP.OSNAP_WORDS[u]
            self.message.emit('Referencia a objeto de una sola vez: %s' % u)
            self.promptChanged.emit('  %s de:' % u.lower())
            return
        if u in IP.SPECIAL_POINT_WORDS:
            w = IP.SPECIAL_POINT_WORDS[u]
            if w == 'FROM':
                self._from_state = 'base'
                self.promptChanged.emit('Punto base:')
            elif w == 'M2P':
                self._m2p = []
                self.promptChanged.emit('Primer punto del punto medio:')
            elif w == 'TT':
                self.message.emit('Rastreo temporal: use el rastreo de referencias (F11) desde un punto adquirido.')
            return
        p = IP.parse_point(t, self.last_point, self.ucs, self.cursor, names, length=self._length,
                           dynmode=False)
        if p is None:
            if getattr(req, 'free_text', False):
                return self._send(t)
            return self._invalid('Punto no válido o se requiere una opción.')
        self.input_point(p, typed=True)

    def _send_default(self, req):
        if req.default is not None:
            d = req.default
            if req.kind == 'angle' and isinstance(d, (int, float)):
                d = math.radians(d)
            elif isinstance(d, str) and req.kind != 'string' and req.options:
                kw = match_option(d, req.options)
                if kw is not None:
                    d = Kw(kw)
            return self._send(d)
        if req.allow_none:
            return self._send(None)
        self.promptChanged.emit(req.prompt_text())

    def _invalid(self, msg):
        self.message.emit(msg)
        if self.req:
            self.promptChanged.emit(self.req.prompt_text())
        self._feed_script()

    def _send(self, value):
        if self.gen is None:
            return
        self._advance(value)

    # ------------------------------------------------------------ entrada de puntos
    def input_point(self, p, typed=False):
        if self.gen is None or self.req is None:
            return
        if self.recording is not None and not typed:
            self.recording.append(('txt', '%r,%r' % (p[0], p[1])))
        req = self.req
        p = (float(p[0]), float(p[1]))
        if self._from_state == 'base':
            self._from_state = ('off', p)
            self.last_point = p
            self.promptChanged.emit('<Desfase>:')
            return
        if isinstance(self._from_state, tuple):
            self._from_state = None
        if self._m2p is not None:
            self._m2p.append(p)
            if len(self._m2p) < 2:
                self.promptChanged.emit('Segundo punto del punto medio:')
                return
            p = G.mid(self._m2p[0], self._m2p[1])
            self._m2p = None
        self.snap_override = None
        k = req.kind
        if k in ('point', 'corner'):
            self.last_point = p
            return self._send(p)
        if k in ('dist', 'angle'):
            base = req.base or self._dist_first
            if base is None:
                self._dist_first = p
                self.promptChanged.emit('Precise segundo punto:')
                return
            self._dist_first = None
            if k == 'dist':
                return self._send(G.dist(base, p))
            return self._send(G.angle_of(base, p))
        if k == 'entity':
            return self.input_entity_at(p)
        if k == 'select':
            ent = SEL.pick_at(self.doc, p, self.pick_tolerance())
            return self._send(('pick', [ent] if ent else [], False))

    def input_entity_at(self, p):
        req = self.req
        ent = SEL.pick_at(self.doc, p, self.pick_tolerance(), filt=req.filt, keys=req.keys or E.LAYER_KEYS)
        if ent is None:
            self.message.emit('No se ha designado ningún objeto.')
            return
        self.last_point = p
        self._send((ent, p))

    def input_selection(self, ents, mode, shift=False):
        """Clic o ventana del ratón. Sin comando activo actúa sobre la selección previa (pickfirst)."""
        if self.gen is not None and self.req is not None and self.req.kind == 'select':
            if self.recording is not None:
                self.recording.append(('txt', '#SEL ' + ','.join(e.uid for e in ents)))
            return self._send((mode, ents, shift))
        if self.gen is None:
            number = mode == 'pick' and not shift and len(ents) == 1 and SEL.is_dim_number(self.doc, ents[0])
            cur = {e.uid: e for e in self.selection}
            if number:
                # clic en el número: queda solo él, aunque la cota estuviera designada entera
                cur = {u: e for u, e in cur.items() if e.a.get('inst') != ents[0].a['inst']}
            else:
                ents = SEL.expand(self.doc, ents)
            for e in ents:
                if shift:
                    cur.pop(e.uid, None)
                else:
                    cur[e.uid] = e
            self.selection = list(cur.values())
            self.selectionChanged.emit()

    # ------------------------------------------------------------ guiones (SCRIPT)
    def run_script(self, text):
        self.script = list(text.replace('\r', ''))
        self._feed_script()

    def _feed_script(self):
        if not self.script:
            return
        QTimer.singleShot(0, self._feed_one)

    def _feed_one(self):
        if not self.script:
            return
        if self.req is not None and self.req.kind == 'wait':
            return
        buf = self.script
        spaces = self.req is not None and self.req.kind == 'string' and getattr(self.req, 'spaces', False)
        token = []
        while buf:
            ch = buf.pop(0)
            if ch == '\n' or (ch == ' ' and not spaces):
                break
            token.append(ch)
        tok = ''.join(token)
        if tok.startswith(';'):
            # comentario hasta fin de línea
            while buf and buf.pop(0) != '\n':
                pass
            return self._feed_script()
        self.message.emit('> ' + tok)
        self.input_text(tok)
        if self.gen is None:
            self._feed_script()
