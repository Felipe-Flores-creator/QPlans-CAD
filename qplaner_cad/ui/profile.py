"""Paleta Perfil del objeto: el poste, semáforo o árbol visto de lado.

Arriba el perfil a escala (se ajusta al tamaño de la paleta), con regla de alturas y la cota de la altura
total. Al pasar el ratón se resalta la sección y con un clic se designa: abajo aparecen sus medidas, el
estado o la poda, y una nota. Las podas anotadas se ven en rojo discontinuo hasta que se aplican.
Cada cambio es una operación del dibujo: se deshace con H / Ctrl+Z.
"""
import copy
import math

from qgis.PyQt.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from qgis.PyQt.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from qgis.PyQt.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                                 QPushButton, QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

from ..core import profiles as PR
from .docks import _Dock

LEVEL_COLORS = ['#d3d8de', '#ffd84a', '#ffae42', '#ff5c5c']
SEL = '#4aa3ff'


def _fill_for(sid, kind):
    if sid == 'copa':
        return QColor(95, 211, 141, 70) if kind != 'PALM' else QColor(95, 211, 141, 0)
    if sid in ('tronco', 'raiz') or sid.startswith('rama'):
        return QColor(150, 105, 70, 150)
    if sid in ('luminaria', 'cabezal'):
        return QColor(255, 216, 74, 90)
    if sid in ('fundacion', 'radier', 'tapa'):
        return QColor(125, 133, 144, 120)
    return QColor(154, 167, 184, 110)


class ProfileView(QWidget):
    """Dibujo del perfil. Emite sectionClicked(id) al designar una sección."""
    sectionClicked = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(160, 200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.rec = None
        self.pieces = []
        self.marks = []
        self.names = {}
        self.selected = None
        self.hover = None
        self._xf = None

    def set_record(self, rec, selected=None):
        self.rec = rec
        self.selected = selected
        if rec is None:
            self.pieces, self.marks, self.names = [], [], {}
        else:
            self.pieces = PR.build(rec)
            self.marks = PR.marks(rec)
            self.names = {k: v[0] for k, v in PR.sections(rec['kind'], rec['P']).items()}
        self.update()

    # -- transformación perfil (m) <-> pantalla
    def _transform(self):
        x0, y0, x1, y1 = PR.extent(self.pieces)
        y0 = min(y0, -0.3)
        w, h = self.width(), self.height()
        left, right, top, bottom = 44, 56, 14, 14
        dx, dy = max(x1 - x0, 0.5), max(y1 - y0, 0.5)
        k = min((w - left - right) / dx, (h - top - bottom) / dy)
        k = max(k, 1e-3)
        ox = left + ((w - left - right) - dx * k) / 2 - x0 * k
        oy = top + ((h - top - bottom) - dy * k) / 2 + y1 * k
        return k, ox, oy

    def _to_px(self, p):
        k, ox, oy = self._xf
        return QPointF(ox + p[0] * k, oy - p[1] * k)

    def _to_m(self, pos):
        k, ox, oy = self._xf
        return ((pos.x() - ox) / k, (oy - pos.y()) / k)

    def _hit(self, pos):
        if not self.pieces or self._xf is None:
            return None
        return PR.hit(self.pieces, self._to_m(pos), tol=6.0 / self._xf[0])

    # -- eventos
    def mouseMoveEvent(self, e):
        sid = self._hit(e.pos())
        if sid != self.hover:
            self.hover = sid
            self.setCursor(Qt.CursorShape.PointingHandCursor if sid else Qt.CursorShape.ArrowCursor)
            self.setToolTip(self.names.get(sid, '') if sid else '')
            self.update()

    def leaveEvent(self, e):
        if self.hover:
            self.hover = None
            self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            sid = self._hit(e.pos())
            if sid:
                self.sectionClicked.emit(sid)

    # -- dibujo
    def _poly(self, pts):
        return QPolygonF([self._to_px(p) for p in pts])

    def paintEvent(self, e):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.fillRect(self.rect(), QColor('#1e2329'))
        if not self.pieces:
            qp.setPen(QColor('#9aa7b8'))
            qp.drawText(self.rect().adjusted(12, 0, -12, 0), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                        'Designe un poste, semáforo, árbol, palmera o arbusto (botón Designar, o doble clic sobre '
                        'el objeto en el dibujo).')
            qp.end()
            return
        self._xf = self._transform()
        k, ox, oy = self._xf
        x0, y0, x1, y1 = PR.extent(self.pieces)
        # terreno
        g = oy
        qp.fillRect(QRectF(0, g, self.width(), self.height() - g), QColor(110, 80, 55, 55))
        qp.setPen(QPen(QColor('#a1887f'), 1.4))
        qp.drawLine(QPointF(0, g), QPointF(self.width(), g))
        kind = self.rec['kind']
        for pc in self.pieces:
            sid = pc['sec']
            lvl = PR.level(self.rec, sid)
            col = QColor(LEVEL_COLORS[lvl])
            width = 1.3
            if sid == self.selected:
                col, width = QColor(SEL), 2.6
            elif sid == self.hover:
                col, width = QColor('#9fd0ff'), 2.0
            poly = self._poly(pc['poly'])
            if pc['fill']:
                fill = _fill_for(sid, kind)
                if sid == self.selected:
                    fill = QColor(74, 163, 255, 80)
                qp.setBrush(QBrush(fill))
                qp.setPen(QPen(col, width))
                qp.drawPolygon(poly)
            elif sid in (self.selected, self.hover) or lvl:
                qp.setBrush(Qt.BrushStyle.NoBrush)
                qp.setPen(QPen(col, 1.0, Qt.PenStyle.DotLine))
                qp.drawPolygon(poly)
            qp.setBrush(Qt.BrushStyle.NoBrush)
            qp.setPen(QPen(col if (pc['fill'] or sid in (self.selected, self.hover) or lvl) else QColor('#d3d8de'),
                           1.1 if pc['fill'] else max(width - 0.3, 1.1)))
            for l in pc['lines']:
                qp.drawPolyline(self._poly(l))
            if pc.get('aux'):
                qp.setPen(QPen(QColor(255, 216, 74, 90), 1.0, Qt.PenStyle.DotLine))
                for l in pc['aux']:
                    qp.drawPolyline(self._poly(l))
        # podas y cortes pendientes
        qp.setPen(QPen(QColor('#ff5252'), 2.0, Qt.PenStyle.DashLine))
        for _sid, l in self.marks:
            qp.drawPolyline(self._poly(l))
        self._ruler(qp, y0, y1)
        self._height_dim(qp, x1)
        qp.end()

    def _ruler(self, qp, y0, y1):
        """Regla de alturas a la izquierda (metros)."""
        k, ox, oy = self._xf
        span = max(y1 - min(y0, 0), 0.5)
        step = next(s for s in (0.25, 0.5, 1, 2, 5, 10, 20) if span / s <= 12)
        qp.setPen(QPen(QColor('#6b7682'), 1))
        qp.drawLine(QPointF(30, oy - y1 * k), QPointF(30, oy - min(y0, 0) * k))
        f = QFont(qp.font())
        f.setPointSizeF(7.5)
        qp.setFont(f)
        n = int(math.floor(min(y0, 0) / step))
        while n * step <= y1 + 1e-9:
            y = oy - n * step * k
            qp.setPen(QPen(QColor('#6b7682'), 1))
            qp.drawLine(QPointF(26, y), QPointF(34, y))
            qp.setPen(QColor('#9aa7b8'))
            txt = ('%g' % (n * step))
            qp.drawText(QRectF(0, y - 7, 24, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, txt)
            n += 1

    def _height_dim(self, qp, x1):
        """Cota de la altura total, a la derecha."""
        k, ox, oy = self._xf
        h = self.rec['P']['altura']
        x = min(ox + x1 * k + 14, self.width() - 40)
        sign = -1 if self.rec['kind'] in PR.UNDERGROUND else 1
        a, b = QPointF(x, oy), QPointF(x, oy - sign * h * k)
        if sign < 0:
            a, b = b, a
        qp.setPen(QPen(QColor('#ffd84a'), 1))
        qp.drawLine(a, b)
        for p, d in ((a, -1), (b, 1)):
            path = QPainterPath(p)
            path.lineTo(p.x() - 3, p.y() + 7 * d)
            path.lineTo(p.x() + 3, p.y() + 7 * d)
            path.closeSubpath()
            qp.fillPath(path, QColor('#ffd84a'))
        qp.save()
        qp.translate(x + 4, (a.y() + b.y()) / 2)
        qp.rotate(-90)
        qp.setPen(QColor('#ffd84a'))
        qp.drawText(QRectF(-40, 0, 80, 14), Qt.AlignmentFlag.AlignCenter, '%.2f m' % h)
        qp.restore()


class ProfilePanel(_Dock):
    """Paleta acoplable Perfil del objeto."""

    def __init__(self, plugin, parent=None):
        super().__init__('Perfil del objeto', 'QPlanerCADProfile', plugin, parent)
        self.setMinimumWidth(240)
        self.inst = None
        self.doc = None
        self.sid = None
        self.rec = None
        self._form_key = None
        self._filling = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.refresh)
        top = QHBoxLayout()
        self.title = QLabel('Sin objeto')
        self.title.setStyleSheet('font-weight:bold;')
        self.title.setWordWrap(True)
        top.addWidget(self.title, 1)
        b = QPushButton('Designar')
        b.setToolTip('Designar otro poste, semáforo o árbol en el dibujo (PERFILOBJETO)')
        b.clicked.connect(self._pick)
        top.addWidget(b)
        self.lay.addLayout(top)
        self.view = ProfileView()
        self.view.sectionClicked.connect(self.select_section)
        self.lay.addWidget(self.view, 3)
        hint = QLabel('Clic en una sección para editarla · amarillo = revisar, naranja = intervenir, '
                      'rojo = retirar · rojo discontinuo = corte pendiente')
        hint.setWordWrap(True)
        hint.setStyleSheet('color:#9aa7b8; font-size:8pt;')
        self.lay.addWidget(hint)
        # formulario de la sección (con barra de desplazamiento si la paleta es baja)
        self.box = QGroupBox('Sección')
        self.form = QFormLayout(self.box)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)   # paleta angosta: campo bajo la etiqueta
        self.pend = QLabel('')
        self.pend.setWordWrap(True)
        self.pend.setTextFormat(Qt.TextFormat.RichText)
        inner = QWidget()
        il = QHBoxLayout(inner)
        il.setContentsMargins(0, 0, 0, 0)
        col = QWidget()
        cl = QVBoxLayout(col)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.addWidget(self.box)
        cl.addWidget(self.pend)
        cl.addStretch()
        il.addWidget(col)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sc.setWidget(inner)
        sc.setFrameShape(QScrollArea.Shape.NoFrame)
        self.lay.addWidget(sc, 2)
        row = QHBoxLayout()
        self.apply_btn = QPushButton('Aplicar poda')
        self.apply_btn.setToolTip('Ejecuta las podas anotadas: cambia las medidas del árbol y las deja en el historial')
        self.apply_btn.clicked.connect(self._apply_pruning)
        row.addWidget(self.apply_btn)
        self.draw_btn = QPushButton('Dibujar perfil')
        self.draw_btn.setToolTip('Pone este perfil en el dibujo como detalle (DIBUJARPERFIL)')
        self.draw_btn.clicked.connect(self._draw)
        row.addWidget(self.draw_btn)
        self.lay.addLayout(row)
        self.refresh()

    # ------------------------------------------------------------ objeto actual
    def set_object(self, inst):
        if inst != self.inst:
            self.sid = None
        self.inst = inst
        self.doc = self.engine.doc
        self.refresh()

    def schedule_refresh(self):
        """Los cambios del dibujo llegan mientras se edita un campo: se redibuja después, nunca dentro de la
        señal del propio campo (borrarlo ahí cerraría QGIS)."""
        self._timer.start(0)

    def _record(self):
        from ..commands import profile as CP
        doc = self.engine.doc
        if doc is None or doc is not self.doc or not self.inst or not CP.insertion(doc, self.inst):
            return None
        if not doc.by_attr('inst', self.inst):       # borrado (la inserción queda hasta limpiar el dibujo)
            return None
        return CP.get_record(doc, self.inst)

    def refresh(self, *a):
        self.rec = self._record()
        rec = self.rec
        if rec is None:
            if self.inst and self.doc is self.engine.doc and self.doc is not None:
                self.title.setText('El objeto ya no está en el dibujo')
            else:
                self.title.setText('Sin objeto')
            self.inst = None if self.doc is not self.engine.doc else self.inst
            self.sid = None
            self.view.set_record(None)
            self._build_form(None)
            self.pend.setText('')
            self.apply_btn.setEnabled(False)
            self.draw_btn.setEnabled(False)
            return
        secs = PR.sections(rec['kind'], rec['P'])
        if self.sid not in secs:
            self.sid = None
        self.title.setText(PR.summary(rec))
        self.view.set_record(rec, self.sid)
        self._build_form(rec)
        self._show_pending(rec)
        prune = any(PR.ACTION_VALUE.get(a) or a in PR.CROWN_ACTIONS[1:] + PR.BRANCH_ACTIONS[1:] +
                    PR.PALM_CROWN_ACTIONS[1:] + PR.SHRUB_ACTIONS[1:] for _s, _n, a, _v in PR.pending(rec))
        self.apply_btn.setVisible(PR.is_vegetation(rec['kind']))
        self.apply_btn.setEnabled(prune)
        self.draw_btn.setEnabled(True)

    def select_section(self, sid):
        self.sid = sid
        self.refresh()

    def _show_pending(self, rec):
        rows = []
        for _sid, name, act, val in PR.pending(rec):
            key = PR.ACTION_VALUE.get(act)
            extra = ''
            if key == 'corte':
                extra = ' (%d %%)' % int(val)
            elif key:
                extra = ' (%.2f m)' % float(val)
            nota = (rec['sec'].get(_sid) or {}).get('nota')
            rows.append('• <b>%s</b>: %s%s%s' % (name, act, extra, (' — ' + nota) if nota else ''))
        html = ''
        if rows:
            html += '<b>Anotado</b><br>' + '<br>'.join(rows)
        if rec['hist']:
            last = rec['hist'][-1]
            html += ('<br>' if html else '') + '<span style="color:#9aa7b8">Última intervención %s: %s</span>' % (
                last['fecha'], '; '.join(last['hecho']))
        self.pend.setText(html)

    # ------------------------------------------------------------ formulario
    def _clear_form(self):
        while self.form.rowCount():
            self.form.removeRow(0)

    def _build_form(self, rec):
        sid = self.sid
        if rec is None or sid is None:
            key = ('none', rec is None)
            if key != self._form_key:
                self._clear_form()
                self.box.setTitle('Sección')
                lbl = QLabel('Haga clic en una parte del perfil para ver sus medidas y anotar su estado o poda.'
                             if rec else '')
                lbl.setWordWrap(True)
                self.form.addRow(lbl)
                self._form_key = key
            return
        name, params, acts = PR.sections(rec['kind'], rec['P'])[sid]
        act = PR.section_action(rec, sid)
        vkey = PR.ACTION_VALUE.get(act)
        key = (self.inst, sid, act, tuple(params))
        if key == self._form_key:          # mismo formulario: solo se actualizan los valores
            self._update_values(rec, sid, params, act, vkey)
            return
        self._form_key = key
        self._clear_form()
        self.box.setTitle('Sección: %s' % name)
        self._widgets = {}
        for p in params:
            w = self._editor(p, lambda v, p=p: self._set_param(p, v))
            self._widgets[p] = w
            self.form.addRow(PR.param_label(rec['kind'], p), w)
        veg = PR.is_vegetation(rec['kind'])
        cb = QComboBox()
        cb.addItems(acts)
        cb.currentTextChanged.connect(self._set_action)
        self._widgets['#accion'] = cb
        self.form.addRow('Poda' if veg and acts[0] == 'Sin intervención' else 'Estado', cb)
        if vkey:
            w = self._editor(vkey, lambda v: self._set_sec_value(vkey, v))
            self._widgets['#valor'] = w
            self.form.addRow(PR.PARAMS[vkey][0], w)
        nota = QLineEdit()
        nota.setPlaceholderText('Nota (fecha de revisión, observación...)')
        nota.editingFinished.connect(lambda: self._set_note(nota.text()))
        self._widgets['#nota'] = nota
        self.form.addRow('Nota', nota)
        self._update_values(rec, sid, params, act, vkey)

    def _editor(self, p, cb):
        _label, cls, lo, hi, step = PR.PARAMS[p]
        if cls == 'choice':
            w = QComboBox()
            w.addItems(PR.CHOICES[p])
            w.currentTextChanged.connect(cb)
            return w
        if cls in ('int', 'pct'):
            w = QSpinBox()
            w.setRange(int(lo), int(hi))
            w.setSingleStep(int(step))
            if cls == 'pct':
                w.setSuffix(' %')
        else:
            w = QDoubleSpinBox()
            w.setDecimals(2)
            w.setRange(lo, hi)
            w.setSingleStep(step)
            w.setSuffix(' °' if cls == 'ang' else ' m')
        w.setKeyboardTracking(False)        # se guarda al pulsar Intro, al salir o con las flechas
        w.valueChanged.connect(cb)
        return w

    def _update_values(self, rec, sid, params, act, vkey):
        self._filling = True
        try:
            for p in params:
                w = self._widgets.get(p)
                v = rec['P'].get(p)
                if isinstance(w, QComboBox):
                    w.setCurrentText(str(v))
                elif w is not None and v is not None:
                    w.setValue(int(v) if isinstance(w, QSpinBox) else float(v))
            self._widgets['#accion'].setCurrentText(act)
            if vkey and '#valor' in self._widgets:
                w = self._widgets['#valor']
                v = PR.section_value(rec, sid, vkey)
                w.setValue(int(v) if isinstance(w, QSpinBox) else float(v))
            nota = self._widgets['#nota']
            if not nota.hasFocus():
                nota.setText((rec['sec'].get(sid) or {}).get('nota', ''))
        finally:
            self._filling = False

    # ------------------------------------------------------------ cambios (cada uno se deshace aparte)
    def _commit(self, label, fn):
        if self._filling or self.rec is None:
            return
        from ..commands import profile as CP
        from ..commands.urban import entities_of
        from ..engine.engine import CommandContext
        eng = self.engine
        doc = eng.doc
        if eng.gen is not None:
            eng.cancel()
        rec = copy.deepcopy(self.rec)
        if fn(rec) is False:
            return
        was_sel = any(e.a.get('inst') == self.inst for e in eng.selection)
        doc.begin(label)
        try:
            CP.save_record(CommandContext(eng, label), self.inst, rec)
        finally:
            doc.end()
        doc.refresh()
        if was_sel:
            eng.set_selection(entities_of(doc, self.inst))
        self.schedule_refresh()

    def _set_param(self, p, v):
        def fn(rec):
            if rec['P'].get(p) == v:
                return False
            rec['P'][p] = v
            if p == 'ramas':
                rec['P']['rf'] = (rec['P'].get('rf') or [])[:int(v)]
        self._commit('PERFIL', fn)

    def _sec(self, rec):
        return rec['sec'].setdefault(self.sid, {})

    def _set_action(self, a):
        def fn(rec):
            if PR.section_action(rec, self.sid) == a:
                return False
            self._sec(rec)['accion'] = a
        self._commit('PERFIL', fn)

    def _set_sec_value(self, key, v):
        def fn(rec):
            self._sec(rec)[key] = v
        self._commit('PERFIL', fn)

    def _set_note(self, text):
        def fn(rec):
            if (rec['sec'].get(self.sid) or {}).get('nota', '') == text:
                return False
            self._sec(rec)['nota'] = text
        self._commit('PERFIL', fn)

    def _apply_pruning(self):
        done = []

        def fn(rec):
            new, d = PR.apply_pruning(rec)
            if not d:
                return False
            rec.clear()
            rec.update(new)
            done.extend(d)
        self._commit('PODA', fn)
        if done:
            self.plugin.message('Poda aplicada: ' + '; '.join(done))

    # ------------------------------------------------------------ comandos
    def _pick(self):
        self.engine.set_selection([])
        self.engine.run_command('OBJPROFILE')
        self.plugin.canvas.setFocus()

    def _draw(self):
        from ..commands.urban import entities_of
        if self.inst and self.engine.doc is not None:
            self.engine.set_selection(entities_of(self.engine.doc, self.inst))
            self.engine.run_command('DRAWPROFILE')
            self.plugin.canvas.setFocus()
