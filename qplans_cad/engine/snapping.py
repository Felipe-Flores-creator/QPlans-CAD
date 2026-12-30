"""Referencias a objetos (OSNAP) como las de AutoCAD.

snap() busca, alrededor del cursor, los puntos característicos de los
objetos visibles: Punto final, Punto medio, Centro, Centro geométrico,
Nodo, Cuadrante, Intersección, Extensión, Inserción, Perpendicular,
Tangente y Cercano. Devuelve el mejor (más cercano y con prioridad).
"""
import math

from qgis.core import QgsGeometry, QgsPointXY, QgsRectangle

from ..core import entities as E
from ..core import geom as G
from ..core.log import ignorado

PRIORITY = {'END': 0, 'INT': 1, 'CEN': 2, 'MID': 3, 'QUA': 4, 'NOD': 5, 'INS': 6, 'GCE': 7, 'TAN': 8, 'PER': 9,
            'EXT': 10, 'PAR': 11, 'APP': 12, 'NEA': 20}
NAMES = {'END': 'Punto final', 'MID': 'Punto medio', 'CEN': 'Centro', 'GCE': 'Centro geométrico', 'NOD': 'Nodo',
         'QUA': 'Cuadrante', 'INT': 'Intersección', 'EXT': 'Extensión', 'INS': 'Inserción', 'PER': 'Perpendicular',
         'TAN': 'Tangente', 'NEA': 'Cercano', 'APP': 'Intersección ficticia', 'PAR': 'Paralelo', 'GRID': 'Rejilla'}

# elementos paramétricos cuyo punto de inserción es su centro
CENTRED = {'COLUMN', 'FOOTING'}


def _segs_of(ent):
    if ent.key == 'pto':
        return []
    if ent.key == 'pol':
        out = []
        for part in E.geom_lines(ent.geom):
            for i in range(len(part) - 1):
                out.append(('L', part[i], part[i + 1]))
        return out
    return E.entity_segs(ent)


def _ang_in_arc(s, a):
    if abs(s[4]) >= G.TAU - 1e-9:
        return True
    if s[4] > 0:
        return G.norm_ang(a - s[3]) <= s[4] + 1e-9
    return G.norm_ang(s[3] - a) <= -s[4] + 1e-9


class Snapper:
    def __init__(self, engine):
        self.engine = engine

    def snap(self, p, tol, modes, base=None):
        """p: punto del cursor; modes: conjunto de códigos; base: último punto (PER, TAN)."""
        doc = self.engine.doc
        if doc is None or not modes:
            return None, None
        rect = QgsRectangle(p[0] - tol, p[1] - tol, p[0] + tol, p[1] + tol)
        ents = list(doc.entities(rect=rect))
        cands = []

        def add(q, code):
            if q is None:
                return
            d = G.dist(q, p)
            if d <= tol:
                cands.append((PRIORITY.get(code, 50), d, q, code))
        all_segs = []
        ins = doc.meta.get('inserciones') or {}
        urb = doc.meta.get('urbanos') or {}
        seen_ins = set()
        for e in ents:
            segs = _segs_of(e)
            all_segs.extend(segs)
            if e.key == 'pto':
                q = E.point_of(e.geom)
                if e.kind == 'POINT' and 'NOD' in modes:
                    add(q, 'NOD')
                elif 'INS' in modes:
                    add(q, 'INS')
            if 'INS' in modes and e.a.get('inst') in ins and e.a['inst'] not in seen_ins:
                seen_ins.add(e.a['inst'])
                add(tuple(ins[e.a['inst']]['p']), 'INS')
            if 'CEN' in modes and e.a.get('inst') in urb and e.a['inst'] not in seen_ins:
                seen_ins.add(e.a['inst'])
                if urb[e.a['inst']].get('tipo') in CENTRED:         # vigas, ejes y zapatas van al centro del pilar
                    add(tuple(urb[e.a['inst']]['v'][0][:2]), 'CEN')
            if 'NOD' in modes and e.kind == 'DIM':
                for k in ('p1', 'p2', 'c', 'v', 'p'):
                    if isinstance(e.d.get(k), list):
                        add(tuple(e.d[k]), 'NOD')
            if 'GCE' in modes and (e.key == 'pol' or e.d.get('closed')) and e.kind not in ('DIMARROW',):
                try:
                    c = e.geom.centroid().asPoint() if e.key == 'pol' else \
                        QgsGeometry.fromPolygonXY([[QgsPointXY(*x) for x in G.segs_points(segs)]]).centroid().asPoint()
                    add((c.x(), c.y()), 'GCE')
                except Exception:
                    ignorado('engine.snapping.add')
            if 'CEN' in modes and e.kind == 'ELLIPSE':
                add(tuple(e.d['c']), 'CEN')
            if e.kind in ('SPLINE', 'ELLIPSE') and 'END' in modes:
                pts = E.geom_lines(e.geom)[0] if E.geom_lines(e.geom) else []
                if pts:
                    add(pts[0], 'END')
                    add(pts[-1], 'END')
                continue
            for s in segs:
                if e.kind in ('SPLINE', 'ELLIPSE'):
                    break
                if s[0] == 'L':
                    if 'END' in modes:
                        add(s[1], 'END')
                        add(s[2], 'END')
                    if 'MID' in modes:
                        add(G.mid(s[1], s[2]), 'MID')
                else:
                    full = abs(s[4]) >= G.TAU - 1e-9
                    if 'END' in modes and not full:
                        add(G.seg_start(s), 'END')
                        add(G.seg_end(s), 'END')
                    if 'MID' in modes and not full:
                        add(G.seg_mid(s), 'MID')
                    if 'CEN' in modes:
                        # el centro se engancha al pasar por el borde, como en AutoCAD
                        if G.seg_nearest(s, p)[1] <= tol or G.dist(s[1], p) <= tol:
                            dc = G.dist(s[1], p)
                            cands.append((PRIORITY['CEN'], dc if dc <= tol else tol * 0.3, s[1], 'CEN'))
                    if 'QUA' in modes:
                        for k in range(4):
                            a = k * math.pi / 2
                            if _ang_in_arc(s, a):
                                add(G.polar(s[1], a, s[2]), 'QUA')
                if base is not None and 'PER' in modes:
                    if s[0] == 'L':
                        u = G.sub(s[2], s[1])
                        L2 = G.dot(u, u)
                        if L2 > 0:
                            t = G.dot(G.sub(base, s[1]), u) / L2
                            if -1e-9 <= t <= 1 + 1e-9:
                                add(G.add(s[1], G.mul(u, t)), 'PER')
                    else:
                        a = G.angle_of(s[1], base)
                        for aa in (a, a + math.pi):
                            if _ang_in_arc(s, aa):
                                add(G.polar(s[1], aa, s[2]), 'PER')
                if base is not None and 'TAN' in modes and s[0] == 'A':
                    d = G.dist(base, s[1])
                    if d > s[2]:
                        a = G.angle_of(s[1], base)
                        da = math.acos(s[2] / d)
                        for aa in (a + da, a - da):
                            if _ang_in_arc(s, aa):
                                add(G.polar(s[1], aa, s[2]), 'TAN')
        if 'INT' in modes and len(all_segs) > 1:
            for i in range(len(all_segs)):
                for j in range(i + 1, len(all_segs)):
                    for q in G.seg_intersections(all_segs[i], all_segs[j]):
                        add(q, 'INT')
        if 'EXT' in modes and not cands:
            big = QgsRectangle(p[0] - tol * 40, p[1] - tol * 40, p[0] + tol * 40, p[1] + tol * 40)
            for e in doc.entities(rect=big, keys=('lin',)):
                for s in E.entity_segs(e):
                    if s[0] != 'L':
                        continue
                    u = G.sub(s[2], s[1])
                    L2 = G.dot(u, u)
                    if L2 <= 0:
                        continue
                    t = G.dot(G.sub(p, s[1]), u) / L2
                    if t < 0 or t > 1:
                        q = G.add(s[1], G.mul(u, t))
                        if G.dist(q, p) <= tol * 0.6:
                            cands.append((PRIORITY['EXT'], G.dist(q, p), q, 'EXT'))
                            self.ext_line = (s[1] if t < 0 else s[2], q)
        if 'NEA' in modes and not cands:
            for s in all_segs:
                q, d, _ = G.seg_nearest(s, p)
                add(q, 'NEA')
        if not cands:
            return None, None
        # gana el marcador más cercano; a distancias parecidas decide la prioridad (FIN antes que MED...)
        step = max(tol * 0.1, 1e-12)
        cands.sort(key=lambda c: (c[1] > tol * 0.35, int(c[1] / step), c[0], c[1]))
        return cands[0][2], cands[0][3]
