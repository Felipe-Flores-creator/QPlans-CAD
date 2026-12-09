"""Catálogo de herramientas de AutoCAD leído de data/guia.txt (la guía en PDF).

Formato del archivo:
    # Sección
    > texto de introducción
    ## Subsección
    Nombre | COMANDO (ALIAS, Ctrl+X) / OTRO | Explicación
Cada fila se convierte en una entrada; de la columna central se sacan los
comandos, los alias y los atajos de teclado. La cinta de opciones, la ayuda
y los comandos "solo referencia" se generan a partir de este catálogo, así
nada de la guía queda fuera del complemento.
"""
import os
import re

HERE = os.path.dirname(os.path.dirname(__file__))
GUIDE = os.path.join(HERE, 'data', 'guia.txt')

_CMD = re.compile(r'^-?[A-Z0-9][A-Z0-9_\-.]*$')
_KEY = re.compile(r'(Ctrl|Shift|Mayús|Alt|Esc|Supr)\b|^F\d{1,2}$', re.I)


class Entry:
    __slots__ = ('section', 'subsection', 'name', 'raw', 'commands', 'aliases', 'keys', 'text', 'kind', 'number')

    def __init__(self, section, subsection, name, raw, text, number):
        self.section = section
        self.subsection = subsection
        self.name = name
        self.raw = raw
        self.text = text
        self.number = number
        self.commands = []
        self.aliases = []
        self.keys = []
        self.kind = 'command'

    @property
    def main(self):
        return self.commands[0] if self.commands else None

    def __repr__(self):
        return '<Entry %s %s>' % (self.name, self.commands)


def _parse_center(raw):
    cmds, aliases, keys = [], [], []
    if raw.strip() in ('—', '-', ''):
        return cmds, aliases, keys
    # contenido entre paréntesis: alias o atajos
    for par in re.findall(r'\(([^)]*)\)', raw):
        for tok in re.split(r'[,/]| o ', par):
            tok = tok.strip()
            if not tok:
                continue
            if _KEY.search(tok) or '+' in tok:
                keys.append(tok)
            elif _CMD.match(tok):
                aliases.append(tok)
    rest = re.sub(r'\([^)]*\)', '', raw)
    for tok in re.split(r'\s*/\s*|,\s*', rest):
        tok = tok.strip()
        if not tok:
            continue
        if _KEY.search(tok) and not _CMD.match(tok):
            keys.append(tok)
        elif _CMD.match(tok):
            cmds.append(tok)
    return cmds, aliases, keys


def load(path=GUIDE):
    entries = []
    sections = []
    intros = {}
    sec = sub = ''
    if not os.path.exists(path):
        return entries, sections, intros
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            if line.startswith('## '):
                sub = line[3:].strip()
                continue
            if line.startswith('# '):
                sec = line[2:].strip()
                sub = ''
                sections.append(sec)
                continue
            if line.startswith('> '):
                intros.setdefault(sec, []).append(line[2:])
                continue
            if '|' not in line:
                continue
            parts = [p.strip() for p in line.split('|')]
            if len(parts) < 3:
                continue
            name, raw, text = parts[0], parts[1], '|'.join(parts[2:]).strip()
            num = re.match(r'^(\d+)\.', sec)
            e = Entry(sec, sub, name, raw, text, int(num.group(1)) if num else 0)
            n = e.number
            if n == 12 and sub.startswith('Referencias'):
                e.kind = 'osnap'
                e.commands = [t.strip() for t in raw.split('/') if t.strip()]
            elif n == 12 and sub.startswith('Entrada'):
                e.kind = 'coord'
            elif n == 13 and raw.strip() in ('—',):
                e.kind = 'select'
            elif n == 13 and not raw.startswith(('FILTER', 'PICK')):
                e.kind = 'select'
                e.aliases = [t.split()[0] for t in raw.split('/') if t.strip()]
            elif n == 24:
                e.kind = 'key'
                e.keys = [name]
                e.commands = [raw] if _CMD.match(raw) else []
            elif n == 25:
                e.kind = 'sysvar'
                e.commands = [t.strip() for t in name.split('/') if t.strip()]
            elif n == 15:
                e.kind = 'option'
                e.commands, e.aliases, e.keys = _parse_center(raw)
            else:
                e.commands, e.aliases, e.keys = _parse_center(raw)
                if not e.commands:
                    e.kind = 'concept'
            entries.append(e)
    return entries, sections, intros


_CACHE = None


def catalog():
    global _CACHE
    if _CACHE is None:
        _CACHE = load()
    return _CACHE


def find(word):
    """Entradas cuyo comando, alias o nombre coincide con la palabra."""
    w = (word or '').strip().upper()
    out = []
    for e in catalog()[0]:
        if w in e.commands or w in e.aliases or w == e.name.upper():
            out.append(e)
    return out


def search(text, limit=40):
    from ..engine.requests import plain
    t = plain(text)
    words = [x for x in t.split() if x]
    res = []
    for e in catalog()[0]:
        hay = plain(' '.join([e.name, e.raw, e.text, e.section, e.subsection]))
        if all(w in hay for w in words):
            score = (0 if any(w in plain(e.name) for w in words) else 1, e.number)
            res.append((score, e))
    res.sort(key=lambda x: x[0])
    return [e for _, e in res[:limit]]
