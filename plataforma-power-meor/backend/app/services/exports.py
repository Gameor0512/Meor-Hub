"""Ejecución de exportaciones (la llama el worker de Celery o, en pruebas, la API)."""

from __future__ import annotations

import re
import unicodedata
import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..export.pdf import pptx_to_pdf
from ..export.pptx_writer import Context, ExportOptions, build_pptx
from ..models import Asset, Job, PresentationVersion, User
from ..schemas.document import parse_document
from ..storage import ObjectStore
from .activity import log
from .brand import brand_dir, load_icons, load_theme

CONTENT_TYPES = {
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "pdf": "application/pdf",
}


def file_name(title: str, version: int, ext: str) -> str:
    """Nombre legible para la descarga: «Propuesta Daikin · v3.pptx» sin caracteres inválidos."""
    clean = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", unicodedata.normalize("NFC", title)).strip() or "Presentación"
    return f"{clean[:120]} · v{version}.{ext}"


def run_export(db: Session, store: ObjectStore, job_id: uuid.UUID, pdf_converter: Callable[[bytes], bytes] = pptx_to_pdf) -> Job | None:
    job = db.get(Job, job_id)
    if job is None or job.status == "terminado":
        return job
    job.status = "ejecutando"
    job.attempts += 1
    job.error = None
    db.commit()
    try:
        version = db.get(PresentationVersion, job.version_id)
        if version is None:
            raise ValueError("La versión a exportar ya no existe.")
        doc = parse_document(version.document)

        def load_asset(aid: str) -> bytes:
            asset = db.get(Asset, uuid.UUID(aid))
            if asset is None:
                raise ValueError(f"El recurso {aid} no existe.")
            return store.get(asset.object_key)

        ctx = Context(
            doc=doc,
            theme=load_theme(doc.themeId),
            icons={i["id"]: i for i in load_icons()["icons"]},
            brand_dir=brand_dir(),
            load_asset=load_asset,
            options=ExportOptions(**job.params.get("options", {})),
        )
        fmt = job.params["format"]
        data = build_pptx(ctx)
        if fmt == "pdf":
            data = pdf_converter(data)
        name = file_name(doc.meta.title, version.number, fmt)
        key = f"exports/{job.id}.{fmt}"
        store.put(key, data, CONTENT_TYPES[fmt])
        job.result_object_key = key
        job.params = {**job.params, "filename": name, "size": len(data), "warnings": ctx.warnings, "slides": len(doc.slides)}
        job.status = "terminado"
        job.finished_at = datetime.now(timezone.utc)
        log(db, db.get(User, job.created_by_id), "exportacion.terminar", "presentation", job.presentation_id,
            formato=fmt, version=version.number, bytes=len(data), avisos=len(ctx.warnings))
        db.commit()
        return job
    except Exception as exc:
        db.rollback()
        job = db.get(Job, job_id)
        job.status = "error"
        job.error = f"{exc}"[:1000] or exc.__class__.__name__
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise
