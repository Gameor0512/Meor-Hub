"""Lenguaje breve para describir layouts de la biblioteca MEOR.

Cada layout es una función que recibe un `SlideBuilder` (con idioma y formato) y
agrega elementos con valores de marca. El resultado es una lámina del modelo
nativo v1 con ids nuevos en cada llamada.

Marcado de texto:
  **negrita**            fragmento en negrita
  [[yellow:texto]]       fragmento con color del tema
  salto de línea         nuevo párrafo
  {{folio}}              número de página automático (lo resuelve el renderizador)
  {{capitulo}}           número de capítulo automático: folio − 1
"""

from __future__ import annotations

import re
import secrets
from typing import Any

_RUN = re.compile(r"(\*\*.+?\*\*|\[\[[a-z0-9-]+:.+?\]\])")


def _id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(5)}"


def run(text: str, bold: bool | None = None, color: str | None = None) -> dict:
    return {"text": text, "bold": bold, "italic": None, "underline": None, "color": color, "fontSize": None, "superscript": None}


def runs(text: str) -> list[dict]:
    out = []
    for part in _RUN.split(text):
        if not part:
            continue
        if part.startswith("**"):
            out.append(run(part[2:-2], bold=True))
        elif part.startswith("[["):
            token, txt = part[2:-2].split(":", 1)
            out.append(run(txt, color=f"token:{token}"))
        else:
            out.append(run(part))
    return out


def paragraphs(text: str, space_after: float = 0, align: str | None = None) -> list[dict]:
    return [
        {"runs": runs(line), "align": align, "bullet": "none", "level": 0, "spaceAfter": space_after}
        for line in text.split("\n")
    ]


def tok(color: str | None) -> str | None:
    if color is None or color.startswith("#") or color.startswith("token:"):
        return color
    return f"token:{color}"


class SlideBuilder:
    def __init__(self, lang: str, fmt: dict, layout_id: str, name: str, bg: str = "white", area: str | None = None):
        self.lang = lang
        self.fmt = fmt
        self.W = fmt["width"]
        self.H = fmt["height"]
        self.layout_id = layout_id
        self.name = name
        self.bg = bg
        self.elements: list[dict] = []
        self.notes = ""
        self.area = area

    # --- utilidades ---------------------------------------------------------
    def t(self, es: str, en: str) -> str:
        return es if self.lang == "es" else en

    def _base(self, prefix: str, name: str, x: float, y: float, w: float, h: float, locked: bool = False, rotation: float = 0) -> dict:
        return {
            "id": _id(prefix), "name": name, "x": x, "y": y, "width": w, "height": h, "rotation": rotation,
            "opacity": 1, "locked": locked, "hidden": False, "placeholder": None,
        }

    def _add(self, el: dict) -> dict:
        self.elements.append(el)
        return el

    # --- elementos ------------------------------------------------------------
    def text(
        self, x: float, y: float, w: float, h: float, content: str, *, style: str = "body", color: str = "navy",
        size: float | None = None, weight: int | None = None, lh: float | None = None, ls: float | None = None,
        upper: bool | None = None, align: str = "left", valign: str = "top", role: str | None = None,
        name: str | None = None, locked: bool = False, space: float = 0, fill: str | None = None, fill_opacity: float = 1,
        padding: float = 0, rotation: float = 0, italic: bool = False,
    ) -> dict:
        el = self._base("txt", name or content.split("\n")[0][:40], x, y, w, h, locked, rotation)
        el.update({
            "type": "text",
            "paragraphs": paragraphs(content, space),
            "style": {
                "typeStyle": style, "fontRole": role, "fontFamily": None, "fontSize": size, "fontWeight": weight,
                "italic": italic, "color": tok(color), "lineHeight": lh, "letterSpacing": ls, "uppercase": upper, "align": align,
            },
            "verticalAlign": valign, "padding": padding, "autoFit": "none",
            "fill": {"color": tok(fill), "opacity": fill_opacity} if fill else None,
        })
        return self._add(el)

    def rect(
        self, x: float, y: float, w: float, h: float, color: str | None, *, opacity: float = 1, name: str = "Forma",
        locked: bool = False, shape: str = "rect", stroke: str | None = None, stroke_w: float = 1,
    ) -> dict:
        el = self._base("shp", name, x, y, w, h, locked)
        el.update({
            "type": "shape", "shape": shape,
            "fill": {"color": tok(color), "opacity": opacity} if color else None,
            "stroke": {"color": tok(stroke), "width": stroke_w, "dash": "solid", "opacity": 1} if stroke else None,
            "flipH": False, "flipV": False,
        })
        return self._add(el)

    def line(self, x: float, y: float, w: float, h: float = 1, *, color: str = "gray-200", width: float = 1,
             opacity: float = 1, name: str = "Línea", locked: bool = False) -> dict:
        el = self._base("shp", name, x, y, w, h, locked)
        el.update({
            "type": "shape", "shape": "line", "fill": None,
            "stroke": {"color": tok(color), "width": width, "dash": "solid", "opacity": opacity},
            "flipH": False, "flipV": False,
        })
        return self._add(el)

    def rule(self, x: float, y: float, w: float = 56, h: float = 3, *, color: str = "yellow", locked: bool = True) -> dict:
        return self.rect(x, y, w, h, color, name="Regla amarilla" if color == "yellow" else "Regla", locked=locked)

    def photo(self, x: float, y: float, w: float, h: float, hint: str, *, scrim: float | None = None,
              name: str | None = None, fit: str = "cover", head: str | None = None) -> dict:
        head = head or self.t("FOTOGRAFÍA OFICIAL MEOR", "OFFICIAL MEOR PHOTOGRAPH")
        el = self._base("img", name or self.t("Fotografía", "Photograph"), x, y, w, h)
        el.update({
            "type": "image", "assetId": None, "fit": fit, "crop": None,
            "scrim": {"color": "token:navy-deep", "opacity": scrim} if scrim else None,
            "alt": None, "naturalWidth": None, "naturalHeight": None,
            "placeholder": f"{head} · {hint}",
        })
        return self._add(el)

    def logo_slot(self, x: float, y: float, w: float, h: float) -> dict:
        """Espacio para logotipo de cliente: se muestra claro (fit=contain)."""
        return self.photo(x, y, w, h, self.t("Insertar logotipo", "Insert logo"),
                          fit="contain", head=self.t("LOGOTIPO", "LOGO"), name=self.t("Logotipo del cliente", "Client logo"))

    def icon(self, x: float, y: float, size: float, icon_id: str, *, color: str = "yellow", name: str | None = None, stroke: float = 2) -> dict:
        el = self._base("ico", name or icon_id, x, y, size, size)
        el.update({"type": "icon", "iconId": icon_id, "color": tok(color), "strokeWidth": stroke})
        return self._add(el)

    LOGO_RATIO = {"meor-blue": 2000 / 418, "meor-white": 2000 / 418, "isotipo": 1297 / 1534, "isotipo-yellow-bg": 1.0}

    def logo(self, x: float, y: float, w: float, variant: str = "meor-blue", *, locked: bool = True) -> dict:
        el = self._base("logo", "Logotipo", x, y, w, round(w / self.LOGO_RATIO[variant], 1), locked)
        el.update({"type": "logo", "variant": variant})
        return self._add(el)

    def table(self, x: float, y: float, columns: list[float], rows: list[list[str]], *, row_h: float, preset: str = "meor-rules",
              header_rows: int = 1, size: float = 22, color: str = "navy", name: str = "Tabla", head_fill: str | None = None,
              fills: dict | None = None, text_colors: dict | None = None) -> dict:
        """`head_fill`: relleno de las filas de encabezado (texto blanco). `fills` y
        `text_colors`: {(fila, columna): color} para celdas puntuales."""
        base_style = {"typeStyle": "body", "fontRole": None, "fontFamily": None, "fontSize": size, "fontWeight": None,
                      "italic": False, "color": tok(color), "lineHeight": 1.3, "letterSpacing": None, "uppercase": None, "align": "left"}

        def cell(ri: int, ci: int, text: str) -> dict:
            fill = (fills or {}).get((ri, ci)) or (head_fill if ri < header_rows else None)
            tcolor = (text_colors or {}).get((ri, ci)) or ("white" if head_fill and ri < header_rows else None)
            return {"paragraphs": paragraphs(text), "colSpan": 1, "rowSpan": 1,
                    "fill": {"color": tok(fill), "opacity": 1} if fill else None,
                    "style": {**base_style, "color": tok(tcolor), "fontWeight": 700 if ri < header_rows else None} if tcolor else None}

        el = self._base("tbl", name, x, y, sum(columns), row_h * len(rows))
        el.update({
            "type": "table", "columns": columns, "headerRows": header_rows, "preset": preset, "style": base_style,
            "rows": [{"height": row_h, "cells": [cell(ri, ci, c) for ci, c in enumerate(r)]} for ri, r in enumerate(rows)],
        })
        return self._add(el)

    def chart(self, x: float, y: float, w: float, h: float, *, chart_type: str, categories: list[str],
              series: list[tuple[str, list[float | None], str | None]], name: str = "Gráfica", source: str | None = None) -> dict:
        el = self._base("cht", name, x, y, w, h)
        el.update({
            "type": "chart", "chartType": chart_type, "categories": categories,
            "series": [{"name": n, "values": v, "color": tok(c)} for n, v, c in series],
            "showLegend": len(series) > 1, "showDataLabels": True, "numberFormat": "#,##0",
            "valueAxisTitle": None, "categoryAxisTitle": None, "source": source,
        })
        return self._add(el)

    # --- piezas recurrentes ------------------------------------------------------
    def chapter(self, label: str, *, dark: bool, x: float = 96, y: float = 80, on_yellow: bool = False) -> None:
        """Número de capítulo + etiqueta, como en The Right Ground. El número es
        automático: {{capitulo}} = folio − 1 (la portada no cuenta)."""
        num = "{{capitulo}}"
        num_color = "navy" if on_yellow else ("yellow" if dark else "yellow-600")
        label_color = "navy" if on_yellow else ("white" if dark else "navy")
        self.text(x, y, 52, 28, num, style="eyebrow", color=num_color, size=17, ls=0.22, name="Número de capítulo")
        self.text(x + 58, y, min(900, self.W - x - 58 - 96), 28, label, style="eyebrow", color=label_color, size=17, ls=0.22, upper=True, name="Capítulo")

    def folio(self, *, dark: bool, x: float | None = None, y: float | None = None, color: str | None = None) -> None:
        if self.fmt["id"] == "letter-portrait":
            fx, fy, size, w = x if x is not None else 740, y if y is not None else 1000, 10, 40
        else:
            fx, fy, size, w = x if x is not None else 1752, y if y is not None else 1000, 24, 80
        self.text(fx, fy, w, 30, "{{folio}}", style="folio", size=size, align="right",
                  color=color or ("white" if dark else "gray-500"), name="Folio", locked=True)

    def build(self) -> dict:
        return {
            "id": _id("sl"),
            "name": self.name,
            "layoutId": self.layout_id,
            "background": {"color": tok(self.bg), "assetId": None, "scrim": None},
            "elements": self.elements,
            "notes": self.notes,
            "hidden": False,
            "area": self.area,
            "status": "pendiente" if self.area else None,
        }


def ensure_list(v: Any) -> list:
    return v if isinstance(v, list) else [v]
