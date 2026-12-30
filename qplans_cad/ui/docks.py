"""Paletas acoplables: Administrador de propiedades de capas, Propiedades, Ayuda,
Paleta de bloques, Calculadora rápida y Tutorial.
"""
import copy
import math
import os
import re

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QBrush
from qgis.PyQt.QtWidgets import (QAbstractItemView, QComboBox, QDockWidget, QHBoxLayout, QHeaderView, QInputDialog,
                                 QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QTableWidget,
                                 QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget, QGridLayout)

from ..core import entities as E
from ..core import geom as G
from ..core.colors import describe, parse_color
from ..core.log import ignorado

DARK = ('QWidget { background:#2b3138; color:#e0e4e8; } QTableWidget, QListWidget, QTextBrowser, QLineEdit, QComboBox '
        '{ background:#1e2329; color:#e8e8e8; gridline-color:#3d4550; } QHeaderView::section { background:#23282e; '
        'color:#c8ced6; border:0; padding:3px; } QPushButton { background:#3a434d; border:1px solid #4a535e; padding:3px 8px; }'
        ' QPushButton:hover { background:#46505b; }')


class _Dock(QDockWidget):
    def __init__(self, title, name, plugin, parent=None):
        super().__init__(title, parent)
        self.setObjectName(name)
        self.plugin = plugin
        self.engine = plugin.engine
        self.body = QWidget()
        self.body.setStyleSheet(DARK)
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(3, 3, 3, 3)
        self.setWidget(self.body)


# ====================================================================== capas
class LayerManager(_Dock):
    COLS = ['Est.', 'Nombre', 'Act.', 'Inutil.', 'Bloq.', 'Trazar', 'Color', 'Tipo de línea', 'Grosor', 'Transp.', 'Descripción']

    def __init__(self, plugin, parent=None):
        super().__init__('Administrador de propiedades de capas', 'QPlansCADLayers', plugin, parent)
        row = QHBoxLayout()
        for text, tip, fn in (('Nueva', 'Capa nueva (Alt+N)', self._new), ('Suprimir', 'Suprimir capa (sin objetos)', self._del),
                              ('Actual', 'Definir actual', self._cur), ('Aislar', 'LAYISO con las capas elegidas', self._iso),
                              ('Todas act.', 'Activar todas', self._all_on)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch()
        self.filter = QLineEdit()
        self.filter.setPlaceholderText('Buscar capa')
        self.filter.textChanged.connect(self.refresh)
        row.addWidget(self.filter)
        self.lay.addLayout(row)
        self.t = QTableWidget(0, len(self.COLS))
        self.t.setHorizontalHeaderLabels(self.COLS)
        self.t.verticalHeader().setVisible(False)
        self.t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.t.horizontalHeader().setStretchLastSection(True)
        self.t.cellClicked.connect(self._clicked)
        self.t.cellDoubleClicked.connect(self._dbl)
        self.t.itemChanged.connect(self._edited)
        self.lay.addWidget(self.t)
        self.info = QLabel('Clic en las columnas Act./Inutil./Bloq./Trazar para cambiar. Doble clic en Est. = actual; '
                           'en Color, Tipo de línea o Grosor para elegir; en Nombre o Descripción para escribir.')
        self.info.setWordWrap(True)
        self.lay.addWidget(self.info)
        self._filling = False

    def refresh(self, *a):
        doc = self.engine.doc
        self._filling = True
        self.t.setRowCount(0)
        if doc is None:
            self._filling = False
            return
        cur = doc.current_layer
        f = self.filter.text().lower()
        # solo el campo "capa", sin geometrías: antes se leía el dibujo entero tras cada comando
        counts = doc.layer_counts()
        for l in doc.cad_layers():
            if f and f not in l['nombre'].lower():
                continue
            r = self.t.rowCount()
            self.t.insertRow(r)
            vals = ['✔' if l['nombre'] == cur else ('▪' if counts.get(l['nombre']) else '▫'), l['nombre'],
                    '💡' if l.get('activada', True) else '·', '❄' if l.get('inutilizada') else '☀',
                    '🔒' if l.get('bloqueada') else '🔓', '🖨' if l.get('trazar', True) else '⊘',
                    describe(l.get('color')), l.get('tipo_linea', 'Continuous'),
                    'Por defecto' if not l.get('grosor') else '%.2f mm' % float(l['grosor']),
                    str(l.get('transparencia', 0)), l.get('descripcion', '')]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c not in (1, 10):
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if c == 6:
                    col = QColor(parse_color(str(l.get('color') or '7')) or '#ffffff')
                    it.setBackground(QBrush(col))
                    it.setForeground(QBrush(QColor('#000000' if col.lightness() > 128 else '#ffffff')))
                it.setData(Qt.ItemDataRole.UserRole, l['nombre'])
                self.t.setItem(r, c, it)
        self._filling = False

    def _name(self, r):
        it = self.t.item(r, 1)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _upd(self, name, **ch):
        doc = self.engine.doc
        with doc.transaction('CAPA'):
            doc.update_layer(name, **ch)
        doc.refresh()
        self.refresh()
        self.plugin.refresh_ui()

    def _clicked(self, r, c):
        name = self._name(r)
        l = self.engine.doc.cad_layer(name) if name else None
        if not l:
            return
        if c == 2:
            if name == self.engine.doc.current_layer and l.get('activada', True):
                self.plugin.message('Aviso: se desactiva la capa actual.')
            self._upd(name, activada=not l.get('activada', True))
        elif c == 3:
            if name == self.engine.doc.current_layer:
                self.plugin.message('No se puede inutilizar la capa actual.')
                return
            self._upd(name, inutilizada=not l.get('inutilizada'))
        elif c == 4:
            self._upd(name, bloqueada=not l.get('bloqueada'))
        elif c == 5:
            self._upd(name, trazar=not l.get('trazar', True))

    def _dbl(self, r, c):
        name = self._name(r)
        doc = self.engine.doc
        l = doc.cad_layer(name) if name else None
        if not l:
            return
        if c == 0:
            doc.set_meta('capa_actual', name, undo=False)
            self.refresh()
            self.plugin.refresh_ui()
        elif c == 6:
            from .colors import pick_color
            v = pick_color(self, l.get('color'))
            if v and v not in ('PorCapa', 'PorBloque'):
                self._upd(name, color=v)
        elif c == 7:
            types = sorted((doc.meta.get('tipos_linea') or {}).keys())
            v, ok = QInputDialog.getItem(self, 'Tipo de línea', 'Tipo de línea de la capa %s:' % name, types,
                                         max(0, types.index(l.get('tipo_linea')) if l.get('tipo_linea') in types else 0), False)
            if ok:
                self._upd(name, tipo_linea=v)
        elif c == 8:
            from .dialogs import LineweightDialog
            items = ['%.2f mm' % x for x in LineweightDialog.WEIGHTS if x > 0]
            v, ok = QInputDialog.getItem(self, 'Grosor de línea', 'Grosor de la capa %s:' % name, items, 0, False)
            if ok:
                self._upd(name, grosor=float(v.split()[0]))
        elif c == 9:
            v, ok = QInputDialog.getInt(self, 'Transparencia', 'Transparencia (0-90):', int(l.get('transparencia', 0)), 0, 90)
            if ok:
                self._upd(name, transparencia=v)

    def _edited(self, it):
        if self._filling:
            return
        name = it.data(Qt.ItemDataRole.UserRole)
        doc = self.engine.doc
        if it.column() == 1:
            new = it.text().strip()
            if not new or new == name:
                return
            if doc.cad_layer(new) or name == '0':
                self.plugin.message('No se puede cambiar el nombre (ya existe o es la capa 0).')
                self.refresh()
                return
            with doc.transaction('RENOMBRAR CAPA'):
                doc.update_layer(name, nombre=new)
                for e in list(doc.entities(expr='"capa" = %s' % _q(name), visible_only=False)):
                    doc.update(e, None, capa=new)
                if doc.current_layer == name or doc.meta.get('capa_actual') == name:
                    doc.set_meta('capa_actual', new)
            doc.refresh()
            self.refresh()
            self.plugin.refresh_ui()
        elif it.column() == 10:
            self._upd(name, descripcion=it.text())

    def _new(self):
        doc = self.engine.doc
        if doc is None:
            return
        i = 1
        while doc.cad_layer('Capa%d' % i):
            i += 1
        with doc.transaction('CAPA NUEVA'):
            doc.ensure_layer('Capa%d' % i)
        doc.dirty_style = True
        doc.refresh()
        self.refresh()
        self.plugin.refresh_ui()

    def _selected(self):
        return [self._name(r) for r in sorted({i.row() for i in self.t.selectedItems()})]

    def _del(self):
        doc = self.engine.doc
        names = [n for n in self._selected() if n]
        caps = copy.deepcopy(doc.cad_layers())
        used = set(doc.layer_counts())
        blocked = [n for n in names if n == '0' or n == doc.current_layer or n in used]
        if blocked:
            self.plugin.message('No se suprimen: %s (capa 0, actual o con objetos; use LAYDEL para borrar con objetos).'
                                % ', '.join(blocked))
        names = [n for n in names if n not in blocked]
        if names:
            with doc.transaction('SUPRIMIR CAPA'):
                doc.set_meta('capas', [l for l in caps if l['nombre'] not in names])
            self.refresh()
            self.plugin.refresh_ui()

    def _cur(self):
        n = self._selected()
        if n and n[0]:
            self.engine.doc.set_meta('capa_actual', n[0], undo=False)
            self.refresh()
            self.plugin.refresh_ui()

    def _iso(self):
        names = set(n for n in self._selected() if n)
        if not names:
            return
        doc = self.engine.doc
        caps = copy.deepcopy(doc.cad_layers())
        with doc.transaction('LAYISO'):
            doc.set_meta('layiso_prev', copy.deepcopy(caps))
            for l in caps:
                l['activada'] = l['nombre'] in names
            doc.set_meta('capas', caps)
        doc.dirty_style = True
        doc.refresh()
        self.refresh()

    def _all_on(self):
        doc = self.engine.doc
        caps = copy.deepcopy(doc.cad_layers())
        for l in caps:
            l['activada'] = True
            l['inutilizada'] = False
        with doc.transaction('LAYON'):
            doc.set_meta('capas', caps)
        doc.dirty_style = True
        doc.refresh()
        self.refresh()


def _q(v):
    from qgis.core import QgsExpression
    return QgsExpression.quotedValue(v)


# ====================================================================== propiedades
class PropertiesPanel(_Dock):
    FIELDS = [('capa', 'Capa'), ('color', 'Color'), ('tipo_linea', 'Tipo de línea'), ('escala_tl', 'Escala tipo de línea'),
              ('grosor', 'Grosor de línea'), ('transparencia', 'Transparencia'), ('texto', 'Contenido'), ('altura', 'Altura texto'),
              ('rotacion', 'Rotación'), ('estilo', 'Estilo'), ('patron', 'Patrón'), ('escala_pat', 'Escala patrón'),
              ('angulo_pat', 'Ángulo patrón'), ('bloque', 'Bloque'), ('elev', 'Elevación'), ('altura_3d', 'Altura 3D'),
              ('hipervinculo', 'Hipervínculo')]

    def __init__(self, plugin, parent=None):
        super().__init__('Propiedades', 'QPlansCADProperties', plugin, parent)
        self.head = QComboBox()
        self.lay.addWidget(self.head)
        self.t = QTableWidget(0, 2)
        self.t.setHorizontalHeaderLabels(['Propiedad', 'Valor'])
        self.t.verticalHeader().setVisible(False)
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.t.itemChanged.connect(self._edited)
        self.lay.addWidget(self.t)
        row = QHBoxLayout()
        b = QPushButton('Selección rápida')
        b.clicked.connect(lambda: self.engine.run_command('QSELECT'))
        row.addWidget(b)
        b2 = QPushButton('Igualar propiedades')
        b2.clicked.connect(lambda: self.engine.run_command('MATCHPROP'))
        row.addWidget(b2)
        self.lay.addLayout(row)
        self._filling = False
        self.ents = []

    def refresh(self, *a):
        doc = self.engine.doc
        self._filling = True
        self.t.setRowCount(0)
        self.head.clear()
        ents = list(self.engine.selection) if doc else []
        self.ents = ents
        if not ents:
            self.head.addItem('Sin selección')
            if doc:
                self._row('Capa actual', doc.current_layer, False)
                self._row('Color actual', describe(doc.var('CECOLOR')), False)
                self._row('Tipo de línea actual', str(doc.var('CELTYPE')), False)
                self._row('Objetos en el dibujo', str(doc.count()), False)
                self._row('SCP', 'Universal' if self.engine.ucs.is_world() else 'Personal', False)
            self._filling = False
            return
        kinds = sorted({e.kind for e in ents})
        self.head.addItem('%s (%d)' % (E.KIND_NAMES.get(kinds[0], kinds[0]) if len(kinds) == 1 else 'Todo', len(ents)))
        self.head.addItem('— Generales —')
        for key, label in self.FIELDS:
            vals = {_fmt(e.a.get(key)) for e in _owners(key, ents) if key in e.a}
            if not vals or (vals == {''} and key not in ('capa', 'color')):
                continue
            v = vals.pop() if len(vals) == 1 else '*VARIOS*'
            if key == 'color':
                v = describe(v) if v != '*VARIOS*' else v
            self._row(label, v, True, key)
        from ..commands.dims import arrow_key, arrow_tips
        sizes = {_fmt(float(e.d['st'][arrow_key(e.d)])) for e in ents
                 if e.kind == 'DIM' and not e.a.get('bloque') and arrow_tips(e.d)}
        if sizes:
            self._row('Tamaño flechas', sizes.pop() if len(sizes) == 1 else '*VARIOS*', True, '#flechas')
        # geometría
        if len(ents) == 1:
            e = ents[0]
            d = e.d
            if e.kind == 'CIRCLE':
                self._row('Centro', '%s, %s' % (G.fmt(d['c'][0], 4), G.fmt(d['c'][1], 4)), False)
                self._row('Radio', G.fmt(d['r'], 4), True, '#r')
                self._row('Diámetro', G.fmt(2 * d['r'], 4), False)
                self._row('Área', G.fmt(math.pi * d['r'] ** 2, 4), False)
                self._row('Circunferencia', G.fmt(2 * math.pi * d['r'], 4), False)
            elif e.kind == 'LINE':
                s = E.entity_segs(e)[0]
                self._row('Inicio', '%s, %s' % (G.fmt(s[1][0], 4), G.fmt(s[1][1], 4)), False)
                self._row('Fin', '%s, %s' % (G.fmt(s[2][0], 4), G.fmt(s[2][1], 4)), False)
                self._row('Longitud', G.fmt(G.dist(s[1], s[2]), 4), False)
                self._row('Ángulo', G.fmt(math.degrees(G.angle_of(s[1], s[2])) % 360, 2) + '°', False)
            else:
                g = e.geom
                if e.key == 'lin':
                    self._row('Longitud', G.fmt(g.length(), 4), False)
                if e.key == 'pol' or d.get('closed'):
                    try:
                        a = g.area() if e.key == 'pol' else abs(G.polygon_area([tuple(v[:2]) for v in d['v']]))
                        self._row('Área', G.fmt(a, 4), False)
                    except Exception:
                        ignorado('ui.docks.refresh')
                if e.key == 'pto':
                    p = E.point_of(g)
                    self._row('Posición', '%s, %s' % (G.fmt(p[0], 4), G.fmt(p[1], 4)), False)
        elif len(ents) > 1:
            # varios objetos: superficie y longitud acumuladas, como la «Área acumulativa» de AutoCAD
            from ..commands._util import poly_from_closed
            from ..core import units as U
            area = length = 0.0
            n_closed = n_lin = 0
            for e in ents:
                try:
                    if e.key in ('lin', 'pol'):
                        length += e.geom.length()
                        n_lin += 1
                        g = poly_from_closed(e) if e.key == 'lin' else e.geom
                        if g is not None and not g.isEmpty():
                            area += g.area()
                            n_closed += 1
                except Exception:
                    ignorado('ui.docks.totales')
            if n_closed:
                self._row('Área total (%d cerrados)' % n_closed, U.fmt_area(area, doc), False)
            if n_lin:
                self._row('Longitud total (%d objetos)' % n_lin, U.fmt_len(length, doc), False)
        self._filling = False

    def _row(self, label, value, editable, key=None):
        r = self.t.rowCount()
        self.t.insertRow(r)
        a = QTableWidgetItem(label)
        a.setFlags(a.flags() & ~Qt.ItemFlag.ItemIsEditable)
        b = QTableWidgetItem(str(value))
        if not editable:
            b.setFlags(b.flags() & ~Qt.ItemFlag.ItemIsEditable)
            b.setForeground(QBrush(QColor('#9aa7b8')))
        b.setData(Qt.ItemDataRole.UserRole, key)
        self.t.setItem(r, 0, a)
        self.t.setItem(r, 1, b)

    def _edited(self, it):
        if self._filling or it.column() != 1:
            return
        key = it.data(Qt.ItemDataRole.UserRole)
        txt = it.text().strip()
        if not key or txt == '*VARIOS*':
            return
        doc = self.engine.doc
        ents = [doc.get(e.key, e.uid) for e in self.ents]
        ents = [e for e in ents if e]
        doc.begin('PROPIEDADES')
        try:
            if key == '#r':
                r = float(txt.replace(',', '.'))
                for e in ents:
                    if e.kind == 'CIRCLE' and r > 0:
                        d = dict(e.d)
                        d['r'] = r
                        doc.update(e, E.curve_geom('CIRCLE', d), datos=d)
            elif key == '#flechas':
                from ..commands.dimassoc import _DocCtx
                from ..commands.dims import arrow_tips, edit_arrows
                v = _parse_val('altura', txt, [])
                if v is None or not v > 0:
                    self.plugin.message('El tamaño de las flechas debe ser un número mayor que cero.')
                else:
                    for e in ents:
                        if e.kind == 'DIM' and not e.a.get('bloque') and arrow_tips(e.d):
                            edit_arrows(_DocCtx(doc), e, v)
            else:
                v = _parse_val(key, txt, ents)
                if v is None:
                    self.plugin.message('Valor no válido para %s.' % key)
                else:
                    if key == 'capa':
                        doc.ensure_layer(v)
                    from ..commands import dims
                    from ..commands.dimassoc import _DocCtx
                    from ..engine import selection as SEL
                    for e in _owners(key, ents):
                        if e.kind == 'DIMTEXT' and key in ('altura', 'rotacion', 'texto') and SEL.own_dim(doc, e):
                            # el número de una cota: se guarda en la cota para que no se pierda al regenerarla
                            if key == 'texto':
                                dims.edit_dim_text(_DocCtx(doc), e, v)
                            else:
                                dims.edit_number(_DocCtx(doc), e, **{key: v})
                        else:
                            doc.update(e, None, **{key: v})
        finally:
            doc.end()
        doc.refresh()
        self.engine._revalidate_selection()     # relee los objetos; una cota regenerada sigue designada


def _owners(key, ents):
    """Objetos a los que se refiere la propiedad. Contenido y altura son de los textos: en una cota entera, del
    número y no de sus líneas."""
    if key in ('texto', 'altura', 'rotacion') and any(e.kind == 'DIMTEXT' for e in ents):
        return [e for e in ents if e.kind not in ('DIM', 'DIMARROW')]
    return ents


def _fmt(v):
    if v is None:
        return ''
    if isinstance(v, float):
        return G.fmt(v, 4)
    return str(v)


def _parse_val(key, txt, ents):
    if key == 'color':
        return parse_color(txt)
    sample = next((e.a.get(key) for e in ents if e.a.get(key) is not None), None)
    if isinstance(sample, (int, float)) or key in ('altura', 'rotacion', 'escala_tl', 'grosor', 'transparencia', 'escala_pat',
                                                   'angulo_pat', 'elev', 'altura_3d'):
        try:
            v = float(txt.replace(',', '.'))
        except ValueError:
            return None
        return int(v) if isinstance(sample, int) and not isinstance(sample, bool) else v
    return txt


# ====================================================================== ayuda
class HelpPanel(_Dock):
    def __init__(self, plugin, parent=None):
        super().__init__('Ayuda de QPlans-CAD (guía de AutoCAD)', 'QPlansCADHelp', plugin, parent)
        self.q = QLineEdit()
        self.q.setPlaceholderText('Busque un comando, alias o tema: "empalme", "OSNAP", "cota", "F8"...')
        self.q.textChanged.connect(self._search)
        self.lay.addWidget(self.q)
        self.lst = QListWidget()
        self.lst.currentItemChanged.connect(self._show)
        self.lst.itemDoubleClicked.connect(self._run)
        self.lay.addWidget(self.lst, 1)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        self.lay.addWidget(self.view, 2)
        row = QHBoxLayout()
        b = QPushButton('Ejecutar comando')
        b.clicked.connect(lambda: self._run(self.lst.currentItem()))
        row.addWidget(b)
        b2 = QPushButton('Abrir guía PDF')
        b2.clicked.connect(lambda: self.engine.run_command('PDFGUIDE'))
        row.addWidget(b2)
        self.lay.addLayout(row)

    def show_topic(self, word):
        self.q.setText(word or '')
        self.show()
        self.raise_()
        if not word:
            self._search('')

    def _search(self, text):
        from ..core import catalog as CAT
        self.lst.clear()
        ents = CAT.search(text, 80) if text.strip() else CAT.catalog()[0][:120]
        exact = CAT.find(text) if text.strip() else []
        seen = set()
        for e in exact + ents:
            if id(e) in seen:
                continue
            seen.add(id(e))
            it = QListWidgetItem('%s   [%s]' % (e.name, ', '.join(e.commands[:3])) if e.commands else e.name)
            it.setData(Qt.ItemDataRole.UserRole, e)
            self.lst.addItem(it)
        if self.lst.count():
            self.lst.setCurrentRow(0)

    def _show(self, it, _prev=None):
        if it is None:
            return
        from ..commands import STATUS_LABEL
        e = it.data(Qt.ItemDataRole.UserRole)
        h = '<h3>%s</h3><p style="color:#9aa7b8">%s › %s</p>' % (e.name, e.section, e.subsection or '')
        if e.commands:
            h += '<p><b>Comando:</b> %s' % ', '.join(e.commands)
            if e.aliases:
                h += ' &nbsp; <b>Alias:</b> %s' % ', '.join(e.aliases)
            h += '</p>'
        if e.keys:
            h += '<p><b>Teclas:</b> %s</p>' % ', '.join(e.keys)
        n0 = next((self.engine.resolve(c) for c in e.commands if self.engine.resolve(c)), None)
        if n0:
            from ..core import howto as HT
            h += '<div style="background:#1f2a36;padding:6px;margin:4px 0">%s</div>' % \
                HT.howto_html(n0, self.engine.commands[n0], e, (e.aliases or [n0])[0])
        h += '<p><b>En AutoCAD:</b> %s</p>' % e.text
        for c in e.commands:
            n = self.engine.resolve(c)
            if n:
                cdef = self.engine.commands[n]
                h += ('<p style="background:#23282e;padding:4px"><b>En QPlans-CAD:</b> %s → <code>%s</code> — <b>%s</b>%s</p>'
                      % (c, n, STATUS_LABEL.get(cdef.status, cdef.status), ('<br><i>%s</i>' % cdef.note) if cdef.note else ''))
                break
        self.view.setHtml(h)

    def _run(self, it):
        if it is None:
            return
        e = it.data(Qt.ItemDataRole.UserRole)
        for c in e.commands:
            if self.engine.resolve(c):
                self.engine.run_command(c)
                self.plugin.canvas.setFocus()
                return
        self.plugin.message('"%s" no es un comando que se pueda ejecutar (es un concepto o una opción).' % e.name)


# ====================================================================== bloques
class BlocksPalette(_Dock):
    def __init__(self, plugin, parent=None):
        super().__init__('Bloques', 'QPlansCADBlocks', plugin, parent)
        self.lst = QListWidget()
        self.lst.setViewMode(QListWidget.ViewMode.IconMode)
        from qgis.PyQt.QtCore import QSize
        self.lst.setIconSize(QSize(72, 72))
        self.lst.setGridSize(QSize(96, 100))
        self.lst.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.lst.itemDoubleClicked.connect(self._insert)
        self.lay.addWidget(QLabel('Doble clic para insertar el bloque.'))
        self.lay.addWidget(self.lst)

    def refresh(self, *a):
        self.lst.clear()
        doc = self.engine.doc
        if doc is None:
            return
        for name in sorted(doc.meta.get('bloques') or {}):
            it = QListWidgetItem(name)
            it.setIcon(block_icon(doc, name, 72))
            it.setToolTip((doc.meta['bloques'][name].get('desc') or name))
            self.lst.addItem(it)

    def _insert(self, it):
        self.engine.run_command('INSERT %s' % it.text())
        self.plugin.canvas.setFocus()


def block_icon(doc, name, size):
    """Miniatura del bloque dibujada con sus líneas."""
    from types import SimpleNamespace
    from qgis.PyQt.QtCore import QPointF
    from qgis.PyQt.QtGui import QIcon, QPainter, QPen, QPixmap
    from ..commands.blocks import block_preview
    pm = QPixmap(size, size)
    pm.fill(QColor('#1e2329'))
    lines = block_preview(SimpleNamespace(doc=doc), name, (0.0, 0.0))
    pts = [p for l in lines for p in l]
    if pts:
        x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
        y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
        k = (size - 8) / max(x1 - x0, y1 - y0, 1e-9)
        ox = (size - (x1 - x0) * k) / 2
        oy = (size - (y1 - y0) * k) / 2
        qp = QPainter(pm)
        qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        qp.setPen(QPen(QColor('#e8e8e8'), 1))
        for l in lines:
            for a, b in zip(l, l[1:]):
                qp.drawLine(QPointF(ox + (a[0] - x0) * k, size - oy - (a[1] - y0) * k),
                            QPointF(ox + (b[0] - x0) * k, size - oy - (b[1] - y0) * k))
        qp.end()
    return QIcon(pm)


# ====================================================================== calculadora
class QuickCalc(_Dock):
    def __init__(self, plugin, parent=None):
        super().__init__('Calculadora rápida', 'QPlansCADCalc', plugin, parent)
        self.expr = QLineEdit()
        self.expr.setPlaceholderText('Expresión: 2*(3.5+4), sqrt(2), sin(30), pi*r^2, nombres de parámetros...')
        self.expr.returnPressed.connect(self._calc)
        self.lay.addWidget(self.expr)
        self.out = QListWidget()
        self.lay.addWidget(self.out)
        g = QGridLayout()
        btns = [('Distancia (2 puntos)', 'DIST'), ('Ángulo de línea', 'MEASUREGEOM'), ('Coordenadas de punto', 'ID'),
                ('Área', 'AREA')]
        for i, (t, c) in enumerate(btns):
            b = QPushButton(t)
            b.clicked.connect(lambda _=False, c=c: (self.engine.run_command(c), self.plugin.canvas.setFocus()))
            g.addWidget(b, i // 2, i % 2)
        self.lay.addLayout(g)
        row = QHBoxLayout()
        for t, factor in (('m → mm', 1000.0), ('mm → m', 0.001), ('pies → m', 0.3048), ('m → pies', 1 / 0.3048)):
            b = QPushButton(t)
            b.clicked.connect(lambda _=False, f=factor, t=t: self._conv(f, t))
            row.addWidget(b)
        self.lay.addLayout(row)
        self.last = None

    def _calc(self):
        from ..engine.inputparse import parse_number
        names = self.engine._param_names()
        v = parse_number(self.expr.text(), names)
        if v is None:
            self.out.insertItem(0, '%s  →  expresión no válida' % self.expr.text())
            return
        self.last = v
        self.out.insertItem(0, '%s = %s' % (self.expr.text(), G.fmt(v, 8)))
        self.expr.setText(G.fmt(v, 8))
        self.expr.selectAll()

    def _conv(self, f, label):
        if self.last is None:
            self._calc()
        if self.last is not None:
            self.last *= f
            self.out.insertItem(0, '%s: %s' % (label, G.fmt(self.last, 8)))
            self.expr.setText(G.fmt(self.last, 8))


# ====================================================================== tutorial
from .lessons import LESSONS  # noqa: E402

_XY = re.compile(r'(?<![@\w.])(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)')


def shift_script(text, bx, by):
    """Traslada las coordenadas absolutas «x,y» de un guion (las relativas @dx,dy no cambian)."""
    return _XY.sub(lambda m: '%s,%s' % (G.fmt(float(m.group(1)) + bx, 4), G.fmt(float(m.group(2)) + by, 4)), text)


class Tutorial(_Dock):
    """Curso guiado: lo básico y «Ahorrar tiempo» (copias, matrices, áreas, automatización) «Vivienda y estructura» y «Textos y materiales», con ejercicios
    que se dibujan solos en una zona libre del dibujo."""

    def __init__(self, plugin, parent=None):
        super().__init__('Tutorial: de AutoCAD a QPlans-CAD', 'QPlansCADTutorial', plugin, parent)
        self.i = 0
        self.pick = QComboBox()
        self.pick.setToolTip('Elija una lección')
        self._rows = []                 # fila del combo -> índice de lección (los capítulos no son lecciones)
        chapter = None
        for n, L in enumerate(LESSONS):
            if L['chapter'] != chapter:
                chapter = L['chapter']
                self.pick.addItem('── %s ──' % chapter)
                item = self.pick.model().item(self.pick.count() - 1)
                item.setEnabled(False)
                self._rows.append(None)
            self.pick.addItem(L['title'])
            self._rows.append(n)
        self.pick.currentIndexChanged.connect(self._picked)
        self.lay.addWidget(self.pick)
        self.title = QLabel()
        self.title.setStyleSheet('font-size: 12pt; font-weight: bold;')
        self.title.setWordWrap(True)
        self.lay.addWidget(self.title)
        self.count = QLabel()
        self.count.setStyleSheet('color: #9fb0c0;')
        self.lay.addWidget(self.count)
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        self.lay.addWidget(self.text)
        self.prepb = QPushButton('Preparar ejercicio')
        self.prepb.setToolTip('Dibuja la figura de práctica de esta lección en una zona libre del dibujo y la encuadra')
        self.prepb.clicked.connect(self._prepare)
        self.lay.addWidget(self.prepb)
        row = QHBoxLayout()
        self.prev = QPushButton('◀ Anterior')
        self.prev.clicked.connect(lambda: self.go(self.i - 1))
        self.tryb = QPushButton('Probar')
        self.tryb.clicked.connect(self._try)
        self.next = QPushButton('Siguiente ▶')
        self.next.clicked.connect(lambda: self.go(self.i + 1))
        for b in (self.prev, self.tryb, self.next):
            row.addWidget(b)
        self.lay.addLayout(row)
        start = 0
        try:
            from qgis.core import QgsSettings
            start = int(QgsSettings().value('qplans_cad/tutorial_lesson', 0))
        except Exception:
            ignorado('ui.docks.tutorial')
        self.go(start)

    def go(self, i):
        self.i = max(0, min(len(LESSONS) - 1, i))
        L = LESSONS[self.i]
        self.title.setText(L['title'])
        self.count.setText('%s · lección %d de %d' % (L['chapter'], self.i + 1, len(LESSONS)))
        self.text.setHtml(L['html'])
        self.prev.setEnabled(self.i > 0)
        self.next.setEnabled(self.i < len(LESSONS) - 1)
        self.tryb.setText('Probar %s' % L['cmd'])
        self.prepb.setVisible(bool(L.get('prep')))
        row = self._rows.index(self.i)
        if self.pick.currentIndex() != row:
            self.pick.blockSignals(True)
            self.pick.setCurrentIndex(row)
            self.pick.blockSignals(False)
        try:
            from qgis.core import QgsSettings
            QgsSettings().setValue('qplans_cad/tutorial_lesson', self.i)
        except Exception:
            ignorado('ui.docks.tutorial')

    def _picked(self, row):
        n = self._rows[row] if 0 <= row < len(self._rows) else None
        if n is not None:
            self.go(n)

    def _try(self):
        if not self.plugin.active():
            self.plugin.activate()
        self.engine.run_command(LESSONS[self.i]['cmd'])
        self.plugin.canvas.setFocus()

    def _prepare(self):
        """Dibuja el ejercicio a la derecha de lo que ya hay (nunca encima) y encuadra esa zona."""
        prep = LESSONS[self.i].get('prep')
        if not prep:
            return
        if not self.plugin.active():
            self.plugin.activate()
        doc = self.engine.doc
        if doc is None:
            self.plugin.message('Primero cree un dibujo (NUEVO) o abra uno (ABRE); luego pulse Preparar ejercicio.')
            return
        if self.engine.gen is not None:
            self.engine.cancel()
        x0, y0, x1, y1 = prep['box']
        ext = doc.extent()
        # cada ejercicio reserva su zona entera (también lo que el alumno pondrá después, como una tabla)
        right = getattr(self, '_reserved', {}).get(id(doc))
        if ext.isNull() and right is None:
            bx, by = -x0, -y0
        else:
            xmax = max(v for v in (None if ext.isNull() else ext.xMaximum(), right) if v is not None)
            bx = math.ceil(xmax + 10 - x0)
            by = math.floor((0.0 if ext.isNull() else ext.yMinimum()) - y0)
        self._reserved = getattr(self, '_reserved', {})
        self._reserved[id(doc)] = bx + x1
        self.engine.selection = []
        self.engine.selectionChanged.emit()
        self.plugin.zoom_to_rect(x0 + bx, y0 + by, x1 + bx, y1 + by)
        if prep.get('file'):
            name, text = prep['file']
            path = os.path.join(self.plugin.default_folder(), name)
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(shift_script(text, bx, by))
                self.plugin.message('Guion de ejemplo guardado en: %s' % path)
            except OSError as ex:
                self.plugin.message('No se pudo guardar el guion de ejemplo: %s' % ex)
        if prep.get('scr'):
            self.engine.run_script(shift_script(prep['scr'], bx, by))
        self.plugin.message('Ejercicio «%s» listo. Siga los pasos del tutorial.' % LESSONS[self.i]['title'])
        self.plugin.canvas.setFocus()
