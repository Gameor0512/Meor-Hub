"""Biblioteca oficial: layouts y plantillas (esqueletos de presentación)."""

from __future__ import annotations

from dataclasses import dataclass

from ..schemas.document import PAGE_FORMATS, PresentationDocument
from . import comercial, ficha, onepager, reporte  # noqa: F401  (registran sus layouts)
from .areas import AREAS
from .base import CATEGORIES, LAYOUTS, Layout
from .dsl import SlideBuilder

FAMILY_FORMAT = {"comercial": "wide-16x9", "ficha": "letter-portrait", "reporte": "wide-16x9", "onepager": "letter-portrait"}
FAMILY_FONTS = {"comercial": "right-ground", "ficha": "ficha", "reporte": "reporte", "onepager": "halyard"}


@dataclass(frozen=True)
class Template:
    id: str
    family: str
    name: tuple[str, str]
    description: tuple[str, str]
    layouts: tuple  # id del layout o (id, área)


def _lid(entry) -> str:
    return entry if isinstance(entry, str) else entry[0]


def _area(entry) -> str | None:
    return None if isinstance(entry, str) else entry[1]


TEMPLATES: dict[str, Template] = {t.id: t for t in [
    Template("comercial-completa", "comercial", ("The Right Ground · Comercial completa", "The Right Ground · Full commercial deck"),
             ("Las 13 láminas de la presentación comercial aprobada, listas para actualizar.", "The 13 slides of the approved commercial deck, ready to update."),
             ("comercial/portada-foto", "comercial/trayectoria", "comercial/cifras", "comercial/propuesta-valor", "comercial/foto-titular",
              "comercial/servicios", "comercial/lista-imagen", "comercial/marca-lista", "comercial/portafolio", "comercial/caso-foto",
              "comercial/caso-cifras", "comercial/clientes", "comercial/cierre")),
    Template("propuesta-cliente", "comercial", ("Propuesta a cliente", "Client proposal"),
             ("Para un prospecto específico: entendimiento, especificaciones, opciones, proceso y servicios.", "For a specific prospect: understanding, specs, options, process and services."),
             ("comercial/portada-dividida", "comercial/agenda", "comercial/titulo-texto", "comercial/especificaciones",
              "comercial/comparativo", "comercial/proceso", "comercial/servicios", "comercial/cierre")),
    Template("presentacion-parque", "comercial", ("Presentación de parque HubsPark", "HubsPark park presentation"),
             ("Un parque o nave: imagen, especificaciones, beneficios, galería y contacto.", "One park or building: image, specs, benefits, gallery and contact."),
             ("comercial/portada-foto", "comercial/imagen-completa", "comercial/especificaciones", "comercial/tres-columnas",
              "comercial/galeria", "comercial/portafolio", "comercial/contacto")),
    Template("institucional-breve", "comercial", ("Institucional breve", "Short corporate deck"),
             ("Seis láminas para presentar a MEOR en una reunión inicial.", "Six slides to introduce MEOR in a first meeting."),
             ("comercial/portada-navy", "comercial/cifras", "comercial/propuesta-valor", "comercial/portafolio", "comercial/clientes", "comercial/cierre")),
    Template("casos-exito", "comercial", ("Casos de éxito", "Success stories"),
             ("Casos con cifras, gráfica de soporte y testimonio.", "Cases with figures, supporting chart and testimonial."),
             ("comercial/portada-navy", "comercial/caso-foto", "comercial/caso-cifras", "comercial/grafica", "comercial/cita", "comercial/cierre")),
    Template("comercial-portada", "comercial", ("Solo portada", "Cover only"),
             ("Una portada para construir la presentación lámina por lámina.", "A cover to build the deck slide by slide."),
             ("comercial/portada-foto",)),
    Template("ficha-nave", "ficha", ("Ficha técnica de nave", "Building fact sheet"),
             ("Las 3 páginas de la ficha aprobada: portada, perfil y ventajas de ubicación.", "The 3 pages of the approved fact sheet: cover, profile and location advantages."),
             ("ficha/portada", "ficha/perfil", "ficha/ventajas")),
    Template("ficha-nave-completa", "ficha", ("Ficha de nave completa", "Complete building fact sheet"),
             ("Cinco páginas: agrega ubicación con distancias y una página de contacto.", "Five pages: adds location with distances and a contact page."),
             ("ficha/portada", "ficha/perfil", "ficha/ventajas", "ficha/ubicacion", "ficha/contacto")),
    Template("ficha-terreno", "ficha", ("Ficha de terreno o BTS", "Land or BTS fact sheet"),
             ("Portada de terreno, plan maestro y ubicación.", "Land cover, master plan and location."),
             ("ficha/portada-terreno", "ficha/plan-maestro", "ficha/ubicacion")),
    Template("ficha-parque", "ficha", ("Ficha de parque", "Park fact sheet"),
             ("Portada, plan maestro, inventario de naves y ventajas.", "Cover, master plan, building inventory and advantages."),
             ("ficha/portada", "ficha/plan-maestro", "ficha/naves-disponibles", "ficha/ventajas")),
    Template("ficha-portada", "ficha", ("Solo portada", "Cover only"),
             ("Una portada de ficha para construir el resto página por página.", "A fact sheet cover to build the rest page by page."),
             ("ficha/portada",)),
]}

TEMPLATES.update({t["id"]: Template(**t) for t in reporte.TEMPLATES})
TEMPLATES.update({t["id"]: Template(**t) for t in onepager.TEMPLATES})

DEFAULT_TEMPLATE = {"comercial": "comercial-portada", "ficha": "ficha-portada", "reporte": "reporte-portada", "onepager": "onepager-fondo", "libre": None}


def build_slide(layout_id: str, lang: str, area: str | None = None) -> dict:
    lay = LAYOUTS[layout_id]
    fmt = PAGE_FORMATS[FAMILY_FORMAT[lay.family]].model_dump()
    s = SlideBuilder(lang, fmt, lay.id, lay.name[0 if lang == "es" else 1], area=area or lay.area)
    lay.build(s)
    return s.build()


def build_document(template_id: str, title: str, lang: str) -> PresentationDocument:
    tpl = TEMPLATES[template_id]
    return PresentationDocument.model_validate({
        "schemaVersion": 1,
        "format": PAGE_FORMATS[FAMILY_FORMAT[tpl.family]].model_dump(),
        "themeId": "meor-brandbook",
        "fontSetId": FAMILY_FONTS[tpl.family],
        "meta": {"title": title, "family": tpl.family, "language": lang},
        "slides": [build_slide(_lid(e), lang, _area(e)) for e in tpl.layouts],
    })


def layout_info(lay: Layout, lang: str, with_slide: bool = True) -> dict:
    i = 0 if lang == "es" else 1
    out = {
        "id": lay.id, "family": lay.family, "category": lay.category, "categoryLabel": CATEGORIES[lay.category][i], "area": lay.area,
        "name": lay.name[i], "description": lay.description[i], "accentException": lay.accent_exception, "source": lay.source,
        "format": FAMILY_FORMAT[lay.family], "fontSetId": FAMILY_FONTS[lay.family],
    }
    if with_slide:
        out["slide"] = build_slide(lay.id, lang)
    return out


def template_info(tpl: Template, lang: str) -> dict:
    i = 0 if lang == "es" else 1
    return {
        "id": tpl.id, "family": tpl.family, "name": tpl.name[i], "description": tpl.description[i],
        "layouts": [_lid(e) for e in tpl.layouts], "slideCount": len(tpl.layouts),
        "format": FAMILY_FORMAT[tpl.family], "fontSetId": FAMILY_FONTS[tpl.family],
        "cover": build_slide(_lid(tpl.layouts[0]), lang, _area(tpl.layouts[0])),
        "slides": [build_slide(_lid(e), lang, _area(e)) for e in tpl.layouts],
    }


def areas_info(lang: str) -> list[dict]:
    i = 0 if lang == "es" else 1
    return [{"id": a["id"], "num": a["num"], "name": a["es"] if i == 0 else a["en"], "color": a["color"], "description": a["desc"][i]} for a in AREAS]
