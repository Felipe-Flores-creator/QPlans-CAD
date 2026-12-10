"""PERFILOBJETO y DIBUJARPERFIL: vista de perfil (elevación) de postes, semáforos y vegetación.

PERFILOBJETO designa un poste, semáforo, árbol, palmera o arbusto y abre la paleta Perfil del objeto, donde
se ve de lado, se designa cada sección con un clic, se cambian sus medidas y se anota su estado o la poda.
DIBUJARPERFIL pone ese perfil en el dibujo como detalle (polilíneas en la capa URB-PERFILES).

La ficha de cada objeto se guarda en el dibujo (meta 'perfiles'). En la vegetación el diámetro de la copa
es el mismo de la planta: cambiarlo en el perfil agranda o achica el símbolo, y el pinzamiento de la planta
cambia el perfil.
"""
import copy

from . import command
from ..core import profiles as PR
from ..engine.requests import GetPoint

LAYER = 'URB-PERFILES'
MARK_LAYER = 'URB-PODA'


# ------------------------------------------------------------------ ficha guardada
def insertion(doc, inst):
    return (doc.meta.get('inserciones') or {}).get(inst)


def kind_of(doc, inst):
    ins = insertion(doc, inst)
    return PR.kind_of_block(ins.get('name')) if ins else None


def profile_inst(doc, ent):
    """Id de la inserción si la entidad es parte de un objeto con perfil; si no, None."""
    if ent is None:
        return None
    inst = ent.a.get('inst')
    if inst and ent.a.get('bloque') and kind_of(doc, inst):
        return inst
    return None


def _plan_diameter(doc, inst):
    from .urban import symbol_radius
    ins = insertion(doc, inst)
    return 2.0 * symbol_radius(doc, ins['name']) * abs(ins.get('sx', 1.0))


def get_record(doc, inst):
    """Ficha completa del objeto (la guardada, o la de fábrica). En la vegetación la copa sale de la planta."""
    kind = kind_of(doc, inst)
    if kind is None:
        return None
    saved = (doc.meta.get('perfiles') or {}).get(inst)
    rec = PR.normalize(saved if saved and saved.get('kind') == kind else PR.default_record(kind))
    if PR.is_vegetation(kind):
        rec['P']['copa'] = round(_plan_diameter(doc, inst), 3)
        if kind == 'TREE':
            rec['P']['fuste'] = min(rec['P']['fuste'], rec['P']['altura'] * 0.9)
    return rec


def save_record(ctx, inst, rec):
    """Guarda la ficha; si cambió la copa de un árbol, palmera o arbusto, rehace su símbolo en la planta.
    Va dentro de la transacción abierta (se deshace con H / Ctrl+Z)."""
    from .blocks import reinsert
    doc = ctx.doc
    rec = PR.normalize(rec)
    allp = dict(doc.meta.get('perfiles') or {})
    allp[inst] = copy.deepcopy(rec)
    doc.set_meta('perfiles', allp)
    if PR.is_vegetation(rec['kind']):
        cur = _plan_diameter(doc, inst)
        want = rec['P']['copa']
        if cur > 0 and abs(cur - want) > 1e-6:
            allins = dict(doc.meta.get('inserciones') or {})
            ins = dict(allins[inst])
            k = want / cur
            ins['sx'] = ins.get('sx', 1.0) * k
            ins['sy'] = ins.get('sy', 1.0) * k
            allins[inst] = ins
            doc.set_meta('inserciones', allins)
            reinsert(ctx, inst)
    return rec


def _pick(ctx, prompt):
    """Usa la selección si es un solo objeto con perfil; si no, pide designarlo."""
    insts = {profile_inst(ctx.doc, e) for e in ctx.engine.selection}
    insts.discard(None)
    if len(insts) == 1 and all(profile_inst(ctx.doc, e) for e in ctx.engine.selection):
        return insts.pop()
    r = yield from ctx.entity(prompt, filt=lambda e: profile_inst(ctx.doc, e) is not None)
    if not isinstance(r, tuple):
        return None
    return profile_inst(ctx.doc, r[0])


PICK_PROMPT = 'Designe poste, semáforo, árbol, palmera, arbusto, banca o cámara'


@command('OBJPROFILE', ['PERFILOBJETO', 'PERFILOBJ', 'VERPERFIL', 'POB'], undo=False, es='PERFILOBJETO',
         note='Abre la paleta Perfil del objeto: el poste o árbol visto de lado, con secciones que se designan con '
              'un clic para cambiar sus medidas y anotar su estado o la poda. También con doble clic sobre el objeto.')
def OBJPROFILE(ctx):
    inst = yield from _pick(ctx, PICK_PROMPT)
    if not inst:
        return
    rec = get_record(ctx.doc, inst)
    ctx.msg(PR.summary(rec) + '  · Haga clic en una sección del perfil para editarla.')
    ctx.engine.plugin.show_object_profile(inst)


def profile_polylines(rec, base, with_marks=True):
    """Polilíneas del perfil trasladadas a base: [(capa, puntos, cerrada)]."""
    pcs = PR.build(rec)
    bx, by = base
    out = []
    for pc in pcs:
        if pc['fill']:
            out.append((LAYER, [(x + bx, y + by) for x, y in pc['poly']], True))
        for l in pc['lines']:
            out.append((LAYER, [(x + bx, y + by) for x, y in l], False))
    x0, _y0, x1, _y1 = PR.extent(pcs)
    out.append((LAYER, [(x0 - 1.0 + bx, by), (x1 + 1.0 + bx, by)], False))      # suelo
    if with_marks:
        for _sid, l in PR.marks(rec):
            out.append((MARK_LAYER, [(x + bx, y + by) for x, y in l], False))
    return out


@command('DRAWPROFILE', ['DIBUJARPERFIL', 'PERFILADIBUJO', 'DPF'], es='DIBUJARPERFIL',
         note='Dibuja el perfil del poste, semáforo o árbol designado como detalle (capa URB-PERFILES; las podas '
              'pendientes en URB-PODA). El punto que se indica es el pie del objeto, a nivel del suelo.')
def DRAWPROFILE(ctx):
    from .urban import _ensure_layer, LAYERS
    LAYERS.setdefault(LAYER, '#c8e6c9')
    LAYERS.setdefault(MARK_LAYER, '#ff5252')
    inst = yield from _pick(ctx, PICK_PROMPT)
    if not inst:
        return
    rec = get_record(ctx.doc, inst)

    def prev(q):
        return [pts for _l, pts, _c in profile_polylines(rec, q)]
    p = yield GetPoint('Punto del pie del objeto (nivel del suelo) para el perfil', preview=prev)
    if not isinstance(p, tuple):
        return
    polys = profile_polylines(rec, p)
    for lay in {l for l, _p, _c in polys}:
        _ensure_layer(ctx.doc, lay)
    for lay, pts, closed in polys:
        if closed and len(pts) > 2 and pts[0] == pts[-1]:
            pts = pts[:-1]
        ctx.add_pline([(x, y, 0.0) for x, y in pts], closed, capa=lay)
    name = PR.KINDS[rec['kind']][0]
    P = rec['P']
    h = max(P['altura'] * 0.03, 0.12)
    under = rec['kind'] in PR.UNDERGROUND
    ty = p[1] - (P['altura'] + 0.3 if under else 0.0) - h * 3
    ctx.add_text((p[0], ty), '%s — perfil (%s %.2f m)' % (name, 'profundidad' if under else 'altura', P['altura']),
                 height=h, just='TC', capa=LAYER)
    ctx.msg('Perfil de %s dibujado.' % name.lower())


# ------------------------------------------------------------------ estado en la planta y listado de mantención
def fichas(doc, only_existing=True):
    """Objetos con ficha de perfil: [(inst, ficha, inserción)], sin los borrados."""
    saved = doc.meta.get('perfiles') or {}
    if not saved:
        return []
    used = doc.used_insts() if only_existing else None
    out = []
    for inst in saved:
        if used is not None and inst not in used:
            continue
        ins = insertion(doc, inst)
        rec = get_record(doc, inst) if ins else None
        if rec is not None:
            out.append((inst, rec, ins))
    return out


def record_level(rec):
    """Nivel más alto de las secciones: 0 bien, 1 revisar, 2 intervenir, 3 retirar o reemplazar."""
    return max([PR.level(rec, s) for s in PR.sections(rec['kind'], rec['P'])] or [0])


def status_marks(doc):
    """Anillos de estado para la planta: [(centro, radio en unidades del mapa, nivel)]."""
    from .urban import symbol_radius
    if doc is None or not int(doc.var('PERFILMARCAS', 1)):
        return []
    out = []
    for _inst, rec, ins in fichas(doc):
        lv = record_level(rec)
        if lv:
            r = symbol_radius(doc, ins['name']) * abs(ins.get('sx', 1.0)) * 1.15
            out.append((tuple(ins['p']), max(r, 0.3), lv))
    return out


@command('MAINTMARKS', ['MARCASESTADO', 'MARCASMANTENCION'], undo=False, es='MARCASESTADO',
         note='Activa o desactiva los anillos de estado alrededor de postes y árboles con algo anotado en su perfil '
              '(amarillo = revisar, naranja = intervenir, rojo = retirar). Solo se ven en pantalla; no se imprimen.')
def MAINTMARKS(ctx):
    on = not int(ctx.var('PERFILMARCAS', 1))
    ctx.set_var('PERFILMARCAS', 1 if on else 0)
    ctx.engine.plugin.update_status_marks()
    ctx.msg('Marcas de estado %s.' % ('activadas' if on else 'desactivadas'))


LEVEL_NAMES = ['Bien', 'Revisar', 'Intervenir', 'Retirar o reemplazar']


def report_rows(doc, only_pending=False):
    """Filas del listado de mantención: una por sección con estado o poda anotada (o una por objeto si está
    todo bien), con la última intervención del historial."""
    rows = []
    for inst, rec, ins in fichas(doc):
        P = rec['P']
        base = [inst, PR.KINDS[rec['kind']][0], round(ins['p'][0], 3), round(ins['p'][1], 3),
                round(P['altura'], 2), round(P['copa'], 2) if 'copa' in P else '']
        last = rec['hist'][-1] if rec['hist'] else None
        tail = [last['fecha'] if last else '', '; '.join(last['hecho']) if last else '']
        pend = PR.pending(rec)
        notes = {s: (rec['sec'].get(s) or {}).get('nota', '') for s in PR.sections(rec['kind'], P)}
        if not pend:
            if only_pending:
                continue
            note = '; '.join('%s: %s' % (PR.sections(rec['kind'], P)[s][0], n) for s, n in notes.items() if n)
            rows.append(base + ['', LEVEL_NAMES[0], '', '', note] + tail)
            continue
        for sid, name, act, val in pend:
            key = PR.ACTION_VALUE.get(act)
            vtxt = '' if not key else ('%d %%' % int(val) if key == 'corte' else '%.2f m' % float(val))
            rows.append(base + [name, LEVEL_NAMES[PR.level(rec, sid)], act, vtxt, notes.get(sid, '')] + tail)
    return rows


REPORT_HEADER = ['id', 'objeto', 'x', 'y', 'altura_m', 'copa_m', 'seccion', 'prioridad', 'estado_o_poda', 'valor',
                 'nota', 'ultima_intervencion', 'detalle_intervencion']


@command('MAINTREPORT', ['INFORMEMANTENCION', 'LISTAMANTENCION', 'LMT'], undo=False, es='INFORMEMANTENCION',
         note='Exporta a CSV (Excel) la lista de mantención de postes, semáforos y vegetación: cada sección con '
              'estado o poda anotada en su perfil, con coordenadas, notas y la última intervención.')
def MAINTREPORT(ctx):
    from ..engine.requests import GetKeyword
    k = yield GetKeyword('Incluir', ['Pendientes', 'Todos'], default='Pendientes')
    only = str(k).upper().startswith('P') if k is not None else True
    rows = report_rows(ctx.doc, only)
    if not rows:
        ctx.msg('No hay objetos con ficha de perfil%s. Ábralos con PERFILOBJETO.' % (' con algo pendiente' if only else ''))
        return
    path = (ctx.args or '').strip()
    if not path:
        from qgis.PyQt.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(ctx.dialog_parent(), 'Lista de mantención',
                                              ctx.engine.plugin.default_folder(), 'CSV (*.csv)')
    if not path:
        return
    import csv
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(REPORT_HEADER)
        w.writerows(rows)
    n = len({r[0] for r in rows})
    ctx.msg('Lista de mantención: %d filas de %d objetos en %s' % (len(rows), n, path))
