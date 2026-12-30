"""Herramienta de mapa de QPlans-CAD: el ratón se comporta como en AutoCAD.

- Mira en cruz con cuadro de selección; referencias a objetos con marcas.
- Orto (F8 o Mayús mantenida), rastreo polar, forzcursor y rastreo de referencias.
- Clic en vacío: ventana (izquierda a derecha, azul) o captura (derecha a izquierda, verde). El área puede ser
  un rectángulo, un lazo, un polígono o un círculo (SELSHAPE).
- Pinzamientos azules sobre la selección; clic en uno lo vuelve caliente.
- Clic derecho = Intro (con comando) o menú contextual (sin comando).
- Mayús + clic derecho: menú de referencias a objetos.
- Doble clic: editar el objeto. Doble clic en la rueda: zoom extensión.
- Lo que se escribe va a la línea de comandos.
"""
import math

from qgis.PyQt.QtCore import QEvent, Qt, QPoint, QTimer
from qgis.PyQt.QtGui import QColor, QCursor
from qgis.PyQt.QtWidgets import QMenu
from qgis.core import QgsGeometry, QgsPointXY, QgsWkbTypes, Qgis
from qgis.gui import QgsMapTool, QgsRubberBand

from . import selection as SEL
from .canvasitems import DynInput, GridItem, OverlayItem
from .snapping import Snapper, NAMES as SNAP_NAMES
from ..compat import QAction, event_pos
from ..core import entities as E
from ..core import geom as G
from ..core import units as U
from ..core.settings import OSNAP_BITS
from ..core.log import ignorado


def _rb(canvas, gtype, color, width=1, fill=None, dash=False):
    rb = QgsRubberBand(canvas, gtype)
    rb.setColor(QColor(color))
    rb.setWidth(width)
    if fill is not None:
        rb.setFillColor(QColor(fill))
    if dash:
        rb.setLineStyle(Qt.PenStyle.DashLine)
    return rb


class CadMapTool(QgsMapTool):
    def __init__(self, canvas, engine, plugin):
        super().__init__(canvas)
        self.canvas_ = canvas
        self.engine = engine
        self.plugin = plugin
        self.snapper = Snapper(engine)
        L = Qgis.GeometryType.Line
        P = Qgis.GeometryType.Polygon
        self.rb_prev = _rb(canvas, L, '#e8e8e8', 1, dash=False)
        self.rb_base = _rb(canvas, L, '#9aa7b8', 1, dash=True)
        self.rb_win = _rb(canvas, P, '#3c78dc', 1, fill=QColor(60, 120, 220, 45))
        self.rb_sel = _rb(canvas, L, '#4aa0ff', 2, dash=True)
        self.rb_hover = _rb(canvas, L, '#ffd34a', 2)
        self.rb_flash = _rb(canvas, P, '#ffd34a', 2, fill=QColor(255, 211, 74, 60))
        self.grid = GridItem(canvas, engine)
        self.overlay = OverlayItem(canvas, engine)
        self.dyn = DynInput(canvas)
        self.win_first = None        # primer punto de ventana (mapa)
        self.win_shape = 'RECT'      # forma del área en curso
        self.win_pts = []            # vértices del polígono o recorrido del lazo
        self.win_cross = None        # True = captura; None = todavía sin sentido definido
        self.press_px = None
        self.hot = None              # pinzamiento caliente {'pt','ent','kind','idx'}
        self.grip_mode = 0
        self.grip_copy = False
        self.grips = []
        self.last_raw = None
        self.last_pt = None
        self.shift = False
        self._hover_uid = None
        self._acq_timer = QTimer()
        self._acq_timer.setSingleShot(True)
        self._acq_timer.timeout.connect(self._acquire)
        self._pending_acq = None
        self._flash_timer = QTimer()
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(lambda: self.rb_flash.reset(Qgis.GeometryType.Polygon))
        self._active = False
        self.setCursor(QCursor(Qt.CursorShape.BlankCursor))
        self._conns = [(engine.selectionChanged, self.update_selection),
                       (engine.highlightChanged, self.update_selection),
                       (engine.requestChanged, self._request_changed),
                       (canvas.extentsChanged, self._sync_items)]
        if hasattr(canvas, 'rotationChanged'):
            self._conns.append((canvas.rotationChanged, self._sync_items))
        for sig, slot in self._conns:
            sig.connect(slot)
        # al salir el cursor del lienzo (hacia la línea de comandos, la cinta...) se borran la mira y la marca
        canvas.viewport().installEventFilter(self)
        self.grid.setVisible(False)
        self.overlay.setVisible(False)
        self._sync_items()

    # ------------------------------------------------------------ ciclo de vida
    def activate(self):
        super().activate()
        self._active = True
        self.grid.setVisible(True)
        self.overlay.setVisible(True)
        self.canvas_.setFocus()
        self._sync_items()
        self.update_selection()

    def deactivate(self):
        # con otra herramienta de QGIS no debe quedar nada del modo CAD en pantalla: rejilla, icono SCP,
        # mira, marca de referencia, pinzamientos ni contornos de la selección
        self._active = False
        self.hot = None
        self.grip_copy = False
        self.clear_temp()
        self._clear_pointer()
        self.overlay.acquired = []
        self.overlay.grips = []
        self.rb_sel.reset(Qgis.GeometryType.Line)
        self.rb_flash.reset(Qgis.GeometryType.Polygon)
        self._flash_timer.stop()
        self.grid.setVisible(False)
        self.overlay.setVisible(False)
        super().deactivate()

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Type.Leave and self._active:
            # Windows también avisa "salida" cuando aparece un globo de ayuda u otra ventana bajo el cursor:
            # solo se borra la mira si el ratón de verdad dejó el mapa
            vp = self.canvas_.viewport()
            if not vp.rect().contains(vp.mapFromGlobal(QCursor.pos())):
                self._clear_pointer()
        elif t == QEvent.Type.Resize:
            # el lienzo cambió de tamaño (paneles, cinta, línea de comandos): el área de dibujo se recalcula
            for it in (self.overlay, self.grid):
                if it is not None:
                    it.sync()
        return False

    def _clear_pointer(self):
        """Quita lo que sigue al cursor: mira, marca de referencia, círculo de alcance, rastreo,
        resaltado bajo el cursor, cotas dinámicas y la etiqueta de entrada dinámica."""
        self._acq_timer.stop()
        self._pending_acq = None
        ov = self.overlay
        ov.cursor = None
        ov.snap = None
        ov.aperture = None
        ov.track = []
        ov.dims = []
        ov.labels = []
        self.last_raw = None
        self.rb_hover.reset(Qgis.GeometryType.Line)
        self._hover_uid = None
        if self.win_first is None:
            self.rb_prev.reset(Qgis.GeometryType.Line)
        self.dyn.hide()
        ov.update()

    def remove_items(self):
        self._active = False
        self._acq_timer.stop()
        self._flash_timer.stop()
        for sig, slot in self._conns:
            try:
                sig.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        self._conns = []
        try:
            self.canvas_.viewport().removeEventFilter(self)
        except RuntimeError:
            pass
        for rb in (self.rb_prev, self.rb_base, self.rb_win, self.rb_sel, self.rb_hover, self.rb_flash):
            rb.reset()
            self.canvas_.scene().removeItem(rb)
        for it in (self.grid, self.overlay):
            self.canvas_.scene().removeItem(it)
        self.dyn.deleteLater()

    def _sync_items(self, *a):
        self.grid.visible_on = bool(self.engine.settings.get('GRIDMODE'))
        self.grid.sync()
        self.overlay.sync()

    def clear_temp(self):
        self.rb_prev.reset(Qgis.GeometryType.Line)
        self.rb_base.reset(Qgis.GeometryType.Line)
        self.rb_win.reset(Qgis.GeometryType.Polygon)
        self.rb_hover.reset(Qgis.GeometryType.Line)
        self._hover_uid = None
        self._reset_window()
        self.overlay.snap = None
        self.overlay.aperture = None
        self.overlay.track = []
        self.overlay.dims = []
        self.overlay.labels = []
        self.overlay.update()

    def _request_changed(self, req):
        self.rb_prev.reset(Qgis.GeometryType.Line)
        self.rb_base.reset(Qgis.GeometryType.Line)
        self.rb_win.reset(Qgis.GeometryType.Polygon)
        # el resaltado bajo el cursor se recalcula: el objeto pudo moverse, borrarse o deshacerse
        self.rb_hover.reset(Qgis.GeometryType.Line)
        self._hover_uid = None
        self._reset_window()
        self.overlay.snap = None
        self.overlay.track = []
        self.overlay.dims = []
        self.overlay.labels = []
        if req is None:
            self.overlay.acquired = []
        self.overlay.pickbox = req is None or req.kind in ('select', 'entity')
        if self.last_raw is not None:
            self._update_motion(self.last_raw)
        self.update_selection()

    # ------------------------------------------------------------ cálculo del punto
    def _tol_px(self, px):
        return px * (self.canvas_.mapUnitsPerPixel() or 1.0)

    def snap_tolerance(self):
        """Tolerancia de la referencia a objetos en unidades del mapa: en píxeles de pantalla
        (APERTURE, como AutoCAD) o como distancia real fija (SNAPTOLDIST)."""
        st = self.engine.settings
        if str(st.get('SNAPTOLMODE') or 'px') == 'dist':
            return max(float(st.get('SNAPTOLDIST') or 0.5), 1e-9)
        return self._tol_px(int(st.get('APERTURE') or 10))

    def sizing_arrows(self):
        """Se está arrastrando el tamaño de las flechas de una cota: cuenta solo la distancia a la punta."""
        return self.hot is not None and self.hot.get('kind') == 'ta' and self.plugin.grip_modes[self.grip_mode] == 'ESTIRAR'

    def _modes(self):
        st = self.engine.settings
        if self.sizing_arrows():
            return set()            # el snap saltaría a la punta o a la línea de cota
        if self.engine.snap_override:
            o = self.engine.snap_override
            return set() if o == 'NON' else {o}
        if not st.get('OSMODE_ON') or (self.hot is None and not getattr(self.engine.req, 'osnap', True)):
            return set()
        m = int(st.get('OSMODE') or 0)
        return {c for c, b, _ in OSNAP_BITS if m & b}

    def _wants_point(self):
        req = self.engine.req
        return self.hot is not None or (req is not None and req.kind in ('point', 'corner', 'dist', 'angle'))

    def _base(self):
        req = self.engine.req
        if self.hot is not None:
            return self.hot['pt']
        if req is None:
            return None
        if req.kind in ('dist', 'angle'):
            return req.base or self.engine._dist_first
        if self.engine._from_state and isinstance(self.engine._from_state, tuple):
            return self.engine._from_state[1]
        return getattr(req, 'base', None)

    def compute(self, raw):
        """Punto final del cursor aplicando referencias, orto, polar y forzcursor."""
        st = self.engine.settings
        self.overlay.track = []
        self.overlay.snap = None
        if not self._wants_point() or self.sizing_arrows():
            return raw, None
        base = self._base()
        tol = self.snap_tolerance()
        modes = self._modes()
        adj = getattr(self.engine.req, 'adjoin', None) if self.hot is None else None
        if modes:
            p, code = self.snapper.snap(raw, tol, modes, base or self.engine.last_point)
            if adj is not None and not self.shift:
                r = adj(raw, p, tol, base)
                if r is not None:      # se adosa al costado de un elemento paralelo (Mayús lo libera)
                    q, track, text = r
                    self.overlay.track = track
                    self._polar_text = text
                    return q, None
            if p is not None:
                self.overlay.snap = (p, code)
                if st.get('OTRACK'):
                    self._schedule_acquire(p)
                return p, code
        p = raw
        ucs = self.engine.ucs
        ortho = bool(st.get('ORTHOMODE')) != self.shift
        odir = getattr(self.engine.req, 'ortho_dir', None) if self.hot is None else None
        if base is not None and odir and not self.shift:
            # ángulos rectos respecto de una dirección dada (p. ej. el tramo anterior de un muro); Mayús lo libera
            u = G.norm(odir)
            n = (-u[1], u[0])
            d = G.sub(raw, base)
            a, b = G.dot(d, u), G.dot(d, n)
            p = G.add(base, G.mul(u, a)) if abs(a) >= abs(b) else G.add(base, G.mul(n, b))
            self.overlay.track = [(base, p)]
        elif base is not None and ortho:
            if st.get('ISODRAFT'):
                plane = int(st.get('ISOPLANE') or 0)
                angs = [[150, 90], [30, 150], [30, 90]][plane]
                cands = []
                for a in angs:
                    for aa in (math.radians(a), math.radians(a) + math.pi):
                        u = (math.cos(aa), math.sin(aa))
                        t = G.dot(G.sub(raw, base), u)
                        if t > 0:
                            cands.append((G.dist(G.add(base, G.mul(u, t)), raw), G.add(base, G.mul(u, t))))
                if cands:
                    p = min(cands)[1]
            else:
                q = ucs.to_ucs(raw)
                b = ucs.to_ucs(base)
                q = (q[0], b[1]) if abs(q[0] - b[0]) >= abs(q[1] - b[1]) else (b[0], q[1])
                p = ucs.to_world(q)
            self.overlay.track = [(base, p)]
        elif base is not None and st.get('POLARMODE'):
            inc = math.radians(float(st.get('POLARANG') or 15.0))
            extra = [math.radians(float(x)) for x in str(st.get('POLARADDANG') or '').replace(';', ',').split(',') if x.strip()]
            a = G.angle_of(base, raw) - ucs.angle
            d = G.dist(base, raw)
            if d > 0:
                cand = [round(a / inc) * inc] + extra
                best = min(cand, key=lambda c: abs(G.norm_ang(a - c + math.pi) - math.pi))
                off = d * math.sin(abs(G.norm_ang(a - best + math.pi) - math.pi))
                if off <= self._tol_px(int(st.get('APERTURE') or 10)):
                    pd = float(st.get('POLARDIST') or 0) if int(st.get('SNAPTYPE') or 0) == 1 else 0
                    dd = d * math.cos(G.norm_ang(a - best + math.pi) - math.pi)
                    if pd > 0:
                        dd = round(dd / pd) * pd
                    p = G.polar(base, best + ucs.angle, dd)
                    self.overlay.track = [(base, p)]
                    self._polar_text = 'Polar: %s < %s°' % (U.fmt_len(dd, self.engine.doc),
                                                            G.fmt(math.degrees(best) % 360, 2))
        if st.get('SNAPMODE') and not self.overlay.track:
            q = ucs.to_ucs(raw)
            sx = float(st.get('SNAPUNIT_X') or 10.0)
            sy = float(st.get('SNAPUNIT_Y') or sx)
            p = ucs.to_world((round(q[0] / sx) * sx, round(q[1] / sy) * sy))
        # rastreo de referencias: alineación con puntos adquiridos
        if st.get('OTRACK') and self.overlay.acquired and not self.overlay.track:
            tolt = self._tol_px(6)
            for a in self.overlay.acquired:
                qa, qp = ucs.to_ucs(a), ucs.to_ucs(p)
                if abs(qp[0] - qa[0]) < tolt:
                    p = ucs.to_world((qa[0], qp[1]))
                    self.overlay.track.append((a, p))
                elif abs(qp[1] - qa[1]) < tolt:
                    p = ucs.to_world((qp[0], qa[1]))
                    self.overlay.track.append((a, p))
        return p, None

    def _schedule_acquire(self, p):
        if self._pending_acq is None or not G.same(self._pending_acq, p):
            self._pending_acq = p
            self._acq_timer.start(450)

    def _acquire(self):
        p = self._pending_acq
        if p is None or self.overlay.snap is None or not G.same(self.overlay.snap[0], p):
            return
        acq = self.overlay.acquired
        for i, a in enumerate(acq):
            if G.same(a, p):
                acq.pop(i)
                self.overlay.update()
                return
        acq.append(p)
        del acq[:-7]
        self.overlay.update()

    # ------------------------------------------------------------ ratón
    def _map(self, e):
        pos = event_pos(e)
        q = self.toMapCoordinates(QPoint(int(pos.x()), int(pos.y())))
        return (q.x(), q.y()), pos

    def canvasMoveEvent(self, e):
        raw, pos = self._map(e)
        self.shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        self.last_raw = raw
        self._last_pos = pos
        self._update_motion(raw)

    def _update_motion(self, raw):
        self._polar_text = None
        p, code = self.compute(raw)
        self.last_pt = p
        self.engine.cursor = p
        self.overlay.cursor = p if code is None else raw
        st = self.engine.settings
        self.overlay.aperture = (raw, self.snap_tolerance()) if (
            st.get('APBOX') and self._modes() and self._wants_point()) else None
        self.plugin.show_coords(p)
        req = self.engine.req
        # vista previa
        lines = []
        base = self._base()
        if self.hot is not None:
            lines = self._grip_preview(p)
        elif req is not None:
            prev = getattr(req, 'preview', None)
            if prev:
                try:
                    lines = prev(p) or []
                except Exception:
                    lines = []
            if req.kind == 'corner' and base is not None:
                lines = lines + [[base, (p[0], base[1]), p, (base[0], p[1]), base]]
            elif base is not None and getattr(req, 'rubber', True) and not lines:
                lines = [[base, p]]
        self._set_lines(self.rb_prev, lines)
        self._set_dims(lines, base, p, req)
        # ventana de selección
        if self.win_first is not None:
            pts = self._window_points(raw)
            crossing = self._window_crossing(raw)
            col = QColor(60, 190, 90) if crossing else QColor(60, 120, 220)
            self.rb_win.setColor(col)
            fill = QColor(col)
            fill.setAlpha(45)
            self.rb_win.setFillColor(fill)
            self.rb_win.setLineStyle(Qt.PenStyle.DashLine if crossing else Qt.PenStyle.SolidLine)
            g = QgsGeometry.fromPolygonXY([[QgsPointXY(*x) for x in pts + [pts[0]]]])
            self.rb_win.setToGeometry(g, None)
        else:
            self._hover(raw)
        # entrada dinámica
        if self.engine.settings.get('DYNMODE') and hasattr(self, '_last_pos'):
            self.dyn.show_at(self._last_pos, self._dyn_text(p, base, code))
        else:
            self.dyn.hide()
        self.overlay.update()

    def _units(self):
        """Abreviatura de la unidad de longitud activa (m, km, cm...)."""
        return U.abbr(self.engine.doc)

    def _set_dims(self, lines, base, p, req):
        """Cotas dinámicas (largo de cada tramo y área de lo cerrado) sobre la vista previa."""
        ov = self.overlay
        ov.dims, ov.labels = [], []
        if not self.engine.settings.get('DYNMODE') or self.engine.doc is None or not lines:
            return
        if self.hot is None and (req is None or req.kind in ('select', 'entity')):
            return
        doc = self.engine.doc
        f = lambda v: U.fmt_len(v, doc)
        mupp = self.canvas_.mapUnitsPerPixel() or 1.0
        segs, closed_poly = [], False
        for l in lines[:50]:
            if len(l) < 2:
                continue
            closed = len(l) >= 4 and G.same(l[0], l[-1])
            if closed:
                a = abs(G.polygon_area([(q[0], q[1]) for q in l[:-1]]))
                if base is not None and len(l) > 13:
                    r = G.dist(base, l[0])
                    if r > 0 and all(abs(G.dist(base, q) - r) <= r * 1e-6 for q in l):
                        a = math.pi * r * r          # círculo: área exacta, no la del polígono densificado
                if a > 0:
                    n = len(l) - 1
                    c = (sum(q[0] for q in l[:-1]) / n, sum(q[1] for q in l[:-1]) / n)
                    if not any(G.same(c, q, mupp) for q, _t in ov.labels):
                        ov.labels.append((c, 'A = %s' % U.fmt_area(a, doc)))
                closed_poly = closed_poly or len(l) <= 13
            for i in range(len(l) - 1):
                a, b = l[i], l[i + 1]
                if G.dist(a, b) / mupp < 30 or self._is_chord(l, i, closed):
                    continue
                if any((G.same(a, x, mupp) and G.same(b, y, mupp)) or (G.same(a, y, mupp) and G.same(b, x, mupp))
                       for x, y in segs):
                    continue
                segs.append((a, b))
        # el tramo base-cursor (radio, distancia) cuando la vista previa es una curva
        if base is not None and not closed_poly and not G.same(base, p):
            if not any((G.same(a, base) and G.same(b, p)) or (G.same(a, p) and G.same(b, base)) for a, b in segs):
                segs.append((base, p))
        # primero los tramos que tocan el cursor
        segs.sort(key=lambda s: 0 if (G.same(s[0], p) or G.same(s[1], p)) else 1)
        # de dos lados opuestos iguales (rectángulo, polígono regular) basta con cotar uno
        keep = []
        for a, b in segs:
            L, ang = G.dist(a, b), G.angle_of(a, b) % math.pi
            if any(abs(L - L2) <= mupp and min(abs(ang - g2), math.pi - abs(ang - g2)) < 1e-6 for L2, g2, _a, _b in keep):
                continue
            keep.append((L, ang, a, b))
        ov.dims = [(a, b, f(L)) for L, _g, a, b in keep[:30]]

    @staticmethod
    def _is_chord(l, i, closed):
        """True si el tramo i es una cuerda de un arco densificado (giro muy pequeño con un vecino)."""
        pts = l[:-1] if closed else l
        n = len(pts)

        def turn(j):
            if closed:
                j %= n
            elif j < 1 or j >= n - 1:
                return None
            a, b, c = pts[j - 1], pts[j], pts[(j + 1) % n]
            if G.same(a, b) or G.same(b, c):
                return None
            return abs((G.angle_of(b, c) - G.angle_of(a, b) + math.pi) % (2 * math.pi) - math.pi)
        for t in (turn(i), turn(i + 1)):
            if t is not None and 1e-4 < t < math.radians(4.5):
                return True
        return False

    def _dyn_text(self, p, base, code):
        req = self.engine.req
        f = lambda v: G.fmt(v, int(self.engine.doc.var('LUPREC', 4)) if self.engine.doc else 4)
        parts = []
        if self.hot is not None:
            parts.append('** %s **%s' % (self.plugin.grip_modes[self.grip_mode], ' (Varias copias)' if self.grip_copy else ''))
        elif req is not None:
            parts.append(req.prompt_text())
        if code:
            parts.append(SNAP_NAMES.get(code, code))
        if getattr(self, '_polar_text', None):
            parts.append(self._polar_text)
        elif base is not None and (req is None or req.kind != 'select'):
            ang = math.degrees(G.angle_of(base, p) - self.engine.ucs.angle) % 360
            parts.append('%s < %s°' % (U.fmt_len(G.dist(base, p), self.engine.doc), G.fmt(ang, 2)))
        elif req is not None and req.kind in ('point', 'corner'):
            q = self.engine.ucs.to_ucs(p)
            parts.append('%s, %s' % (f(q[0]), f(q[1])))
        return '\n'.join(parts) if req is not None or self.hot is not None else ''

    def _hover(self, raw):
        doc = self.engine.doc
        req = self.engine.req
        if doc is None or (req is not None and req.kind not in ('select', 'entity')) or self.hot is not None:
            self.rb_hover.reset(Qgis.GeometryType.Line)
            self._hover_uid = None
            return
        if int(self.engine.settings.get('SELECTIONPREVIEW') or 0) == 0:
            return
        filt = getattr(req, 'filt', None) if req is not None else None
        ent = SEL.pick_at(doc, raw, self.engine.pick_tolerance(), filt=filt, keys=getattr(req, 'keys', None) or E.LAYER_KEYS)
        uid = ent.uid if ent else None
        if uid == self._hover_uid:
            return
        self._hover_uid = uid
        if ent is None:
            self.rb_hover.reset(Qgis.GeometryType.Line)
            return
        group = SEL.pick_group(doc, ent) if req is None else SEL.expand(doc, [ent]) if req.kind == 'select' else [ent]
        self._set_lines(self.rb_hover, [l for g in group for l in E.geom_lines(E.outline_geom(g))])

    @staticmethod
    def _set_lines(rb, lines):
        rb.reset(Qgis.GeometryType.Line)
        parts = [[QgsPointXY(*p) for p in l] for l in lines if len(l) >= 2]
        if parts:
            rb.setToGeometry(QgsGeometry.fromMultiPolylineXY(parts[:3000]), None)

    def canvasPressEvent(self, e):
        raw, pos = self._map(e)
        self.press_px = pos
        btn = e.button()
        shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if btn == Qt.MouseButton.RightButton:
            if self.polygon_open():
                self.close_polygon(shift)
            elif self.engine.req is not None and self.engine.req.kind == 'select' and shift:
                self._shape_menu(e)
            elif shift or (e.modifiers() & Qt.KeyboardModifier.ControlModifier):
                self._osnap_menu(e)
            elif self.hot is not None:
                self._grip_menu(e)
            elif self.engine.gen is not None:
                self.engine.enter()
            else:
                self._context_menu(e)
            return
        if btn != Qt.MouseButton.LeftButton:
            return
        eng = self.engine
        if eng.req is not None and getattr(eng.req, 'click_ends', False):
            # escribiendo un TEXTO: el clic guarda lo escrito y termina, así se puede tomar cualquier objeto
            self.plugin.finish_typing()
        p, _ = self.compute(raw)
        # segundo clic de la ventana
        if self.win_first is not None:
            if self.polygon_open():
                self._polygon_click(raw, pos, shift)
            else:
                self._finish_window(raw, shift)
            return
        if self.hot is not None:
            self._apply_grip(p)
            return
        if eng.gen is not None and eng.req is not None:
            k = eng.req.kind
            if k in ('point', 'corner', 'dist', 'angle'):
                eng.input_point(p)
                return
            if k == 'entity':
                eng.input_entity_at(raw)
                return
            if k == 'select':
                ent = SEL.pick_at(eng.doc, raw, eng.pick_tolerance())
                if ent is not None:
                    eng.input_selection([ent], 'pick', shift)
                else:
                    self._start_window(raw)
                return
            return
        if eng.doc is None:
            return
        # sin comando: pinzamientos, designación previa o ventana
        g = self._grip_at(pos)
        if g is not None:
            self.hot = g
            self.grip_mode = 0
            self.grip_copy = False
            if g['kind'] == 'ta':
                self.plugin.message('Tamaño de las flechas: aleje o acerque el cursor a la punta y haga clic, o escriba '
                                    'el tamaño y pulse Intro.')
                self.update_selection()
                return
            self.plugin.message('** ESTIRAR **  Precise punto de estiramiento o [Punto base/Copiar/Deshacer/eXit] '
                                '(Intro o Espacio = siguiente modo)')
            self.update_selection()
            return
        ent = SEL.pick_at(eng.doc, raw, eng.pick_tolerance())
        if ent is not None:
            if eng.doc.locked_layers() and ent.a['capa'] in eng.doc.locked_layers():
                self.plugin.message('El objeto está en una capa bloqueada.')
                return
            eng.input_selection([ent], 'pick', shift)
            if not shift and SEL.is_dim_number(eng.doc, ent):
                self.plugin.message('Número de la cota: el cuadrito de la esquina cambia su tamaño, el del comienzo lo '
                                    'mueve y el del final lo gira. Clic en la línea = cota completa.')
        else:
            self._start_window(raw)

    def canvasReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or self.win_first is None or self.press_px is None:
            return
        if self.polygon_open():
            return
        raw, pos = self._map(e)
        moved = abs(pos.x() - self.press_px.x()) + abs(pos.y() - self.press_px.y()) > 8
        if moved or (self.win_shape == 'LAZO' and len(self.win_pts) > 3):
            # arrastre: ventana con un solo gesto (un lazo suele terminar justo donde empezó)
            self._finish_window(raw, bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier))

    # ---- área de selección: rectángulo, lazo, polígono o círculo
    def _start_window(self, raw):
        shape = self.engine.settings.get('SELSHAPE')
        self.win_shape = shape if shape in SEL.SHAPE_NAMES else 'RECT'
        self.win_first = raw
        self.win_pts = [raw]
        self.win_cross = None

    def _reset_window(self):
        self.win_first = None
        self.win_pts = []
        self.win_cross = None
        self.rb_win.reset(Qgis.GeometryType.Polygon)

    def _window_points(self, raw):
        """Contorno del área con el cursor en raw."""
        a = self.win_first
        if self.win_shape == 'CIRCULO':
            return SEL.circle_points(a, G.dist(a, raw))
        if self.win_shape == 'RECT':
            return [a, (raw[0], a[1]), raw, (a[0], raw[1])]
        if self.win_shape == 'LAZO' and G.dist(self.win_pts[-1], raw) > self._tol_px(3):
            self.win_pts.append(raw)
        return self.win_pts + [raw]

    def _window_crossing(self, raw):
        """El sentido del trazo decide: hacia la derecha solo lo de dentro, hacia la izquierda todo lo que toca.
        El lazo y el polígono vuelven a su origen, así que en ellos manda el comienzo del trazo."""
        dx = raw[0] - self.win_first[0]
        if self.win_shape in ('RECT', 'CIRCULO'):
            return dx < 0
        if self.win_cross is None:
            if self.win_shape == 'LAZO' and abs(dx) > self._tol_px(10):
                self.win_cross = dx < 0
            return dx < 0
        return self.win_cross

    def polygon_open(self):
        return self.win_first is not None and self.win_shape == 'POLIGONO'

    def _polygon_click(self, raw, pos, shift):
        q = self.toCanvasCoordinates(QgsPointXY(*self.win_first))
        if len(self.win_pts) >= 3 and abs(q.x() - pos.x()) <= 8 and abs(q.y() - pos.y()) <= 8:
            self.close_polygon(shift)
            return
        if G.dist(self.win_pts[-1], raw) <= self._tol_px(1):
            return
        if len(self.win_pts) == 1:
            self.win_cross = raw[0] < self.win_first[0]
        self.win_pts.append(raw)
        self._update_motion(raw)

    def close_polygon(self, shift=False):
        """Cierra el polígono de selección (Intro, clic derecho, doble clic o clic en el primer punto)."""
        pts, crossing = self.win_pts, bool(self.win_cross)
        self._reset_window()
        if len(pts) < 3:
            self.plugin.message('El polígono de selección necesita al menos tres puntos.')
            return
        self._select_area(SEL.polygon_select(self.engine.doc, pts, crossing), crossing, shift)

    def _finish_window(self, raw, shift):
        a, shape = self.win_first, self.win_shape
        pts, crossing = self._window_points(raw), self._window_crossing(raw)
        self._reset_window()
        if shape != 'LAZO' and G.same(a, raw, 1e-12):
            return
        if shape == 'RECT':
            ents = SEL.window_select(self.engine.doc, a, raw, crossing)
        else:
            ents = SEL.polygon_select(self.engine.doc, pts, crossing)
        self._select_area(ents, crossing, shift)

    def _select_area(self, ents, crossing, shift):
        locked = self.engine.doc.locked_layers()
        ents = [x for x in ents if x.a['capa'] not in locked]
        self.engine.input_selection(ents, 'crossing' if crossing else 'window', shift)

    def canvasDoubleClickEvent(self, e):
        raw, pos = self._map(e)
        if e.button() == Qt.MouseButton.MiddleButton:
            self.plugin.zoom_extents()
            return
        if e.button() == Qt.MouseButton.LeftButton and self.polygon_open():
            self.close_polygon(bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            return
        if e.button() != Qt.MouseButton.LeftButton or self.engine.gen is not None or self.engine.doc is None:
            return
        if not self.engine.settings.get('DBLCLKEDIT'):
            return
        ent = SEL.pick_at(self.engine.doc, raw, self.engine.pick_tolerance())
        if ent is None:
            return
        self.hot = None
        self.engine.set_selection(SEL.expand(self.engine.doc, [ent]))
        k = ent.kind
        from ..commands import urban, profile
        # celda de una tabla; un TEXTO dentro de una matriz también tiene "inst", pero se edita como texto
        table = k == 'TABLE' or (k == 'TEXT' and any(x.kind == 'TABLE' for x in self.engine.selection))
        if urban.record_of(self.engine.doc, ent)[1]:
            self.engine.run_command('URBEDIT')
            return
        if k in ('TEXT', 'MTEXT', 'ATTDEF', 'FIELD', 'DIMTEXT') and not table and not (ent.a.get('bloque') and k != 'DIMTEXT'):
            self.engine.set_selection([ent])
            self.engine.run_command('TEXTEDIT')
        elif k != 'ATTRIB' and profile.profile_inst(self.engine.doc, ent):
            self.engine.run_command('OBJPROFILE')     # poste o árbol: su perfil
        elif k == 'ATTRIB' or (ent.a.get('bloque') and k != 'DIMTEXT'):
            self.engine.run_command('EATTEDIT')
        elif k in ('HATCH', 'GRADIENT'):
            self.engine.run_command('HATCHEDIT')
        elif k == 'PLINE':
            self.engine.run_command('PEDIT')
        elif table:
            self.engine.run_command('TABLEDIT')
        else:
            self.plugin.show_properties()

    # ------------------------------------------------------------ pinzamientos
    def update_selection(self):
        if not self._active:
            return
        doc = self.engine.doc
        sel = self.engine.selection if self.engine.gen is None else []
        hl = list(self.engine.highlight) + (list(self.engine.selection) if self.engine.gen is not None else [])
        lines = []
        for e in (sel + hl)[:3000]:
            try:
                lines.extend(E.geom_lines(E.outline_geom(e)))
            except Exception:
                ignorado('engine.maptool.update_selection')
        self._set_lines(self.rb_sel, lines)
        self.grips = []
        if doc is not None and sel and int(self.engine.settings.get('GRIPS') or 1) and len(sel) <= 300:
            from ..commands.grips import grips_for
            seen = set()
            whole = {e.a.get('inst') for e in sel if e.kind == 'DIM'}
            for ent in sel:
                for pt, kind, idx in grips_for(doc, ent):
                    if kind in ('tr', 'th') and ent.kind == 'DIMTEXT' and ent.a.get('inst') in whole:
                        continue        # cota entera: giro y tamaño del número solo al designarlo aparte
                    key = (round(pt[0], 9), round(pt[1], 9), ent.a.get('inst') or ent.uid)
                    if key in seen:
                        continue
                    seen.add(key)
                    self.grips.append({'pt': pt, 'ent': ent, 'kind': kind, 'idx': idx})
        self.overlay.grips = [(g['pt'], self.hot is not None and G.same(g['pt'], self.hot['pt'])) for g in self.grips]
        if not sel:
            self.hot = None
        self.overlay.update()

    def _grip_at(self, pos):
        gs = int(self.engine.settings.get('GRIPSIZE') or 5) + 2
        for g in self.grips:
            q = self.toCanvasCoordinates(QgsPointXY(*g['pt']))
            if abs(q.x() - pos.x()) <= gs and abs(q.y() - pos.y()) <= gs:
                return g
        return None

    def _grip_preview(self, p):
        from ..commands._util import transformed_outline
        base = self.hot['pt']
        mode = self.plugin.grip_modes[self.grip_mode]
        sel = self.engine.selection
        if mode == 'ESTIRAR':
            kind = self.hot.get('kind')
            if kind in ('tr', 'th'):
                from ..commands.grips import text_grip_preview
                try:
                    return text_grip_preview(self.hot['ent'], kind, p, base)
                except Exception:
                    return [[base, p]]
            if kind == 'ta':
                from ..commands.dims import arrow_preview, arrow_size_at
                d = self.hot['ent'].d
                return arrow_preview(d, arrow_size_at(d, self.hot['idx'], p))
            if kind == 'dp':
                from ..commands.grips import dim_grip_preview
                try:
                    return dim_grip_preview(self.engine.doc, self.hot['ent'], self.hot['idx'], p) or [[base, p]]
                except Exception:
                    return [[base, p]]
            if kind == 'sr':
                from ..commands.smooth import grip_preview
                try:
                    return grip_preview(self.hot['ent'], self.hot['idx'], p) or [[base, p]]
                except Exception:
                    return [[base, p]]
            if kind in ('u', 'us'):
                from ..commands import urban
                try:
                    if kind == 'u':
                        return urban.grip_preview(self.engine.doc, self.hot['ent'], self.hot['idx'], p, base)
                    ins = (self.engine.doc.meta.get('inserciones') or {}).get(self.hot['ent'].a.get('inst'))
                    return urban.symbol_preview(self.engine.doc, ins, p) if ins else [[base, p]]
                except Exception:
                    return [[base, p]]
            return [[base, p]]
        if mode == 'DESPLAZAR':
            M = G.Affine.translate(p[0] - base[0], p[1] - base[1])
        elif mode == 'GIRAR':
            M = G.Affine.rotate(G.angle_of(base, p), base)
        elif mode == 'ESCALA':
            M = G.Affine.scale_about(max(G.dist(base, p), 1e-9), base)
        else:
            M = G.Affine.mirror(base, p)
        return transformed_outline(sel, M) + [[base, p]]

    def cycle_grip_mode(self):
        self.grip_mode = (self.grip_mode + 1) % len(self.plugin.grip_modes)
        self.plugin.message('** %s **' % self.plugin.grip_modes[self.grip_mode])
        if self.last_raw is not None:
            self._update_motion(self.last_raw)

    def _apply_grip(self, p):
        g = self.hot
        self.engine.grip_request = {'ents': list(self.engine.selection), 'grip': g, 'mode': self.plugin.grip_modes[self.grip_mode],
                                    'p': p, 'copy': self.grip_copy}
        self.engine.run_command('GRIPEDIT')
        if not self.grip_copy:
            self.hot = None
            # se recargan las entidades editadas para que los pinzamientos sigan a la geometría
            doc = self.engine.doc
            sel = [doc.get(e.key, e.uid) for e in self.engine.selection]
            sel = [e for e in sel if e]
            rebuilt = getattr(self.engine, 'last_rebuilt', None) or []
            if g.get('kind') in ('u', 'us') and rebuilt:
                # el elemento se regeneró: se mantiene designado para seguir editándolo
                uids = {e.uid for e in sel}
                sel += [e for e in rebuilt if e.uid not in uids]
            self.engine.last_rebuilt = None
            self.engine.set_selection(sel)
        self.rb_prev.reset(Qgis.GeometryType.Line)

    def _grip_menu(self, e):
        m = QMenu(self.canvas_)
        for i, name in enumerate(self.plugin.grip_modes):
            a = m.addAction(name.title())
            a.triggered.connect(lambda _=False, i=i: self._set_grip_mode(i))
        m.addSeparator()
        a = m.addAction('Copiar (varias)')
        a.setCheckable(True)
        a.setChecked(self.grip_copy)
        a.triggered.connect(lambda v: setattr(self, 'grip_copy', bool(v)))
        m.addAction('Salir').triggered.connect(self.cancel_grip)
        m.exec(event_pos_global(e))
        m.deleteLater()        # cada clic derecho creaba un menú que nunca se liberaba

    def _set_grip_mode(self, i):
        self.grip_mode = i
        self.plugin.message('** %s **' % self.plugin.grip_modes[i])

    def cancel_grip(self):
        self.hot = None
        self.grip_copy = False
        self.rb_prev.reset(Qgis.GeometryType.Line)
        self.update_selection()

    # ------------------------------------------------------------ menús contextuales
    def _osnap_menu(self, e):
        m = QMenu(self.canvas_)
        m.addAction('Rastreo temporal').triggered.connect(lambda: self.engine.input_text('TT'))
        m.addAction('Desde').triggered.connect(lambda: self.engine.input_text('DESDE'))
        m.addAction('Punto medio entre 2 puntos').triggered.connect(lambda: self.engine.input_text('M2P'))
        m.addSeparator()
        for code, bit, name in OSNAP_BITS:
            m.addAction(name).triggered.connect(lambda _=False, c=code: self._one_shot(c))
        m.addAction('Ninguno').triggered.connect(lambda: self._one_shot('NON'))
        m.addSeparator()
        m.addAction('Parámetros de referencia a objetos...').triggered.connect(lambda: self.engine.run_command('DSETTINGS'))
        m.exec(event_pos_global(e))
        m.deleteLater()        # cada clic derecho creaba un menú que nunca se liberaba

    def _shape_menu(self, e):
        """Mayús + clic derecho en «Designe objetos»: forma del área de selección."""
        m = QMenu(self.canvas_)
        self.plugin.fill_shape_menu(m)
        m.exec(event_pos_global(e))
        m.deleteLater()

    def _one_shot(self, code):
        self.engine.snap_override = code
        self.plugin.message('Referencia de una sola vez: %s' % SNAP_NAMES.get(code, 'Ninguna'))

    def _context_menu(self, e):
        eng = self.engine
        m = QMenu(self.canvas_)
        if eng.last_cmd:
            m.addAction('Repetir %s' % eng.last_cmd).triggered.connect(lambda: eng.run_command(eng.last_cmd))
        self.plugin.fill_shape_menu(m.addMenu('Forma de selección'))
        if eng.selection:
            m.addSeparator()
            from ..commands.annotate import TEXT_EDITABLE
            if len(eng.selection) == 1 and eng.selection[0].kind in TEXT_EDITABLE:
                m.addAction('Editar texto...').triggered.connect(lambda: eng.run_command('TEXTEDIT'))
            for label, cmd in (('Borrar', 'ERASE'), ('Desplazar', 'MOVE'), ('Desplazar a objeto', 'MOVETOOBJECT'),
                               ('Copiar selección', 'COPY'), ('Escala', 'SCALE'),
                               ('Girar', 'ROTATE'), ('Simetría', 'MIRROR'), ('Igualar propiedades', 'MATCHPROP')):
                m.addAction(label).triggered.connect(lambda _=False, c=cmd: eng.run_command(c))
            m.addSeparator()
            m.addAction('Copiar al portapapeles (Ctrl+C)').triggered.connect(lambda: eng.run_command('COPYCLIP'))
            m.addAction('Cortar (Ctrl+X)').triggered.connect(lambda: eng.run_command('CUTCLIP'))
            m.addAction('Seleccionar similares').triggered.connect(lambda: eng.run_command('SELECTSIMILAR'))
            m.addAction('Aislar objetos').triggered.connect(lambda: eng.run_command('ISOLATEOBJECTS'))
            m.addAction('Deseleccionar todo').triggered.connect(lambda: eng.set_selection([]))
            m.addSeparator()
            m.addAction('Propiedades (Ctrl+1)').triggered.connect(self.plugin.show_properties)
        else:
            m.addSeparator()
            m.addAction('Pegar (Ctrl+V)').triggered.connect(lambda: eng.run_command('PASTECLIP'))
            m.addAction('Deshacer (Ctrl+Z)').triggered.connect(lambda: eng.run_command('UNDO'))
            m.addAction('Rehacer (Ctrl+Y)').triggered.connect(lambda: eng.run_command('REDO'))
            m.addAction('Zoom extensión').triggered.connect(self.plugin.zoom_extents)
            m.addAction('Selección rápida...').triggered.connect(lambda: eng.run_command('QSELECT'))
            m.addAction('Calculadora rápida').triggered.connect(lambda: eng.run_command('QUICKCALC'))
            m.addAction('Opciones...').triggered.connect(lambda: eng.run_command('OPTIONS'))
        m.exec(event_pos_global(e))
        m.deleteLater()        # cada clic derecho creaba un menú que nunca se liberaba

    # ------------------------------------------------------------ teclado
    def keyPressEvent(self, e):
        if self.plugin.handle_canvas_key(e):
            e.accept()
            return
        e.ignore()

    def flash(self, geom):
        self.rb_flash.setToGeometry(geom, None)
        self._flash_timer.start(2500)       # un solo temporizador: un destello nuevo no lo corta otro viejo


def event_pos_global(e):
    try:
        return e.globalPosition().toPoint()
    except AttributeError:
        return e.globalPos()
