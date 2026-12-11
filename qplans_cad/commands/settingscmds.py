"""Ajustes: OPCIONES, PARAMSDIB, REFENT, REJILLA, FORZCURSOR, ORTO, POLAR, LÍMITES, alias..."""
from . import command, alias, FULL, PARTIAL, INFO, QGIS
from ._util import is_kw
from ..core.settings import OSNAP_BITS
from ..engine.requests import GetPoint, GetNumber, GetKeyword, GetString, GetDist, GetAngle
from ..core.log import ignorado


def _toggle(ctx, name, label):
    v = ctx.settings.toggle(name)
    ctx.msg('<%s %s>' % (label, 'act' if v else 'des'))
    ctx.engine.plugin.apply_settings()


@command('OPTIONS', ['OP', 'OPCIONES', 'PREFERENCES', 'CONFIG'], undo=False, needs_doc=False, es='OPCIONES',
         note='Visualización (colores, mira, fondo), Abrir y guardar, Selección (cuadro, pinzamientos), Dibujo (AutoSnap), '
              'Perfil (alias en español, inglés o ambos) y ruta de ODA File Converter.')
def OPTIONS(ctx):
    from ..ui.dialogs import OptionsDialog
    dlg = OptionsDialog(ctx.dialog_parent(), ctx.settings, ctx.doc)
    if dlg.run():
        ctx.engine.plugin.apply_settings()
        if ctx.doc:
            ctx.doc.dirty_style = True
            ctx.doc.refresh()


@command('DSETTINGS', ['DS', 'PARAMSDIB', 'SE', 'DDRMODES', 'OSNAP', 'OS', 'REFENT', 'DDOSNAP'], undo=False, needs_doc=False,
         es='PARAMSDIB', note='Resolución y rejilla, rastreo polar, referencia a objetos, entrada dinámica y ciclo de selección.')
def DSETTINGS(ctx):
    from ..ui.dialogs import DraftingDialog
    dlg = DraftingDialog(ctx.dialog_parent(), ctx.settings)
    if dlg.run():
        ctx.engine.plugin.apply_settings()


@command('-OSNAP', ['-REFENT', '-OS'], undo=False, needs_doc=False, es='-REFENT',
         note='Escriba los modos separados por comas: FIN,MED,CEN,INT... o NIN para ninguno.')
def OSNAP_CMD(ctx):
    names = {'FIN': 'END', 'END': 'END', 'MED': 'MID', 'MID': 'MID', 'CEN': 'CEN', 'NOD': 'NOD', 'PUN': 'NOD',
             'CUA': 'QUA', 'QUA': 'QUA', 'INT': 'INT', 'INS': 'INS', 'PER': 'PER', 'TAN': 'TAN', 'CER': 'NEA',
             'NEA': 'NEA', 'GCE': 'GCE', 'APP': 'APP', 'FIC': 'APP', 'EXT': 'EXT', 'PAR': 'PAR'}
    cur = int(ctx.settings.get('OSMODE'))
    on = [c for c, b, _ in OSNAP_BITS if cur & b]
    v = yield GetString('Lista de modos de referencia actual: %s. Indique lista de modos' % ','.join(on), default=','.join(on))
    if v is None:
        return
    if v.strip().upper() in ('NIN', 'NONE', 'NINGUNO'):
        ctx.settings.set('OSMODE', 0)
    else:
        bits = dict((c, b) for c, b, _ in OSNAP_BITS)
        m = 0
        for t in v.replace(' ', '').upper().split(','):
            c = names.get(t[:3])
            if c:
                m |= bits[c]
        ctx.settings.set('OSMODE', m)
    ctx.engine.plugin.apply_settings()


@command('OSNAPTOGGLE', ['REFENTACT'], undo=False, needs_doc=False, es='REFENTACT', note='F3')
def OSNAPTOGGLE(ctx):
    _toggle(ctx, 'OSMODE_ON', 'Refent')


@command('GRID', ['REJILLA', 'GRIDMODE'], undo=False, es='REJILLA', note='F7. Act/Des, separación, Mayores, Límites.')
def GRID(ctx):
    v = yield GetDist('Precise intervalo de rejilla (X) o', options=['ACT', 'DES', 'Forzcursor', 'Mayor', 'aDaptativa', 'Límites'],
                      default=float(ctx.settings.get('GRIDUNIT_X')))
    if is_kw(v, 'ACT'):
        ctx.settings.set('GRIDMODE', True)
    elif is_kw(v, 'DES'):
        ctx.settings.set('GRIDMODE', False)
    elif is_kw(v, 'FORZCURSOR'):
        ctx.settings.set('GRIDUNIT_X', ctx.settings.get('SNAPUNIT_X'))
        ctx.settings.set('GRIDUNIT_Y', ctx.settings.get('SNAPUNIT_Y'))
    elif is_kw(v, 'MAYOR'):
        n = yield GetNumber('Indique número de líneas de rejilla por línea mayor', integer=True, minimum=1,
                            default=int(ctx.settings.get('GRIDMAJOR')))
        ctx.settings.set('GRIDMAJOR', n)
    elif is_kw(v, 'LÍMITES'):
        k = yield GetKeyword('¿Mostrar rejilla más allá de los límites?', options=['Sí', 'No'], default='Sí')
        ctx.settings.set('GRIDDISPLAY', 1 if str(k).startswith('S') else 0)
    elif is_kw(v, 'ADAPTATIVA'):
        ctx.msg('La rejilla siempre es adaptativa: se aclara al alejar el zoom.')
    elif isinstance(v, float) and v > 0:
        ctx.settings.set('GRIDUNIT_X', v)
        ctx.settings.set('GRIDUNIT_Y', v)
        ctx.settings.set('GRIDMODE', True)
    ctx.engine.plugin.apply_settings()


@command('GRIDTOGGLE', ['REJILLAACT'], undo=False, needs_doc=False, es='REJILLAACT', note='F7 o Ctrl+G')
def GRIDTOGGLE(ctx):
    _toggle(ctx, 'GRIDMODE', 'Rejilla')


@command('SNAP', ['SN', 'FORZCURSOR', 'FORZC'], undo=False, es='FORZCURSOR', note='F9. Intervalo, Act/Des, Aspecto, Estilo (estándar/isométrico), Tipo (rejilla/polar).')
def SNAP(ctx):
    v = yield GetDist('Precise intervalo de resolución o', options=['ACT', 'DES', 'Aspecto', 'Estilo', 'Tipo'],
                      default=float(ctx.settings.get('SNAPUNIT_X')))
    if is_kw(v, 'ACT'):
        ctx.settings.set('SNAPMODE', True)
    elif is_kw(v, 'DES'):
        ctx.settings.set('SNAPMODE', False)
    elif is_kw(v, 'ASPECTO'):
        x = yield GetDist('Precise intervalo X', default=float(ctx.settings.get('SNAPUNIT_X')))
        y = yield GetDist('Precise intervalo Y', default=float(ctx.settings.get('SNAPUNIT_Y')))
        ctx.settings.set('SNAPUNIT_X', x)
        ctx.settings.set('SNAPUNIT_Y', y)
    elif is_kw(v, 'ESTILO'):
        k = yield GetKeyword('Indique estilo de forzcursor', options=['Estándar', 'Isométrico'], default='Estándar')
        ctx.settings.set('ISODRAFT', str(k).startswith('I'))
    elif is_kw(v, 'TIPO'):
        k = yield GetKeyword('Indique tipo de forzcursor', options=['Polar', 'Rejilla'], default='Rejilla')
        ctx.settings.set('SNAPTYPE', 1 if str(k) == 'POLAR' else 0)
    elif isinstance(v, float) and v > 0:
        ctx.settings.set('SNAPUNIT_X', v)
        ctx.settings.set('SNAPUNIT_Y', v)
        ctx.settings.set('SNAPMODE', True)
    ctx.engine.plugin.apply_settings()


@command('SNAPTOGGLE', ['FORZCURSORACT'], undo=False, needs_doc=False, es='FORZCURSORACT', note='F9 o Ctrl+B')
def SNAPTOGGLE(ctx):
    _toggle(ctx, 'SNAPMODE', 'Forzcursor')


@command('ORTHO', ['ORTO', 'ORTHOMODE'], undo=False, needs_doc=False, es='ORTO', note='F8 o Ctrl+L')
def ORTHO(ctx):
    _toggle(ctx, 'ORTHOMODE', 'Orto')


@command('POLAR', ['POLARMODE', 'RASTREOPOLAR'], undo=False, needs_doc=False, es='RASTREOPOLAR',
         note='F10 activa o desactiva; este comando también fija el ángulo incremental.')
def POLAR(ctx):
    v = yield GetNumber('Ángulo incremental de rastreo polar (grados) o Intro para alternar', allow_none=True,
                        options=['ACT', 'DES'])
    if v is None:
        _toggle(ctx, 'POLARMODE', 'Polar')
        return
    if is_kw(v, 'ACT', 'DES'):
        ctx.settings.set('POLARMODE', str(v) == 'ACT')
    else:
        ctx.settings.set('POLARANG', float(v))
        ctx.settings.set('POLARMODE', True)
    ctx.engine.plugin.apply_settings()


@command('OTRACK', ['RASTREOREF', 'AUTOTRACK'], undo=False, needs_doc=False, es='RASTREOREF', note='F11')
def OTRACK(ctx):
    _toggle(ctx, 'OTRACK', 'Rastreo de referencia a objetos')


@command('DYNMODE', ['ENTRADADINAMICA', 'DYNINPUT'], undo=False, needs_doc=False, es='ENTRADADINÁMICA', note='F12')
def DYNMODE(ctx):
    _toggle(ctx, 'DYNMODE', 'Entrada dinámica')


@command('ISODRAFT', ['ISOPLANE', 'ISOPLANO', 'ISODIBUJO'], undo=False, needs_doc=False, es='ISODIBUJO',
         note='F5 cambia de isoplano (Izquierda, Superior, Derecha); en modo isométrico Orto sigue los ejes a 30°, 90° y 150°.')
def ISODRAFT(ctx):
    if not ctx.settings.get('ISODRAFT'):
        ctx.settings.set('ISODRAFT', True)
        ctx.settings.set('ISOPLANE', 0)
    else:
        nxt = (int(ctx.settings.get('ISOPLANE', 0) or 0) + 1) % 4
        if nxt == 3:
            ctx.settings.set('ISODRAFT', False)
            ctx.settings.set('ISOPLANE', 0)
        else:
            ctx.settings.set('ISOPLANE', nxt)
    iso = ctx.settings.get('ISODRAFT')
    ctx.msg('<Isoplano %s>' % (['Izquierda', 'Superior', 'Derecha'][int(ctx.settings.get('ISOPLANE', 0) or 0)] if iso else 'desactivado'))
    ctx.engine.plugin.apply_settings()


@command('LWDISPLAY', ['MOSTRARGROSOR', 'LWT'], undo=False, es='MOSTRARGROSOR', note='Mostrar u ocultar grosores de línea.')
def LWDISPLAY(ctx):
    v = 0 if int(ctx.var('LWDISPLAY', 1)) else 1
    ctx.set_var('LWDISPLAY', v)
    ctx.doc.dirty_style = True
    ctx.msg('<Grosores %s>' % ('act' if v else 'des'))


@command('TRANSPARENCYDISPLAY', ['MOSTRARTRANSPARENCIA'], undo=False, es='MOSTRARTRANSPARENCIA')
def TRANSPARENCYDISPLAY(ctx):
    _toggle(ctx, 'TRANSPARENCYDISPLAY', 'Transparencia')
    ctx.doc.dirty_style = True


@command('SELECTIONCYCLING', ['CICLOSELECCION'], undo=False, needs_doc=False, es='CICLOSELECCIÓN', note='Ctrl+W')
def SELECTIONCYCLING(ctx):
    _toggle(ctx, 'SELECTIONCYCLING', 'Ciclo de selección')


@command('LIMITS', ['LIMITES', 'LÍMITES'], es='LÍMITES', note='Esquinas inferior izquierda y superior derecha; ZOOM Todo y la rejilla las usan.')
def LIMITS(ctx):
    lo = ctx.var('LIMMIN')
    p = yield GetPoint('Precise esquina inferior izquierda o', options=['ACT', 'DES'], default=tuple(lo))
    if is_kw(p, 'ACT', 'DES'):
        ctx.set_var('LIMCHECK', 1 if str(p) == 'ACT' else 0)
        return
    q = yield GetPoint('Precise esquina superior derecha', base=p, default=tuple(ctx.var('LIMMAX')))
    ctx.set_var('LIMMIN', [min(p[0], q[0]), min(p[1], q[1])])
    ctx.set_var('LIMMAX', [max(p[0], q[0]), max(p[1], q[1])])


@command('PICKBOX', ['CUADROSEL'], undo=False, needs_doc=False, es='CUADROSEL')
def PICKBOX(ctx):
    v = yield GetNumber('Tamaño del cuadro de selección en píxeles', integer=True, minimum=1, default=int(ctx.settings.get('PICKBOX')))
    ctx.settings.set('PICKBOX', v)
    ctx.engine.plugin.apply_settings()


@command('APERTURE', ['APERTURA'], undo=False, needs_doc=False, es='APERTURA')
def APERTURE(ctx):
    v = yield GetNumber('Tamaño de la apertura de referencia a objetos en píxeles', integer=True, minimum=1,
                        default=int(ctx.settings.get('APERTURE')))
    ctx.settings.set('APERTURE', v)
    ctx.settings.set('SNAPTOLMODE', 'px')
    ctx.engine.plugin.apply_settings()


def snap_tol_text(settings, doc=None):
    from ..core import units
    if str(settings.get('SNAPTOLMODE') or 'px') == 'dist':
        return units.fmt_len(float(settings.get('SNAPTOLDIST') or 0.5), doc)
    return '%d px' % int(settings.get('APERTURE') or 10)


@command('SNAPTOL', ['TOLSNAP', 'TOLREFENT', 'TOLERANCIASNAP'], undo=False, needs_doc=False, es='TOLSNAP',
         note='Activa el snap (referencia a objetos, F3) y fija su tolerancia: en píxeles de pantalla o como distancia '
              'real (por ejemplo 0.5 m). Mostrar dibuja el círculo de alcance junto al cursor; Apagar desactiva el snap.')
def SNAPTOL(ctx):
    st = ctx.settings
    ctx.msg('Snap %s · Tolerancia actual = %s · Círculo de alcance %s' % (
        'activado' if st.get('OSMODE_ON') else 'desactivado', snap_tol_text(st, ctx.doc),
        'visible' if st.get('APBOX') else 'oculto'))
    while True:
        k = yield GetKeyword('Tolerancia del snap', options=['Píxeles', 'Distancia', 'Mostrar', 'Apagar'],
                             default='Distancia' if str(st.get('SNAPTOLMODE')) == 'dist' else 'Píxeles', allow_none=True)
        if k is None:
            return
        if is_kw(k, 'PÍXELES', 'PIXELES'):
            v = yield GetNumber('Tolerancia en píxeles de pantalla (radio del alcance)', integer=True, minimum=1,
                                default=int(st.get('APERTURE') or 10))
            if v:
                st.set('APERTURE', int(v))
                st.set('SNAPTOLMODE', 'px')
            break
        if is_kw(k, 'DISTANCIA'):
            v = yield GetDist('Tolerancia como distancia real (se respeta con cualquier zoom)',
                              default=float(st.get('SNAPTOLDIST') or 0.5))
            if v:
                st.set('SNAPTOLDIST', abs(float(v)))
                st.set('SNAPTOLMODE', 'dist')
            break
        if is_kw(k, 'MOSTRAR'):
            st.set('APBOX', not st.get('APBOX'))
            ctx.msg('Círculo de alcance %s.' % ('visible' if st.get('APBOX') else 'oculto'))
            continue
        if is_kw(k, 'APAGAR'):
            st.set('OSMODE_ON', False)
            ctx.msg('Snap desactivado (F3 lo vuelve a activar).')
            ctx.engine.plugin.apply_settings()
            return
    st.set('OSMODE_ON', True)
    ctx.msg('Snap activado · Tolerancia = %s' % snap_tol_text(st, ctx.doc))
    ctx.engine.plugin.apply_settings()


@command('LENUNIT', ['UNIDADLONGITUD', 'UNIDADMEDIDA', 'UNIDADLARGO'], undo=False, es='UNIDADLONGITUD',
         note='Unidad en que se muestran y escriben las longitudes: milímetros, centímetros, metros (por defecto), '
              'kilómetros, pies o pulgadas. También se puede escribir la unidad junto al número: 2km, 15cm, 500m.')
def LENUNIT(ctx):
    from ..core import units
    cur = units.code(ctx.doc)
    names = [units.UNITS[c][2] for c in units.ORDER]
    ctx.msg('Unidad de longitud actual: %s (%s)' % (units.UNITS[cur][2], cur))
    arg = (ctx.args or '').strip()
    while True:
        if not arg:
            arg = yield GetString('Unidad para mostrar y escribir longitudes [%s] (o mm/cm/m/km/ft/in)' % '/'.join(names),
                                  default=units.UNITS[cur][2])
            if not arg:
                return
        new = _unit_from_text(arg)
        if new:
            break
        ctx.msg('Unidad no reconocida: %s' % arg)
        arg = ''
    ctx.set_var('LENUNIT', new)
    ctx.msg('Las longitudes se muestran y se escriben en %s (%s). Ejemplo: 1 %s = %s m.' % (
        units.UNITS[new][2].lower(), new, new, G_fmt(units.UNITS[new][0])))
    ctx.engine.plugin.refresh_ui()


def _unit_from_text(t):
    from ..core import units
    from ..engine.requests import plain
    t = (t or '').strip()
    if t.lower() in units.ALIASES:
        return units.ALIASES[t.lower()]
    for c in units.ORDER:
        if plain(units.UNITS[c][2]).startswith(plain(t)) and len(t) >= 2:
            return c
    return None


def G_fmt(v):
    from ..core import geom as G
    return G.fmt(v, 6)


@command('ALIASEDIT', ['EDITARALIAS', 'ACAD.PGP'], undo=False, needs_doc=False, es='EDITARALIAS',
         note='Alias propios (como acad.pgp). Se guardan en los ajustes de QGIS del usuario.')
def ALIASEDIT(ctx):
    from ..ui.dialogs import AliasDialog
    dlg = AliasDialog(ctx.dialog_parent(), ctx.settings.user_aliases(), sorted(ctx.engine.commands))
    if dlg.run():
        ctx.settings.set_user_aliases(dlg.aliases())
        ctx.engine.plugin.reload_aliases()
        ctx.msg('Alias actualizados.')


@command('REINIT', ['REINICIAR'], undo=False, needs_doc=False, es='REINICIAR', note='Vuelve a cargar alias y ajustes.')
def REINIT(ctx):
    ctx.engine.plugin.reload_aliases()
    ctx.engine.plugin.apply_settings()
    ctx.msg('Alias y ajustes recargados.')


@command('CUI', ['IUP', 'CUSTOMIZE', 'PERSONALIZAR', 'TOOLBAR', 'MENU', 'WORKSPACE', 'WSSAVE', 'WSCURRENT'],
         status=QGIS, undo=False, needs_doc=False, es='IUP',
         note='En QGIS: Configuración > Personalización de la interfaz y Ver > Barras de herramientas. Los atajos con '
              'Configuración > Atajos de teclado. QPlans-CAD guarda la posición de sus paneles con QGIS.')
def CUI(ctx):
    ctx.msg('Personalice la interfaz con Configuración > Personalización de la interfaz de QGIS, y los atajos con '
            'Configuración > Atajos de teclado. Los alias de comando se editan con ALIASEDIT.')
    try:
        ctx.iface.showOptionsDialog(ctx.iface.mainWindow(), 'mOptionsPageCustomization')
    except Exception:
        ignorado('commands.settingscmds.CUI')


@command('RIBBON', ['CINTA', 'RIBBONCLOSE'], undo=False, needs_doc=False, es='CINTA', note='Muestra u oculta la cinta de opciones.')
def RIBBON(ctx):
    _toggle(ctx, 'RIBBON', 'Cinta de opciones')


@command('COMMANDLINE', ['LINEACOMANDOS', 'COMMANDLINEHIDE'], undo=False, needs_doc=False, es='LÍNEACOMANDOS', note='Ctrl+9')
def COMMANDLINE(ctx):
    _toggle(ctx, 'COMMANDLINE', 'Línea de comandos')


@command('STATUSBAR', ['BARRAESTADO'], undo=False, needs_doc=False, es='BARRAESTADO')
def STATUSBAR(ctx):
    _toggle(ctx, 'STATUSBAR', 'Barra de estado')


@command('SAVETIME', ['TIEMPOGUARDADO'], undo=False, needs_doc=False, es='TIEMPOGUARDADO',
         note='Minutos entre guardados automáticos (los cambios ya se escriben al momento; esto guarda historial y fecha).')
def SAVETIME(ctx):
    v = yield GetNumber('Minutos entre guardados automáticos (0 = nunca)', integer=True, minimum=0,
                        default=int(ctx.settings.get('SAVETIME')))
    ctx.settings.set('SAVETIME', v)
    ctx.engine.plugin.apply_settings()
