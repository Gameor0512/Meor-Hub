"""Documentos iniciales: se construyen con la biblioteca oficial de plantillas."""

from __future__ import annotations

import secrets

from ..library.registry import DEFAULT_TEMPLATE, TEMPLATES, build_document
from ..schemas.document import PAGE_FORMATS, PresentationDocument


def starter_document(title: str, family: str, language: str, template_id: str | None = None) -> PresentationDocument:
    template_id = template_id or DEFAULT_TEMPLATE.get(family)
    if template_id:
        if template_id not in TEMPLATES or TEMPLATES[template_id].family != family:
            raise ValueError(f"La plantilla {template_id!r} no pertenece a la familia {family!r}.")
        return build_document(template_id, title, language)
    return PresentationDocument.model_validate({
        "schemaVersion": 1,
        "format": PAGE_FORMATS["wide-16x9"].model_dump(),
        "themeId": "meor-brandbook",
        "fontSetId": "right-ground",
        "meta": {"title": title, "family": family, "language": language},
        "slides": [{"id": f"sl_{secrets.token_hex(5)}", "name": "Lámina 1", "background": {"color": "token:white"}, "elements": []}],
    })
