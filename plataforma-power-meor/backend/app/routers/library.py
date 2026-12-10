"""Biblioteca de marca: tema, íconos, logotipos y fuentes.

Logotipos y fuentes son públicos (los necesita la pantalla de inicio de sesión);
el resto requiere sesión.
"""

from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response

from ..auth import CurrentUser
from ..library.base import CATEGORIES, LAYOUTS
from ..library.registry import TEMPLATES, areas_info, build_slide, layout_info, template_info
from ..services.brand import brand_dir, load_icons, load_theme

router = APIRouter(prefix="/api/library", tags=["library"])
_SAFE = re.compile(r"^[A-Za-z0-9_.-]+$")
_CACHE = {"Cache-Control": "public, max-age=3600"}


def _safe_file(folder: str, name: str):
    if not _SAFE.match(name) or ".." in name:
        raise HTTPException(404)
    path = brand_dir() / folder / name
    if not path.is_file():
        raise HTTPException(404)
    return path


@router.get("/themes/{theme_id}")
def theme(theme_id: str, user: CurrentUser) -> dict:
    try:
        return load_theme(theme_id)
    except KeyError as exc:
        raise HTTPException(404, "El tema no existe.") from exc


@router.get("/icons")
def icons(user: CurrentUser) -> dict:
    return load_icons()


@router.get("/icons/{name}")
def icon_svg(name: str, user: CurrentUser) -> Response:
    return FileResponse(_safe_file("icons", name), media_type="image/svg+xml", headers=_CACHE)


@router.get("/logos/{name}")
def logo(name: str) -> Response:
    return FileResponse(_safe_file("logos", name), headers=_CACHE)


@router.get("/fonts/{name}")
def font(name: str) -> Response:
    return FileResponse(_safe_file("fonts", name), headers=_CACHE)


# --- Layouts y plantillas ---------------------------------------------------------


def _lang(lang: str) -> str:
    return "en" if lang == "en" else "es"


@router.get("/layouts")
def layouts(user: CurrentUser, family: str | None = None, lang: str = "es", slides: bool = True) -> dict:
    lang = _lang(lang)
    items = [layout_info(l, lang, with_slide=slides) for l in LAYOUTS.values() if not family or l.family == family]
    i = 0 if lang == "es" else 1
    return {"categories": {k: v[i] for k, v in CATEGORIES.items()}, "layouts": items}


@router.get("/layouts/{family}/{name}/slide")
def layout_slide(family: str, name: str, user: CurrentUser, lang: str = "es") -> dict:
    """Lámina nueva (ids frescos) lista para insertar."""
    lid = f"{family}/{name}"
    if lid not in LAYOUTS:
        raise HTTPException(404, "El layout no existe.")
    return build_slide(lid, _lang(lang))


@router.get("/templates")
def templates(user: CurrentUser, family: str | None = None, lang: str = "es") -> list[dict]:
    lang = _lang(lang)
    return [template_info(t, lang) for t in TEMPLATES.values() if not family or t.family == family]


@router.get("/areas")
def areas(user: CurrentUser, lang: str = "es") -> list[dict]:
    """Áreas que colaboran en el reporte mensual (con su color de la paleta Cultura)."""
    return areas_info(_lang(lang))
