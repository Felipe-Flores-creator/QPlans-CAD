"""Herramientas: guiones, grabadora de acciones, Python, normas CAD y ayuda."""
import json
import os
import runpy

from . import command, alias, COMMANDS, FULL, PARTIAL, INFO, QGIS, STATUS_LABEL
from ._util import is_kw, ensure
from ..engine.requests import GetPoint, GetNumber, GetKeyword, GetString, Wait


# ------------------------------------------------------------------ guiones
@command('SCRIPT', ['SCR', 'GUION', 'GUIÓN'], undo=False, needs_doc=False, repeatable=False, es='GUIÓN',
         note='Ejecuta un archivo .scr: cada espacio o salto de línea es un Intro, como en AutoCAD. ";" inicia un comentario.')
def SCRIPT(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getOpenFileName(ctx.dialog_parent(), 'Seleccionar archivo de guion', ctx.engine.plugin.default_folder(),
                                          'Guion (*.scr *.txt)')
    if path:
        run_script_file(ctx, path)


def run_script_file(ctx, path):
    with open(path, encoding='utf-8', errors='replace') as f:
        text = f.read()
    ctx.engine.last_script = path
    ctx.engine.run_script(text)


@command('RSCRIPT', ['REPETIRGUION'], undo=False, needs_doc=False, repeatable=False, es='REPETIRGUIÓN',
         note='Escrito al final de un guion, lo vuelve a empezar (Esc para detenerlo).')
def RSCRIPT(ctx):
    p = getattr(ctx.engine, 'last_script', None)
    if p and os.path.exists(p):
        run_script_file(ctx, p)
    else:
        ctx.msg('No hay ningún guion en ejecución.')


@command('DELAY', ['RETARDO'], undo=False, needs_doc=False, repeatable=False, es='RETARDO')
def DELAY(ctx):
    ms = yield GetNumber('Indique el retardo (en milisegundos)', integer=True, minimum=0)
    yield Wait(min(int(ms or 0), 32767))


@command('RESUME', ['REANUDAR'], undo=False, needs_doc=False, es='REANUDAR')
def RESUME(ctx):
    ctx.msg('Para reanudar un guion interrumpido ejecútelo de nuevo con SCRIPT.')


@command('TEXTSCR', ['HISTORIAL', 'COMMANDHISTORY'], undo=False, needs_doc=False, es='HISTORIAL', note='F2')
def TEXTSCR(ctx):
    ctx.engine.plugin.show_history()


# ------------------------------------------------------------------ grabadora de acciones
@command('ACTRECORD', ['GRABARACCION', 'GRABARACCIÓN'], undo=False, needs_doc=False, repeatable=False, es='GRABARACCIÓN',
         note='Graba comandos, puntos y valores. ACTSTOP termina y guarda la macro con nombre.')
def ACTRECORD(ctx):
    ctx.engine.recording = []
    ctx.msg('Grabando acciones... (ACTSTOP para terminar)')
    ctx.engine.plugin.set_recording_flag(True)


@command('ACTSTOP', ['DETENERACCION', 'DETENERACCIÓN'], undo=False, needs_doc=False, repeatable=False, es='DETENERACCIÓN')
def ACTSTOP(ctx):
    rec = ctx.engine.recording
    ctx.engine.recording = None
    ctx.engine.plugin.set_recording_flag(False)
    if not rec:
        ctx.msg('No se grabó nada.')
        return
    name = yield GetString('Nombre de la macro de acciones', default='Macro%d' % (len(_macros(ctx)) + 1))
    if not name:
        return
    lines = []
    for kind, v in rec:
        lines.append(v if kind == 'cmd' else (v if v else ''))
    m = _macros(ctx)
    m[name] = lines
    ctx.engine.settings.s.setValue('qplaner_cad/MACROS', json.dumps(m))
    ctx.msg('Macro "%s" guardada (%d pasos). Ejecútela con ACTPLAY.' % (name, len(lines)))


def _macros(ctx):
    try:
        return json.loads(ctx.engine.settings.s.value('qplaner_cad/MACROS', '{}') or '{}')
    except ValueError:
        return {}


@command('ACTPLAY', ['REPRODUCIRACCION', 'REPRODUCIRACCIÓN', 'ACTMANAGER'], undo=False, needs_doc=False, repeatable=False,
         es='REPRODUCIRACCIÓN', note='Ejecuta una macro grabada. Opción Suprimir y Exportar a .scr.')
def ACTPLAY(ctx):
    m = _macros(ctx)
    ensure(m, 'No hay macros grabadas (ACTRECORD).')
    ctx.msg('Macros: ' + ', '.join(sorted(m)))
    k = yield GetKeyword('Opción', options=['Reproducir', 'Suprimir', 'Exportar'], default='Reproducir')
    name = yield GetString('Nombre de la macro', default=sorted(m)[0])
    ensure(name in m, 'No existe la macro "%s".' % name)
    if str(k) == 'SUPRIMIR':
        m.pop(name)
        ctx.engine.settings.s.setValue('qplaner_cad/MACROS', json.dumps(m))
        return
    text = '\n'.join(m[name]) + '\n'
    if str(k) == 'EXPORTAR':
        from qgis.PyQt.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(ctx.dialog_parent(), 'Exportar como guion', name + '.scr', 'Guion (*.scr)')
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
        return
    ctx.engine.run_script(text)


@command('ACTUSERMESSAGE', ['MENSAJEACCION'], undo=False, needs_doc=False, es='MENSAJEACCIÓN')
def ACTUSERMESSAGE(ctx):
    t = yield GetString('Mensaje', spaces=True)
    if ctx.engine.recording is not None and t:
        ctx.engine.recording.append(('cmd', '; ' + t))


# ------------------------------------------------------------------ programación
@command('APPLOAD', ['AP', 'CARGAAPL'], undo=False, needs_doc=False, es='CARGAAPL',
         note='Carga un archivo Python (.py). Puede registrar comandos nuevos con el decorador @command de QPlaner-CAD.')
def APPLOAD(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getOpenFileName(ctx.dialog_parent(), 'Cargar aplicación', ctx.engine.plugin.default_folder(),
                                          'Python (*.py)')
    if not path:
        return
    before = set(COMMANDS)
    from ..engine import requests as R
    names = {'command': command, 'iface': ctx.iface, 'engine': ctx.engine}
    for n in ('GetPoint', 'GetCorner', 'GetDist', 'GetAngle', 'GetNumber', 'GetString', 'GetKeyword', 'Kw'):
        names[n] = getattr(R, n)
    runpy.run_path(path, init_globals=names)
    ctx.engine.plugin.reload_commands()
    new = sorted(set(COMMANDS) - before)
    ctx.msg('%s cargado. Comandos nuevos: %s' % (os.path.basename(path), ', '.join(new) or '(ninguno)'))


@command('VLISP', ['VLIDE', 'VBAIDE', 'VBARUN', 'VBAMAN', 'NETLOAD', 'PYTHON', 'CONSOLA'], status=QGIS, undo=False, needs_doc=False,
         es='CONSOLA', note='AutoLISP, VBA y .NET se sustituyen por Python: abre la consola de Python de QGIS. '
                            'Desde ella: qpc = qgis.utils.plugins["qplaner_cad"]; qpc.engine.run_command("LINE").')
def VLISP(ctx):
    try:
        ctx.iface.actionShowPythonDialog().trigger()
    except Exception:
        ctx.msg('Abra la consola desde Complementos > Consola de Python.')
    ctx.msg('En la consola: qpc = qgis.utils.plugins["qplaner_cad"]  y  qpc.engine.run_script("LINE 0,0 100,0\\n\\n")')


# ------------------------------------------------------------------ normas CAD
def _load_standard(ctx, path):
    """Copia de las capas y ajustes del dibujo de normas (el archivo se cierra enseguida)."""
    from ..core.document import CadDocument
    with CadDocument.reading(path) as std:
        return _StdSnapshot(std.meta)


class _StdSnapshot:
    def __init__(self, meta):
        import copy
        self.meta = copy.deepcopy(meta)

    def cad_layers(self):
        return self.meta.get('capas', [])

    def cad_layer(self, name):
        return next((l for l in self.cad_layers() if l.get('nombre') == name), None)


@command('STANDARDS', ['NORMAS'], undo=True, es='NORMAS', note='Asocia un dibujo de normas (.gpkg) con capas, estilos y tipos de línea de referencia.')
def STANDARDS(ctx):
    from qgis.PyQt.QtWidgets import QFileDialog
    path, _ = QFileDialog.getOpenFileName(ctx.dialog_parent(), 'Archivo de normas', ctx.engine.plugin.default_folder(),
                                          'Dibujo QPlaner-CAD (*.gpkg)')
    if path:
        ctx.doc.set_meta('normas', path)
        ctx.msg('Normas asociadas: %s. Compruebe con CHECKSTANDARDS.' % path)


@command('CHECKSTANDARDS', ['COMPROBARNORMAS'], es='COMPROBARNORMAS',
         note='Compara capas (color, tipo de línea, grosor), estilos de texto y tipos de línea con las normas; ofrece corregir.')
def CHECKSTANDARDS(ctx):
    path = ctx.doc.meta.get('normas')
    ensure(path and os.path.exists(path), 'No hay normas asociadas: use STANDARDS.')
    std = _load_standard(ctx, path)
    ref = {l['nombre'].lower(): l for l in std.cad_layers()}
    problems = []
    for l in ctx.doc.cad_layers():
        r = ref.get(l['nombre'].lower())
        if r is None:
            problems.append(('capa', l['nombre'], 'no existe en las normas'))
            continue
        for k in ('color', 'tipo_linea', 'grosor'):
            if str(l.get(k)) != str(r.get(k)):
                problems.append(('prop', l['nombre'], '%s %s (norma: %s)' % (k, l.get(k), r.get(k))))
    for k in ('estilos_texto', 'tipos_linea'):
        for n in (ctx.doc.meta.get(k) or {}):
            if n not in (std.meta.get(k) or {}):
                problems.append(('otro', n, '%s no normalizado' % k))
    for p in problems:
        ctx.msg('  %s: %s' % (p[1], p[2]))
    ctx.msg('%d problemas encontrados.' % len(problems))
    if any(p[0] == 'prop' for p in problems):
        k = yield GetKeyword('¿Corregir las propiedades de capa según las normas?', options=['Sí', 'No'], default='Sí')
        if str(k).startswith('S'):
            for kind, name, _ in problems:
                if kind == 'prop':
                    r = ref[name.lower()]
                    ctx.doc.update_layer(name, color=r['color'], tipo_linea=r['tipo_linea'], grosor=r['grosor'])


@command('LAYTRANS', ['TRADUCTORCAPAS'], es='TRADUCTORCAPAS',
         note='Traduce capas a otras (por ejemplo de la norma de un cliente a la propia): pares origen=destino.')
def LAYTRANS(ctx):
    ctx.msg('Capas del dibujo: ' + ', '.join(l['nombre'] for l in ctx.doc.cad_layers()))
    t = yield GetString('Pares origen=destino separados por comas (ej. MUROS=A-WALL,COTAS=A-DIMS)', spaces=True)
    if not t:
        return
    pairs = dict(x.split('=', 1) for x in t.split(',') if '=' in x)
    pairs = {k.strip(): v.strip() for k, v in pairs.items()}
    n = 0
    for v in pairs.values():
        ctx.doc.ensure_layer(v)
    for e in list(ctx.doc.entities(visible_only=False)):
        if e.a['capa'] in pairs:
            ctx.update(e, None, capa=pairs[e.a['capa']])
            n += 1
    ctx.doc.set_meta('capas', [l for l in ctx.doc.cad_layers() if l['nombre'] not in pairs or l['nombre'] == '0'])
    ctx.msg('%d objetos traducidos.' % n)


# ------------------------------------------------------------------ ayuda
@command('HELP', ['AYUDA', '?', 'APRENDER'], undo=False, needs_doc=False, repeatable=False, es='AYUDA',
         note='F1. Busca en la guía de AutoCAD (la del PDF) y dice cómo se hace cada cosa en QPlaner-CAD.')
def HELP(ctx):
    word = (ctx.args or '').strip()
    if not word and ctx.engine.plugin.last_command_for_help():
        word = ctx.engine.plugin.last_command_for_help()
    ctx.engine.plugin.show_help(word)


@command('ABOUT', ['ACERCADE'], undo=False, needs_doc=False, es='ACERCADE')
def ABOUT(ctx):
    counts = {}
    for c in COMMANDS.values():
        counts[c.status] = counts.get(c.status, 0) + 1
    ctx.msg('QPlaner-CAD: AutoCAD para aprender, sobre QGIS. %d comandos: %s.' % (
        len(COMMANDS), ', '.join('%s %d' % (STATUS_LABEL[k], v) for k, v in counts.items())))


@command('PDFGUIDE', ['GUIAPDF', 'GUÍAPDF', 'MANUAL'], undo=False, needs_doc=False, es='GUÍAPDF',
         note='Abre la guía explicada de AutoCAD en PDF incluida con el complemento.')
def PDFGUIDE(ctx):
    from qgis.PyQt.QtGui import QDesktopServices
    from qgis.PyQt.QtCore import QUrl
    p = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'Guia_comandos_CAD.pdf')
    QDesktopServices.openUrl(QUrl.fromLocalFile(p))


@command('TUTORIAL', ['PRACTICA', 'PRÁCTICA', 'EJERCICIOS'], undo=False, needs_doc=False, es='PRÁCTICA',
         note='Ejercicios guiados que se resuelven igual que en AutoCAD.')
def TUTORIAL(ctx):
    ctx.engine.plugin.show_tutorial()
