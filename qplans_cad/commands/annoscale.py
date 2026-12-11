"""Escala de anotación y objetos anotativos: CANNOSCALE, ANOTATIVO, OBJECTSCALE, ANNORESET...

Ver core/anno.py: los textos, cotas y directrices anotativos se reajustan solos al cambiar la escala de
anotación, y TRAZAR a una escala fija la pone igual a la del trazado.
"""
from . import command, alias, FULL, PARTIAL, INFO
from ..core import anno as A
from ..engine.requests import GetKeyword, GetString
from ..core.log import ignorado


@command('CANNOSCALE', ['ESCALAANOTACION', 'ESCALAANOTACIÓN'], es='ESCALAANOTACIÓN',
         note='Escala de anotación (1:50, 1:500...). Los textos, cotas y directrices anotativos se reajustan para '
              'medir lo mismo en el papel (2.5 mm a 1:500 = 1.25 m). También fija DIMSCALE para las cotas no '
              'anotativas. Un solo deshacer.')
def CANNOSCALE(ctx):
    cur = ctx.var('CANNOSCALE', '1:1')
    v = (ctx.args or '').strip()
    if not v:
        ctx.msg('Escalas de la lista: ' + ', '.join(ctx.doc.meta.get('escalas') or []))
        v = yield GetString('Indique nuevo valor para CANNOSCALE', default=cur)
    if not v:
        return
    r = A.set_scale(ctx.doc, v)
    if r is None:
        ctx.msg('Escala no válida: %s (escriba por ejemplo 1:500).' % v)
        return
    text, k, n = r
    ctx.msg('Escala de anotación = %s (1 mm de papel = %s m). %d objeto(s) anotativo(s) reajustado(s).'
            % (text, ctx.fmt(k), n))
    try:
        ctx.engine.plugin._sync_status()
    except Exception:
        ignorado('commands.annoscale.CANNOSCALE')


@command('ANNOTATIVE', ['ANOTATIVO', 'ANNOTATIVEDWG'], es='ANOTATIVO',
         note='Activa o desactiva la creación de textos, cotas y directrices anotativos. Con ANOTATIVO, la altura '
              'de texto se indica en milímetros de papel.')
def ANNOTATIVE(ctx):
    on = not int(ctx.var('ANNOTATIVE', 0))
    arg = (ctx.args or '').strip().upper()
    if arg in ('SI', 'SÍ', 'ON', '1', 'ACT'):
        on = True
    elif arg in ('NO', 'OFF', '0', 'DES'):
        on = False
    ctx.set_var('ANNOTATIVE', 1 if on else 0)
    ctx.msg('Anotativo: %s. %s' % ('Sí' if on else 'No',
                                  ('Los textos, cotas y directrices nuevos siguen a la escala de anotación (%s).'
                                   % ctx.var('CANNOSCALE', '1:1')) if on else 'Los objetos nuevos tienen tamaño fijo.'))
    try:
        ctx.engine.plugin._sync_status()
    except Exception:
        ignorado('commands.annoscale.ANNOTATIVE')


def _annotatable(e):
    if e.kind in ('TEXT', 'MTEXT'):
        return not e.a.get('inst')
    return e.kind in ('DIM', 'DIMTEXT', 'DIMARROW', 'LEADER') and bool(e.a.get('inst'))


def _heads(ctx, ents):
    """Objetos anotables de la selección: textos sueltos y la cabeza (DIM o LEADER) de cotas y directrices."""
    out, seen = [], set()
    for e in ents:
        if not _annotatable(e):
            continue
        if e.kind in ('TEXT', 'MTEXT'):
            out.append(e)
            continue
        inst = e.a['inst']
        if inst in seen:
            continue
        seen.add(inst)
        head = next((x for x in ctx.doc.by_attr('inst', inst) if x.kind in ('DIM', 'LEADER') and x.d), None)
        if head is not None and (head.kind == 'LEADER' or head.d.get('tipo')):
            out.append(head)
    return out


def _set_annotative(ctx, ents, on):
    k = A.k_of(ctx.doc)
    n = 0
    for e in _heads(ctx, ents):
        d = dict(e.d)
        if on == ('anno_k' in d):
            continue
        if on:
            d['anno_k'] = k
            if e.kind == 'LEADER' and 'asz' not in d:
                d['asz'] = float(ctx.var('DIMASZ', 2.5)) * float(ctx.var('DIMSCALE', 1.0))
        else:
            d.pop('anno_k', None)
        ctx.update(e, None, datos=d)
        n += 1
    return n


def _objectscale(ctx, mode=None):
    ents = yield from ctx.select('Designe textos, cotas o directrices')
    if not ents:
        return
    if mode is None:
        k = yield GetKeyword('Indique una opción', ['Agregar', 'Quitar'], default='Agregar')
        mode = 'Q' if str(k).upper().startswith('Q') else 'A'
    n = _set_annotative(ctx, ents, mode == 'A')
    if mode == 'A':
        ctx.msg('%d objeto(s) ahora anotativo(s) a la escala %s: conservan su tamaño y desde ahora siguen a la '
                'escala de anotación.' % (n, ctx.var('CANNOSCALE', '1:1')))
    else:
        ctx.msg('%d objeto(s) dejan de ser anotativos (tamaño fijo).' % n)


@command('OBJECTSCALE', ['ESCALAOBJETO'], status=PARTIAL, es='ESCALAOBJETO',
         note='Agregar hace anotativos los textos, cotas y directrices designados (a la escala actual); Quitar los '
              'deja con tamaño fijo. Cada objeto tiene una sola representación: la de la escala actual.')
def OBJECTSCALE(ctx):
    yield from _objectscale(ctx)


@command('AIOBJECTSCALEADD', ['AGREGARESCALAOBJETO'], status=PARTIAL, es='AGREGARESCALAOBJETO',
         note='Hace anotativos los objetos designados a la escala de anotación actual.')
def AIOBJECTSCALEADD(ctx):
    yield from _objectscale(ctx, 'A')


@command('AIOBJECTSCALEREMOVE', ['QUITARESCALAOBJETO'], status=PARTIAL, es='QUITARESCALAOBJETO',
         note='Quita la condición de anotativo a los objetos designados (quedan con su tamaño actual).')
def AIOBJECTSCALEREMOVE(ctx):
    yield from _objectscale(ctx, 'Q')


@command('ANNORESET', ['ANNOUPDATE', 'ACTUALIZARANOTATIVOS'], status=PARTIAL, es='ACTUALIZARANOTATIVOS',
         note='Vuelve a ajustar todos los objetos anotativos a la escala de anotación actual (textos de cota a su '
              'posición inicial).')
def ANNORESET(ctx):
    n = A.rescale_all(ctx.doc, A.k_of(ctx.doc))
    ctx.msg('%d objeto(s) anotativo(s) ajustado(s) a %s.' % (n, ctx.var('CANNOSCALE', '1:1')))


for _n, _t in (('ANNOALLVISIBLE', 'Cada objeto anotativo tiene una sola representación (la de la escala actual): '
                                  'siempre está visible.'),
               ('ANNOAUTOSCALE', 'No hace falta: al cambiar CANNOSCALE, todos los objetos anotativos se reajustan solos.')):
    def _mk(n, t):
        @command(n, [], status=INFO, undo=False, needs_doc=False, note=t)
        def _f(ctx):
            ctx.msg('%s: %s' % (n, t))
        return _f
    _mk(_n, _t)
