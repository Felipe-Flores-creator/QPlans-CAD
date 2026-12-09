"""Lectura y escritura de DXF (el formato de intercambio de AutoCAD).

Escritura: DXF R12 (AC1009), que abre cualquier versión de AutoCAD, BricsCAD,
LibreCAD, QCAD o DraftSight. Líneas, arcos y círculos se escriben como tales,
las polilíneas conservan sus curvaturas (bulges) y las capas su color y tipo
de línea. Cotas, tablas y bloques se escriben descompuestos.

Lectura: LINE, ARC, CIRCLE, LWPOLYLINE, POLYLINE, ELLIPSE, SPLINE, POINT,
TEXT, MTEXT, ATTRIB, INSERT (con sus bloques), SOLID, TRACE, 3DFACE, HATCH,
LEADER y DIMENSION (como su bloque anónimo).
"""
import json
import math
import re

from . import geom as G
from .colors import aci_hex, to_aci

# ======================================================================= lectura


def _pairs(path):
    with open(path, 'rb') as f:
        raw = f.read()
    if raw[:22].startswith(b'AutoCAD Binary DXF'):
        raise IOError('DXF binario no admitido: guárdelo como DXF ASCII desde AutoCAD.')
    enc = 'utf-8'
    m = re.search(rb'\$DWGCODEPAGE\s*\r?\n\s*3\s*\r?\n\s*(\S+)', raw[:20000])
    ver = re.search(rb'\$ACADVER\s*\r?\n\s*1\s*\r?\n\s*(\S+)', raw[:20000])
    if ver and ver.group(1) < b'AC1021':
        enc = 'cp1252'
        if m and m.group(1).upper().startswith(b'ANSI_'):
            enc = 'cp' + m.group(1)[5:].decode('ascii', 'ignore')
    try:
        text = raw.decode(enc)
    except (UnicodeDecodeError, LookupError):
        text = raw.decode('latin-1')
    lines = text.splitlines()
    out = []
    for i in range(0, len(lines) - 1, 2):
        try:
            code = int(lines[i].strip())
        except ValueError:
            continue
        out.append((code, lines[i + 1].strip() if code != 1 else lines[i + 1]))
    return out


def _f(v, d=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def _i(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d


_SYMS = (('%%c', 'Ø'), ('%%C', 'Ø'), ('%%d', '°'), ('%%D', '°'), ('%%p', '±'), ('%%P', '±'), ('%%%', '%'),
         ('%%u', ''), ('%%U', ''), ('%%o', ''), ('%%O', ''))


def clean_text(t):
    for a, b in _SYMS:
        t = t.replace(a, b)
    t = re.sub(r'\\U\+([0-9A-Fa-f]{4})', lambda m: chr(int(m.group(1), 16)), t)
    return t


def clean_mtext(t):
    t = clean_text(t)
    t = t.replace('\\P', '\n').replace('\\~', ' ')
    t = re.sub(r'\\[ACFHQTWfchqtw][^;\\{}]*;', '', t)
    t = re.sub(r'\\S([^;]*)\^([^;]*);', r'\1/\2', t)
    t = re.sub(r'\\S([^;]*)[#/]([^;]*);', r'\1/\2', t)
    t = re.sub(r'\\[LlOoKk]', '', t)
    t = t.replace('{', '').replace('}', '').replace('\\\\', '\\')
    return t


class _Ent:
    def __init__(self, typ):
        self.typ = typ
        self.g = []       # [(code, value)]
        self.sub = []     # vértices / atributos

    def first(self, code, d=None):
        for c, v in self.g:
            if c == code:
                return v
        return d

    def all(self, code):
        return [v for c, v in self.g if c == code]


def _split_entities(pairs, i, end_marks):
    ents = []
    cur = None
    while i < len(pairs):
        c, v = pairs[i]
        if c == 0:
            if v in end_marks:
                break
            if v in ('VERTEX', 'ATTRIB') and cur is not None and cur.typ in ('POLYLINE', 'INSERT'):
                sub = _Ent(v)
                cur.sub.append(sub)
                i += 1
                while i < len(pairs) and pairs[i][0] != 0:
                    sub.g.append(pairs[i])
                    i += 1
                continue
            if v == 'SEQEND':
                i += 1
                while i < len(pairs) and pairs[i][0] != 0:
                    i += 1
                continue
            cur = _Ent(v)
            ents.append(cur)
        elif cur is not None:
            cur.g.append((c, v))
        i += 1
    return ents, i


def read(path):
    """Devuelve {'layers', 'ltypes', 'blocks', 'entities', 'units'}.

    Cada entidad es un dict {'kind', 'key', 'pts'|'parts'|..., 'd', 'a'} que
    files.py convierte en entidades de QPlaner-CAD.
    """
    pairs = _pairs(path)
    res = {'layers': [], 'ltypes': {}, 'blocks': {}, 'entities': [], 'units': 0}
    i = 0
    n = len(pairs)
    while i < n:
        c, v = pairs[i]
        if c == 0 and v == 'SECTION' and i + 1 < n:
            name = pairs[i + 1][1]
            i += 2
            if name == 'HEADER':
                while i < n and pairs[i] != (0, 'ENDSEC'):
                    if pairs[i] == (9, '$INSUNITS') and i + 1 < n:
                        res['units'] = _i(pairs[i + 1][1])
                    i += 1
            elif name == 'TABLES':
                ents, i = _split_entities(pairs, i, ('ENDSEC',))
                for e in ents:
                    if e.typ == 'LAYER':
                        col = _i(e.first(62, 7), 7)
                        tc = e.first(420)
                        color = ('#%06x' % (_i(tc) & 0xFFFFFF)) if tc else aci_hex(abs(col) or 7)
                        lw = _i(e.first(370, -3), -3)
                        res['layers'].append({'nombre': e.first(2, '0'), 'color': color,
                                              'tipo_linea': e.first(6, 'Continuous'),
                                              'activada': col >= 0, 'inutilizada': bool(_i(e.first(70, 0)) & 1),
                                              'bloqueada': bool(_i(e.first(70, 0)) & 4),
                                              'grosor': lw / 100.0 if lw >= 0 else 0.25})
                    elif e.typ == 'LTYPE':
                        name_lt = e.first(2, '')
                        pat = [abs(_f(x)) for x in e.all(49)]
                        if name_lt and pat:
                            res['ltypes'][name_lt] = [e.first(3, name_lt), pat]
            elif name == 'BLOCKS':
                while i < n and pairs[i] != (0, 'ENDSEC'):
                    if pairs[i] == (0, 'BLOCK'):
                        hdr = _Ent('BLOCK')
                        i += 1
                        while i < n and pairs[i][0] != 0:
                            hdr.g.append(pairs[i])
                            i += 1
                        ents, i = _split_entities(pairs, i, ('ENDBLK',))
                        bname = hdr.first(2, '')
                        base = (_f(hdr.first(10)), _f(hdr.first(20)))
                        res['blocks'][bname] = {'base': base, 'raw': ents}
                    else:
                        i += 1
            elif name == 'ENTITIES':
                ents, i = _split_entities(pairs, i, ('ENDSEC',))
                res['entities_raw'] = ents
            else:
                while i < n and pairs[i] != (0, 'ENDSEC'):
                    i += 1
        i += 1
    res['entities'] = [x for e in res.get('entities_raw', []) for x in convert(e)]
    for b in res['blocks'].values():
        b['ents'] = [x for e in b['raw'] for x in convert(e)]
    return res


def _common(e):
    a = {'capa': e.first(8, '0')}
    col = e.first(62)
    tc = e.first(420)
    if tc is not None:
        a['color'] = '#%06x' % (_i(tc) & 0xFFFFFF)
    elif col is not None:
        ci = _i(col)
        a['color'] = 'PorCapa' if ci in (256,) else ('PorBloque' if ci == 0 else aci_hex(abs(ci)))
    lt = e.first(6)
    if lt and lt.upper() not in ('BYLAYER',):
        a['tipo_linea'] = 'PorBloque' if lt.upper() == 'BYBLOCK' else lt
    lw = e.first(370)
    if lw is not None and _i(lw) >= 0:
        a['grosor'] = _i(lw) / 100.0
    s = e.first(48)
    if s is not None:
        a['escala_tl'] = _f(s, 1.0)
    return a


def _pt(e, cx=10, cy=20):
    return (_f(e.first(cx)), _f(e.first(cy)))


def _ocs(e, p):
    """Las entidades con extrusión (0,0,-1) están reflejadas en X (OCS)."""
    if _f(e.first(230, 1.0), 1.0) < 0:
        return (-p[0], p[1])
    return p


def _flip_ang(e, a):
    return math.pi - a if _f(e.first(230, 1.0), 1.0) < 0 else a


def _just(h, v):
    hh = {0: 'L', 1: 'C', 2: 'R', 3: 'L', 4: 'C', 5: 'L'}.get(h, 'L')
    vv = {0: 'B', 1: 'B', 2: 'M', 3: 'T'}.get(v, 'B')
    if h == 4:
        vv = 'M'
    return vv + hh


def convert(e):
    """Entidad DXF -> lista de entidades intermedias."""
    t = e.typ
    a = _common(e)
    out = []
    if t == 'LINE':
        out.append({'kind': 'LINE', 'pts': [_pt(e), _pt(e, 11, 21)], 'a': a})
    elif t == 'CIRCLE':
        out.append({'kind': 'CIRCLE', 'd': {'c': list(_ocs(e, _pt(e))), 'r': _f(e.first(40))}, 'a': a})
    elif t == 'ARC':
        c = _ocs(e, _pt(e))
        a0 = math.radians(_f(e.first(50)))
        a1 = math.radians(_f(e.first(51)))
        if _f(e.first(230, 1.0), 1.0) < 0:
            a0, a1 = math.pi - a1, math.pi - a0
        sw = (a1 - a0) % G.TAU or G.TAU
        out.append({'kind': 'ARC', 'd': {'c': list(c), 'r': _f(e.first(40)), 'a0': G.norm_ang(a0), 'sw': sw}, 'a': a})
    elif t == 'LWPOLYLINE':
        verts = []
        for c, v in e.g:
            if c == 10:
                verts.append([_f(v), 0.0, 0.0])
            elif c == 20 and verts:
                verts[-1][1] = _f(v)
            elif c == 42 and verts:
                verts[-1][2] = _f(v)
        flip = _f(e.first(230, 1.0), 1.0) < 0
        if flip:
            verts = [[-x, y, -b] for x, y, b in verts]
        closed = bool(_i(e.first(70, 0)) & 1)
        if len(verts) >= 2:
            d = {'v': verts, 'closed': closed}
            w = _f(e.first(43, 0.0))
            if w:
                a['altura'] = w   # el campo "altura" guarda la anchura global de la polilínea
            out.append({'kind': 'PLINE', 'd': d, 'a': a})
    elif t == 'POLYLINE':
        flag = _i(e.first(70, 0))
        verts = [[_f(s.first(10)), _f(s.first(20)), _f(s.first(42, 0.0))] for s in e.sub
                 if s.typ == 'VERTEX' and not (_i(s.first(70, 0)) & 128 and not _i(s.first(70, 0)) & 64)]
        if flag & 16 or flag & 64:
            # malla o cara múltiple: solo aristas
            pts = [(v[0], v[1]) for v in verts]
            if len(pts) >= 2:
                out.append({'kind': 'PLINE', 'd': {'v': [[p[0], p[1], 0.0] for p in pts], 'closed': False}, 'a': a})
        elif len(verts) >= 2:
            out.append({'kind': 'PLINE', 'd': {'v': verts, 'closed': bool(flag & 1)}, 'a': a})
    elif t == 'ELLIPSE':
        c = _pt(e)
        mx, my = _f(e.first(11)), _f(e.first(21))
        rx = math.hypot(mx, my)
        d = {'c': list(c), 'rx': rx, 'ry': rx * _f(e.first(40, 1.0)), 'rot': math.atan2(my, mx)}
        p0, p1 = _f(e.first(41, 0.0)), _f(e.first(42, G.TAU))
        if abs((p1 - p0) - G.TAU) > 1e-9:
            d['a0'], d['a1'] = p0, p1 if p1 > p0 else p1 + G.TAU
        out.append({'kind': 'ELLIPSE', 'd': d, 'a': a})
    elif t == 'SPLINE':
        ctrl, fit = [], []
        for c, v in e.g:
            if c == 10:
                ctrl.append([_f(v), 0.0])
            elif c == 20 and ctrl:
                ctrl[-1][1] = _f(v)
            elif c == 11:
                fit.append([_f(v), 0.0])
            elif c == 21 and fit:
                fit[-1][1] = _f(v)
        closed = bool(_i(e.first(70, 0)) & 1)
        if len(ctrl) >= 2:
            out.append({'kind': 'SPLINE', 'd': {'ctrl': ctrl, 'deg': _i(e.first(71, 3), 3), 'closed': closed}, 'a': a})
        elif len(fit) >= 2:
            out.append({'kind': 'SPLINE', 'd': {'fit': fit, 'closed': closed}, 'a': a})
    elif t == 'POINT':
        out.append({'kind': 'POINT', 'pt': _pt(e), 'a': a})
    elif t in ('TEXT', 'ATTRIB', 'ATTDEF'):
        h, v = _i(e.first(72, 0)), _i(e.first(74 if t != 'TEXT' else 73, 0))
        p = _pt(e) if (h == 0 and v == 0) or e.first(11) is None else _pt(e, 11, 21)
        txt = clean_text(e.first(1, '') or '')
        a.update({'texto': txt, 'altura': _f(e.first(40, 2.5)), 'rotacion': _f(e.first(50, 0.0)),
                  'justif': _just(h, v), 'estilo': e.first(7, 'Standard')})
        kind = 'TEXT'
        if t == 'ATTDEF':
            kind = 'ATTDEF'
            a['texto'] = e.first(2, txt)
            a['datos'] = {'tag': e.first(2, ''), 'prompt': e.first(3, ''), 'default': txt,
                          'const': bool(_i(e.first(70, 0)) & 2)}
        elif t == 'ATTRIB':
            kind = 'ATTRIB'
            a['datos'] = {'tag': e.first(2, '')}
        if _i(e.first(70, 0)) & 1 and t != 'TEXT':
            return []   # atributo invisible
        out.append({'kind': kind, 'pt': p, 'a': a})
    elif t == 'MTEXT':
        txt = ''.join(e.all(3)) + (e.first(1, '') or '')
        rot = _f(e.first(50, 0.0))
        if e.first(11) is not None:
            rot = math.degrees(math.atan2(_f(e.first(21)), _f(e.first(11))))
        att = _i(e.first(71, 1), 1)
        just = {1: 'TL', 2: 'TC', 3: 'TR', 4: 'ML', 5: 'MC', 6: 'MR', 7: 'BL', 8: 'BC', 9: 'BR'}.get(att, 'TL')
        a.update({'texto': clean_mtext(txt), 'altura': _f(e.first(40, 2.5)), 'rotacion': rot, 'justif': just,
                  'estilo': e.first(7, 'Standard'), 'datos': {'w': _f(e.first(41, 0.0))}})
        out.append({'kind': 'MTEXT', 'pt': _pt(e), 'a': a})
    elif t in ('SOLID', 'TRACE', '3DFACE'):
        pts = [_pt(e, 10, 20), _pt(e, 11, 21), _pt(e, 12, 22), _pt(e, 13, 23)]
        if t != '3DFACE':
            pts = [pts[0], pts[1], pts[3], pts[2]]   # orden de SOLID: 1-2-4-3
        ring = []
        for p in pts:
            if not ring or not G.same(ring[-1], p):
                ring.append(p)
        if len(ring) >= 3:
            ring.append(ring[0])
            if t == '3DFACE':
                out.append({'kind': 'PLINE', 'd': {'v': [[p[0], p[1], 0.0] for p in ring[:-1]], 'closed': True}, 'a': a})
            else:
                out.append({'kind': 'SOLID', 'rings': [ring], 'a': a})
    elif t == 'HATCH':
        rings = _hatch_paths(e)
        if rings:
            solid = bool(_i(e.first(70, 0)))
            a.update({'patron': 'SOLID' if solid else (e.first(2, 'ANSI31') or 'ANSI31'),
                      'escala_pat': _f(e.first(41, 1.0), 1.0), 'angulo_pat': _f(e.first(52, 0.0))})
            out.append({'kind': 'HATCH', 'rings': rings, 'a': a})
    elif t == 'LEADER':
        pts = list(zip([_f(x) for x in e.all(10)], [_f(y) for y in e.all(20)]))
        if len(pts) >= 2:
            out.append({'kind': 'LEADER', 'pts': pts, 'a': a, 'arrow': True})
    elif t in ('INSERT', 'DIMENSION'):
        name = e.first(2, '')
        sx, sy = _f(e.first(41, 1.0), 1.0), _f(e.first(42, 1.0), 1.0)
        rot = math.radians(_f(e.first(50, 0.0)))
        p = _ocs(e, _pt(e)) if t == 'INSERT' else (0.0, 0.0)
        if t == 'DIMENSION':
            sx = sy = 1.0
            rot = 0.0
        if _f(e.first(230, 1.0), 1.0) < 0:
            sx = -sx
            rot = -rot
        attrs = {s.first(2, ''): clean_text(s.first(1, '') or '') for s in e.sub if s.typ == 'ATTRIB'}
        cols, rows = max(_i(e.first(70, 1), 1), 1), max(_i(e.first(71, 1), 1), 1)
        dc, dr = _f(e.first(44, 0.0)), _f(e.first(45, 0.0))
        for r in range(rows):
            for c in range(cols):
                off = G.Affine.rotate(rot).apply((c * dc, r * dr))
                out.append({'kind': 'INSERT', 'name': name, 'p': (p[0] + off[0], p[1] + off[1]), 'sx': sx, 'sy': sy,
                            'rot': rot, 'attrs': attrs, 'a': a, 'anon': t == 'DIMENSION' or name.startswith('*')})
    return out


def _hatch_paths(e):
    g = e.g
    rings = []
    i = 0
    n = len(g)
    # saltar hasta el número de contornos (91)
    while i < n and g[i][0] != 91:
        i += 1
    if i >= n:
        return rings
    count = _i(g[i][1])
    i += 1
    for _ in range(count):
        while i < n and g[i][0] != 92:
            i += 1
        if i >= n:
            break
        flag = _i(g[i][1])
        i += 1
        pts = []
        if flag & 2:   # polilínea
            has_bulge = closed = 0
            nv = 0
            while i < n and g[i][0] in (72, 73, 93):
                if g[i][0] == 72:
                    has_bulge = _i(g[i][1])
                elif g[i][0] == 93:
                    nv = _i(g[i][1])
                i += 1
            verts = []
            while i < n and len(verts) <= nv and g[i][0] in (10, 20, 42):
                c, v = g[i]
                if c == 10:
                    if len(verts) == nv:
                        break
                    verts.append([_f(v), 0.0, 0.0])
                elif c == 20 and verts:
                    verts[-1][1] = _f(v)
                elif c == 42 and verts:
                    verts[-1][2] = _f(v)
                i += 1
            if len(verts) >= 2:
                pts = G.segs_points(G.pline_segs([tuple(v) for v in verts], True))
        else:          # aristas
            while i < n and g[i][0] != 93:
                i += 1
            ne = _i(g[i][1]) if i < n else 0
            i += 1
            for _e in range(ne):
                while i < n and g[i][0] != 72:
                    i += 1
                if i >= n:
                    break
                et = _i(g[i][1])
                i += 1
                vals = {}
                ctrl = []
                while i < n and g[i][0] not in (72, 92, 97, 75):
                    c, v = g[i]
                    if et == 4 and c == 10:
                        ctrl.append([_f(v), 0.0])
                    elif et == 4 and c == 20 and ctrl:
                        ctrl[-1][1] = _f(v)
                    else:
                        vals.setdefault(c, _f(v))
                    i += 1
                if et == 1:
                    seg = [(vals.get(10, 0), vals.get(20, 0)), (vals.get(11, 0), vals.get(21, 0))]
                elif et == 2:
                    c0 = (vals.get(10, 0), vals.get(20, 0))
                    r = vals.get(40, 0)
                    a0, a1 = math.radians(vals.get(50, 0)), math.radians(vals.get(51, 360))
                    if vals.get(73, 1):
                        sw = (a1 - a0) % G.TAU or G.TAU
                    else:
                        # en sentido horario los ángulos se guardan reflejados
                        a0, a1 = -a0, -a1
                        sw = -((a0 - a1) % G.TAU or G.TAU)
                    seg = G.seg_densify(('A', c0, r, a0, sw))
                elif et == 3:
                    c0 = (vals.get(10, 0), vals.get(20, 0))
                    mx, my = vals.get(11, 1), vals.get(21, 0)
                    rx = math.hypot(mx, my)
                    seg = G.ellipse_points(c0, rx, rx * vals.get(40, 1), math.atan2(my, mx),
                                           vals.get(50, 0), vals.get(51, G.TAU))
                else:
                    seg = G.bspline_points([tuple(p) for p in ctrl]) if len(ctrl) >= 2 else []
                for p in seg:
                    if not pts or not G.same(pts[-1], p, 1e-9):
                        pts.append(tuple(p))
            while i < n and g[i][0] != 97:
                i += 1
        if len(pts) >= 3:
            if not G.same(pts[0], pts[-1]):
                pts.append(pts[0])
            rings.append(pts)
    return rings


# ======================================================================= escritura


class _W:
    def __init__(self):
        self.out = []

    def __call__(self, code, value):
        if isinstance(value, float):
            value = ('%.10f' % value).rstrip('0').rstrip('.') or '0'
        self.out.append('%3d\n%s\n' % (code, value))

    def text(self):
        return ''.join(self.out)


def _enc(t):
    t = (t or '').replace('Ø', '%%c').replace('°', '%%d').replace('±', '%%p')
    return t


def _ent_head(w, typ, ent, layer_color):
    w(0, typ)
    w(8, ent['capa'] or '0')
    c = ent.get('color')
    if c and c not in ('PorCapa', ''):
        w(62, 0 if c == 'PorBloque' else to_aci(c))
    lt = ent.get('tipo_linea')
    if lt and lt not in ('PorCapa', ''):
        w(6, 'BYBLOCK' if lt == 'PorBloque' else lt)


def write(path, doc, ents, exploded_text_lines=True):
    """Escribe las entidades (iterable de core.entities.Entity) en DXF R12."""
    from . import entities as E
    w = _W()
    layers = doc.cad_layers()
    ltypes = doc.meta.get('tipos_linea') or {}
    ents = list(ents)
    bb = None
    for e in ents:
        r = e.geom.boundingBox()
        if bb is None:
            bb = r
        else:
            bb.combineExtentWith(r)
    # HEADER
    w(0, 'SECTION'); w(2, 'HEADER')
    w(9, '$ACADVER'); w(1, 'AC1009')
    w(9, '$DWGCODEPAGE'); w(3, 'ANSI_1252')
    w(9, '$INSUNITS'); w(70, int(doc.var('INSUNITS', 6)))
    w(9, '$LTSCALE'); w(40, float(doc.var('LTSCALE', 1.0)))
    if bb is not None:
        w(9, '$EXTMIN'); w(10, bb.xMinimum()); w(20, bb.yMinimum()); w(30, 0.0)
        w(9, '$EXTMAX'); w(10, bb.xMaximum()); w(20, bb.yMaximum()); w(30, 0.0)
    w(0, 'ENDSEC')
    # TABLES
    w(0, 'SECTION'); w(2, 'TABLES')
    used_lt = {'CONTINUOUS'}
    w(0, 'TABLE'); w(2, 'LTYPE'); w(70, len(ltypes) + 1)
    w(0, 'LTYPE'); w(2, 'CONTINUOUS'); w(70, 0); w(3, 'Solid line'); w(72, 65); w(73, 0); w(40, 0.0)
    for name, (desc, pat) in ltypes.items():
        if name.upper() == 'CONTINUOUS':
            continue
        used_lt.add(name.upper())
        w(0, 'LTYPE'); w(2, name); w(70, 0); w(3, desc); w(72, 65); w(73, len(pat)); w(40, float(sum(pat)))
        for k, v in enumerate(pat):
            w(49, float(v if k % 2 == 0 else -v))
    w(0, 'ENDTAB')
    w(0, 'TABLE'); w(2, 'LAYER'); w(70, len(layers))
    for l in layers:
        col = to_aci(l.get('color', '#ffffff'))
        if not l.get('activada', True):
            col = -col
        w(0, 'LAYER'); w(2, l['nombre']); w(70, (1 if l.get('inutilizada') else 0) | (4 if l.get('bloqueada') else 0))
        w(62, col)
        lt = l.get('tipo_linea') or 'Continuous'
        w(6, 'CONTINUOUS' if lt.upper() == 'CONTINUOUS' or lt.upper() not in used_lt else lt)
    w(0, 'ENDTAB')
    w(0, 'TABLE'); w(2, 'STYLE'); w(70, 1)
    w(0, 'STYLE'); w(2, 'STANDARD'); w(70, 0); w(40, 0.0); w(41, 1.0); w(50, 0.0); w(71, 0); w(42, 2.5); w(3, 'arial.ttf'); w(4, '')
    w(0, 'ENDTAB')
    w(0, 'ENDSEC')
    w(0, 'SECTION'); w(2, 'BLOCKS'); w(0, 'ENDSEC')
    # ENTITIES
    w(0, 'SECTION'); w(2, 'ENTITIES')
    n = 0
    for e in ents:
        n += _write_entity(w, e, doc, E)
    w(0, 'ENDSEC')
    w(0, 'EOF')
    with open(path, 'w', encoding='cp1252', errors='replace', newline='\r\n') as f:
        f.write(w.text())
    return n


def _poly(w, ent, verts, closed, width=0.0):
    _ent_head(w, 'POLYLINE', ent, None)
    w(66, 1); w(10, 0.0); w(20, 0.0); w(30, 0.0); w(70, 1 if closed else 0)
    if width:
        w(40, float(width)); w(41, float(width))
    for v in verts:
        w(0, 'VERTEX'); w(8, ent['capa'] or '0'); w(10, float(v[0])); w(20, float(v[1])); w(30, 0.0)
        if len(v) > 2 and abs(v[2]) > 1e-12:
            w(42, float(v[2]))
    w(0, 'SEQEND'); w(8, ent['capa'] or '0')


def _write_entity(w, e, doc, E):
    a = e.a
    k = e.kind
    d = e.d
    if e.key == 'pto':
        p = E.point_of(e.geom)
        if k == 'POINT':
            _ent_head(w, 'POINT', a, None); w(10, p[0]); w(20, p[1]); w(30, 0.0)
            return 1
        if k == 'ATTDEF':
            return 0
        lines = (a.get('texto') or '').split('\n')
        h = float(a.get('altura') or 2.5)
        rot = float(a.get('rotacion') or 0.0)
        just = a.get('justif') or 'BL'
        hj = {'L': 0, 'C': 1, 'R': 2}[just[1]]
        vj = {'B': 0, 'M': 2, 'T': 3}[just[0]]
        # con varias líneas, cada una se desplaza hacia abajo desde el punto de inserción
        step = h * 1.6667
        n_lines = len(lines)
        if just[0] == 'B':
            shift0 = (n_lines - 1) * step
        elif just[0] == 'M':
            shift0 = (n_lines - 1) * step / 2.0
        else:
            shift0 = 0.0
        down = G.polar((0, 0), math.radians(rot) - math.pi / 2, 1.0)
        for i, ln in enumerate(lines):
            off = shift0 - i * step
            q = (p[0] - down[0] * off, p[1] - down[1] * off)
            _ent_head(w, 'TEXT', a, None)
            w(10, q[0]); w(20, q[1]); w(30, 0.0); w(40, h); w(1, _enc(ln))
            if rot:
                w(50, rot)
            w(7, 'STANDARD')
            if hj or vj:
                w(72, hj); w(11, q[0]); w(21, q[1]); w(31, 0.0); w(73, vj)
        return n_lines
    if e.key == 'pol':
        n = 0
        rings = []
        if e.geom.isMultipart():
            for poly in e.geom.asMultiPolygon():
                rings.extend(poly)
        else:
            rings.extend(e.geom.asPolygon())
        if k in ('DIMARROW', 'SOLID') and len(rings) == 1 and len(rings[0]) in (4, 5):
            r = [(q.x(), q.y()) for q in rings[0][:-1]]
            if len(r) == 3:
                r.append(r[2])
            _ent_head(w, 'SOLID', a, None)
            order = [r[0], r[1], r[3], r[2]]
            for j, q in enumerate(order):
                w(10 + j, q[0]); w(20 + j, q[1]); w(30 + j, 0.0)
            return 1
        for ring in rings:
            _poly(w, a, [(q.x(), q.y()) for q in ring[:-1]], True)
            n += 1
        return n
    # líneas
    if k == 'LINE':
        s = E.entity_segs(e)
        if s:
            _ent_head(w, 'LINE', a, None)
            w(10, s[0][1][0]); w(20, s[0][1][1]); w(30, 0.0); w(11, s[0][2][0]); w(21, s[0][2][1]); w(31, 0.0)
            return 1
    if k == 'CIRCLE' and d.get('c'):
        _ent_head(w, 'CIRCLE', a, None)
        w(10, float(d['c'][0])); w(20, float(d['c'][1])); w(30, 0.0); w(40, float(d['r']))
        return 1
    if k == 'ARC' and d.get('c'):
        _ent_head(w, 'ARC', a, None)
        w(10, float(d['c'][0])); w(20, float(d['c'][1])); w(30, 0.0); w(40, float(d['r']))
        w(50, math.degrees(d['a0']) % 360.0); w(51, math.degrees(d['a0'] + d['sw']) % 360.0)
        return 1
    if 'v' in d and d.get('v'):
        _poly(w, a, d['v'], d.get('closed', False), a.get('altura') or 0.0)
        return 1
    n = 0
    for part in E.geom_lines(e.geom):
        if len(part) >= 2:
            closed = len(part) > 3 and G.same(part[0], part[-1])
            _poly(w, a, part[:-1] if closed else part, closed)
            n += 1
    return n
