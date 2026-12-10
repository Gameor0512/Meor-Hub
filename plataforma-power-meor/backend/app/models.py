"""Tablas de la plataforma.

Presentación = copia de trabajo (`document`, se guarda automáticamente con
control de revisión) + versiones inmutables (`presentation_versions`), cada una
con la instantánea completa del documento. Los recursos se guardan una sola vez
en MinIO por su hash y nunca se modifican, así ninguna versión pierde imágenes.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from .db import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def now() -> datetime:
    return datetime.now(timezone.utc)


class UtcDateTime(TypeDecorator):
    """Fecha y hora siempre en UTC con zona. PostgreSQL ya la devuelve con zona; SQLite
    (modo local) la guarda sin ella, así que aquí se normaliza al guardar y al leer
    para que la API la entregue con «+00:00» y se compare bien con now()."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is not None:
            return value.astimezone(timezone.utc)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    external_id: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(320), index=True)
    display_name: Mapped[str] = mapped_column(String(200))
    roles: Mapped[list[str]] = mapped_column(JSONType, default=list)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now)
    last_login_at: Mapped[datetime | None] = mapped_column(UtcDateTime())


class Presentation(Base):
    __tablename__ = "presentations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200))
    family: Mapped[str] = mapped_column(String(40), default="libre")
    language: Mapped[str] = mapped_column(String(5), default="es")
    format_id: Mapped[str] = mapped_column(String(40))
    folder: Mapped[str | None] = mapped_column(String(200), index=True)
    status: Mapped[str] = mapped_column(String(20), default="borrador")  # borrador | final | archivada
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    document: Mapped[dict] = mapped_column(JSONType)
    schema_version: Mapped[int] = mapped_column(Integer, default=1)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now, onupdate=now)
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    deleted_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), index=True)
    # Reporte colaborativo: periodo «AAAA-MM» y asignación por área
    # {"areas": {"<área>": {"assignees": ["<user id>"], "due": "AAAA-MM-DD" | None}}}.
    period: Mapped[str | None] = mapped_column(String(7), index=True)
    collab: Mapped[dict | None] = mapped_column(JSONType)

    owner: Mapped[User] = relationship(foreign_keys=[owner_id], lazy="joined")
    versions: Mapped[list["PresentationVersion"]] = relationship(
        back_populates="presentation", order_by="PresentationVersion.number", lazy="noload"
    )


class PresentationVersion(Base):
    __tablename__ = "presentation_versions"
    __table_args__ = (UniqueConstraint("presentation_id", "number", name="uq_version_number"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    presentation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("presentations.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(200))
    document: Mapped[dict] = mapped_column(JSONType)
    schema_version: Mapped[int] = mapped_column(Integer)
    source_revision: Mapped[int] = mapped_column(Integer)
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now)

    presentation: Mapped[Presentation] = relationship(back_populates="versions")
    created_by: Mapped[User] = relationship(lazy="joined")


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sha256: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    object_key: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    filename: Mapped[str] = mapped_column(String(300))
    kind: Mapped[str] = mapped_column(String(30), default="image")
    tags: Mapped[list[str]] = mapped_column(JSONType, default=list)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)  # recurso aprobado por Marca
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now)


class Job(Base):
    """Tareas asíncronas: exportación PPTX/PDF, conversión, procesamiento."""

    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="pendiente")  # pendiente | ejecutando | terminado | error
    presentation_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("presentations.id", ondelete="SET NULL"))
    version_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("presentation_versions.id", ondelete="SET NULL"))
    params: Mapped[dict] = mapped_column(JSONType, default=dict)
    result_object_key: Mapped[str | None] = mapped_column(String(300))
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime())


class SlideComment(Base):
    """Comentario sobre una lámina. `kind`: comentario | devolucion | aprobacion."""

    __tablename__ = "slide_comments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    presentation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("presentations.id", ondelete="CASCADE"), index=True)
    slide_id: Mapped[str] = mapped_column(String(64), index=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("slide_comments.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20), default="comentario")
    body: Mapped[str] = mapped_column(Text)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now)
    resolved_at: Mapped[datetime | None] = mapped_column(UtcDateTime())
    resolved_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    author: Mapped[User] = relationship(foreign_keys=[author_id], lazy="joined")
    resolved_by: Mapped[User | None] = relationship(foreign_keys=[resolved_by_id], lazy="joined")


class Notification(Base):
    """Aviso para una persona. `kind`: asignacion | entrega | devolucion | aprobacion |
    comentario | nuevo_mes | vence. `delivery`: estado del envío externo (correo o Teams):
    omitido | pendiente | enviado | error."""

    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(String(300), default="/")
    presentation_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("presentations.id", ondelete="CASCADE"), index=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    dedupe_key: Mapped[str | None] = mapped_column(String(200), index=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now, index=True)
    read_at: Mapped[datetime | None] = mapped_column(UtcDateTime())
    delivery: Mapped[str] = mapped_column(String(12), default="omitido")
    delivery_error: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="joined")
    actor: Mapped[User | None] = relationship(foreign_keys=[actor_id], lazy="joined")


class ActivityLog(Base):
    __tablename__ = "activity_log"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(60), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str | None] = mapped_column(String(64), index=True)
    data: Mapped[dict] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), default=now, index=True)
