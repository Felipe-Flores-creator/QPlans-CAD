"""Simbología de las capas de dibujo.

Convierte las propiedades CAD (color PorCapa, tipo de línea, grosor,
transparencia, patrones de sombreado, estilos de texto) en simbología QGIS
mediante expresiones, de modo que al cambiar una capa CAD todo se actualiza.
"""
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtCore import Qt
from qgis.core import (Qgis, QgsExpression, QgsFeatureRequest, QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol,
                       QgsPalLayerSettings, QgsProperty, QgsRuleBasedRenderer, QgsSimpleFillSymbolLayer,
                       QgsSimpleLineSymbolLayer, QgsSimpleMarkerSymbolLayer, QgsLinePatternFillSymbolLayer,
                       QgsPointPatternFillSymbolLayer, QgsGradientFillSymbolLayer, QgsSymbolLayer,
                       QgsTextBufferSettings, QgsTextFormat, QgsVectorLayerSimpleLabeling, QgsPropertyCollection, QgsSVGFillSymbolLayer)

from .document import DEFAULT_LINETYPES
from .log import ignorado

MM = Qgis.RenderUnit.Millimeters
MU = Qgis.RenderUnit.MapUnits

# patrón: (descripción, [(ángulo, separación, desfase), ...] ) ; 'dots' = puntos
HATCH_PATTERNS = {
    'SOLID': ('Sólido', None),
    'ANSI31': ('ANSI31 - hierro, ladrillo, piedra (45°)', [(45, 3.175)]),
    'ANSI32': ('ANSI32 - acero', [(45, 9.525), (45, 9.525, 1.6)]),
    'ANSI33': ('ANSI33 - bronce, latón, cobre', [(45, 6.35), (45, 6.35, 3.17)]),
    'ANSI34': ('ANSI34 - plástico, goma', [(45, 19.05), (45, 19.05, 1.6), (45, 19.05, 3.2)]),
    'ANSI35': ('ANSI35 - ladrillo refractario', [(45, 6.35), (45, 6.35, 1.6)]),
    'ANSI36': ('ANSI36 - mármol, vidrio', [(45, 5.7)]),
    'ANSI37': ('ANSI37 - plomo, zinc, magnesio', [(45, 3.175), (135, 3.175)]),
    'ANSI38': ('ANSI38 - aluminio', [(45, 3.175), (135, 6.35)]),
    'AR-BRSTD': ('AR-BRSTD - ladrillo estándar (aprox.)', [(0, 67.7), (90, 203.2)]),
    'AR-CONC': ('AR-CONC - hormigón (aprox.)', 'dots', 8.0),
    'AR-SAND': ('AR-SAND - arena (aprox.)', 'dots', 3.0),
    'AR-PARQ1': ('AR-PARQ1 - parqué (aprox.)', [(0, 30.0), (90, 30.0)]),
    'EARTH': ('EARTH - tierra (aprox.)', [(0, 6.35), (90, 6.35)]),
    'GRASS': ('GRASS - césped (aprox.)', 'dots', 12.0),
    'GRAVEL': ('GRAVEL - grava (aprox.)', 'dots', 6.0),
    'HONEY': ('HONEY - panal', [(0, 5.5), (60, 5.5), (120, 5.5)]),
    'NET': ('NET - rejilla', [(0, 3.175), (90, 3.175)]),
    'NET3': ('NET3 - rejilla a 60°', [(0, 3.175), (60, 3.175), (120, 3.175)]),
    'LINE': ('LINE - líneas horizontales', [(0, 3.175)]),
    'DASH': ('DASH - trazos (aprox.)', [(0, 3.175)]),
    'DOTS': ('DOTS - puntos', 'dots', 2.5),
    'CROSS': ('CROSS - cruces (aprox.)', [(0, 6.35), (90, 6.35)]),
    'ZIGZAG': ('ZIGZAG (aprox.)', [(45, 4.0), (135, 4.0)]),
    'SQUARE': ('SQUARE - cuadrados', [(0, 3.175), (90, 3.175)]),
    'TRIANG': ('TRIANG - triángulos', [(0, 6.0), (60, 6.0), (120, 6.0)]),
}
# materiales (mosaicos SVG con su medida real en metros a escala 1): césped, baldosas, madera, adoquines...
from . import patterns as _PAT
for _n, (_desc, _fn) in _PAT.DESIGNS.items():
    HATCH_PATTERNS[_n] = (_desc, 'svg')


def q(s):
    return QgsExpression.quotedValue(s)


def _is_dark(hexcol):
    c = QColor(hexcol or '#000000')
    return (0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()) < 128


def fg_color(doc):
    if int(doc.var('PLOTMONO', 0) or 0):
        return '#000000'
    return '#ffffff' if _is_dark(doc.var('BACKGROUND', '#212830')) else '#000000'


# en una composición (al trazar) el fondo es papel blanco; en pantalla, el color de fondo del dibujo
ON_PAPER = '(@layout_name IS NOT NULL)'


def _layer_case(doc, prop, default, field_alias=None):
    parts = ['WHEN "capa" = %s THEN %s' % (q(l['nombre']), q(l.get(prop)) if isinstance(l.get(prop), str)
                                         else repr(l.get(prop))) for l in doc.cad_layers()]
    return 'CASE %s ELSE %s END' % (' '.join(parts), q(default) if isinstance(default, str) else repr(default)) \
        if parts else (q(default) if isinstance(default, str) else repr(default))


def color_expr(doc, field='color'):
    """Expresión con el color final (con transparencia) de una entidad."""
    fg = fg_color(doc)
    if int(doc.var('PLOTMONO', 0) or 0):
        base = q('#000000')
    else:
        lay = _layer_case(doc, 'color', '#ffffff')
        base = 'CASE WHEN "%s" IS NOT NULL AND "%s" NOT IN (\'PorCapa\', \'PorBloque\', \'\') THEN "%s" ELSE %s END' % (
            field, field, field, lay)
    tr = 'CASE WHEN "transparencia" >= 0 THEN "transparencia" ELSE %s END' % _layer_case(doc, 'transparencia', 0)
    return ("with_variable('c', %s, with_variable('t', %s, set_color_part("
            "CASE WHEN lower(@c) = '#ffffff' THEN CASE WHEN %s THEN '#000000' ELSE %s END ELSE @c END, "
            "'alpha', 255 * (1 - coalesce(@t, 0) / 100.0))))" % (base, tr, ON_PAPER, q(fg)))


def width_expr(doc):
    if not int(doc.var('LWDISPLAY', 1)):
        return '0.0'
    return ('with_variable(\'w\', CASE WHEN "grosor" >= 0 THEN "grosor" ELSE %s END, '
            'CASE WHEN %s THEN max(@w, 0.05) WHEN @w <= 0.25 THEN 0.0 ELSE @w END)'
            % (_layer_case(doc, 'grosor', 0.25), ON_PAPER))


def linetype_expr(doc):
    return ('CASE WHEN "tipo_linea" IS NOT NULL AND "tipo_linea" NOT IN (\'PorCapa\', \'PorBloque\', \'\') '
            'THEN "tipo_linea" ELSE %s END' % _layer_case(doc, 'tipo_linea', 'Continuous'))


def dash_expr(doc):
    lts = float(doc.var('LTSCALE', 1.0) or 1.0)
    types = doc.meta.get('tipos_linea') or {k: list(v) for k, v in DEFAULT_LINETYPES.items()}
    parts = []
    for name, val in types.items():
        pat = val[1] if isinstance(val, (list, tuple)) and len(val) > 1 else []
        if not pat:
            continue
        concat = ", ';', ".join('%r * @k' % float(max(x, 0.05)) for x in pat)
        parts.append('WHEN @lt = %s THEN concat(%s)' % (q(name), concat))
    return ("with_variable('lt', %s, with_variable('k', %r * coalesce(\"escala_tl\", 1), CASE %s ELSE '1;0' END))"
            % (linetype_expr(doc), lts, ' '.join(parts) or "WHEN 1=0 THEN ''"))


def visibility_expr(doc):
    conds = []
    hidden = doc.hidden_layers()
    if hidden:
        conds.append('"capa" NOT IN (%s)' % ', '.join(q(n) for n in hidden))
    if doc.hidden:
        conds.append('"uid" NOT IN (%s)' % ', '.join(q(u) for u in doc.hidden))
    if doc.isolated is not None:
        conds.append('"uid" IN (%s)' % (', '.join(q(u) for u in doc.isolated) or "''"))
    return ' AND '.join(conds) or 'TRUE'


# ---------------------------------------------------------------- renderizadores
def _line_layer(doc, dashed, map_width=False):
    sl = QgsSimpleLineSymbolLayer()
    sl.setWidthUnit(MU if map_width else MM)
    sl.setPenCapStyle(Qt.PenCapStyle.FlatCap if map_width else Qt.PenCapStyle.RoundCap)
    sl.setPenJoinStyle(Qt.PenJoinStyle.MiterJoin if map_width else Qt.PenJoinStyle.RoundJoin)
    sl.setDataDefinedProperty(QgsSymbolLayer.Property.StrokeColor, QgsProperty.fromExpression(color_expr(doc)))
    if map_width:
        sl.setDataDefinedProperty(QgsSymbolLayer.Property.StrokeWidth, QgsProperty.fromExpression('"altura"'))
    else:
        sl.setDataDefinedProperty(QgsSymbolLayer.Property.StrokeWidth, QgsProperty.fromExpression(width_expr(doc)))
    if dashed:
        sl.setUseCustomDashPattern(True)
        sl.setCustomDashPatternUnit(MU)
        sl.setCustomDashVector([5.0, 2.0])
        sl.setDataDefinedProperty(QgsSymbolLayer.Property.CustomDash, QgsProperty.fromExpression(dash_expr(doc)))
    sym = QgsLineSymbol()
    sym.changeSymbolLayer(0, sl)
    return sym


def _rule(sym, label, filt):
    r = QgsRuleBasedRenderer.Rule(sym, 0, 0, filt, label)
    return r


def _ordered(renderer):
    renderer.setOrderBy(QgsFeatureRequest.OrderBy([QgsFeatureRequest.OrderByClause('orden', True)]))
    renderer.setOrderByEnabled(True)
    return renderer


def lines_renderer(doc):
    root = QgsRuleBasedRenderer.Rule(None)
    vis = QgsRuleBasedRenderer.Rule(None, 0, 0, visibility_expr(doc), 'visible')
    root.appendChild(vis)
    lt = linetype_expr(doc)
    vis.appendChild(_rule(_line_layer(doc, False, True), 'Polilínea con grosor', '"altura" > 0'))
    vis.appendChild(_rule(_line_layer(doc, False), 'Continua', '(coalesce("altura",0) <= 0) AND (%s) = \'Continuous\'' % lt))
    vis.appendChild(_rule(_line_layer(doc, True), 'Discontinua', '(coalesce("altura",0) <= 0) AND (%s) <> \'Continuous\'' % lt))
    return _ordered(QgsRuleBasedRenderer(root))


def _fill_solid(doc, bg=False):
    fl = QgsSimpleFillSymbolLayer()
    fl.setStrokeStyle(Qt.PenStyle.NoPen)
    if bg:
        fl.setColor(QColor(doc.var('BACKGROUND', '#212830')))
        fl.setDataDefinedProperty(QgsSymbolLayer.Property.FillColor, QgsProperty.fromExpression(
            "CASE WHEN %s THEN '#ffffff' ELSE %s END" % (ON_PAPER, q(doc.var('BACKGROUND', '#212830')))))
    else:
        fl.setDataDefinedProperty(QgsSymbolLayer.Property.FillColor, QgsProperty.fromExpression(color_expr(doc)))
    sym = QgsFillSymbol()
    sym.changeSymbolLayer(0, fl)
    return sym


def _fill_outline(doc):
    sym = QgsFillSymbol()
    fl = QgsSimpleFillSymbolLayer()
    fl.setBrushStyle(Qt.BrushStyle.NoBrush)
    fl.setStrokeWidthUnit(MM)
    fl.setDataDefinedProperty(QgsSymbolLayer.Property.StrokeColor, QgsProperty.fromExpression(color_expr(doc)))
    fl.setDataDefinedProperty(QgsSymbolLayer.Property.StrokeWidth, QgsProperty.fromExpression(width_expr(doc)))
    sym.changeSymbolLayer(0, fl)
    return sym


def _fill_pattern(doc, name):
    spec = HATCH_PATTERNS[name]
    sym = QgsFillSymbol()
    sym.deleteSymbolLayer(0)
    col = QgsProperty.fromExpression(color_expr(doc))
    if spec[1] == 'svg':
        src, width = _PAT.svg_embedded(name)        # incrustado: nunca falta el archivo
        sl = QgsSVGFillSymbolLayer(src, width, 0.0)
        sl.setPatternWidthUnit(MU)
        sl.setDataDefinedProperty(QgsSymbolLayer.Property.Width,
                                  QgsProperty.fromExpression('%r * coalesce("escala_pat",1)' % width))
        sl.setDataDefinedProperty(QgsSymbolLayer.Property.Angle, QgsProperty.fromExpression('coalesce("angulo_pat",0)'))
        sl.setDataDefinedProperty(QgsSymbolLayer.Property.StrokeColor, col)
        sl.setSvgFillColor(QColor(0, 0, 0, 0))
        sl.setSvgStrokeWidth(0.18)
        sl.setSvgStrokeWidthUnit(MM)
        try:
            sl.setSubSymbol(None)          # sin contorno propio: el borde lo dibuja el sombreado si corresponde
        except Exception:
            ignorado('core.styling._fill_pattern')
        sym.appendSymbolLayer(sl)
        return sym
    if spec[1] == 'dots':
        pl = QgsPointPatternFillSymbolLayer()
        pl.setDistanceXUnit(MU)
        pl.setDistanceYUnit(MU)
        dist = spec[2]
        pl.setDataDefinedProperty(QgsSymbolLayer.Property.DistanceX,
                                  QgsProperty.fromExpression('%r * coalesce("escala_pat",1)' % dist))
        pl.setDataDefinedProperty(QgsSymbolLayer.Property.DistanceY,
                                  QgsProperty.fromExpression('%r * coalesce("escala_pat",1)' % dist))
        msym = QgsMarkerSymbol()
        ml = QgsSimpleMarkerSymbolLayer()
        ml.setShape(Qgis.MarkerShape.Circle)
        ml.setSize(0.5)
        ml.setStrokeStyle(Qt.PenStyle.NoPen)
        ml.setDataDefinedProperty(QgsSymbolLayer.Property.FillColor, col)
        msym.changeSymbolLayer(0, ml)
        pl.setSubSymbol(msym)
        sym.appendSymbolLayer(pl)
        return sym
    for fam in spec[1]:
        ang, d = fam[0], fam[1]
        off = fam[2] if len(fam) > 2 else 0.0
        ll = QgsLinePatternFillSymbolLayer()
        ll.setDistanceUnit(MU)
        ll.setOffsetUnit(MU)
        ll.setOffset(off)
        ll.setDataDefinedProperty(QgsSymbolLayer.Property.LineAngle,
                                  QgsProperty.fromExpression('%r + coalesce("angulo_pat",0)' % float(ang)))
        ll.setDataDefinedProperty(QgsSymbolLayer.Property.LineDistance,
                                  QgsProperty.fromExpression('%r * coalesce("escala_pat",1)' % float(d)))
        lsym = QgsLineSymbol()
        sl = QgsSimpleLineSymbolLayer()
        sl.setWidth(0.0)
        sl.setDataDefinedProperty(QgsSymbolLayer.Property.StrokeColor, col)
        lsym.changeSymbolLayer(0, sl)
        ll.setSubSymbol(lsym)
        sym.appendSymbolLayer(ll)
    return sym


def _fill_gradient(doc):
    gl = QgsGradientFillSymbolLayer()
    gl.setDataDefinedProperty(QgsSymbolLayer.Property.FillColor, QgsProperty.fromExpression(color_expr(doc)))
    gl.setColor2(QColor(doc.var('BACKGROUND', '#212830')))
    gl.setDataDefinedProperty(QgsSymbolLayer.Property.Angle, QgsProperty.fromExpression('coalesce("angulo_pat",0)'))
    sym = QgsFillSymbol()
    sym.changeSymbolLayer(0, gl)
    return sym


def used_patterns(doc):
    """Patrones de sombreado que el dibujo usa (el documento los anota al leer y al escribir)."""
    return set(getattr(doc, 'patterns', None) or ())


def patterns_outdated(doc):
    """¿Hay un sombreado con un patrón que todavía no tiene regla de dibujo?"""
    have = getattr(doc, '_styled_patterns', None)
    if have is None:
        return True
    return any(n in HATCH_PATTERNS and n != 'SOLID' and n not in have for n in used_patterns(doc))


def polygons_renderer(doc):
    root = QgsRuleBasedRenderer.Rule(None)
    vis = QgsRuleBasedRenderer.Rule(None, 0, 0, visibility_expr(doc), 'visible')
    root.appendChild(vis)
    fill_on = int(doc.var('FILLMODE', 1))
    vis.appendChild(_rule(_fill_solid(doc, bg=True), 'Cobertura', '"entidad" = \'WIPEOUT\''))
    if fill_on:
        vis.appendChild(_rule(_fill_solid(doc), 'Relleno sólido',
                              '"entidad" IN (\'SOLID\', \'DONUT\', \'DIMARROW\') OR ("entidad" = \'HATCH\' AND "patron" = \'SOLID\')'))
        vis.appendChild(_rule(_fill_gradient(doc), 'Degradado', '"entidad" = \'GRADIENT\''))
        # solo los patrones que el dibujo usa: cada regla prepara su símbolo (mosaicos SVG incluidos) en
        # cada redibujado aunque no haya nada que pintar; con ~40 patrones eso costaba decenas de ms
        styled = []
        for name in sorted(used_patterns(doc)):
            if name == 'SOLID' or name not in HATCH_PATTERNS:
                continue
            styled.append(name)
            vis.appendChild(_rule(_fill_pattern(doc, name), HATCH_PATTERNS[name][0],
                                  '"entidad" = \'HATCH\' AND "patron" = %s' % q(name)))
        vis.appendChild(_rule(_fill_pattern(doc, 'ANSI31'), 'Sombreado (otro patrón)',
                              '"entidad" = \'HATCH\' AND "patron" NOT IN (%s)' % ', '.join(q(n) for n in styled + ['SOLID'])))
        doc._styled_patterns = set(styled)
    else:
        vis.appendChild(_rule(_fill_outline(doc), 'Rellenos desactivados (FILLMODE=0)',
                              '"entidad" IN (\'SOLID\', \'DONUT\', \'DIMARROW\', \'HATCH\', \'GRADIENT\')'))
    vis.appendChild(_rule(_fill_outline(doc), 'Contorno',
                          '"entidad" NOT IN (\'WIPEOUT\', \'SOLID\', \'DONUT\', \'DIMARROW\', \'HATCH\', \'GRADIENT\')'))
    return _ordered(QgsRuleBasedRenderer(root))


def points_renderer(doc):
    root = QgsRuleBasedRenderer.Rule(None)
    vis = QgsRuleBasedRenderer.Rule(None, 0, 0, visibility_expr(doc), 'visible')
    root.appendChild(vis)
    pdmode = int(doc.var('PDMODE', 0) or 0)
    pdsize = float(doc.var('PDSIZE', 0) or 0)
    shape = {0: Qgis.MarkerShape.Circle, 2: Qgis.MarkerShape.Cross, 3: Qgis.MarkerShape.Cross2,
             32: Qgis.MarkerShape.Circle, 33: Qgis.MarkerShape.Circle, 34: Qgis.MarkerShape.Cross,
             35: Qgis.MarkerShape.Cross2, 64: Qgis.MarkerShape.Square, 66: Qgis.MarkerShape.Cross}.get(pdmode, Qgis.MarkerShape.Cross)
    ml = QgsSimpleMarkerSymbolLayer()
    ml.setShape(shape)
    if pdsize > 0:
        ml.setSizeUnit(MU)
        ml.setSize(pdsize)
    elif pdsize < 0:
        ml.setSize(abs(pdsize))
    else:
        ml.setSize(1.0 if pdmode == 0 else 3.0)
    ml.setDataDefinedProperty(QgsSymbolLayer.Property.StrokeColor, QgsProperty.fromExpression(color_expr(doc)))
    if pdmode == 0:
        ml.setDataDefinedProperty(QgsSymbolLayer.Property.FillColor, QgsProperty.fromExpression(color_expr(doc)))
    else:
        ml.setColor(QColor(0, 0, 0, 0))
    sym = QgsMarkerSymbol()
    sym.changeSymbolLayer(0, ml)
    vis.appendChild(_rule(sym, 'Punto', '"entidad" = \'POINT\''))
    inv = QgsMarkerSymbol()
    il = QgsSimpleMarkerSymbolLayer()
    il.setSize(0.01)
    il.setColor(QColor(0, 0, 0, 0))
    il.setStrokeStyle(Qt.PenStyle.NoPen)
    inv.changeSymbolLayer(0, il)
    vis.appendChild(_rule(inv, 'Texto', '"entidad" <> \'POINT\''))
    return _ordered(QgsRuleBasedRenderer(root))


def font_expr(doc):
    styles = doc.meta.get('estilos_texto', {})
    parts = ['WHEN "estilo" = %s THEN %s' % (q(n), q(s.get('fuente') or 'Arial')) for n, s in styles.items()]
    return 'CASE %s ELSE \'Arial\' END' % ' '.join(parts) if parts else "'Arial'"


def text_labeling(doc):
    s = QgsPalLayerSettings()
    s.fieldName = 'texto'
    s.isExpression = False
    fmt = QgsTextFormat()
    fmt.setSizeUnit(MU)
    fmt.setSize(2.5)
    fmt.setColor(QColor(fg_color(doc)))
    # fondo del número de una cota: despeja las líneas y sombreados que le pasan por detrás (DIMTFILL)
    halo = QgsTextBufferSettings()
    halo.setEnabled(False)
    halo.setSizeUnit(MU)
    halo.setSize(0.5)
    fmt.setBuffer(halo)
    s.setFormat(fmt)
    try:
        s.placementSettings().setOverlapHandling(Qgis.LabelOverlapHandling.AllowOverlapAtNoCost)
        s.placementSettings().setAllowDegradedPlacement(True)
    except Exception:
        ignorado('core.styling.text_labeling')
    try:
        s.obstacleSettings().setIsObstacle(False)
    except Exception:
        ignorado('core.styling.text_labeling')
    try:
        s.upsidedownLabels = Qgis.UpsideDownLabelHandling.AlwaysAllowUpsideDown
    except Exception:
        ignorado('core.styling.text_labeling')
    try:
        s.multilineAlign = Qgis.LabelMultiLineAlignment.FollowPlacement
    except Exception:
        ignorado('core.styling.text_labeling')
    P = QgsPalLayerSettings.Property
    dd = s.dataDefinedProperties()
    dd.setProperty(P.Size, QgsProperty.fromExpression('coalesce("altura", 2.5) / 0.716'))
    dd.setProperty(P.Color, QgsProperty.fromExpression(color_expr(doc)))
    dd.setProperty(P.PositionX, QgsProperty.fromExpression('$x'))
    dd.setProperty(P.PositionY, QgsProperty.fromExpression('$y'))
    dd.setProperty(P.LabelRotation, QgsProperty.fromExpression('360 - coalesce("rotacion", 0)'))
    dd.setProperty(P.Family, QgsProperty.fromExpression(font_expr(doc)))
    # QGIS solo admite CASE WHEN condición (no CASE valor WHEN ...): con la otra forma la justificación se ignoraba
    dd.setProperty(P.Hali, QgsProperty.fromExpression(
        "CASE WHEN substr(\"justif\", 2, 1) = 'C' THEN 'Center' WHEN substr(\"justif\", 2, 1) = 'R' THEN 'Right' "
        "ELSE 'Left' END"))
    dd.setProperty(P.Vali, QgsProperty.fromExpression(
        "CASE WHEN substr(\"justif\", 1, 1) = 'M' THEN 'Half' WHEN substr(\"justif\", 1, 1) = 'T' THEN 'Cap' "
        "ELSE 'Base' END"))
    if int(doc.var('DIMTFILL', 1) or 0):
        dd.setProperty(P.BufferDraw, QgsProperty.fromExpression('"entidad" = \'DIMTEXT\''))
        dd.setProperty(P.BufferSize, QgsProperty.fromExpression('coalesce("altura", 2.5) * 0.2'))
        dd.setProperty(P.BufferColor, QgsProperty.fromExpression(
            "CASE WHEN %s THEN '#ffffff' ELSE %s END" % (ON_PAPER, q(doc.var('BACKGROUND', '#212830')))))
    show = "(%s) AND \"entidad\" <> 'POINT' AND coalesce(\"texto\", '') <> ''" % visibility_expr(doc)
    if int(doc.var('QTEXTMODE', 0) or 0):
        show = 'FALSE'
    dd.setProperty(P.Show, QgsProperty.fromExpression(show))
    s.setDataDefinedProperties(dd)
    s.priority = 10
    return QgsVectorLayerSimpleLabeling(s)


def apply_3d(doc):
    try:
        from qgis._3d import QgsPolygon3DSymbol, QgsVectorLayer3DRenderer, QgsAbstract3DSymbol
        sym = QgsPolygon3DSymbol()
        props = sym.dataDefinedProperties()
        props.setProperty(QgsAbstract3DSymbol.Property.ExtrusionHeight, QgsProperty.fromField('altura_3d'))
        props.setProperty(QgsAbstract3DSymbol.Property.Height, QgsProperty.fromField('elev'))
        sym.setDataDefinedProperties(props)
        doc.layers['pol'].setRenderer3D(QgsVectorLayer3DRenderer(sym))
    except Exception:
        ignorado('core.styling.apply_3d')


def apply(doc):
    """Reconstruye toda la simbología del dibujo."""
    doc.layers['lin'].setRenderer(lines_renderer(doc))
    doc.layers['pol'].setRenderer(polygons_renderer(doc))
    pto = doc.layers['pto']
    pto.setRenderer(points_renderer(doc))
    pto.setLabeling(text_labeling(doc))
    pto.setLabelsEnabled(True)
    apply_3d(doc)
    _store_filter(doc)


def _store_filter(doc):
    doc._vis_expr = visibility_expr(doc)


def apply_filters(doc):
    """Actualiza solo la visibilidad (capas apagadas, aislar, ocultar)."""
    expr = visibility_expr(doc)
    if getattr(doc, '_vis_expr', None) == expr:
        return
    for key in ('lin', 'pol', 'pto'):
        r = doc.layers[key].renderer()
        if isinstance(r, QgsRuleBasedRenderer) and r.rootRule().children():
            r.rootRule().children()[0].setFilterExpression(expr)
    lab = doc.layers['pto'].labeling()
    if lab is not None:
        s = QgsPalLayerSettings(lab.settings())
        dd = s.dataDefinedProperties()
        dd.setProperty(QgsPalLayerSettings.Property.Show, QgsProperty.fromExpression(
            "(%s) AND \"entidad\" <> 'POINT' AND coalesce(\"texto\", '') <> ''" % expr))
        s.setDataDefinedProperties(dd)
        doc.layers['pto'].setLabeling(QgsVectorLayerSimpleLabeling(s))
    doc._vis_expr = expr
