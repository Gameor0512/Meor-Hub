from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .config import get_settings
from .db import get_engine
from .routers import ai, assets, auth, library, presentations
from .schemas.document import SCHEMA_VERSION


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    if s.env != "test":
        from .storage import S3Store, get_store

        store = get_store()
        if isinstance(store, S3Store):
            store.ensure_bucket()
    yield


app = FastAPI(
    title="Corporate Presentation Studio · MEOR",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

for r in (auth.router, presentations.router, assets.router, library.router, ai.router):
    app.include_router(r)


@app.get("/api/health", tags=["ops"])
def health() -> JSONResponse:
    checks: dict[str, bool] = {}
    try:
        with get_engine().connect() as c:
            c.execute(text("select 1"))
        checks["database"] = True
    except Exception:
        checks["database"] = False
    s = get_settings()
    if s.env != "test":
        try:
            import redis

            checks["redis"] = bool(redis.Redis.from_url(s.redis_url, socket_timeout=2).ping())
        except Exception:
            checks["redis"] = False
        from .storage import get_store

        checks["storage"] = get_store().ping()
    ok = all(checks.values())
    return JSONResponse(
        {"status": "ok" if ok else "degradado", "checks": checks, "schemaVersion": SCHEMA_VERSION, "authMode": s.auth_mode},
        status_code=200 if ok else 503,
    )
