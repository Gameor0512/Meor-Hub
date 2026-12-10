"""Modo local: las exportaciones corren en un hilo del mismo proceso, una a la vez,
en lugar de pasar por Celery y Redis. Misma lógica (run_export) que el worker."""

from __future__ import annotations

import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

log = logging.getLogger("powermeor.local")
_pool: ThreadPoolExecutor | None = None
_lock = threading.Lock()


def _executor() -> ThreadPoolExecutor:
    global _pool
    with _lock:
        if _pool is None:
            _pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="exportacion")
        return _pool


def _run(job_id: uuid.UUID) -> None:
    from .db import get_engine
    from .export.pdf import pptx_to_pdf_local
    from .services.exports import run_export
    from .storage import get_store

    with Session(get_engine()) as db:
        try:
            run_export(db, get_store(), job_id, pdf_converter=pptx_to_pdf_local)
        except Exception:  # run_export ya dejó el error registrado en el trabajo
            log.exception("La exportación %s terminó con error", job_id)


def dispatch_export(job_id: uuid.UUID) -> None:
    _executor().submit(_run, job_id)


def recover_pending() -> int:
    """Al arrancar, retoma las exportaciones que quedaron a medias si la plataforma se cerró."""
    from sqlalchemy import select

    from .db import get_sessionmaker
    from .models import Job

    with get_sessionmaker()() as db:
        ids = list(db.scalars(select(Job.id).where(Job.kind.like("export_%"), Job.status.in_(("pendiente", "ejecutando")))))
    for jid in ids:
        dispatch_export(jid)
    return len(ids)
