"""Modelo nativo → PPTX editable (python-pptx).

Equivalencias:
  texto     → cuadro de texto con párrafos y fragmentos (negrita, color, tracking, mayúsculas)
  forma     → autoforma (rect, elipse, triángulo, paralelogramo, chevrón) o conector (línea)
  ícono     → grupo de formas libres vectoriales (recoloreables en PowerPoint)
  logotipo  → imagen PNG oficial
  imagen    → imagen con recorte (cubrir/contener/estirar) y velo opcional
  tabla     → tabla nativa sin estilo de Office, con líneas y rellenos de marca
  gráfica   → gráfica nativa (datos editables en PowerPoint)
Unidades: 1 px del modelo = 9,525 EMU (96 dpi); 1 px = 0.75 pt.
"""

from __future__ import annotations

import io
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

from ..schemas.document import (
    ChartElement,
    IconElement,
    ImageElement,
    LogoElement,
    Paragraph,
    PresentationDocument,
    ShapeElement,
    Slide,
    TableElement,
    TextElement,
    TextStyle,
)
from .svgpath import apply_transform, sample

EMU_PX = 9525
PT_PX = 0.75
NO_STYLE_TABLE = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # «Sin estilo, sin cuadrícula» de Office
LOGO_FILES = {"meor-blue": "meor-blue.png", "meor-white": "meor-white.png", "isotipo": "isotipo.png", "isotipo-yellow-bg": "isotipo-yellow-bg.png"}
SERIES_PALETTE = ["navy", "yellow", "gray-500", "slate", "navy-600", "gray-300", "blue-corporate", "teal-deep"]
SERIES_PALETTE_DARK = ["yellow", "white", "gray-400", "gray-500", "navy-600", "yellow-600", "gray-300", "slate"]
_AUTO = re.compile(r"\{\{(folio|capitulo)\}\}")


def emu(px: float) -> Emu:
    return Emu(int(round(px * EMU_PX)))


@dataclass
class ExportOptions:
    fonts: str = "marca"  # marca | compatible (Arial)
    placeholders: bool = True  # dibujar espacios para fotografía pendientes


@dataclass
class Context:
    doc: PresentationDocument
    theme: dict
    icons: dict[str, dict]
    brand_dir: Path
    load_asset: Callable[[str], bytes]
    options: ExportOptions = field(default_factory=ExportOptions)
    warnings: list[str] = field(default_factory=list)

    def color(self, ref: str | None, fallback: str = "#22263E") -> str:
        if not ref:
            return fallback
        if ref.startswith("token:"):
            return self.theme["colors"].get(ref[6:], {}).get("value", fallback)
        return ref

    def rgb(self, ref: str | None, fallback: str = "#22263E") -> RGBColor:
        return RGBColor.from_string(self.color(ref, fallback).lstrip("#").upper())


def luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


# ---------------------------------------------------------------------------
# Utilidades XML
# ---------------------------------------------------------------------------

def _set_alpha(color_parent, opacity: float) -> None:
    """Agrega <a:alpha> al color sólido dentro de `color_parent` (spPr o similar)."""
    if opacity >= 1:
        return
    for clr in color_parent.iter(qn("a:srgbClr")):
        for a in clr.findall(qn("a:alpha")):
            clr.remove(a)
        etree.SubElement(clr, qn("a:alpha"), val=str(int(round(opacity * 100000))))
        break


def _fill(shape, ctx: Context, color: str | None, opacity: float = 1) -> None:
    if not color:
        shape.fill.background()
        return
    shape.fill.solid()
    shape.fill.fore_color.rgb = ctx.rgb(color)
    _set_alpha(shape._element.spPr.find(qn("a:solidFill")), opacity)


def _no_line(shape) -> None:
    shape.line.fill.background()


def _round_line(shape) -> None:
    ln = shape._element.spPr.find(qn("a:ln"))
    if ln is None:
        return
    ln.set("cap", "rnd")
    for tag in ("a:round", "a:bevel", "a:miter"):
        for x in ln.findall(qn(tag)):
            ln.remove(x)
    etree.SubElement(ln, qn("a:round"))


# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------

@dataclass
class ResolvedStyle:
    font: str
    size_px: float
    bold: bool
    italic: bool
    color: str
    line_height: float
    letter_spacing: float
    upper: bool
    align: str


def resolve_style(ctx: Context, style: TextStyle) -> ResolvedStyle:
    fmt = ctx.doc.format.id
    scale = ctx.theme["typeScales"].get(fmt, {})
    spec = scale.get(style.typeStyle) or scale.get("body") or {}
    role = style.fontRole or spec.get("role", "body")
    font_spec = ctx.theme["fontSets"].get(ctx.doc.fontSetId, {}).get(role, {"family": "Lato", "weight": 400})
    weight = style.fontWeight or font_spec.get("weight", 400)
    family = style.fontFamily or font_spec.get("family", "Lato")
    if ctx.options.fonts == "compatible":
        family = "Arial"
    elif family == "Lato" and weight >= 900:
        family = "Lato Black"
    elif family in ("halyard-display", "halyard-text"):
        family = "Halyard Display"
    return ResolvedStyle(
        font=family,
        size_px=style.fontSize or spec.get("size", 24),
        bold=weight >= 600 and family != "Lato Black",
        italic=style.italic,
        color=ctx.color(style.color),
        line_height=style.lineHeight or spec.get("lineHeight", 1.3),
        letter_spacing=style.letterSpacing if style.letterSpacing is not None else spec.get("letterSpacing", 0),
        upper=style.uppercase if style.uppercase is not None else bool(spec.get("uppercase", False)),
        align=style.align,
    )


ALIGN = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT, "justify": PP_ALIGN.JUSTIFY}
ANCHOR = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE, "bottom": MSO_ANCHOR.BOTTOM}


def _write_paragraphs(ctx: Context, tf, paragraphs: list[Paragraph], st: ResolvedStyle, folio: int, header_bold: bool = False) -> None:
    values = {"folio": f"{folio:02d}", "capitulo": f"{max(folio - 1, 0):02d}"}
    paras = paragraphs or [Paragraph(runs=[])]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = ALIGN.get(p.align or st.align, PP_ALIGN.LEFT)
        para.line_spacing = st.line_height
        if p.spaceAfter:
            para.space_after = Pt(p.spaceAfter * PT_PX)
        prefix = "• " if p.bullet == "disc" else (f"{i + 1}. " if p.bullet == "number" else "")
        runs = p.runs or []
        if not runs:
            # Párrafo vacío: conserva el tamaño de la línea.
            para.font.size = Pt(st.size_px * PT_PX)
            continue
        for j, r in enumerate(runs):
            run = para.add_run()
            text = _AUTO.sub(lambda m: values[m.group(1)], r.text)
            run.text = (prefix if j == 0 else "") + text
            f = run.font
            size = r.fontSize or st.size_px
            f.name = st.font
            f.size = Pt(size * PT_PX)
            f.bold = r.bold if r.bold is not None else (st.bold or header_bold)
            f.italic = r.italic if r.italic is not None else st.italic
            if r.underline:
                f.underline = True
            f.color.rgb = ctx.rgb(r.color) if r.color else RGBColor.from_string(st.color.lstrip("#").upper())
            rpr = run._r.get_or_add_rPr()
            if st.letter_spacing:
                rpr.set("spc", str(int(round(st.letter_spacing * size * PT_PX * 100))))
            if st.upper:
                rpr.set("cap", "all")
            if r.superscript:
                rpr.set("baseline", "30000")


def add_text(ctx: Context, shapes, el: TextElement, folio: int) -> None:
    box = shapes.add_textbox(emu(el.x), emu(el.y), emu(el.width), emu(el.height))
    box.name = el.name or "Texto"
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    pad = emu(el.padding)
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = pad
    tf.vertical_anchor = ANCHOR[el.verticalAlign]
    if el.fill:
        _fill(box, ctx, el.fill.color, el.fill.opacity)
    _write_paragraphs(ctx, tf, el.paragraphs, resolve_style(ctx, el.style), folio)
    if el.rotation:
        box.rotation = el.rotation


# ---------------------------------------------------------------------------
# Formas, íconos, logotipos
# ---------------------------------------------------------------------------

SHAPES = {"rect": MSO_SHAPE.RECTANGLE, "ellipse": MSO_SHAPE.OVAL, "triangle": MSO_SHAPE.ISOSCELES_TRIANGLE,
          "parallelogram": MSO_SHAPE.PARALLELOGRAM, "chevron": MSO_SHAPE.CHEVRON}
DASH = {"dash": MSO_LINE_DASH_STYLE.DASH, "dot": MSO_LINE_DASH_STYLE.ROUND_DOT}


def add_shape(ctx: Context, shapes, el: ShapeElement) -> None:
    if el.shape == "line":
        # Igual que el editor: de esquina a esquina; 1 px de ancho o alto = recta.
        x1, y1, x2, y2 = el.x, el.y, el.x + el.width, el.y + el.height
        if el.width <= 1:
            x2 = x1
        elif el.height <= 1:
            y2 = y1
        if el.flipH:
            x1, x2 = x2, x1
        if el.flipV:
            y1, y2 = y2, y1
        ln = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, emu(x1), emu(y1), emu(x2), emu(y2))
        ln.name = el.name or "Línea"
        st = el.stroke
        ln.line.color.rgb = ctx.rgb(st.color if st else "token:gray-200")
        ln.line.width = emu(st.width if st else 1)
        if st and st.dash in DASH:
            ln.line.dash_style = DASH[st.dash]
        if st and st.opacity < 1:
            _set_alpha(ln._element.spPr.find(qn("a:ln")), st.opacity)
        return
    shp = shapes.add_shape(SHAPES[el.shape], emu(el.x), emu(el.y), emu(el.width), emu(el.height))
    shp.name = el.name or "Forma"
    if el.shape in ("parallelogram", "chevron"):
        s = min(el.height * 0.4, el.width * 0.25) if el.shape == "parallelogram" else min(el.height * 0.5, el.width * 0.4)
        shp.adjustments[0] = s / min(el.width, el.height)
    _fill(shp, ctx, el.fill.color if el.fill else None, (el.fill.opacity if el.fill else 1) * el.opacity)
    if el.stroke and el.stroke.width > 0:
        shp.line.color.rgb = ctx.rgb(el.stroke.color)
        shp.line.width = emu(el.stroke.width)
        if el.stroke.dash in DASH:
            shp.line.dash_style = DASH[el.stroke.dash]
    else:
        _no_line(shp)
    shp.text_frame.text = ""
    if el.rotation:
        shp.rotation = el.rotation
    xfrm = shp._element.spPr.find(qn("a:xfrm"))
    if el.flipH:
        xfrm.set("flipH", "1")
    if el.flipV:
        xfrm.set("flipV", "1")


def add_icon(ctx: Context, shapes, el: IconElement) -> None:
    icon = ctx.icons.get(el.iconId)
    if not icon:
        ctx.warnings.append(f"Ícono desconocido: {el.iconId}")
        return
    k = el.width / 48  # px por unidad de la retícula
    group = shapes.add_group_shape()
    group.name = el.name or icon["label"]["es"]
    color = ctx.rgb(el.color)
    width = emu(el.strokeWidth * k)
    for d in icon["paths"]:
        for pts, closed in sample(d):
            pts = apply_transform(pts, icon.get("transform"))
            builder = group.shapes.build_freeform(pts[0][0], pts[0][1], scale=k * EMU_PX)
            builder.add_line_segments(pts[1:], close=closed)
            shp = builder.convert_to_shape(emu(el.x), emu(el.y))
            shp.fill.background()
            shp.line.color.rgb = color
            shp.line.width = width
            _round_line(shp)
    if el.rotation:
        try:
            group.rotation = el.rotation
        except Exception:  # pragma: no cover
            ctx.warnings.append("Un ícono rotado se exportó sin rotación.")


def add_logo(ctx: Context, shapes, el: LogoElement) -> None:
    path = ctx.brand_dir / "logos" / LOGO_FILES.get(el.variant, "meor-blue.png")
    pic = shapes.add_picture(str(path), emu(el.x), emu(el.y), emu(el.width), emu(el.height))
    pic.name = "Logotipo MEOR"


# ---------------------------------------------------------------------------
# Imágenes
# ---------------------------------------------------------------------------

def add_image(ctx: Context, shapes, el: ImageElement) -> None:
    if not el.assetId:
        if ctx.options.placeholders:
            ph = shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(el.x), emu(el.y), emu(el.width), emu(el.height))
            ph.name = "Espacio para fotografía"
            light = el.fit == "contain"
            _fill(ph, ctx, "token:gray-50" if light else "token:navy-700")
            if light:
                ph.line.color.rgb = ctx.rgb("token:gray-300")
                ph.line.width = Emu(9525)
                ph.line.dash_style = MSO_LINE_DASH_STYLE.DASH
            else:
                _no_line(ph)
            # Misma etiqueta que el editor: pequeña; fotografías arriba a la derecha.
            W = ctx.doc.format.width
            fs = max(W / 140, min(el.width / 16, W / 80)) if light else max(W / 110, min(el.width / 34, W / 70))
            head, _, rest = (el.placeholder or "FOTOGRAFÍA OFICIAL MEOR").partition("·")
            tf = ph.text_frame
            tf.word_wrap = True
            tf.vertical_anchor = MSO_ANCHOR.MIDDLE if light else MSO_ANCHOR.TOP
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = emu(fs * (1 if light else 2))
            font = "Arial" if ctx.options.fonts == "compatible" else "Lato"
            for i, (txt, color, bold) in enumerate([
                (head.strip(), "token:gray-500" if light else "token:yellow", True),
                (rest.strip(), "token:gray-400" if light else "token:white", False),
            ]):
                if not txt:
                    continue
                para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                para.alignment = PP_ALIGN.CENTER if light else PP_ALIGN.RIGHT
                r = para.add_run()
                r.text = txt
                r.font.size = Pt(fs * PT_PX * (0.9 if i and light else 1))
                r.font.bold = bold
                r.font.name = font
                r.font.color.rgb = ctx.rgb(color)
                if bold:
                    r._r.get_or_add_rPr().set("spc", str(int(fs * PT_PX * (18 if light else 20))))
        if el.scrim:
            add_scrim(ctx, shapes, el.x, el.y, el.width, el.height, el.scrim.color, el.scrim.opacity)
        return
    data = ctx.load_asset(el.assetId)
    nw, nh = el.naturalWidth, el.naturalHeight
    if not nw or not nh:
        with Image.open(io.BytesIO(data)) as im:
            nw, nh = im.size
    c = el.crop
    cl, ct, cr, cb = (c.left, c.top, c.right, c.bottom) if c else (0.0, 0.0, 0.0, 0.0)
    vis_w, vis_h = nw * (1 - cl - cr), nh * (1 - ct - cb)
    x, y, w, h = el.x, el.y, el.width, el.height
    frame = w / h
    ratio = vis_w / vis_h
    if el.fit == "cover":
        if ratio > frame:  # sobra ancho
            extra = (vis_w - vis_h * frame) / nw / 2
            cl, cr = cl + extra, cr + extra
        else:
            extra = (vis_h - vis_w / frame) / nh / 2
            ct, cb = ct + extra, cb + extra
    elif el.fit == "contain":
        if ratio > frame:
            nh_px = w / ratio
            y, h = y + (h - nh_px) / 2, nh_px
        else:
            nw_px = h * ratio
            x, w = x + (w - nw_px) / 2, nw_px
    pic = shapes.add_picture(io.BytesIO(data), emu(x), emu(y), emu(w), emu(h))
    pic.name = el.name or "Imagen"
    pic.crop_left, pic.crop_top, pic.crop_right, pic.crop_bottom = cl, ct, cr, cb
    if el.alt:
        pic._element.nvPicPr.cNvPr.set("descr", el.alt)
    if el.rotation:
        pic.rotation = el.rotation
    if el.scrim:
        add_scrim(ctx, shapes, el.x, el.y, el.width, el.height, el.scrim.color, el.scrim.opacity)


def add_scrim(ctx: Context, shapes, x: float, y: float, w: float, h: float, color: str, opacity: float) -> None:
    s = shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(x), emu(y), emu(w), emu(h))
    s.name = "Velo"
    _fill(s, ctx, color, opacity)
    _no_line(s)


# ---------------------------------------------------------------------------
# Tablas
# ---------------------------------------------------------------------------

def _cell_border(cell, side: str, color: str | None, width_px: float) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tag = qn(f"a:ln{side}")
    for old in tcPr.findall(tag):
        tcPr.remove(old)
    ln = etree.Element(tag, w=str(int(width_px * EMU_PX)) if color else "0")
    if color:
        sf = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr"), val=color.lstrip("#").upper())
    else:
        etree.SubElement(ln, qn("a:noFill"))
    # Orden del esquema: lnL, lnR, lnT, lnB antes del relleno.
    order = ["L", "R", "T", "B"]
    idx = 0
    for i, s in enumerate(order):
        if s == side:
            break
        if tcPr.find(qn(f"a:ln{s}")) is not None:
            idx += 1
    tcPr.insert(idx, ln)


def add_table(ctx: Context, shapes, el: TableElement, folio: int) -> None:
    rows, cols = len(el.rows), len(el.columns)
    gf = shapes.add_table(rows, cols, emu(el.x), emu(el.y), emu(el.width), emu(el.height))
    gf.name = el.name or "Tabla"
    tbl = gf.table
    tbl.first_row = False
    tbl.horz_banding = False
    tbl_pr = gf._element.graphic.graphicData.tbl.tblPr
    style_id = tbl_pr.find(qn("a:tableStyleId"))
    if style_id is None:
        style_id = etree.SubElement(tbl_pr, qn("a:tableStyleId"))
    style_id.text = NO_STYLE_TABLE

    kx = el.width / (sum(el.columns) or 1)
    ky = el.height / (sum(r.height for r in el.rows) or 1)
    for i, w in enumerate(el.columns):
        tbl.columns[i].width = emu(w * kx)
    for i, r in enumerate(el.rows):
        tbl.rows[i].height = emu(r.height * ky)

    dark = el.preset == "meor-dark"
    plain = el.preset == "meor-plain"
    base = resolve_style(ctx, el.style)
    if dark:
        base.color = ctx.color("token:white")
    rule = ctx.color("token:navy-700") if dark else ctx.color("token:gray-200")
    head_rule = ctx.color("token:yellow") if dark else ctx.color("token:navy")
    pad = base.size_px * 0.35

    for ri, row in enumerate(el.rows):
        header = ri < el.headerRows
        for ci in range(cols):
            cell = tbl.cell(ri, ci)
            src = row.cells[ci] if ci < len(row.cells) else None
            fill = src.fill.color if src and src.fill else ("token:navy-deep" if dark else None)
            if fill:
                cell.fill.solid()
                cell.fill.fore_color.rgb = ctx.rgb(fill)
            else:
                cell.fill.background()
            cell.margin_left = cell.margin_right = emu(base.size_px * 0.6)
            cell.margin_top = cell.margin_bottom = emu(pad)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            for side in ("L", "R", "T"):
                _cell_border(cell, side, None, 0)
            if plain:
                _cell_border(cell, "B", None, 0)
            elif ri == el.headerRows - 1:
                _cell_border(cell, "B", head_rule, 2)
            else:
                _cell_border(cell, "B", rule, 1)
            st = resolve_style(ctx, src.style) if src and src.style else ResolvedStyle(**vars(base))
            if header and dark and not (src and src.style):
                st.color = ctx.color("token:yellow")
            cell.text_frame.word_wrap = True
            _write_paragraphs(ctx, cell.text_frame, src.paragraphs if src else [], st, folio, header_bold=header)


# ---------------------------------------------------------------------------
# Gráficas
# ---------------------------------------------------------------------------

CHART_TYPES = {
    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "stacked-column": XL_CHART_TYPE.COLUMN_STACKED,
    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "line": XL_CHART_TYPE.LINE_MARKERS,
    "pie": XL_CHART_TYPE.PIE,
    "doughnut": XL_CHART_TYPE.DOUGHNUT,
}


def add_chart(ctx: Context, shapes, el: ChartElement, dark: bool) -> None:
    pie = el.chartType in ("pie", "doughnut")
    data = CategoryChartData(number_format=el.numberFormat)
    data.categories = el.categories
    for s in (el.series[:1] if pie else el.series):
        data.add_series(s.name, s.values, number_format=el.numberFormat)
    gf = shapes.add_chart(CHART_TYPES[el.chartType], emu(el.x), emu(el.y), emu(el.width), emu(el.height), data)
    gf.name = el.name or "Gráfica"
    chart = gf.chart
    palette = SERIES_PALETTE_DARK if dark else SERIES_PALETTE
    text_color = ctx.rgb("token:gray-300" if dark else "token:gray-700")
    strong = ctx.rgb("token:white" if dark else "token:navy")
    font_name = "Arial" if ctx.options.fonts == "compatible" else ctx.theme["fontSets"].get(ctx.doc.fontSetId, {}).get("body", {}).get("family", "Lato")
    fs = max(9.0, min(26.0, min(el.width, el.height) / 24)) * PT_PX

    chart.font.name = font_name
    chart.font.size = Pt(fs)
    chart.font.color.rgb = text_color
    chart.has_legend = el.showLegend
    if el.showLegend:
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(fs)
        chart.legend.font.color.rgb = text_color

    plot = chart.plots[0]
    plot.has_data_labels = el.showDataLabels
    if el.showDataLabels:
        dl = plot.data_labels
        dl.number_format = el.numberFormat
        dl.number_format_is_linked = False
        dl.font.size = Pt(fs * 0.9)
        dl.font.bold = True
        dl.font.color.rgb = strong

    if pie:
        series = plot.series[0]
        for i in range(len(el.categories)):
            pt = series.points[i]
            color = palette[i % len(palette)]
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = ctx.rgb(f"token:{color}")
            pt.format.line.color.rgb = ctx.rgb("token:navy" if dark else "token:white")
            if el.showDataLabels:
                lum_ = luminance(ctx.color(f"token:{color}"))
                pt.data_label.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if lum_ < 0.45 else ctx.rgb("token:navy")
                pt.data_label.font.bold = True
                pt.data_label.font.size = Pt(fs)
        if el.chartType == "doughnut":
            for hole in gf._element.iter(qn("c:holeSize")):
                hole.set("val", "58")
        return

    if el.chartType in ("column", "bar"):
        plot.gap_width = 60
        plot.overlap = -10 if len(el.series) > 1 else 0
    elif el.chartType == "stacked-column":
        plot.gap_width = 80
        plot.overlap = 100
    plot.vary_by_categories = False
    for i, s in enumerate(plot.series):
        token = el.series[i].color or f"token:{palette[i % len(palette)]}"
        if el.chartType == "line":
            s.format.line.color.rgb = ctx.rgb(token)
            s.format.line.width = Pt(max(1.5, fs / 6))
            s.smooth = False
            s.marker.style = XL_MARKER_STYLE.CIRCLE
            s.marker.size = 7
            s.marker.format.fill.solid()
            s.marker.format.fill.fore_color.rgb = ctx.rgb("token:navy" if dark else "token:white")
            s.marker.format.line.color.rgb = ctx.rgb(token)
        else:
            s.format.fill.solid()
            s.format.fill.fore_color.rgb = ctx.rgb(token)

    va = chart.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = ctx.rgb("token:navy-700" if dark else "token:gray-200")
    va.major_gridlines.format.line.width = Pt(0.75)
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(fs * 0.9)
    va.tick_labels.font.color.rgb = text_color
    va.tick_labels.number_format = el.numberFormat
    va.tick_labels.number_format_is_linked = False
    if el.valueAxisTitle:
        va.has_title = True
        va.axis_title.text_frame.text = el.valueAxisTitle
        va.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(fs * 0.9)
    ca = chart.category_axis
    ca.format.line.color.rgb = ctx.rgb("token:navy-600" if dark else "token:gray-300")
    ca.tick_labels.font.size = Pt(fs)
    ca.tick_labels.font.color.rgb = text_color
    if el.categoryAxisTitle:
        ca.has_title = True
        ca.axis_title.text_frame.text = el.categoryAxisTitle
        ca.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(fs * 0.9)


# ---------------------------------------------------------------------------
# Documento
# ---------------------------------------------------------------------------

def _background(ctx: Context, slide_pptx, slide: Slide) -> bool:
    bg = slide.background
    fill = slide_pptx.background.fill
    fill.solid()
    fill.fore_color.rgb = ctx.rgb(bg.color, "#FFFFFF")
    if bg.assetId:
        pic = slide_pptx.shapes.add_picture(io.BytesIO(ctx.load_asset(bg.assetId)), 0, 0, emu(ctx.doc.format.width), emu(ctx.doc.format.height))
        pic.name = "Fondo"
    if bg.scrim:
        add_scrim(ctx, slide_pptx.shapes, 0, 0, ctx.doc.format.width, ctx.doc.format.height, bg.scrim.color, bg.scrim.opacity)
    return luminance(ctx.color(bg.color, "#FFFFFF")) < 0.45


def _no_theme_effects(slide) -> None:
    """python-pptx crea formas y conectores con `effectRef idx="2"`, que en el tema
    por omisión es una sombra exterior. Las piezas MEOR no llevan sombras: se
    apunta al efecto 0 (ninguno) en toda la lámina."""
    for ref in slide.shapes._spTree.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}effectRef"):
        ref.set("idx", "0")


def build_pptx(ctx: Context) -> bytes:
    prs = Presentation()
    prs.slide_width = emu(ctx.doc.format.width)
    prs.slide_height = emu(ctx.doc.format.height)
    blank = prs.slide_layouts[6]
    core = prs.core_properties
    core.title = ctx.doc.meta.title
    core.author = "MEOR"
    core.language = "es-MX" if ctx.doc.meta.language == "es" else "en-US"

    for n, slide in enumerate(ctx.doc.slides, start=1):
        s = prs.slides.add_slide(blank)
        dark = _background(ctx, s, slide)
        for el in slide.elements:
            if el.hidden:
                continue
            try:
                if isinstance(el, TextElement):
                    add_text(ctx, s.shapes, el, n)
                elif isinstance(el, ShapeElement):
                    add_shape(ctx, s.shapes, el)
                elif isinstance(el, IconElement):
                    add_icon(ctx, s.shapes, el)
                elif isinstance(el, LogoElement):
                    add_logo(ctx, s.shapes, el)
                elif isinstance(el, ImageElement):
                    add_image(ctx, s.shapes, el)
                elif isinstance(el, TableElement):
                    add_table(ctx, s.shapes, el, n)
                elif isinstance(el, ChartElement):
                    add_chart(ctx, s.shapes, el, dark)
            except Exception as exc:  # un elemento defectuoso no tumba la exportación
                ctx.warnings.append(f"Lámina {n}: no se exportó «{el.name or el.id}» ({exc.__class__.__name__}: {exc}).")
        _no_theme_effects(s)
        if slide.notes:
            s.notes_slide.notes_text_frame.text = slide.notes
        if slide.hidden:
            s._element.set("show", "0")

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()
