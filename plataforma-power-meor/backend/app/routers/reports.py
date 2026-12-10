"""Reporte mensual colaborativo: áreas con responsables y fecha límite, revisión
(aprobar o devolver), comentarios por lámina, «Nuevo mes» y pendientes personales."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..auth import CurrentUser, Role, has_role, require
from ..db import get_db
from ..library.areas import AREA_BY_ID, AREAS
from ..models import Presentation, SlideComment, User
from ..schemas.api import PresentationOut, UserOut
from ..services import collab as C
from ..services.activity import log
from ..services.notify import notify
from ..services.starter import starter_document
from ..schemas.document import SCHEMA_VERSION
from .presentations import _get, _snapshot, _summary, can_edit

router = APIRouter(tags=["reportes"])
DB = Annotated[Session, Depends(get_db)]


# --- Esquemas ------------------------------------------------------------------------


class AreaOut(BaseModel):
    id: str
    num: str
    name: str
    color: str
    due: str | None
    overdue: bool
    assignees: list[UserOut]
    counts: dict[str, int]
    openComments: int


class CollabOut(BaseModel):
    period: str | None
    periodLabel: str | None
    canManage: bool
    myAreas: list[str]
    areas: list[AreaOut]
    openBySlide: dict[str, int]


class AreaIn(BaseModel):
    assigneeIds: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    due: date | None = None


class PeriodIn(BaseModel):
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


class ReviewIn(BaseModel):
    action: Literal["aprobar", "devolver"]
    comment: str | None = Field(None, max_length=2000)
    revision: int


class CommentIn(BaseModel):
    slideId: str = Field(max_length=64)
    body: str = Field(min_length=1, max_length=2000)
    parentId: uuid.UUID | None = None


class CommentPatch(BaseModel):
    resolved: bool


class CommentOut(BaseModel):
    id: uuid.UUID
    slideId: str
    parentId: uuid.UUID | None
    kind: str
    body: str
    author: UserOut
    createdAt: datetime
    resolved: bool
    resolvedBy: UserOut | None


class NewMonthIn(BaseModel):
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    title: str | None = Field(None, max_length=200)


class MyArea(BaseModel):
    id: str
    name: str
    color: str
    due: str | None
    overdue: bool
    counts: dict[str, int]


class MyReport(BaseModel):
    id: uuid.UUID
    title: str
    period: str | None
    periodLabel: str | None
    role: Literal["responsable", "revisor"]
    areas: list[MyArea]
    toReview: int
    openComments: int
    updated_at: datetime


# --- Utilidades -------------------------------------------------------------------------


def _lang(p: Presentation) -> str:
    return "en" if p.language == "en" else "es"


def _manage(db: Session, pid: uuid.UUID, user: User) -> Presentation:
    p = _get(db, pid)
    if not can_edit(user, p):
        raise HTTPException(403, "Solo quien administra el reporte (propietario o Marca) puede hacerlo.")
    return p


def _open_counts(db: Session, pid: uuid.UUID) -> dict[str, int]:
    rows = db.execute(
        select(SlideComment.slide_id, func.count())
        .where(SlideComment.presentation_id == pid, SlideComment.resolved_at.is_(None), SlideComment.parent_id.is_(None))
        .group_by(SlideComment.slide_id)
    ).all()
    return {sid: n for sid, n in rows}


def _comment_out(c: SlideComment) -> CommentOut:
    return CommentOut(
        id=c.id, slideId=c.slide_id, parentId=c.parent_id, kind=c.kind, body=c.body, author=UserOut.model_validate(c.author),
        createdAt=c.created_at, resolved=c.resolved_at is not None,
        resolvedBy=UserOut.model_validate(c.resolved_by) if c.resolved_by else None,
    )


def _slide_pos(p: Presentation, slide_id: str) -> int:
    return next((i for i, s in enumerate(p.document.get("slides", [])) if s["id"] == slide_id), 0)


def _link(p: Presentation, slide_id: str) -> str:
    return f"/p/{p.id}?l={_slide_pos(p, slide_id) + 1}&panel=reporte"


def _area_people(p: Presentation, area: str | None) -> list[str]:
    return list(C.areas_cfg(p.collab).get(area or "", {}).get("assignees", [])) if area else []


def _fmt_due(due: str | None) -> str:
    if not due:
        return "Sin fecha límite."
    d = date.fromisoformat(due)
    return f"Fecha límite: {d.day}/{d.month}/{d.year}."


def _slide_area(p: Presentation, slide_id: str) -> str | None:
    s = next((s for s in p.document.get("slides", []) if s["id"] == slide_id), None)
    if s is None:
        raise HTTPException(404, "La lámina no existe.")
    return s.get("area")


# --- Usuarios (para asignar) -----------------------------------------------------------


@router.get("/api/users", response_model=list[UserOut])
def users(db: DB, user: CurrentUser, q: str | None = Query(None, max_length=100)) -> list[UserOut]:
    stmt = select(User).where(User.active.is_(True))
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(User.display_name).like(like), func.lower(User.email).like(like)))
    return [UserOut.model_validate(u) for u in db.scalars(stmt.order_by(User.display_name).limit(100))]


# --- Colaboración ------------------------------------------------------------------------


@router.get("/api/presentations/{pid}/collab", response_model=CollabOut)
def get_collab(pid: uuid.UUID, db: DB, user: CurrentUser) -> CollabOut:
    p = _get(db, pid)
    lang = _lang(p)
    cfg = C.areas_cfg(p.collab)
    cnt = C.counts(p.document.get("slides", []))
    open_by_slide = _open_counts(db, p.id)
    slide_area = {s["id"]: s.get("area") for s in p.document.get("slides", [])}
    ids = {uuid.UUID(u) for a in cfg.values() for u in a.get("assignees", [])}
    people = {str(u.id): u for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}
    areas = []
    for a in AREAS:
        if a["id"] not in cnt and a["id"] not in cfg:
            continue
        c = cnt.get(a["id"], {k: 0 for k in (*C.STATUSES, "total")})
        due = cfg.get(a["id"], {}).get("due")
        areas.append(AreaOut(
            id=a["id"], num=a["num"], name=a[lang], color=a["color"], due=due, overdue=C.is_overdue(due, c),
            assignees=[UserOut.model_validate(people[u]) for u in cfg.get(a["id"], {}).get("assignees", []) if u in people],
            counts=c, openComments=sum(n for sid, n in open_by_slide.items() if slide_area.get(sid) == a["id"]),
        ))
    return CollabOut(
        period=p.period, periodLabel=C.period_label(p.period, lang) if p.period else None,
        canManage=can_edit(user, p), myAreas=C.user_areas(p.collab, user.id), areas=areas, openBySlide=open_by_slide,
    )


@router.put("/api/presentations/{pid}/collab/areas/{area}", response_model=CollabOut)
def put_area(pid: uuid.UUID, area: str, body: AreaIn, db: DB, user: CurrentUser) -> CollabOut:
    p = _manage(db, pid, user)
    if area not in AREA_BY_ID:
        raise HTTPException(404, "El área no existe.")
    ids = [str(i) for i in body.assigneeIds]
    found = set(str(u) for u in db.scalars(select(User.id).where(User.id.in_(body.assigneeIds)))) if ids else set()
    if missing := [i for i in ids if i not in found]:
        raise HTTPException(422, f"Personas no encontradas: {', '.join(missing)}")
    before = set(_area_people(p, area))
    p.collab = C.set_area(p.collab, area, ids, body.due.isoformat() if body.due else None)
    name = AREA_BY_ID[area][_lang(p)]
    notify(db, [i for i in ids if i not in before], "asignacion", f"Le asignaron {name} en «{p.title}»",
           body=_fmt_due(p.collab["areas"][area]["due"]), link="/pendientes", presentation_id=p.id, actor=user)
    log(db, user, "reporte.asignar", "presentation", p.id, area=area, personas=len(ids), fecha=p.collab["areas"][area]["due"])
    db.commit()
    return get_collab(pid, db, user)


@router.put("/api/presentations/{pid}/collab/period", response_model=CollabOut)
def put_period(pid: uuid.UUID, body: PeriodIn, db: DB, user: CurrentUser) -> CollabOut:
    p = _manage(db, pid, user)
    p.period = body.period
    log(db, user, "reporte.periodo", "presentation", p.id, periodo=body.period)
    db.commit()
    return get_collab(pid, db, user)


@router.post("/api/presentations/{pid}/slides/{slide_id}/review", response_model=PresentationOut)
def review(pid: uuid.UUID, slide_id: str, body: ReviewIn, db: DB, user: CurrentUser) -> PresentationOut:
    """Aprobar o devolver una lámina. Cambia el estado en el documento (nueva
    revisión) y deja constancia en los comentarios."""
    p = _manage(db, pid, user)
    if body.revision != p.revision:
        raise HTTPException(409, {"message": "La presentación cambió en otra sesión.", "revision": p.revision})
    if body.action == "devolver" and not (body.comment or "").strip():
        raise HTTPException(422, "Indique qué hay que corregir al devolver la lámina.")
    doc = p.document
    slides = [dict(s) for s in doc.get("slides", [])]
    s = next((s for s in slides if s["id"] == slide_id), None)
    if s is None or not s.get("area"):
        raise HTTPException(404, "La lámina no existe o no pertenece a un área.")
    s["status"] = "aprobada" if body.action == "aprobar" else "en-proceso"
    p.document = {**doc, "slides": slides}
    p.revision += 1
    p.updated_by_id = user.id
    p.updated_at = datetime.now(timezone.utc)
    text = (body.comment or "").strip() or ("Lámina aprobada." if body.action == "aprobar" else "")
    db.add(SlideComment(presentation_id=p.id, slide_id=slide_id, kind="aprobacion" if body.action == "aprobar" else "devolucion",
                        body=text, author_id=user.id, resolved_at=p.updated_at if body.action == "aprobar" else None,
                        resolved_by_id=user.id if body.action == "aprobar" else None))
    if body.action == "aprobar":
        # Al aprobar, las devoluciones abiertas de la lámina quedan atendidas.
        for c in db.scalars(select(SlideComment).where(
            SlideComment.presentation_id == p.id, SlideComment.slide_id == slide_id,
            SlideComment.kind == "devolucion", SlideComment.resolved_at.is_(None),
        )):
            c.resolved_at, c.resolved_by_id = p.updated_at, user.id
    num = f"{_slide_pos(p, slide_id) + 1:02d}"
    if body.action == "aprobar":
        notify(db, _area_people(p, s["area"]), "aprobacion", f"Aprobaron la lámina {num} en «{p.title}»",
               link=_link(p, slide_id), presentation_id=p.id, actor=user)
    else:
        notify(db, _area_people(p, s["area"]), "devolucion", f"Le devolvieron la lámina {num} en «{p.title}»",
               body=text, link=_link(p, slide_id), presentation_id=p.id, actor=user)
    log(db, user, f"reporte.{body.action}", "presentation", p.id, lamina=slide_id, area=s["area"])
    db.commit()
    db.refresh(p)
    return _summary(db, p, user, include_doc=True)


# --- Comentarios --------------------------------------------------------------------------


@router.get("/api/presentations/{pid}/comments", response_model=list[CommentOut])
def list_comments(pid: uuid.UUID, db: DB, user: CurrentUser, slideId: str | None = None) -> list[CommentOut]:
    _get(db, pid)
    stmt = select(SlideComment).where(SlideComment.presentation_id == pid)
    if slideId:
        stmt = stmt.where(SlideComment.slide_id == slideId)
    return [_comment_out(c) for c in db.scalars(stmt.order_by(SlideComment.created_at)).unique()]


@router.post("/api/presentations/{pid}/comments", response_model=CommentOut, status_code=201)
def add_comment(pid: uuid.UUID, body: CommentIn, db: DB, user: CurrentUser) -> CommentOut:
    p = _get(db, pid)
    _slide_area(p, body.slideId)
    if body.parentId:
        parent = db.get(SlideComment, body.parentId)
        if parent is None or parent.presentation_id != p.id:
            raise HTTPException(404, "El comentario no existe.")
    c = SlideComment(presentation_id=p.id, slide_id=body.slideId, parent_id=body.parentId, kind="comentario",
                     body=body.body.strip(), author_id=user.id)
    db.add(c)
    num = f"{_slide_pos(p, body.slideId) + 1:02d}"
    notify(db, [*_area_people(p, _slide_area(p, body.slideId)), str(p.owner_id)], "comentario",
           f"{user.display_name} comentó la lámina {num} de «{p.title}»", body=body.body.strip()[:500],
           link=_link(p, body.slideId), presentation_id=p.id, actor=user)
    log(db, user, "reporte.comentar", "presentation", p.id, lamina=body.slideId)
    db.commit()
    db.refresh(c)
    return _comment_out(c)


@router.patch("/api/presentations/{pid}/comments/{cid}", response_model=CommentOut)
def patch_comment(pid: uuid.UUID, cid: uuid.UUID, body: CommentPatch, db: DB, user: CurrentUser) -> CommentOut:
    p = _get(db, pid)
    c = db.get(SlideComment, cid)
    if c is None or c.presentation_id != p.id:
        raise HTTPException(404, "El comentario no existe.")
    area = _slide_area(p, c.slide_id) if any(s["id"] == c.slide_id for s in p.document.get("slides", [])) else None
    if not (c.author_id == user.id or can_edit(user, p) or (area and area in C.user_areas(p.collab, user.id))):
        raise HTTPException(403, "Solo el autor, el área responsable o quien administra el reporte puede resolverlo.")
    c.resolved_at = datetime.now(timezone.utc) if body.resolved else None
    c.resolved_by_id = user.id if body.resolved else None
    db.commit()
    db.refresh(c)
    return _comment_out(c)


@router.delete("/api/presentations/{pid}/comments/{cid}", status_code=204, response_model=None)
def delete_comment(pid: uuid.UUID, cid: uuid.UUID, db: DB, user: CurrentUser) -> None:
    c = db.get(SlideComment, cid)
    if c is None or c.presentation_id != pid:
        raise HTTPException(404, "El comentario no existe.")
    if not (c.author_id == user.id or has_role(user, Role.admin)):
        raise HTTPException(403, "Solo el autor o un Admin puede borrarlo.")
    db.delete(c)
    db.commit()


# --- Nuevo mes -------------------------------------------------------------------------------


@router.post("/api/presentations/{pid}/new-month", response_model=PresentationOut, status_code=201)
def new_month(pid: uuid.UUID, body: NewMonthIn, db: DB, user: Annotated[User, Depends(require(Role.editor))]) -> PresentationOut:
    src = _manage(db, pid, user)
    old = src.period or C.shift_period(body.period, -1)
    if body.period <= old:
        raise HTTPException(422, "El periodo nuevo debe ser posterior al del reporte actual.")
    months = (C.parse_period(body.period)[0] * 12 + C.parse_period(body.period)[1]) - (C.parse_period(old)[0] * 12 + C.parse_period(old)[1])
    doc, replaced = C.roll_document(src.document, old, body.period)
    if body.title:
        doc["meta"]["title"] = body.title.strip()
    elif replaced == 0 or doc["meta"]["title"] == src.document["meta"]["title"]:
        doc["meta"]["title"] = f"{src.title} · {C.period_label(body.period, _lang(src))}"[:200]
    p = Presentation(
        title=doc["meta"]["title"][:200], family=src.family, language=src.language, format_id=src.format_id, folder=src.folder,
        owner_id=user.id, updated_by_id=user.id, document=doc, schema_version=src.schema_version,
        period=body.period, collab=C.roll_collab(src.collab, months),
    )
    db.add(p)
    db.flush()
    _snapshot(db, p, user, f"Inicio de {C.period_label(body.period, _lang(src))} (desde «{src.title}»)")
    for a, cfg in C.areas_cfg(p.collab).items():
        if a in AREA_BY_ID:
            notify(db, cfg.get("assignees", []), "nuevo_mes", f"Ya puede actualizar {AREA_BY_ID[a][_lang(p)]} en «{p.title}»",
                   body=_fmt_due(cfg.get("due")), link="/pendientes", presentation_id=p.id, actor=user)
    log(db, user, "reporte.nuevo_mes", "presentation", p.id, origen=str(src.id), periodo=body.period, textos=replaced)
    db.commit()
    db.refresh(p)
    return _summary(db, p, user, include_doc=True)


# --- Mis pendientes -------------------------------------------------------------------------


@router.get("/api/reports/mine", response_model=list[MyReport])
def my_reports(db: DB, user: CurrentUser) -> list[MyReport]:
    rows = db.scalars(
        select(Presentation).where(Presentation.deleted_at.is_(None), Presentation.collab.is_not(None))
        .order_by(Presentation.updated_at.desc()).limit(200)
    ).unique().all()
    out: list[MyReport] = []
    for p in rows:
        mine = C.user_areas(p.collab, user.id)
        reviewer = p.owner_id == user.id
        if not mine and not reviewer:
            continue
        lang = _lang(p)
        slides = p.document.get("slides", [])
        cnt = C.counts(slides)
        cfg = C.areas_cfg(p.collab)
        opened = _open_counts(db, p.id)
        area_of = {s["id"]: s.get("area") for s in slides}
        areas = [
            MyArea(id=a, name=AREA_BY_ID[a][lang], color=AREA_BY_ID[a]["color"], due=cfg[a].get("due"),
                   overdue=C.is_overdue(cfg[a].get("due"), cnt.get(a)), counts=cnt.get(a, {k: 0 for k in (*C.STATUSES, "total")}))
            for a in mine if a in AREA_BY_ID
        ]
        out.append(MyReport(
            id=p.id, title=p.title, period=p.period, periodLabel=C.period_label(p.period, lang) if p.period else None,
            role="responsable" if mine else "revisor", areas=areas,
            toReview=sum(1 for s in slides if s.get("status") == "lista") if reviewer else 0,
            openComments=sum(n for sid, n in opened.items() if not mine or area_of.get(sid) in mine),
            updated_at=p.updated_at,
        ))
    return out


# --- Mis tareas por lámina -------------------------------------------------------------


class TaskOut(BaseModel):
    kind: Literal["entregar", "revisar"]
    presentationId: uuid.UUID
    presentationTitle: str
    periodLabel: str | None
    slideIndex: int
    slideId: str
    slideName: str
    area: str
    areaName: str
    areaColor: str
    status: str
    due: str | None
    overdue: bool
    openComments: int


class TasksOut(BaseModel):
    items: list[TaskOut]
    toDeliver: int
    toReview: int
    overdue: int


@router.get("/api/reports/tasks", response_model=TasksOut)
def my_tasks(db: DB, user: CurrentUser) -> TasksOut:
    """Láminas que esperan a la persona: «entregar» en sus áreas (sin lista ni aprobada)
    y «revisar» en los reportes que administra (las marcadas como lista)."""
    rows = db.scalars(
        select(Presentation).where(Presentation.deleted_at.is_(None), Presentation.collab.is_not(None))
        .order_by(Presentation.updated_at.desc()).limit(200)
    ).unique().all()
    today = date.today()
    items: list[TaskOut] = []
    for p in rows:
        mine = set(C.user_areas(p.collab, user.id))
        reviewer = p.owner_id == user.id  # misma regla que «Mis pendientes del reporte» en Inicio
        if not mine and not reviewer:
            continue
        lang = _lang(p)
        cfg = C.areas_cfg(p.collab)
        opened = _open_counts(db, p.id)
        for idx, s in enumerate(p.document.get("slides", [])):
            area = s.get("area")
            if not area or area not in AREA_BY_ID:
                continue
            status = s.get("status") or "pendiente"
            if area in mine and status not in ("lista", "aprobada"):
                kind = "entregar"
            elif reviewer and status == "lista":
                kind = "revisar"
            else:
                continue
            due = cfg.get(area, {}).get("due")
            overdue = kind == "entregar" and bool(due) and date.fromisoformat(due) < today
            items.append(TaskOut(
                kind=kind, presentationId=p.id, presentationTitle=p.title,
                periodLabel=C.period_label(p.period, lang) if p.period else None,
                slideIndex=idx, slideId=s["id"], slideName=s.get("name") or f"Lámina {idx + 1}",
                area=area, areaName=AREA_BY_ID[area][lang], areaColor=AREA_BY_ID[area]["color"],
                status=status, due=due, overdue=overdue, openComments=opened.get(s["id"], 0),
            ))
    # Primero lo vencido, luego lo que vence antes; las revisiones antes que las entregas del mismo día.
    items.sort(key=lambda t: (not t.overdue, t.kind != "revisar", t.due or "9999-12-31"))
    return TasksOut(
        items=items,
        toDeliver=sum(t.kind == "entregar" for t in items),
        toReview=sum(t.kind == "revisar" for t in items),
        overdue=sum(t.overdue for t in items),
    )


# --- Crear un reporte completo en un paso (asistente de 3 pasos) ------------------------


class AreaSetup(BaseModel):
    id: str
    assigneeIds: list[uuid.UUID] = Field(default_factory=list, max_length=20)
    due: date | None = None


class ReportCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    templateId: str
    language: Literal["es", "en"] = "es"
    folder: str | None = Field(None, max_length=200)
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    areas: list[AreaSetup] = Field(default_factory=list, max_length=20)


@router.post("/api/reports", response_model=PresentationOut, status_code=201)
def create_report(body: ReportCreate, db: DB, user: Annotated[User, Depends(require(Role.editor))]) -> PresentationOut:
    """Crea el reporte con periodo, responsables y fechas límite en una sola operación."""
    try:
        doc = starter_document(body.title.strip(), "reporte", body.language, body.templateId)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    ids = {i for a in body.areas for i in a.assigneeIds}
    found = set(db.scalars(select(User.id).where(User.id.in_(ids)))) if ids else set()
    if missing := ids - found:
        raise HTTPException(422, f"Personas no encontradas: {', '.join(map(str, missing))}")
    collab: dict = {}
    for a in body.areas:
        if a.id not in AREA_BY_ID:
            raise HTTPException(422, f"Área desconocida: {a.id}")
        collab = C.set_area(collab, a.id, [str(i) for i in a.assigneeIds], a.due.isoformat() if a.due else None)
    p = Presentation(
        title=body.title.strip(), family="reporte", language=body.language, format_id=doc.format.id,
        folder=(body.folder or "").strip() or None, owner_id=user.id, updated_by_id=user.id,
        document=doc.model_dump(mode="json"), schema_version=SCHEMA_VERSION, period=body.period, collab=collab or {"areas": {}},
    )
    db.add(p)
    db.flush()
    _snapshot(db, p, user, "Creación del reporte")
    for a in body.areas:
        notify(db, [str(i) for i in a.assigneeIds], "asignacion", f"Le asignaron {AREA_BY_ID[a.id][body.language]} en «{p.title}»",
               body=_fmt_due(a.due.isoformat() if a.due else None), link="/pendientes", presentation_id=p.id, actor=user)
    log(db, user, "reporte.crear", "presentation", p.id, plantilla=body.templateId, periodo=body.period, areas=len(body.areas))
    db.commit()
    db.refresh(p)
    return _summary(db, p, user, include_doc=True)


# --- Vista previa de «Nuevo mes» --------------------------------------------------------------


class DueChange(BaseModel):
    area: str
    name: str
    before: str | None
    after: str | None


class NewMonthPreview(BaseModel):
    fromPeriod: str
    toPeriod: str
    fromLabel: str
    toLabel: str
    title: str
    resetSlides: int
    replacedTexts: int
    keptAssignees: int
    dues: list[DueChange]


@router.get("/api/presentations/{pid}/new-month/preview", response_model=NewMonthPreview)
def new_month_preview(pid: uuid.UUID, db: DB, user: CurrentUser, period: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")) -> NewMonthPreview:
    src = _manage(db, pid, user)
    old = src.period or C.shift_period(period, -1)
    if period <= old:
        raise HTTPException(422, "El periodo nuevo debe ser posterior al del reporte actual.")
    (oy, om), (ny, nm) = C.parse_period(old), C.parse_period(period)
    months = (ny * 12 + nm) - (oy * 12 + om)
    doc, replaced = C.roll_document(src.document, old, period)
    lang = _lang(src)
    title = doc["meta"]["title"]
    if replaced == 0 or title == src.document["meta"]["title"]:
        title = f"{src.title} · {C.period_label(period, lang)}"[:200]
    cfg = C.areas_cfg(src.collab)
    return NewMonthPreview(
        fromPeriod=old, toPeriod=period, fromLabel=C.period_label(old, lang), toLabel=C.period_label(period, lang), title=title,
        resetSlides=sum(1 for s in src.document.get("slides", []) if s.get("area") and (s.get("status") or "pendiente") != "pendiente"),
        replacedTexts=replaced,
        keptAssignees=len({u for a in cfg.values() for u in a.get("assignees", [])}),
        dues=[DueChange(area=a, name=AREA_BY_ID[a][lang], before=v.get("due"), after=C.shift_date(v.get("due"), months))
              for a, v in cfg.items() if a in AREA_BY_ID],
    )
