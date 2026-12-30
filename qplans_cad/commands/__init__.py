"""Registro de comandos.

Cada comando se declara con el decorador @command indicando su nombre en
inglés (el que usa AutoCAD), sus alias y cuánto se parece a AutoCAD:

    COMPLETO  funciona como en AutoCAD
    PARCIAL   funciona, con menos opciones (se explica en `note`)
    QGIS      se resuelve con la herramienta equivalente de QGIS
    INFO      solo explica qué hace en AutoCAD y cómo lograrlo en QGIS
"""
FULL, PARTIAL, QGIS, INFO = 'completo', 'parcial', 'qgis', 'info'
STATUS_LABEL = {FULL: 'Completo', PARTIAL: 'Parcial', QGIS: 'Equivalente QGIS', INFO: 'Solo referencia'}

COMMANDS = {}


class CommandDef:
    def __init__(self, name, func, aliases, status, note, undo, needs_doc, repeatable, spanish):
        self.name = name
        self.func = func
        self.aliases = list(aliases)
        self.status = status
        self.note = note
        self.undo = undo
        self.needs_doc = needs_doc
        self.repeatable = repeatable
        self.spanish = spanish
        self.symbol = None          # 'muro' / 'libre' si coloca un símbolo con clics seguidos


def command(name, aliases=(), status=FULL, note='', undo=True, needs_doc=True, repeatable=True, es=''):
    """Decorador que registra un comando."""
    def deco(func):
        COMMANDS[name] = CommandDef(name, func, aliases, status, note, undo, needs_doc, repeatable, es)
        return func
    return deco


def alias(name, target, status=None, note=None):
    """Registra `name` como otro nombre de un comando ya existente."""
    base = COMMANDS[target]
    COMMANDS[name] = CommandDef(name, base.func, [], status or base.status, note if note is not None else base.note,
                                base.undo, base.needs_doc, base.repeatable, base.spanish)


def load_all():
    """Importa todos los módulos de comandos (registran sus comandos al importarse)."""
    from . import (draw, modify, annotate, dims, layers, blocks, inquiry, view, files, output,  # noqa: F401
                   settingscmds, param, solids, express, tools, grips, info, urban, networks, justcut, profile, dimassoc, annoscale, hatchassoc, arrayassoc, smooth,
                   walls, openings, dwelling, dwelling_symbols, structure, layertemplate, autodim)
    from ..core.document import CadDocument
    if dimassoc.on_commit not in CadDocument.commit_hooks:
        CadDocument.commit_hooks.append(dimassoc.on_commit)
    if arrayassoc.on_commit not in CadDocument.commit_hooks:
        CadDocument.commit_hooks.insert(0, arrayassoc.on_commit)     # primero: las copias nuevas pasan por los demás
    if walls.on_commit not in CadDocument.commit_hooks:
        # después de las matrices y antes de cotas, sombreados y campos, que así ven los muros ya limpios
        CadDocument.commit_hooks.insert(1, walls.on_commit)
    if hatchassoc.on_commit not in CadDocument.commit_hooks:
        CadDocument.commit_hooks.append(hatchassoc.on_commit)
    if annotate.on_commit not in CadDocument.commit_hooks:
        CadDocument.commit_hooks.append(annotate.on_commit)        # al final: los campos ven los contornos ya rehechos
    if openings.on_commit not in CadDocument.commit_hooks:
        CadDocument.commit_hooks.append(openings.on_commit)        # cuadro de puertas y ventanas al día
    return COMMANDS


# Alias que significan cosas distintas en AutoCAD en inglés y en español.
# Se resuelven según el ajuste LANG_ALIASES (ingles, espanol o ambos -> inglés).
ALIAS_CONFLICTS = {'POL': {'en': 'POLYGON', 'es': 'PLINE'}, 'H': {'en': 'HATCH', 'es': 'UNDO'}}


def build_alias_map(lang='ambos', user=None):
    amap = {}
    for name, c in COMMANDS.items():
        for a in c.aliases:
            amap.setdefault(a.upper(), name)
        if c.spanish:
            from ..engine.requests import plain
            for s in {c.spanish.upper(), plain(c.spanish)}:
                if s not in COMMANDS:
                    amap.setdefault(s, name)
    for a, opts in ALIAS_CONFLICTS.items():
        amap[a] = opts['es'] if lang == 'espanol' else opts['en']
    for a, target in (user or {}).items():
        if target.upper() in COMMANDS:
            amap[a.upper()] = target.upper()
    return amap
