from __future__ import annotations

import hashlib
import io
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import CurrentUser, Role, require
from ..config import get_settings
from ..db import get_db
from ..models import Asset, User
from ..schemas.api import AssetOut
from ..services.activity import log
from ..storage import ObjectStore, get_store

router = APIRouter(prefix="/api/assets", tags=["assets"])
DB = Annotated[Session, Depends(get_db)]
Store = Annotated[ObjectStore, Depends(get_store)]

# Solo formatos raster verificados por contenido, no por extensión. SVG se excluye
# porque puede contener scripts; los íconos vectoriales viven en la biblioteca de marca.
ALLOWED = {"JPEG": ("image/jpeg", "jpg"), "PNG": ("image/png", "png"), "WEBP": ("image/webp", "webp")}
Image.MAX_IMAGE_PIXELS = 120_000_000  # protección contra imágenes descomunales


@router.post("", response_model=AssetOut, status_code=201)
async def upload(
    db: DB, store: Store, user: Annotated[User, Depends(require(Role.editor))], file: UploadFile = File(...)
) -> AssetOut:
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"El archivo supera {get_settings().max_upload_mb} MB.")
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = im.format
            im.verify()
        with Image.open(io.BytesIO(data)) as im:
            width, height = im.size
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(415, "El archivo no es una imagen válida.") from exc
    if fmt not in ALLOWED:
        raise HTTPException(415, "Formatos permitidos: JPG, PNG y WebP.")
    content_type, ext = ALLOWED[fmt]
    sha = hashlib.sha256(data).hexdigest()

    existing = db.scalar(select(Asset).where(Asset.sha256 == sha))
    if existing:
        return AssetOut.model_validate(existing)

    key = f"assets/{sha[:2]}/{sha}.{ext}"
    if not store.exists(key):
        store.put(key, data, content_type)
    a = Asset(
        sha256=sha, object_key=key, content_type=content_type, size_bytes=len(data), width=width, height=height,
        filename=(file.filename or f"imagen.{ext}")[:300], uploaded_by_id=user.id,
    )
    db.add(a)
    db.flush()
    log(db, user, "recurso.subir", "asset", a.id, archivo=a.filename, bytes=len(data))
    db.commit()
    db.refresh(a)
    return AssetOut.model_validate(a)


@router.get("", response_model=list[AssetOut])
def list_assets(db: DB, user: CurrentUser, approved: bool | None = None) -> list[AssetOut]:
    stmt = select(Asset).order_by(Asset.created_at.desc()).limit(500)
    if approved is not None:
        stmt = stmt.where(Asset.approved == approved)
    return [AssetOut.model_validate(a) for a in db.scalars(stmt).all()]


@router.get("/{aid}/content")
def content(aid: uuid.UUID, db: DB, store: Store, user: CurrentUser) -> Response:
    a = db.get(Asset, aid)
    if a is None:
        raise HTTPException(404, "El recurso no existe.")
    # Inmutable: el contenido de un id nunca cambia.
    return Response(
        store.get(a.object_key), media_type=a.content_type,
        headers={"Cache-Control": "private, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/{aid}/approve", response_model=AssetOut)
def approve(aid: uuid.UUID, db: DB, user: Annotated[User, Depends(require(Role.brand))]) -> AssetOut:
    a = db.get(Asset, aid)
    if a is None:
        raise HTTPException(404, "El recurso no existe.")
    a.approved = True
    log(db, user, "recurso.aprobar", "asset", a.id)
    db.commit()
    return AssetOut.model_validate(a)
