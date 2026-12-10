from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    display_name: str
    roles: list[str]


class DevLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    name: str = Field(min_length=1, max_length=200)
    roles: list[Literal["admin", "marca", "editor", "lector"]] = Field(min_length=1)


class AuthConfigOut(BaseModel):
    mode: Literal["dev", "entra", "local"]
    tenantId: str | None = None
    audience: str | None = None


class PresentationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    family: Literal["comercial", "ficha", "reporte", "onepager", "libre"] = "comercial"
    language: Literal["es", "en"] = "es"
    folder: str | None = Field(None, max_length=200)
    templateId: str | None = Field(None, max_length=80, description="Plantilla de la biblioteca; por omisión, solo portada.")


class PresentationPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    folder: str | None = Field(None, max_length=200)
    status: Literal["borrador", "final", "archivada"] | None = None


class PresentationSummary(BaseModel):
    id: uuid.UUID
    title: str
    family: str
    language: str
    format_id: str
    folder: str | None
    status: str
    owner: UserOut
    revision: int
    slide_count: int
    latest_version: int | None
    updated_at: datetime
    created_at: datetime
    cover: dict | None = Field(None, description="Primera lámina, para la miniatura.")
    can_edit: bool
    progress: dict | None = Field(None, description="Avance por área en reportes colaborativos: {total, listas, aprobadas, areas: {id: [listas, total]}}. «listas» incluye las aprobadas.")
    period: str | None = Field(None, description="Periodo del reporte (AAAA-MM).")
    edit_areas: list[str] = Field(default_factory=list, description="Áreas que la persona puede editar sin ser propietaria (reporte colaborativo).")


class PresentationOut(PresentationSummary):
    document: dict


class DocumentSave(BaseModel):
    document: dict
    revision: int = Field(description="Revisión sobre la que se editó; evita sobrescribir cambios ajenos.")


class SaveResult(BaseModel):
    revision: int
    updated_at: datetime
    warnings: list[str] = []


class VersionCreate(BaseModel):
    label: str = Field(min_length=1, max_length=200)


class VersionOut(BaseModel):
    id: uuid.UUID
    number: int
    label: str
    created_at: datetime
    created_by: UserOut
    source_revision: int
    slide_count: int


class VersionDetail(VersionOut):
    document: dict


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    width: int | None
    height: int | None
    kind: str
    tags: list[str]
    approved: bool
    created_at: datetime
