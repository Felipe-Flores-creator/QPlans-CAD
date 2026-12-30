"""Línea de comandos al estilo AutoCAD.

- Historial arriba, petición actual con las opciones [entre corchetes] clicables.
- Intro o Espacio envían (Espacio escribe un espacio solo cuando el comando pide un texto con espacios).
- Esc cancela. Flechas arriba/abajo recorren los comandos anteriores. F2 amplía el historial.
- Al escribir aparecen sugerencias (autocompletar) con el nombre en español y si es completo, parcial o de referencia.
"""
import html
import re

from qgis.PyQt.QtCore import Qt, QStringListModel, pyqtSignal
from qgis.PyQt.QtGui import QFont, QTextCursor
from qgis.PyQt.QtWidgets import (QCompleter, QDockWidget, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout,
                                 QWidget)

from ..engine.requests import abbrev


class CmdEdit(QLineEdit):
    escape = pyqtSignal()
    history_up = pyqtSignal()
    history_down = pyqtSignal()
    submit = pyqtSignal(str)
    toggle_history = pyqtSignal()

    def __init__(self, panel):
        super().__init__()
        self.panel = panel

    def event(self, e):
        # Tab no debe sacar el foco: completa el comando
        from qgis.PyQt.QtCore import QEvent
        if e.type() == QEvent.Type.KeyPress and e.key() == Qt.Key.Key_Tab:
            c = self.completer()
            if c and c.popup().isVisible():
                idx = c.popup().currentIndex()
                if not idx.isValid():
                    c.popup().setCurrentIndex(c.completionModel().index(0, 0))
                txt = c.popup().currentIndex().data()
                if txt:
                    self.setText(txt.split()[0])
                c.popup().hide()
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        # F1-F12 y Ctrl+tecla funcionan igual con el foco en la línea de comandos
        if self.panel.plugin.handle_global_key(e):
            return
        k = e.key()
        c = self.completer()
        popup = c.popup().isVisible() if c else False
        if k == Qt.Key.Key_Escape:
            if popup:
                c.popup().hide()
            self.escape.emit()
            return
        if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if popup and c.popup().currentIndex().isValid():
                self.setText(c.popup().currentIndex().data().split()[0])
                c.popup().hide()
            self.submit.emit(self.text())
            return
        if k == Qt.Key.Key_Space and not self.panel.space_is_text():
            if popup and c.popup().currentIndex().isValid():
                self.setText(c.popup().currentIndex().data().split()[0])
            if c:
                c.popup().hide()
            self.submit.emit(self.text())
            return
        if k == Qt.Key.Key_Up and not popup:
            self.history_up.emit()
            return
        if k == Qt.Key.Key_Down and not popup:
            self.history_down.emit()
            return
        if k == Qt.Key.Key_F2:
            self.toggle_history.emit()
            return
        super().keyPressEvent(e)


class CommandLine(QDockWidget):
    MAX_LINES = 3000

    def __init__(self, plugin, engine, parent=None):
        super().__init__('Línea de comandos', parent)
        self.setObjectName('QPlansCADCommandLine')
        self.plugin = plugin
        self.engine = engine
        self.hist_cmds = []
        self.hist_pos = 0
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(1)
        mono = QFont('Consolas')
        mono.setStyleHint(QFont.StyleHint.Monospace)
        mono.setPointSize(9)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(mono)
        self.log.setMaximumBlockCount(self.MAX_LINES)
        self.log.setFixedHeight(70)
        self.log.setStyleSheet('QPlainTextEdit { background:#1e2329; color:#c8ced6; border:none; }')
        lay.addWidget(self.log)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.prompt = QLabel('Comando:')
        self.prompt.setFont(mono)
        self.prompt.setTextFormat(Qt.TextFormat.RichText)
        self.prompt.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.prompt.linkActivated.connect(self._option_clicked)
        self.prompt.setStyleSheet('QLabel { color:#e8e8e8; } a { color:#6fb3ff; }')
        # mínimo explícito: un aviso largo se recorta (texto completo en el tooltip) y no ensancha QGIS
        self.prompt.setMinimumWidth(40)
        row.addWidget(self.prompt)
        self.edit = CmdEdit(self)
        self.edit.setFont(mono)
        self.edit.setPlaceholderText('Escriba un comando (LINEA, L, CIRCLE...)')
        self.edit.setStyleSheet('QLineEdit { background:#2b3138; color:#ffffff; border:1px solid #3d4550; padding:2px; }')
        row.addWidget(self.edit, 1)
        lay.addLayout(row)
        w.setStyleSheet('QWidget { background:#2b3138; }')
        self.setWidget(w)
        self.model = QStringListModel()
        self.comp = comp = QCompleter(self.model, self)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchStartsWith)
        comp.setMaxVisibleItems(12)
        comp.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.edit.setCompleter(comp)
        self.edit.submit.connect(self._submit)
        self.edit.escape.connect(self._escape)
        self.edit.history_up.connect(lambda: self._hist(-1))
        self.edit.history_down.connect(lambda: self._hist(1))
        self.edit.toggle_history.connect(self.toggle_history)
        self.edit.textEdited.connect(self._edited)
        engine.message.connect(self.add_message)
        engine.promptChanged.connect(self.set_prompt)
        engine.requestChanged.connect(self._request)
        self.rebuild_completer()

    # ------------------------------------------------------------ autocompletar
    def rebuild_completer(self):
        from ..commands import STATUS_LABEL
        items = []
        seen = set()
        cmds = self.engine.commands
        for name, cdef in cmds.items():
            if name.startswith('GRIPEDIT'):
                continue
            tag = STATUS_LABEL.get(cdef.status, '')
            es = getattr(cdef, 'spanish', '') or ''
            items.append('%s   %s%s' % (name, es + ' ' if es and es != name else '', '(%s)' % tag if tag else ''))
            seen.add(name)
        for a, c in self.engine.aliases.items():
            if a not in seen:
                items.append('%s   → %s' % (a, c))
                seen.add(a)
        self.model.setStringList(sorted(items, key=lambda s: (len(s.split()[0]), s)))
        self.comp.setModel(self.model)

    def _edited(self, text):
        if not self.plugin.settings.get('AUTOCOMPLETE'):
            self.comp.popup().hide()

    # ------------------------------------------------------------ historial
    def add_message(self, text):
        for line in str(text).splitlines() or ['']:
            self.log.appendPlainText(line)
        self.log.moveCursor(QTextCursor.MoveOperation.End)
        self.log.ensureCursorVisible()

    def toggle_history(self):
        self.log.setFixedHeight(70 if self.log.height() > 100 else 360)

    def history_text(self):
        return self.log.toPlainText()

    def _hist(self, step):
        if not self.hist_cmds:
            return
        self.hist_pos = max(0, min(len(self.hist_cmds), self.hist_pos + step))
        self.edit.setText(self.hist_cmds[self.hist_pos] if self.hist_pos < len(self.hist_cmds) else '')

    # ------------------------------------------------------------ petición
    def set_prompt(self, text):
        req = self.engine.req
        if req is None or not req.options or text != req.prompt_text():
            self.prompt.setText(html.escape(text or 'Comando:'))
            self.prompt.setToolTip(text or '')
            return
        parts = []
        for o in req.options:
            ab = abbrev(o)
            i = o.find(ab)
            label = html.escape(o)
            if i >= 0:
                label = html.escape(o[:i]) + '<u>' + html.escape(ab) + '</u>' + html.escape(o[i + len(ab):])
            parts.append('<a href="opt:%s">%s</a>' % (html.escape(o, quote=True), label))
        base = html.escape(req.prompt)
        tail = ''
        if req.default is not None and req.default != '':
            tail = ' &lt;%s&gt;' % html.escape(req._fmt_default())
        self.prompt.setText('%s [%s]%s:' % (base, '/'.join(parts), tail))
        self.prompt.setToolTip(self._plain_prompt())

    def _request(self, req):
        # el autocompletado de comandos solo tiene sentido en "Comando:"
        if req is None:
            self.edit.setCompleter(self.comp)
            self.set_prompt('Comando:')
        else:
            self.comp.popup().hide()
            self.edit.setCompleter(None)

    def _option_clicked(self, link):
        if link.startswith('opt:'):
            opt = html.unescape(link[4:])
            self.add_message('%s %s' % (self._plain_prompt(), opt))
            self.engine.input_text(opt)
            self.plugin.canvas.setFocus()

    def _plain_prompt(self):
        return re.sub('<[^>]+>', '', self.prompt.text()).replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')

    def space_is_text(self):
        req = self.engine.req
        return req is not None and req.kind == 'string' and getattr(req, 'spaces', False)

    # ------------------------------------------------------------ envío
    def _submit(self, text):
        if not text.strip() and self.plugin.tool.polygon_open():
            self.edit.clear()
            self.plugin.tool.close_polygon()        # Intro cierra el polígono de selección, no el comando
            return
        self.comp.popup().hide()
        self.edit.clear()
        shown = text if text else ''
        self.add_message('%s %s' % (self._plain_prompt(), shown))
        if self.engine.gen is None and text.strip():
            self.hist_cmds.append(text.strip())
            del self.hist_cmds[:-200]
            self.hist_pos = len(self.hist_cmds)
        self.engine.input_text(text)

    def _escape(self):
        self.plugin.escape()

    def feed_key(self, e):
        """Recibe una tecla pulsada sobre el lienzo (escribir sin hacer clic en la línea de comandos)."""
        txt = e.text()
        k = e.key()
        if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._submit(self.edit.text())
            return True
        if k == Qt.Key.Key_Space:
            if self.space_is_text() and self.edit.text():
                self.edit.insert(' ')
            else:
                self._submit(self.edit.text())
            return True
        if k == Qt.Key.Key_Backspace:
            self.edit.backspace()
            return True
        if k == Qt.Key.Key_Up:
            self._hist(-1)
            return True
        if k == Qt.Key.Key_Down:
            self._hist(1)
            return True
        if txt and txt.isprintable() and not (e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)):
            self.edit.setFocus()
            self.edit.insert(txt)
            self.edit.textEdited.emit(self.edit.text())
            if self.engine.gen is None and self.plugin.settings.get('AUTOCOMPLETE'):
                self.comp.setCompletionPrefix(self.edit.text())
                self.comp.complete()
            return True
        return False
