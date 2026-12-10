"""Reporte mensual colaborativo.

Cada área (Generales, Regulatorio, Desarrollo y Property, Financiero, Comercial,
Riesgo) tiene personas asignadas y una fecha límite. Quien está asignado a un área
puede editar solo las láminas de esa área; quien administra el reporte (propietario
o Marca) revisa, aprueba o devuelve. «Nuevo mes» copia el reporte al periodo
siguiente con el avance en cero.
"""

from __future__ import annotations

import copy
import re
from datetime import date

from ..library.areas import AREA_BY_ID

STATUSES = ("pendiente", "en-proceso", "lista", "aprobada")

MONTHS = {
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
}
PERIOD_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


# --- Asignaciones ----------------------------------------------------------------


def areas_cfg(collab: dict | None) -> dict[str, dict]:
    return dict((collab or {}).get("areas", {}))


def user_areas(collab: dict | None, user_id) -> list[str]:
    uid = str(user_id)
    return [a for a, cfg in areas_cfg(collab).items() if uid in cfg.get("assignees", [])]


def set_area(collab: dict | None, area: str, assignees: list[str], due: str | None) -> dict:
    if area not in AREA_BY_ID:
        raise ValueError(f"Área desconocida: {area}")
    out = copy.deepcopy(collab or {})
    out.setdefault("areas", {})[area] = {"assignees": list(dict.fromkeys(assignees)), "due": due}
    return out


# --- Permisos por área al guardar ------------------------------------------------------


def _without_status(s: dict) -> dict:
    return {k: v for k, v in s.items() if k != "status"}


def area_violations(old: dict, new: dict, areas: list[str], may_approve: bool) -> list[str]:
    """Cambios que una persona asignada solo a `areas` no puede hacer.

    Reglas: no cambia datos generales del documento; las láminas de otras áreas
    quedan intactas y en el mismo orden relativo; las láminas nuevas deben ser de
    sus áreas; «aprobada» solo la asigna quien revisa, y una lámina aprobada no
    se modifica sin que antes se devuelva."""
    out: list[str] = []
    mine = set(areas)
    for key in set(old) | set(new):
        if key != "slides" and old.get(key) != new.get(key):
            out.append(f"Solo quien administra el reporte cambia «{key}».")
    old_slides = {s["id"]: s for s in old.get("slides", [])}
    new_slides = {s["id"]: s for s in new.get("slides", [])}
    foreign_old = [sid for sid, s in old_slides.items() if s.get("area") not in mine]
    for sid in foreign_old:
        if new_slides.get(sid) != old_slides[sid]:
            out.append(f"La lámina «{old_slides[sid].get('name') or sid}» es de otra área.")
    order_old = [s["id"] for s in old.get("slides", []) if s["id"] in foreign_old]
    order_new = [s["id"] for s in new.get("slides", []) if s["id"] in foreign_old]
    if order_old != order_new and not out:
        out.append("No puede reordenar láminas de otras áreas.")
    for sid, s in new_slides.items():
        prev = old_slides.get(sid)
        if prev is None and s.get("area") not in mine:
            out.append("Las láminas nuevas deben pertenecer a su área.")
        if prev is not None and prev.get("area") in mine and s.get("area") not in mine:
            out.append("No puede pasar una lámina a otra área.")
        if not may_approve and s.get("status") == "aprobada":
            if prev is None or prev.get("status") != "aprobada":
                out.append("Solo quien revisa el reporte puede aprobar láminas.")
            elif _without_status(prev) != _without_status(s):
                out.append(f"La lámina «{s.get('name') or sid}» ya está aprobada; pida que se devuelva para cambiarla.")
    return list(dict.fromkeys(out))


# --- Avance -------------------------------------------------------------------------


def counts(slides: list[dict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for s in slides:
        if not s.get("area"):
            continue
        c = out.setdefault(s["area"], {k: 0 for k in (*STATUSES, "total")})
        c[s.get("status") or "pendiente"] += 1
        c["total"] += 1
    return out


def is_overdue(due: str | None, c: dict[str, int] | None, today: date | None = None) -> bool:
    if not due or not c:
        return False
    done = c.get("lista", 0) + c.get("aprobada", 0)
    return done < c.get("total", 0) and date.fromisoformat(due) < (today or date.today())


# --- Periodos y «Nuevo mes» -----------------------------------------------------------


def parse_period(period: str) -> tuple[int, int]:
    m = PERIOD_RE.match(period or "")
    if not m:
        raise ValueError("El periodo debe tener el formato AAAA-MM.")
    return int(m.group(1)), int(m.group(2))


def shift_period(period: str, months: int) -> str:
    y, m = parse_period(period)
    idx = y * 12 + (m - 1) + months
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def period_label(period: str, lang: str = "es") -> str:
    y, m = parse_period(period)
    return f"{MONTHS['en' if lang == 'en' else 'es'][m - 1]} {y}"


def shift_date(iso: str | None, months: int) -> str | None:
    if not iso:
        return None
    d = date.fromisoformat(iso)
    idx = d.year * 12 + (d.month - 1) + months
    y, m = idx // 12, idx % 12 + 1
    last = [31, 29 if (y % 4 == 0 and (y % 100 or y % 400 == 0)) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    return date(y, m, min(d.day, last)).isoformat()


def _case_like(src: str, word: str) -> str:
    if src.isupper():
        return word.upper()
    if src[:1].isupper():
        return word[:1].upper() + word[1:]
    return word.lower()


def roll_text(text: str, old: str, new: str) -> tuple[str, int]:
    """Reemplaza «noviembre 2026» por «diciembre 2026» (y en inglés), respetando
    mayúsculas. Solo cambia el par mes-año del periodo anterior."""
    oy, om = parse_period(old)
    ny, nm = parse_period(new)
    total = 0
    for lang in ("es", "en"):
        old_m, new_m = MONTHS[lang][om - 1], MONTHS[lang][nm - 1]
        pat = re.compile(rf"\b({old_m})(\s+(?:de\s+|of\s+)?){oy}\b", re.IGNORECASE)

        def rep(m: re.Match) -> str:
            return f"{_case_like(m.group(1), new_m)}{m.group(2)}{ny}"

        text, n = pat.subn(rep, text)
        total += n
    return text, total


def roll_document(doc: dict, old: str, new: str) -> tuple[dict, int]:
    """Copia el documento para el periodo nuevo: avance de áreas en «pendiente» y
    el mes actualizado en textos, notas y título."""
    out = copy.deepcopy(doc)
    replaced = 0
    title, n = roll_text(out["meta"]["title"], old, new)
    out["meta"]["title"] = title
    replaced += n
    for s in out.get("slides", []):
        if s.get("area"):
            s["status"] = "pendiente"
        s["notes"], n = roll_text(s.get("notes") or "", old, new)
        replaced += n
        for e in s.get("elements", []):
            holders = [e] if e.get("type") == "text" else [c for row in e.get("rows", []) for c in row.get("cells", [])] if e.get("type") == "table" else []
            for h in holders:
                for p in h.get("paragraphs", []):
                    for r in p.get("runs", []):
                        r["text"], n = roll_text(r["text"], old, new)
                        replaced += n
    return out, replaced


def roll_collab(collab: dict | None, months: int = 1) -> dict | None:
    if not collab:
        return None
    out = copy.deepcopy(collab)
    for cfg in out.get("areas", {}).values():
        cfg["due"] = shift_date(cfg.get("due"), months)
    return out
