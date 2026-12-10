from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..auth import CurrentUser, Role, has_role, require
from ..db import get_db
from ..models import Presentation, PresentationVersion, User
from ..schemas.api import (
    DocumentSave,
    PresentationCreate,
    PresentationOut,
    PresentationPatch,
    PresentationSummary,
    SaveResult,
    UserOut,
    VersionCreate,
    VersionDetail,
    VersionOut,
)
from ..schemas.document import SCHEMA_VERSION, PresentationDocument, parse_document
from ..services.activity import log
from ..services.brand import brand_problems
from ..services.collab import area_violations, user_areas
from ..services.notify import notify
from ..services.starter import starter_document

router = APIRouter(prefix="/api/presentations", tags=["presentations"])
DB = Annotated[Session, Depends(get_db)]


# ---------------------------------------------------------------------------
# Permisos (v1): toda persona con acceso consulta las presentaciones internas;
# edita quien es propietario, Marca o Admin. Permisos por presentación: Parte 7.
# ---------------------------------------------------------------------------

def can_edit(user: User, p: Presentation) -> bool:
    if has_role(user, Role.brand):
        return True
    return has_role(user, Role.editor) and p.owner_id == user.id


def _get(db: Session, pid: uuid.UUID) -> Presentation:
    p = db.get(Presentation, pid)
    if p is None or p.deleted_at is not None:
        raise HTTPException(404, "La presentación no existe.")
    return p


def _get_editable(db: Session, pid: uuid.UUID, user: User) -> Presentation:
    p = _get(db, pid)
    if not can_edit(user, p):
        raise HTTPException(403, "No tiene permiso para editar esta presentación.")
    return p


def _validate(raw: dict) -> tuple[PresentationDocument, list[str]]:
    try:
        doc = parse_document(raw)
    except (ValidationError, ValueError) as exc:
        detail = exc.errors(include_url=False) if isinstance(exc, ValidationError) else str(exc)
        raise HTTPException(422, {"message": "El documento no es válido.", "errors": detail}) from exc
    problems = brand_problems(doc)
    return doc, problems


def locked_violations(old: dict, new: dict) -> list[str]:
    """Elementos bloqueados de la versión guardada que cambiaron o desaparecieron
    en una lámina que sigue existiendo. Borrar la lámina completa sí se permite."""
    new_slides = {s["id"]: s for s in new.get("slides", [])}
    out: list[str] = []
    for s in old.get("slides", []):
        ns = new_slides.get(s["id"])
        if ns is None:
            continue
        new_els = {e["id"]: e for e in ns.get("elements", [])}
        for e in s.get("elements", []):
            if e.get("locked") and new_els.get(e["id"]) != e:
                out.append(e["id"])
    return out


def _notify_deliveries(db: Session, p: Presentation, old: dict, new: dict, user: User) -> None:
    """Avisa a quien administra el reporte cuando un área entrega una lámina (pasa a «lista»)."""
    from ..library.areas import AREA_BY_ID

    before = {s["id"]: s.get("status") for s in old.get("slides", [])}
    for i, s in enumerate(new.get("slides", [])):
        if s.get("area") in AREA_BY_ID and s.get("status") == "lista" and before.get(s["id"]) != "lista":
            name = AREA_BY_ID[s["area"]]["en" if p.language == "en" else "es"]
            notify(db, [str(p.owner_id)], "entrega", f"{name} entregó la lámina {i + 1:02d} de «{p.title}»",
                   body=f"Entregada por {user.display_name}. Revísela y apruébela o devuélvala.",
                   link=f"/p/{p.id}?l={i + 1}&panel=reporte", presentation_id=p.id, actor=user)


def _latest_version(db: Session, pid: uuid.UUID) -> int | None:
    return db.scalar(select(func.max(PresentationVersion.number)).where(PresentationVersion.presentation_id == pid))


def _progress(slides: list[dict]) -> dict | None:
    owned = [s for s in slides if s.get("area")]
    if not owned:
        return None
    areas: dict[str, list[int]] = {}
    for s in owned:
        a = areas.setdefault(s["area"], [0, 0])
        a[1] += 1
        a[0] += s.get("status") in ("lista", "aprobada")
    aprobadas = sum(1 for s in owned if s.get("status") == "aprobada")
    return {"total": len(owned), "listas": sum(v[0] for v in areas.values()), "aprobadas": aprobadas, "areas": areas}


def _summary(db: Session, p: Presentation, user: User, include_doc: bool = False):
    slides = p.document.get("slides", [])
    data = dict(
        id=p.id, title=p.title, family=p.family, language=p.language, format_id=p.format_id, folder=p.folder,
        status=p.status, owner=UserOut.model_validate(p.owner), revision=p.revision, slide_count=len(slides),
        latest_version=_latest_version(db, p.id), updated_at=p.updated_at, created_at=p.created_at,
        cover={"format": p.document.get("format"), "fontSetId": p.document.get("fontSetId"), "slide": slides[0]} if slides else None,
        can_edit=can_edit(user, p),
        progress=_progress(slides),
        period=p.period,
        edit_areas=user_areas(p.collab, user.id) if has_role(user, Role.editor) else [],
    )
    if include_doc:
        return PresentationOut(**data, document=p.document)
    return PresentationSummary(**data)


def _snapshot(db: Session, p: Presentation, user: User, label: str) -> PresentationVersion:
    number = (_latest_version(db, p.id) or 0) + 1
    v = PresentationVersion(
        presentation_id=p.id, number=number, label=label, document=p.document,
        schema_version=p.schema_version, source_revision=p.revision, created_by_id=user.id,
    )
    db.add(v)
    return v


# ---------------------------------------------------------------------------


@router.get("", response_model=list[PresentationSummary])
def list_presentations(
    db: DB,
    user: CurrentUser,
    q: str | None = Query(None, max_length=100),
    folder: str | None = None,
    family: str | None = None,
    mine: bool = False,
) -> list[PresentationSummary]:
    stmt = select(Presentation).where(Presentation.deleted_at.is_(None))
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(Presentation.title).like(like), func.lower(Presentation.folder).like(like)))
    if folder:
        stmt = stmt.where(Presentation.folder == folder)
    if family:
        stmt = stmt.where(Presentation.family == family)
    if mine:
        stmt = stmt.where(Presentation.owner_id == user.id)
    rows = db.scalars(stmt.order_by(Presentation.updated_at.desc()).limit(500)).unique().all()
    return [_summary(db, p, user) for p in rows]


@router.get("/folders", response_model=list[str])
def folders(db: DB, user: CurrentUser) -> list[str]:
    rows = db.scalars(
        select(Presentation.folder).where(Presentation.deleted_at.is_(None), Presentation.folder.is_not(None)).distinct()
    ).all()
    return sorted(r for r in rows if r)


@router.post("", response_model=PresentationOut, status_code=201)
def create(body: PresentationCreate, db: DB, user: Annotated[User, Depends(require(Role.editor))]) -> PresentationOut:
    try:
        doc = starter_document(body.title, body.family, body.language, body.templateId)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    p = Presentation(
        title=body.title, family=body.family, language=body.language, format_id=doc.format.id,
        folder=(body.folder or None), owner_id=user.id, updated_by_id=user.id,
        document=doc.model_dump(mode="json"), schema_version=SCHEMA_VERSION,
    )
    db.add(p)
    db.flush()
    _snapshot(db, p, user, "Creación")
    log(db, user, "presentacion.crear", "presentation", p.id, familia=body.family, idioma=body.language, plantilla=body.templateId)
    db.commit()
    db.refresh(p)
    return _summary(db, p, user, include_doc=True)


@router.get("/{pid}", response_model=PresentationOut)
def get_one(pid: uuid.UUID, db: DB, user: CurrentUser) -> PresentationOut:
    return _summary(db, _get(db, pid), user, include_doc=True)


@router.patch("/{pid}", response_model=PresentationSummary)
def patch(pid: uuid.UUID, body: PresentationPatch, db: DB, user: CurrentUser) -> PresentationSummary:
    p = _get_editable(db, pid, user)
    changes = body.model_dump(exclude_unset=True)
    if "title" in changes:
        p.title = changes["title"]
        p.document = {**p.document, "meta": {**p.document["meta"], "title": changes["title"]}}
    if "folder" in changes:
        p.folder = changes["folder"] or None
    if "status" in changes:
        p.status = changes["status"]
    p.updated_by_id = user.id
    log(db, user, "presentacion.propiedades", "presentation", p.id, **changes)
    db.commit()
    db.refresh(p)
    return _summary(db, p, user)


@router.put("/{pid}/document", response_model=SaveResult)
def save_document(pid: uuid.UUID, body: DocumentSave, db: DB, user: CurrentUser) -> SaveResult:
    """Guardado de la copia de trabajo (autoguardado). Rechaza con 409 si otra
    sesión guardó después de la revisión que se editó."""
    p = _get(db, pid)
    full = can_edit(user, p)
    areas = user_areas(p.collab, user.id) if has_role(user, Role.editor) else []
    if not full and not areas:
        raise HTTPException(403, "No tiene permiso para editar esta presentación.")
    if body.revision != p.revision:
        raise HTTPException(409, {"message": "La presentación cambió en otra sesión.", "revision": p.revision})
    doc, warnings = _validate(body.document)
    if not full:
        old = parse_document(p.document).model_dump(mode="json")  # misma normalización en ambos lados
        problems = area_violations(old, doc.model_dump(mode="json"), areas, may_approve=False)
        if problems:
            raise HTTPException(403, {"message": problems[0], "problems": problems})
    if not has_role(user, Role.brand):
        violations = locked_violations(p.document, doc.model_dump(mode="json"))
        if violations:
            raise HTTPException(403, {"message": "Hay elementos corporativos bloqueados que solo Marca puede modificar.", "elements": violations})
    new_doc = doc.model_dump(mode="json")
    _notify_deliveries(db, p, p.document, new_doc, user)
    p.document = new_doc
    p.schema_version = doc.schemaVersion
    p.title = doc.meta.title
    p.revision += 1
    p.updated_by_id = user.id
    p.updated_at = datetime.now(timezone.utc)
    db.commit()
    return SaveResult(revision=p.revision, updated_at=p.updated_at, warnings=warnings)


@router.delete("/{pid}", status_code=204, response_model=None)
def delete(pid: uuid.UUID, db: DB, user: CurrentUser) -> None:
    p = _get(db, pid)
    if not (p.owner_id == user.id or has_role(user, Role.admin)):
        raise HTTPException(403, "Solo el propietario o un Admin puede eliminarla.")
    p.deleted_at = datetime.now(timezone.utc)
    log(db, user, "presentacion.eliminar", "presentation", p.id)
    db.commit()


@router.post("/{pid}/duplicate", response_model=PresentationOut, status_code=201)
def duplicate(pid: uuid.UUID, db: DB, user: Annotated[User, Depends(require(Role.editor))]) -> PresentationOut:
    src = _get(db, pid)
    title = f"{src.title} (copia)"[:200]
    doc = {**src.document, "meta": {**src.document["meta"], "title": title}}
    p = Presentation(
        title=title, family=src.family, language=src.language, format_id=src.format_id, folder=src.folder,
        owner_id=user.id, updated_by_id=user.id, document=doc, schema_version=src.schema_version,
    )
    db.add(p)
    db.flush()
    _snapshot(db, p, user, f"Copia de «{src.title}»")
    log(db, user, "presentacion.duplicar", "presentation", p.id, origen=str(src.id))
    db.commit()
    db.refresh(p)
    return _summary(db, p, user, include_doc=True)


# --- Versiones -------------------------------------------------------------------


def _version_out(v: PresentationVersion, detail: bool = False):
    data = dict(
        id=v.id, number=v.number, label=v.label, created_at=v.created_at, created_by=UserOut.model_validate(v.created_by),
        source_revision=v.source_revision, slide_count=len(v.document.get("slides", [])),
    )
    return VersionDetail(**data, document=v.document) if detail else VersionOut(**data)


@router.get("/{pid}/versions", response_model=list[VersionOut])
def list_versions(pid: uuid.UUID, db: DB, user: CurrentUser) -> list[VersionOut]:
    _get(db, pid)
    rows = db.scalars(
        select(PresentationVersion).where(PresentationVersion.presentation_id == pid).order_by(PresentationVersion.number.desc())
    ).unique().all()
    return [_version_out(v) for v in rows]


@router.post("/{pid}/versions", response_model=VersionOut, status_code=201)
def create_version(pid: uuid.UUID, body: VersionCreate, db: DB, user: CurrentUser) -> VersionOut:
    p = _get_editable(db, pid, user)
    v = _snapshot(db, p, user, body.label)
    log(db, user, "version.crear", "presentation", p.id, numero=v.number, etiqueta=body.label)
    db.commit()
    db.refresh(v)
    return _version_out(v)


def _get_version(db: Session, pid: uuid.UUID, number: int) -> PresentationVersion:
    v = db.scalar(
        select(PresentationVersion).where(PresentationVersion.presentation_id == pid, PresentationVersion.number == number)
    )
    if v is None:
        raise HTTPException(404, "La versión no existe.")
    return v


@router.get("/{pid}/versions/{number}", response_model=VersionDetail)
def get_version(pid: uuid.UUID, number: int, db: DB, user: CurrentUser) -> VersionDetail:
    _get(db, pid)
    v = _get_version(db, pid, number)
    # Las versiones antiguas se migran al formato vigente al abrirse.
    v_doc = parse_document(v.document).model_dump(mode="json")
    out = _version_out(v, detail=True)
    out.document = v_doc
    return out


@router.post("/{pid}/versions/{number}/restore", response_model=PresentationOut)
def restore_version(pid: uuid.UUID, number: int, db: DB, user: CurrentUser) -> PresentationOut:
    """Restaurar no borra historia: primero respalda el estado actual y luego crea
    una versión nueva con el contenido restaurado."""
    p = _get_editable(db, pid, user)
    v = _get_version(db, pid, number)
    _snapshot(db, p, user, f"Antes de restaurar v{number}")
    db.flush()
    doc = parse_document(v.document)
    p.document = doc.model_dump(mode="json")
    p.title = doc.meta.title
    p.revision += 1
    p.updated_by_id = user.id
    p.updated_at = datetime.now(timezone.utc)
    db.flush()
    _snapshot(db, p, user, f"Restaurada desde v{number}")
    log(db, user, "version.restaurar", "presentation", p.id, numero=number)
    db.commit()
    db.refresh(p)
    return _summary(db, p, user, include_doc=True)
