"""Avisos de la persona: lista, no leídos y marcar como leídos."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ..auth import CurrentUser
from ..config import get_settings
from ..db import get_db
from ..models import Notification, Presentation
from ..schemas.api import UserOut
from ..services.notify import due_reminders

router = APIRouter(prefix="/api/notifications", tags=["avisos"])
DB = Annotated[Session, Depends(get_db)]


class NotificationOut(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    body: str
    link: str
    createdAt: datetime
    read: bool
    actor: UserOut | None


class NotificationsOut(BaseModel):
    items: list[NotificationOut]
    unread: int
    channel: Literal["none", "email", "teams"]


class ReadIn(BaseModel):
    ids: list[uuid.UUID] | None = Field(None, max_length=200, description="Sin ids: marca todos como leídos.")


@router.get("", response_model=NotificationsOut)
def list_notifications(db: DB, user: CurrentUser, limit: int = Query(30, ge=1, le=100)) -> NotificationsOut:
    if due_reminders(db, user_id=user.id):
        db.commit()
    # Sin avisos de presentaciones eliminadas.
    alive = or_(Notification.presentation_id.is_(None),
                Notification.presentation_id.in_(select(Presentation.id).where(Presentation.deleted_at.is_(None))))
    rows = db.scalars(
        select(Notification).where(Notification.user_id == user.id, alive).order_by(Notification.created_at.desc()).limit(limit)
    ).unique().all()
    unread = db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None), alive)) or 0
    return NotificationsOut(
        items=[NotificationOut(id=n.id, kind=n.kind, title=n.title, body=n.body, link=n.link, createdAt=n.created_at, read=n.read_at is not None,
                               actor=UserOut.model_validate(n.actor) if n.actor else None) for n in rows],
        unread=unread, channel=get_settings().notify_channel,
    )


@router.post("/read", status_code=204, response_model=None)
def mark_read(body: ReadIn, db: DB, user: CurrentUser) -> None:
    stmt = update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    if body.ids:
        stmt = stmt.where(Notification.id.in_(body.ids))
    db.execute(stmt.values(read_at=datetime.now(timezone.utc)))
    db.commit()
