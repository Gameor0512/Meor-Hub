from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text

from .config import get_settings
from .db import get_engine
from .routers import ai, assets, auth, exports, library, notifications, presentations, reports
from .schemas.document import SCHEMA_VERSION
from .version import __version__


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    if s.env != "test":
        from .storage import S3Store, get_store

        store = get_store()
        if isinstance(store, S3Store):
            store.ensure_bucket()
    if s.local:
        from .local_tasks import recover_pending

        recover_pending()
    yield


app = FastAPI(
    title="Corporate Presentation Studio · MEOR",
    version=__version__,
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

if get_settings().local:
    # Modo local: solo se atiende a 127.0.0.1 / localhost (evita DNS rebinding).
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

for r in (auth.router, presentations.router, exports.router, assets.router, library.router, ai.router, reports.router, notifications.router):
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
    if s.env != "test" and not s.local:
        try:
            import redis

            checks["redis"] = bool(redis.Redis.from_url(s.redis_url, socket_timeout=2).ping())
        except Exception:
            checks["redis"] = False
        from .storage import get_store

        checks["storage"] = get_store().ping()
    elif s.local:
        from .storage import get_store

        checks["storage"] = get_store().ping()
    ok = all(checks.values())
    return JSONResponse(
        {"status": "ok" if ok else "degradado", "checks": checks, "schemaVersion": SCHEMA_VERSION, "authMode": s.auth_mode,
         "runMode": s.run_mode, "version": __version__},
        status_code=200 if ok else 503,
    )


@app.get("/api/exports/capabilities", tags=["exports"])
def export_capabilities() -> dict:
    """Qué formatos puede generar esta instalación. En servidor, el worker trae LibreOffice."""
    s = get_settings()
    if not s.local:
        return {"pptx": True, "pdf": True, "pdfEngine": "libreoffice"}
    from .export.pdf import pdf_engine_local

    engine = pdf_engine_local()
    return {"pptx": True, "pdf": engine is not None, "pdfEngine": engine}


def _serve_frontend(dist: Path) -> None:
    """Modo local: la misma API sirve la interfaz ya compilada (frontend/dist)."""
    dist = dist.resolve()
    index = dist / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "No existe.")
        f = (dist / path).resolve()
        if path and f.is_file() and dist in f.parents:
            cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
            return FileResponse(f, headers={"Cache-Control": cache})
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


if get_settings().frontend_dir and (get_settings().frontend_dir / "index.html").is_file():
    _serve_frontend(get_settings().frontend_dir)
