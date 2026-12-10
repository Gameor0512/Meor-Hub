"""Planificador: de una descripción en lenguaje natural a una presentación.

Sin modelos: detecta intención por palabras clave con peso, extrae datos con
patrones (cliente, superficie, ciudad, parque, periodo, energía) y llena solo
los espacios que corresponden a esos datos. Lo que la descripción no dice se
queda como texto de ejemplo para que el revisor lo marque.
"""

from __future__ import annotations

import re
import unicodedata

from ..library.registry import TEMPLATES, build_document

MARKETS = ["Tijuana", "Ciudad Juárez", "Juárez", "Monterrey", "Apodaca", "Pesquería", "Cuautitlán", "Estado de México", "Zapopan", "Guadalajara", "Tecate", "Mexicali"]
PARKS = ["HubsPark El Valle", "HubsPark Technology Campus", "HubsPark Northwestern", "Hubs El Florido", "Hubs Otay", "HubsPark Independencia",
         "Hubs Victoria", "HubsPark Juárez", "HubsPark Apodaca", "Pesquería Logistic Hub", "Hubs San Lorenzo", "Zapopan Norte"]
MONTHS_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

INTENTS: dict[str, list[tuple[str, float]]] = {
    "reporte-mensual": [("reporte", 3), ("inversionista", 3), ("mensual", 2), ("comite", 2), ("fondo", 1), ("axa", 2), ("avance", 1)],
    "reporte-comercial": [("estatus comercial", 4), ("pipeline", 2), ("prospectos", 1)],
    "reporte-breve": [("reporte breve", 4), ("pocos cambios", 2)],
    "propuesta-cliente": [("propuesta", 3), ("cliente", 1), ("prospecto", 2), ("requerimiento", 2), ("rfp", 2), ("bts", 2), ("build to suit", 2), ("necesita", 1), ("opciones", 1)],
    "presentacion-parque": [("parque", 2), ("hubspark", 1), ("recorrido", 2), ("nave disponible", 2), ("disponibilidad", 1)],
    "casos-exito": [("caso", 2), ("exito", 2), ("testimonio", 2)],
    "institucional-breve": [("institucional", 3), ("primera reunion", 3), ("introduccion", 2), ("quienes somos", 2), ("breve", 1)],
    "comercial-completa": [("the right ground", 3), ("corporativa", 2), ("comercial completa", 3)],
    "onepager-teaser-fondo": [("teaser", 4), ("one pager", 2), ("afore", 3), ("fondo", 2), ("levantamiento", 2), ("inversionistas institucionales", 3)],
    "onepager-fondo": [("one pager", 3), ("onepager", 3), ("una pagina", 3), ("una hoja", 3), ("resumen del fondo", 3)],
    "onepager-proyecto": [("oportunidad de inversion", 4), ("one pager de proyecto", 4), ("proyecto para inversionistas", 3)],
    "onepager-corporativo": [("meor en una pagina", 5), ("one pager corporativo", 5), ("one pager de meor", 4)],
    "ficha-nave": [("ficha", 3), ("flyer", 2), ("hoja tecnica", 3), ("brochure", 2)],
    "ficha-terreno": [("terreno", 2), ("lote", 1)],
    "ficha-parque": [("ficha de parque", 4), ("inventario", 2), ("plan maestro", 2)],
}
EXTRA_LAYOUTS = {
    "comercial": [("servicios", "comercial/servicios", "Mencionó servicios: se agrega One Hub Solution."),
                  ("one hub", "comercial/servicios", "Mencionó One Hub Solution."),
                  ("mercado", "comercial/grafica", "Mencionó mercado: se agrega una lámina de gráfica para datos."),
                  ("testimonio", "comercial/cita", "Mencionó un testimonio."),
                  ("fotos", "comercial/galeria", "Mencionó fotografías: se agrega una galería."),
                  ("galeria", "comercial/galeria", "Mencionó una galería."),
                  ("especificaciones", "comercial/especificaciones", "Mencionó especificaciones."),
                  ("compar", "comercial/comparativo", "Mencionó comparar opciones.")],
}


def _norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def detect_language(text: str) -> str:
    t = f" {_norm(text)} "
    en = sum(t.count(f" {w} ") for w in ("the", "for", "and", "with", "building", "proposal", "report"))
    es = sum(t.count(f" {w} ") for w in ("el", "la", "para", "con", "de", "propuesta", "reporte", "nave"))
    return "en" if en > es else "es"


def extract(text: str) -> dict:
    t = text
    ent: dict = {}
    m = re.search(r"\b(?:para|cliente|for|client)\s+([A-ZÁÉÍÓÚÑ][\w&.\-]*(?:\s+(?:de\s+)?[A-ZÁÉÍÓÚÑ][\w&.\-]*){0,3})", t)
    if m and _norm(m.group(1)) not in ("hubspark", "meor"):
        ent["cliente"] = m.group(1).strip(" .,")
    m = re.search(r"([\d][\d.,]*)\s*(m²|m2|metros(?: cuadrados)?|ft²|ft2|sf|pies(?: cuadrados)?)", t, re.I)
    if m:
        unit = "m²" if m.group(2).lower().startswith(("m", "metros")) else "SF"
        try:
            num = float(m.group(1).replace(",", ""))
            ent["superficie"] = f"{num:,.0f} {unit}"
        except ValueError:
            pass
    m = re.search(r"([\d][\d.,]*)\s*kva", t, re.I)
    if m:
        ent["energia"] = f"{m.group(1)} kVA"
    for p in PARKS:
        if _norm(p) in _norm(t):
            ent["parque"] = p
            break
    for c in MARKETS:
        if _norm(c) in _norm(t):
            ent["ciudad"] = "Ciudad Juárez" if c == "Juárez" else c
            break
    m = re.search(r"\b(" + "|".join(MONTHS_ES) + r")\s*(?:de\s*)?((?:19|20)\d\d)", _norm(t))
    if m:
        ent["periodo"] = f"{m.group(1).capitalize()} {m.group(2)}"
    return ent


def plan(text: str, family_hint: str | None = None) -> dict:
    nt = _norm(text)
    scores = {tid: sum(w for kw, w in kws if kw in nt) for tid, kws in INTENTS.items()}
    if family_hint:
        scores = {k: v + (2 if TEMPLATES[k].family == family_hint else -5) for k, v in scores.items()}
    best = max(scores, key=lambda k: scores[k])
    reasons = []
    if scores[best] <= 0:
        best = "propuesta-cliente" if "cliente" in nt or "para " in nt else "institucional-breve"
        reasons.append("No hubo palabras clave claras: se eligió la plantilla más general.")
    else:
        hits = [kw for kw, _ in INTENTS[best] if kw in nt]
        reasons.append(f"Plantilla «{TEMPLATES[best].name[0]}» por: {', '.join(hits)}.")
    tpl = TEMPLATES[best]
    layouts = [e if isinstance(e, str) else e[0] for e in tpl.layouts]
    extras = []
    for kw, lid, why in EXTRA_LAYOUTS.get(tpl.family, []):
        if kw in nt and lid not in layouts and lid not in [x[0] for x in extras]:
            extras.append((lid, why))
    if extras:
        layouts = layouts[:-1] + [lid for lid, _ in extras] + layouts[-1:]
        reasons += [why for _, why in extras]
    ent = extract(text)
    lang = detect_language(text)
    return {"templateId": best, "family": tpl.family, "language": lang, "layouts": layouts, "entities": ent, "reasons": reasons}


def _title(p: dict) -> str:
    e = p["entities"]
    lang = p["language"]
    if p["family"] == "reporte":
        base = f"{e.get('cliente', 'Reporte')} · " + ("Reporte mensual" if lang == "es" else "Monthly report")
        return base + (f" {e['periodo']}" if e.get("periodo") else "")
    if p["family"] == "ficha":
        return e.get("parque") or (f"Ficha {e.get('ciudad')}" if e.get("ciudad") else "Ficha técnica")
    head = ("Propuesta " if lang == "es" else "Proposal ") + e["cliente"] if e.get("cliente") else ("Presentación comercial" if lang == "es" else "Commercial deck")
    return head + (f" · {e['ciudad']}" if e.get("ciudad") else "")


def build(p: dict, title: str | None = None):
    """Construye el documento y llena solo los datos que la descripción trae."""
    from ..library.registry import build_slide
    from ..schemas.document import PresentationDocument

    tpl = TEMPLATES[p["templateId"]]
    doc = build_document(p["templateId"], title or _title(p), p["language"])
    if p["layouts"] != [e if isinstance(e, str) else e[0] for e in tpl.layouts]:
        raw = doc.model_dump(mode="json")
        raw["slides"] = [build_slide(lid, p["language"]) for lid in p["layouts"]]
        doc = PresentationDocument.model_validate(raw)
    e = p["entities"]
    lang = p["language"]
    fills = {
        "Destinatario": (f"Preparado para: {e['cliente']}" if lang == "es" else f"Prepared for: {e['cliente']}") if e.get("cliente") else None,
        "Cliente": e.get("cliente"),
        "Proyecto": e.get("parque").upper() if p["family"] == "reporte" and e.get("parque") else (f"{e['parque']} · {e.get('ciudad', '')}".strip(" ·") if e.get("parque") else None),
        "Nombre del inmueble": e.get("parque", "").upper() or None,
        "Ciudad": e.get("ciudad", "").upper() or None,
        "Cifra principal": e.get("superficie"),
        "Título": None,
        "Cliente y periodo": (f"[[yellow:{e.get('cliente', 'Cliente')} – MEOR]] · Reporte mensual · {e['periodo']}" if e.get("periodo") else None),
    }
    if p["family"] == "comercial" and e.get("cliente"):
        fills["Título"] = (f"Una nave a la medida de {e['cliente']}." if lang == "es" else f"A building tailored to {e['cliente']}.")
    filled = []
    raw = doc.model_dump(mode="json")
    from ..library.dsl import paragraphs
    for s in raw["slides"]:
        for el in s["elements"]:
            if el["type"] == "text" and el.get("name") in fills and fills[el["name"]]:
                el["paragraphs"] = paragraphs(fills[el["name"]])
                filled.append(el["name"])
    from ..schemas.document import PresentationDocument as PD
    return PD.model_validate(raw), sorted(set(filled))
