from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..ai.provider import Tone, get_provider
from ..auth import CurrentUser
from ..config import get_settings
from ..db import get_db
from ..services.activity import log

router = APIRouter(prefix="/api/ai", tags=["ai"])


class AIStatus(BaseModel):
    enabled: bool
    provider: str
    simulated: bool


class RewriteIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    tone: Tone = "ejecutivo"
    language: str = "es"
    maxWords: int | None = Field(None, ge=3, le=400)


class RewriteOut(BaseModel):
    text: str
    provider: str
    simulated: bool
    notes: list[str]


@router.get("/status", response_model=AIStatus)
def status(user: CurrentUser) -> AIStatus:
    kind = get_settings().ai_provider
    return AIStatus(enabled=kind != "disabled", provider=get_provider(kind).name, simulated=kind == "mock")


@router.post("/rewrite", response_model=RewriteOut)
def rewrite(body: RewriteIn, user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> RewriteOut:
    provider = get_provider(get_settings().ai_provider)
    try:
        s = provider.rewrite(body.text, body.tone, body.language, body.maxWords)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    log(db, user, "ia.reescribir", "ai", None, proveedor=s.provider, caracteres=len(body.text), tono=body.tone)
    db.commit()
    return RewriteOut(text=s.text, provider=s.provider, simulated=s.simulated, notes=s.notes)
