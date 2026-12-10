"""Acceso a los recursos de marca (tema, íconos, logotipos, fuentes) y
validaciones del documento contra ellos."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ..config import get_settings
from ..schemas.document import IconElement, PresentationDocument


def brand_dir() -> Path:
    return get_settings().brand_dir


@lru_cache
def load_theme(theme_id: str) -> dict:
    path = brand_dir() / "themes" / f"{theme_id}.json"
    if not path.is_file():
        raise KeyError(theme_id)
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache
def load_icons() -> dict:
    return json.loads((brand_dir() / "icons" / "manifest.json").read_text(encoding="utf-8"))


def icon_ids() -> set[str]:
    return {i["id"] for i in load_icons()["icons"]}


def brand_problems(doc: PresentationDocument) -> list[str]:
    """Errores que el esquema por sí solo no detecta: tokens, íconos o fuentes inexistentes."""
    problems: list[str] = []
    try:
        theme = load_theme(doc.themeId)
    except KeyError:
        return [f"El tema {doc.themeId!r} no existe."]
    if doc.fontSetId not in theme["fontSets"]:
        problems.append(f"El juego de fuentes {doc.fontSetId!r} no existe en el tema.")
    missing = sorted(doc.color_tokens() - set(theme["colors"]))
    if missing:
        problems.append("Colores fuera del tema: " + ", ".join(missing))
    known = icon_ids()
    for s in doc.slides:
        for e in s.elements:
            if isinstance(e, IconElement) and e.iconId not in known:
                problems.append(f"Ícono desconocido {e.iconId!r} en la lámina {s.id}.")
            if isinstance(e, IconElement) and e.color != "token:yellow":
                problems.append(f"El ícono {e.name or e.iconId!r} debe ir en amarillo (regla de marca).")
    return problems
