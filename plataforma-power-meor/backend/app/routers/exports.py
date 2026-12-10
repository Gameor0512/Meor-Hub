"""Exportaciones PPTX/PDF.

Cada exportación queda ligada a una versión inmutable, así se sabe exactamente
qué contenido se envió. Si quien exporta puede editar y la copia de trabajo
cambió desde la última versión, se crea una versión «Exportación …» antes.
El Lector exporta la última versión guardada.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import CurrentUser
from ..db import get_db
from ..models import Job, Presentation, PresentationVersion
from ..services.activity import log
from ..storage import ObjectStore, get_store
from .presentations import _get, _get_version, _latest_version, _snapshot, can_edit

router = APIRouter(tags=["exports"])
DB = Annotated[Session, Depends(get_db)]


def get_dispatcher() -> Callable[[uuid.UUID], None]:
    from ..config import get_settings

    if get_settings().local:
        from ..local_tasks import dispatch_export
    else:
        from ..worker import dispatch_export

    return dispatch_export


class ExportOptionsIn(BaseModel):
    fonts: Literal["marca", "compatible"] = "marca"
    placeholders: bool = True


class ExportIn(BaseModel):
    format: Literal["pptx", "pdf"]
    versionNumber: int | None = Field(None, ge=1)
    options: ExportOptionsIn = Field(default_factory=ExportOptionsIn)


class JobOut(BaseModel):
    id: uuid.UUID
    status: str
    format: str
    versionNumber: int | None
    filename: str | None
    size: int | None
    warnings: list[str]
    error: str | None
    attempts: int
    createdAt: datetime
    finishedAt: datetime | None
    createdBy: str | None = None


def _out(job: Job, db: Session) -> JobOut:
    from ..models import User

    u = db.get(User, job.created_by_id)
    return JobOut(
        id=job.id, status=job.status, format=job.params.get("format", "pptx"), versionNumber=job.params.get("versionNumber"),
        filename=job.params.get("filename"), size=job.params.get("size"), warnings=job.params.get("warnings", []),
        error=job.error, attempts=job.attempts, createdAt=job.created_at, finishedAt=job.finished_at,
        createdBy=u.display_name if u else None,
    )


def _version_for_export(db: Session, p: Presentation, user, number: int | None, fmt: str) -> PresentationVersion:
    if number:
        return _get_version(db, p.id, number)
    latest_n = _latest_version(db, p.id)
    latest = _get_version(db, p.id, latest_n) if latest_n else None
    if can_edit(user, p) and (latest is None or latest.document != p.document):
        v = _snapshot(db, p, user, f"Exportación {fmt.upper()}")
        db.flush()
        return v
    if latest is None:
        raise HTTPException(409, "La presentación no tiene versiones guardadas para exportar.")
    return latest


@router.post("/api/presentations/{pid}/exports", response_model=JobOut, status_code=202)
def request_export(pid: uuid.UUID, body: ExportIn, db: DB, user: CurrentUser,
                   dispatch: Annotated[Callable[[uuid.UUID], None], Depends(get_dispatcher)]) -> JobOut:
    p = _get(db, pid)
    v = _version_for_export(db, p, user, body.versionNumber, body.format)
    job = Job(
        kind=f"export_{body.format}", status="pendiente", presentation_id=p.id, version_id=v.id, created_by_id=user.id,
        params={"format": body.format, "versionNumber": v.number, "options": body.options.model_dump()},
    )
    db.add(job)
    db.flush()
    log(db, user, "exportacion.solicitar", "presentation", p.id, formato=body.format, version=v.number)
    db.commit()
    try:
        dispatch(job.id)
    except Exception as exc:
        job.status = "error"
        job.error = f"No fue posible encolar la exportación: {exc}"[:1000]
        db.commit()
    db.refresh(job)
    return _out(job, db)


@router.get("/api/presentations/{pid}/exports", response_model=list[JobOut])
def list_exports(pid: uuid.UUID, db: DB, user: CurrentUser) -> list[JobOut]:
    _get(db, pid)
    rows = db.scalars(select(Job).where(Job.presentation_id == pid).order_by(Job.created_at.desc()).limit(20)).all()
    return [_out(j, db) for j in rows]


def _job(db: Session, jid: uuid.UUID) -> Job:
    job = db.get(Job, jid)
    if job is None or not job.kind.startswith("export_"):
        raise HTTPException(404, "La exportación no existe.")
    if job.presentation_id:
        _get(db, job.presentation_id)  # la presentación debe seguir existiendo
    return job


@router.get("/api/jobs/{jid}", response_model=JobOut)
def job_status(jid: uuid.UUID, db: DB, user: CurrentUser) -> JobOut:
    return _out(_job(db, jid), db)


@router.get("/api/jobs/{jid}/download")
def download(jid: uuid.UUID, db: DB, user: CurrentUser, store: Annotated[ObjectStore, Depends(get_store)]) -> Response:
    job = _job(db, jid)
    if job.status != "terminado" or not job.result_object_key:
        raise HTTPException(409, "La exportación todavía no está lista.")
    fmt = job.params.get("format", "pptx")
    name = job.params.get("filename") or f"presentacion.{fmt}"
    ascii_name = name.encode("ascii", "ignore").decode() or f"presentacion.{fmt}"
    log(db, user, "exportacion.descargar", "presentation", job.presentation_id, formato=fmt)
    db.commit()
    from ..services.exports import CONTENT_TYPES

    return Response(
        store.get(job.result_object_key),
        media_type=CONTENT_TYPES[fmt],
        headers={
            "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}",
            "Cache-Control": "private, no-store",
        },
    )
