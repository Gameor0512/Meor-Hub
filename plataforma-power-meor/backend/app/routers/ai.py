"""Asistente MEOR: inteligencia propia basada en reglas y algoritmos clásicos.

No usa modelos de lenguaje externos ni locales. Todo se calcula dentro de la
plataforma y cada sugerencia explica qué regla la produjo.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from ..assistant import data as data_mod
from ..assistant import planner, review as review_mod, style, summarize
from ..auth import CurrentUser, Role, require
from ..db import get_db
from ..library.base import LAYOUTS
from ..models import Presentation, User
from ..schemas.api import PresentationOut
from ..schemas.document import SCHEMA_VERSION, parse_document
from ..services.activity import log
from ..services.brand import load_theme

router = APIRouter(prefix="/api/ai", tags=["ai"])
DB = Annotated[Session, Depends(get_db)]
NAME = "Asistente MEOR"


class AIStatus(BaseModel):
    enabled: bool
    provider: str
    simulated: bool
    capabilities: list[str]


@router.get("/status", response_model=AIStatus)
def status(user: CurrentUser) -> AIStatus:
    return AIStatus(enabled=True, provider=NAME, simulated=False,
                    capabilities=["revisar", "corregir", "compactar", "resumir", "datos", "planear"])


# --- Redacción -------------------------------------------------------------------

class RewriteIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    mode: Literal["corregir", "compactar", "resumir"] = "corregir"
    language: Literal["es", "en"] = "es"
    maxWords: int | None = Field(None, ge=3, le=400)
    sentences: int = Field(3, ge=1, le=8)


class ChangeOut(BaseModel):
    rule: str
    label: str
    before: str
    after: str


class RewriteOut(BaseModel):
    text: str
    provider: str = NAME
    simulated: bool = False
    changes: list[ChangeOut]
    notes: list[str]


@router.post("/rewrite", response_model=RewriteOut)
def rewrite(body: RewriteIn, user: CurrentUser, db: DB) -> RewriteOut:
    notes: list[str] = []
    if body.mode == "corregir":
        res = style.fix(body.text)
        text, changes = res.text, res.changes
    elif body.mode == "compactar":
        res = style.compact(body.text, body.maxWords, body.language)
        text, changes = res.text, res.changes
    else:
        picked = summarize.textrank(body.text, body.sentences, body.language)
        fixed = [style.fix(s) for s in picked]
        text = "\n".join("• " + f.text.rstrip(".") + "." for f in fixed)
        changes = [c for f in fixed for c in f.changes]
        notes.append(f"Se eligieron {len(picked)} oraciones del texto original con TextRank; no se agregó información nueva.")
    if not changes and text == body.text:
        notes.append("El texto ya cumple las reglas de estilo MEOR.")
    log(db, user, "asistente.redactar", "ai", None, modo=body.mode, caracteres=len(body.text), cambios=len(changes))
    db.commit()
    return RewriteOut(text=text, changes=[ChangeOut(**c.__dict__) for c in changes], notes=notes)


# --- Revisión ----------------------------------------------------------------------

class ReviewIn(BaseModel):
    document: dict


@router.post("/review")
def review(body: ReviewIn, user: CurrentUser, db: DB) -> dict:
    try:
        doc = parse_document(body.document)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(422, "El documento no es válido.") from exc
    exceptions = {lid: l.accent_exception for lid, l in LAYOUTS.items() if l.accent_exception}
    out = review_mod.review(doc, load_theme(doc.themeId), exceptions)
    log(db, user, "asistente.revisar", "ai", None, laminas=len(doc.slides), hallazgos=len(out["findings"]), puntaje=out["score"])
    db.commit()
    return out


# --- Datos a lámina ------------------------------------------------------------------

class DataIn(BaseModel):
    text: str = Field(min_length=3, max_length=50000)
    language: Literal["es", "en"] = "es"
    format: Literal["wide-16x9", "letter-portrait"] = "wide-16x9"


@router.post("/data")
def data(body: DataIn, user: CurrentUser, db: DB) -> dict:
    try:
        result = data_mod.analyze(body.text, body.language)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    log(db, user, "asistente.datos", "ai", None, categorias=len(result["categories"]), series=len(result["series"]))
    db.commit()
    return {**result, "elements": data_mod.slide_elements(result, body.format, body.language)}


# --- Planear y crear --------------------------------------------------------------------

class PlanIn(BaseModel):
    brief: str = Field(min_length=8, max_length=4000)
    family: Literal["comercial", "ficha", "reporte", "onepager"] | None = None
    language: Literal["es", "en"] | None = None


@router.post("/plan")
def make_plan(body: PlanIn, user: CurrentUser) -> dict:
    p = planner.plan(body.brief, body.family)
    if body.language:
        p["language"] = body.language
    p["title"] = planner._title(p)
    p["layoutNames"] = [LAYOUTS[l].name[0 if p["language"] == "es" else 1] for l in p["layouts"]]
    return p


class CreateFromPlanIn(PlanIn):
    title: str | None = Field(None, max_length=200)
    folder: str | None = Field(None, max_length=200)


@router.post("/plan/create", response_model=PresentationOut, status_code=201)
def create_from_plan(body: CreateFromPlanIn, db: DB, user: Annotated[User, Depends(require(Role.editor))]) -> PresentationOut:
    from .presentations import _snapshot, _summary

    p = planner.plan(body.brief, body.family)
    if body.language:
        p["language"] = body.language
    doc, filled = planner.build(p, body.title)
    pres = Presentation(
        title=doc.meta.title, family=doc.meta.family, language=doc.meta.language, format_id=doc.format.id,
        folder=body.folder or None, owner_id=user.id, updated_by_id=user.id,
        document=doc.model_dump(mode="json"), schema_version=SCHEMA_VERSION,
    )
    db.add(pres)
    db.flush()
    _snapshot(db, pres, user, "Creación con el Asistente MEOR")
    log(db, user, "asistente.crear", "presentation", pres.id, plantilla=p["templateId"], datos=list(p["entities"]), llenados=filled)
    db.commit()
    db.refresh(pres)
    return _summary(db, pres, user, include_doc=True)
