"""Revisor de marca: recorre la presentación y aplica las reglas de MEOR.

Severidades: «error» (rompe una regla de marca), «aviso» (afecta la calidad),
«sugerencia» (mejora opcional). Las correcciones de estilo vienen listas para
aplicarse con un clic.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from ..schemas.document import (
    ChartElement,
    IconElement,
    ImageElement,
    PresentationDocument,
    ShapeElement,
    TableElement,
    TextElement,
)
from . import style

PLACEHOLDER = re.compile(
    r"00,000|0,000|0\.00|0\.0x|\[__\]|Nombre del|Nombre y apellido|Nombre del cliente|Describ[ae] |Client name|Contact name|Full name|"
    r"Mes 20\d\d|Month 20\d\d|Día 0|Semana 00|Week 00|nombre@meor|\+52 000|Parque · Ciudad|Park · City|Ciudad · Mes|Escriba aquí",
)
TITLE_STYLES = {"display", "h1", "h2"}
SEVERITY_COST = {"error": 12, "aviso": 5, "sugerencia": 1}


@dataclass
class Finding:
    id: str
    severity: str
    category: str
    message: str
    slide: int
    slideId: str
    elementId: str | None = None
    fix: dict | None = None


def _text(el: TextElement) -> str:
    return "\n".join("".join(r.text for r in p.runs) for p in el.paragraphs)


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    def ch(i: int) -> float:
        c = int(h[i:i + 2], 16) / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(0) + 0.7152 * ch(2) + 0.0722 * ch(4)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def review(doc: PresentationDocument, theme: dict, accent_exceptions: dict[str, str]) -> dict:
    colors = theme["colors"]
    scale = theme["typeScales"].get(doc.format.id, {})
    W, H = doc.format.width, doc.format.height
    wide = doc.format.id == "wide-16x9"
    min_px = 16 if wide else 8

    def col(ref: str | None, fb: str = "#FFFFFF") -> str:
        if not ref:
            return fb
        return colors.get(ref[6:], {}).get("value", fb) if ref.startswith("token:") else ref

    findings: list[Finding] = []
    seq = 0

    def add(sev: str, cat: str, msg: str, n: int, sid: str, eid: str | None = None, fix: dict | None = None) -> None:
        nonlocal seq
        seq += 1
        findings.append(Finding(f"f{seq}", sev, cat, msg, n, sid, eid, fix))

    for n, s in enumerate(doc.slides, start=1):
        if s.hidden:
            continue
        slide_words = 0
        yellow = 0.0
        for idx, e in enumerate(s.elements):
            if e.hidden:
                continue
            name = e.name or e.type
            # Fuera de la página
            if e.x + e.width < 0 or e.y + e.height < 0 or e.x > W or e.y > H:
                add("aviso", "Composición", f"«{name}» queda fuera de la lámina.", n, s.id, e.id)
            if isinstance(e, (ShapeElement, TextElement)) and e.fill and e.fill.color in ("token:yellow", "token:yellow-600"):
                yellow += e.width * e.height * e.fill.opacity
            if isinstance(e, TextElement):
                txt = _text(e)
                wc = style.words(txt)
                slide_words += wc
                spec = scale.get(e.style.typeStyle, {})
                size = e.style.fontSize or spec.get("size", 24)
                if not txt.strip():
                    add("sugerencia", "Contenido", f"«{name}» está vacío.", n, s.id, e.id)
                    continue
                if PLACEHOLDER.search(txt) and "{{" not in txt:
                    add("aviso", "Contenido", f"Texto de ejemplo sin reemplazar en «{name}»: «{txt[:60]}».", n, s.id, e.id)
                if e.style.typeStyle in TITLE_STYLES and wc > 8:
                    add("aviso", "Voz MEOR", f"Titular de {wc} palabras; la guía pide 8 o menos.", n, s.id, e.id)
                if e.style.typeStyle == "lead" and wc > 25:
                    add("sugerencia", "Voz MEOR", f"Entrada de {wc} palabras; la guía pide 25 o menos.", n, s.id, e.id)
                if size < min_px and "{{" not in txt:
                    add("aviso", "Legibilidad", f"Texto de {size:.0f} px en «{name}»: difícil de leer proyectado.", n, s.id, e.id)
                # Estilo: corrige cada fragmento sin perder el formato.
                changes, new_pars = [], []
                for p in e.paragraphs:
                    runs = []
                    for r in p.runs:
                        res = style.fix(r.text)
                        changes += res.changes
                        runs.append({**r.model_dump(), "text": res.text})
                    new_pars.append({**p.model_dump(), "runs": runs})
                if changes:
                    labels = sorted({c.label for c in changes})
                    sample = changes[0]
                    add("sugerencia", "Estilo", f"{len(changes)} corrección(es) de estilo: {'; '.join(labels)} (p. ej., «{sample.before}» → «{sample.after}»).",
                        n, s.id, e.id, {"type": "paragraphs", "paragraphs": new_pars})
                # Contraste contra lo que está debajo (fondo o forma rellena).
                under = col(s.background.color)
                photo = False
                cx, cy = e.x + e.width / 2, e.y + e.height / 2
                for b in reversed(s.elements[:idx]):
                    if b.hidden or not (b.x <= cx <= b.x + b.width and b.y <= cy <= b.y + b.height):
                        continue
                    if isinstance(b, ImageElement):
                        photo = True
                        break
                    if isinstance(b, (ShapeElement, TextElement)) and b.fill and b.fill.opacity > 0.5:
                        under = col(b.fill.color)
                        break
                if e.fill and e.fill.opacity > 0.5:
                    under = col(e.fill.color)
                # Combinaciones previstas por el sistema de diseño (no se señalan):
                # acentos amarillos grandes y los estilos eyebrow, folio y nota en sus tonos de marca.
                color = e.style.color or ""
                accent = (color.startswith("token:yellow") and size >= 24) or (
                    e.style.typeStyle in ("eyebrow", "folio", "caption") and (color.startswith("token:yellow") or color.startswith("token:gray")))
                if not photo and not accent:
                    ratio = contrast(col(e.style.color, "#22263E"), under)
                    need = 3.0 if size >= 24 else 4.5
                    if ratio < need:
                        add("aviso", "Legibilidad", f"Contraste bajo en «{name}» ({ratio:.1f}:1; se recomienda {need:.1f}:1).", n, s.id, e.id)
            elif isinstance(e, IconElement) and e.color != "token:yellow":
                add("error", "Marca", f"El ícono «{name}» debe ir en amarillo.", n, s.id, e.id, {"type": "patch", "patch": {"color": "token:yellow"}})
            elif isinstance(e, ImageElement) and not e.assetId:
                add("sugerencia", "Contenido", f"Falta la fotografía: {e.placeholder or name}.", n, s.id, e.id)
            elif isinstance(e, ChartElement) and not e.source:
                add("aviso", "Datos", f"La gráfica «{name}» no indica la fuente de los datos.", n, s.id, e.id)
            elif isinstance(e, TableElement):
                cells = " ".join("".join(r.text for p in c.paragraphs for r in p.runs) for row in e.rows for c in row.cells)
                slide_words += style.words(cells) // 3
                if PLACEHOLDER.search(cells):
                    add("aviso", "Contenido", f"La tabla «{name}» conserva valores de ejemplo.", n, s.id, e.id)
        if yellow / (W * H) > 0.05 and not (s.layoutId and s.layoutId in accent_exceptions):
            add("aviso", "Marca", f"El amarillo cubre {yellow / (W * H):.0%} de la lámina (máximo 5 %).", n, s.id)
        limit = 90 if wide else 260
        if slide_words > limit:
            add("aviso", "Voz MEOR", f"La lámina tiene unas {slide_words} palabras; una idea por lámina (máx. ~{limit}).", n, s.id)

    cost = sum(SEVERITY_COST[f.severity] for f in findings)
    score = max(0, round(100 - cost * 100 / (cost + 60 * max(1, len(doc.slides)) ** 0.5))) if findings else 100
    counts = {k: sum(1 for f in findings if f.severity == k) for k in SEVERITY_COST}
    return {"score": score, "counts": counts, "findings": [asdict(f) for f in findings]}
