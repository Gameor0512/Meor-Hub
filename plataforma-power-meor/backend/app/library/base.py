from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .dsl import SlideBuilder


@dataclass(frozen=True)
class Layout:
    id: str
    family: str  # comercial | ficha
    category: str
    name: tuple[str, str]  # (es, en)
    description: tuple[str, str]
    build: Callable[[SlideBuilder], None]
    accent_exception: str | None = None  # motivo aprobado para superar el 5 % de amarillo
    source: str | None = None  # pieza de referencia


LAYOUTS: dict[str, Layout] = {}

CATEGORIES = {
    "portada": ("Portadas", "Covers"),
    "seccion": ("Secciones y agenda", "Sections and agenda"),
    "contenido": ("Contenido", "Content"),
    "cifras": ("Cifras y datos", "Figures and data"),
    "imagen": ("Imagen", "Image"),
    "portafolio": ("Portafolio y casos", "Portfolio and cases"),
    "cierre": ("Cierre y contacto", "Closing and contact"),
    "ficha": ("Páginas de ficha", "Fact sheet pages"),
}


def layout(id: str, family: str, category: str, name: tuple[str, str], description: tuple[str, str], *,
           accent_exception: str | None = None, source: str | None = None):
    def deco(fn: Callable[[SlideBuilder], None]):
        if id in LAYOUTS:
            raise ValueError(f"Layout repetido: {id}")
        LAYOUTS[id] = Layout(id, family, category, name, description, fn, accent_exception, source)
        return fn

    return deco
