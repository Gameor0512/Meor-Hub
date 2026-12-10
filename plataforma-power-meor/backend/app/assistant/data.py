"""De datos a lámina: lee una tabla pegada, sugiere la gráfica y redacta
hallazgos calculados SOLO con esos datos (máximos, participación, cambios).
"""

from __future__ import annotations

import re
import secrets

MONTHS = r"(ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic|jan|apr|aug|dec)[a-z]*\.?"
TIME_RX = re.compile(rf"^((19|20)\d\d|[1-4]\s?[TQ]\s?(19|20)?\d\d|[TQ][1-4]|{MONTHS}(\s*(19|20)?\d\d)?|\d{{1,2}}/\d{{2,4}})$", re.I)


def parse_number(s: str) -> float | None:
    t = re.sub(r"[$\s%]|m²|ft²|kVA|MXN|USD", "", s or "").replace(",", "")
    if t in ("", "-", "—"):
        return None
    try:
        return float(t)
    except ValueError:
        return None


def parse_grid(text: str) -> list[list[str]]:
    lines = [l for l in text.replace("\r", "").split("\n") if l.strip()]
    sep = "\t" if any("\t" in l for l in lines) else (";" if any(";" in l for l in lines) else None)
    if sep is None:
        return [re.split(r"\s{2,}", l.strip()) for l in lines]
    return [[c.strip() for c in l.split(sep)] for l in lines]


def fmt(v: float, decimals: int = 0) -> str:
    return f"{v:,.{decimals}f}"


def analyze(text: str, lang: str = "es") -> dict:
    grid = parse_grid(text)
    if len(grid) < 2 or max(len(r) for r in grid) < 2:
        raise ValueError("Pegue al menos dos filas y dos columnas: categorías en la primera columna y valores en las siguientes.")
    first_numeric = all(parse_number(c) is not None for c in grid[0][1:])
    header = [f"Serie {i + 1}" for i in range(len(grid[0]) - 1)] if first_numeric else grid[0][1:]
    body = grid if first_numeric else grid[1:]
    cats = [r[0] for r in body]
    series = [{"name": h or f"Serie {i + 1}", "values": [parse_number(r[i + 1]) if i + 1 < len(r) else None for r in body]} for i, h in enumerate(header)]
    series = [s for s in series if any(v is not None for v in s["values"])]
    if not series:
        raise ValueError("No se encontraron valores numéricos.")

    is_time = sum(bool(TIME_RX.match(c.strip())) for c in cats) >= max(2, len(cats) * 0.6)
    percent_like = "%" in text
    first = series[0]["values"]
    nonneg = all(v is None or v >= 0 for v in first)
    total = sum(v for v in first if v is not None)
    parts = len(series) == 1 and nonneg and 2 <= len(cats) <= 6 and not is_time and (95 <= total <= 105 or percent_like)
    long_labels = sum(len(c) for c in cats) / len(cats) > 12 or len(cats) > 8

    reasons = []
    if parts:
        chart = "doughnut"
        reasons.append("Una sola serie que suma 100: es una composición del total.")
    elif is_time:
        chart = "line" if len(cats) > 6 else "column"
        reasons.append("Las categorías son periodos: se lee como evolución en el tiempo.")
    elif long_labels:
        chart = "bar"
        reasons.append("Muchas categorías o nombres largos: las barras horizontales se leen mejor.")
    else:
        chart = "column"
        reasons.append("Comparación entre categorías.")
    if len(series) > 1 and chart == "column" and not is_time and nonneg:
        reasons.append("Varias series: columnas agrupadas para comparar.")

    decimals = 1 if any(v is not None and abs(v - round(v)) > 1e-9 for s in series for v in s["values"]) else 0
    es = lang == "es"
    insights: list[str] = []
    title = None
    for s in series[:2]:
        pairs = [(c, v) for c, v in zip(cats, s["values"]) if v is not None]
        if not pairs:
            continue
        top = max(pairs, key=lambda p: p[1])
        low = min(pairs, key=lambda p: p[1])
        tot = sum(v for _, v in pairs)
        name = s["name"]
        if is_time and len(pairs) >= 2 and pairs[0][1]:
            ch = (pairs[-1][1] - pairs[0][1]) / abs(pairs[0][1]) * 100
            verb = ("creció" if ch >= 0 else "bajó") if es else ("grew" if ch >= 0 else "fell")
            insights.append(f"{name} {verb} {abs(ch):.0f} % entre {pairs[0][0]} y {pairs[-1][0]} ({fmt(pairs[0][1], decimals)} → {fmt(pairs[-1][1], decimals)})." if es
                            else f"{name} {verb} {abs(ch):.0f}% from {pairs[0][0]} to {pairs[-1][0]} ({fmt(pairs[0][1], decimals)} → {fmt(pairs[-1][1], decimals)}).")
            title = title or (f"{name} {verb} {abs(ch):.0f} % entre {pairs[0][0]} y {pairs[-1][0]}." if es else f"{name} {verb} {abs(ch):.0f}% from {pairs[0][0]} to {pairs[-1][0]}.")
        if nonneg and tot > 0 and not is_time:
            share = top[1] / tot * 100
            insights.append(f"{top[0]} concentra {share:.0f} % de {name.lower()} ({fmt(top[1], decimals)} de {fmt(tot, decimals)})." if es
                            else f"{top[0]} accounts for {share:.0f}% of {name} ({fmt(top[1], decimals)} of {fmt(tot, decimals)}).")
            title = title or (f"{top[0]} concentra {share:.0f} % de {name.lower()}." if es else f"{top[0]} accounts for {share:.0f}% of {name}.")
        insights.append(f"Máximo: {top[0]} ({fmt(top[1], decimals)}). Mínimo: {low[0]} ({fmt(low[1], decimals)})." if es
                        else f"Highest: {top[0]} ({fmt(top[1], decimals)}). Lowest: {low[0]} ({fmt(low[1], decimals)}).")
    if len(series) >= 2 and not is_time:
        a, b = series[0], series[1]
        ta = sum(v for v in a["values"] if v is not None)
        tb = sum(v for v in b["values"] if v is not None)
        if tb:
            insights.append(f"Total {a['name']}: {fmt(ta, decimals)} frente a {fmt(tb, decimals)} de {b['name']}." if es
                            else f"Total {a['name']}: {fmt(ta, decimals)} vs. {fmt(tb, decimals)} for {b['name']}.")
    number_format = ('#,##0" %"' if chart == "doughnut" else ("#,##0.0" if decimals else "#,##0"))
    return {
        "chartType": chart,
        "reasons": reasons,
        "categories": cats,
        "series": [{"name": s["name"], "values": s["values"], "color": None} for s in series],
        "numberFormat": number_format,
        "title": title or (series[0]["name"]),
        "insights": insights[:4],
    }


def slide_elements(result: dict, fmt_id: str, lang: str = "es") -> list[dict]:
    """Elementos listos para insertar: titular, gráfica y hallazgos (fuente por llenar)."""
    wide = fmt_id == "wide-16x9"
    k = 1 if wide else 0.425
    W = 1920 if wide else 816

    def base(prefix: str, name: str, x: float, y: float, w: float, h: float) -> dict:
        return {"id": f"{prefix}_{secrets.token_hex(5)}", "name": name, "x": x, "y": y, "width": w, "height": h, "rotation": 0,
                "opacity": 1, "locked": False, "hidden": False, "placeholder": None}

    def text(name: str, x, y, w, h, content: str, style: str, size: float, color: str, weight=None, space=0) -> dict:
        el = base("txt", name, x, y, w, h)
        el.update({"type": "text", "verticalAlign": "top", "padding": 0, "autoFit": "none", "fill": None,
                   "paragraphs": [{"runs": [{"text": t, "bold": None, "italic": None, "underline": None, "color": None, "fontSize": None, "superscript": None}],
                                   "align": None, "bullet": "none", "level": 0, "spaceAfter": space} for t in content.split("\n")],
                   "style": {"typeStyle": style, "fontRole": None, "fontFamily": None, "fontSize": size, "fontWeight": weight, "italic": False,
                             "color": f"token:{color}", "lineHeight": None, "letterSpacing": None, "uppercase": None, "align": "left"}})
        return el

    m = 96 * k
    chart = base("cht", "Gráfica", m, 300 * k, 1100 * k if wide else 720 * k * 1.75, 600 * k)
    chart.update({"type": "chart", "chartType": result["chartType"], "categories": result["categories"], "series": result["series"],
                  "showLegend": len(result["series"]) > 1 or result["chartType"] == "doughnut", "showDataLabels": True,
                  "numberFormat": result["numberFormat"], "valueAxisTitle": None, "categoryAxisTitle": None, "source": None})
    out = [text("Titular", m, 150 * k, W - 2 * m, 70 * k, result["title"], "h2", 46 * k if wide else 18, "navy", 700), chart]
    if wide:
        out.append(text("Hallazgos", 1290, 320, 534, 560, "\n".join("• " + i for i in result["insights"]), "body", 22, "gray-700", space=14))
    else:
        chart["width"] = W - 2 * m
        out.append(text("Hallazgos", m, 600, W - 2 * m, 200, "\n".join("• " + i for i in result["insights"]), "body", 12, "gray-700", space=6))
    out.append(text("Fuente", m, (950 if wide else 880) * (1 if wide else 1), 900 * k * (1 if wide else 1.8), 30, "Fuente: indique la fuente de los datos." if lang == "es" else "Source: state the data source.",
                    "caption", 20 if wide else 10, "gray-500"))
    return out
