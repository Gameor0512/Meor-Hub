"""Procesos en segundo plano (Celery + Redis): exportación PPTX/PDF."""

from __future__ import annotations

import subprocess
import uuid

from botocore.exceptions import BotoCoreError, ClientError
from celery import Celery
from celery.signals import worker_process_init
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from .config import get_settings

settings = get_settings()
celery_app = Celery("studio", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=600,
    task_soft_time_limit=540,
    broker_connection_retry_on_startup=True,
    task_default_queue="studio",
)

# Errores que suelen resolverse solos (red, almacenamiento, base de datos ocupada).
TRANSIENT = (OperationalError, BotoCoreError, ClientError, subprocess.TimeoutExpired, ConnectionError)
MAX_RETRIES = 2


@worker_process_init.connect
def _warm_up(**_kwargs) -> None:
    """Cada proceso importa al arrancar lo pesado (python-pptx, lxml, Pillow, tema e
    íconos) para que la primera exportación no pague esa espera."""
    from .export import pptx_writer  # noqa: F401
    from .services import exports  # noqa: F401
    from .services.brand import load_icons, load_theme

    load_theme("meor-brandbook")
    load_icons()


# Recordatorio diario de fechas límite (requiere un proceso «celery beat»; ver docs/decisiones.md).
celery_app.conf.beat_schedule = {
    "recordatorios-fechas": {"task": "studio.due_reminders", "schedule": 60 * 60 * 24},
}


@celery_app.task(bind=True, name="studio.notify", max_retries=3, default_retry_delay=120)
def notify_task(self, ids: list[str]) -> dict:
    """Envía por correo o Teams los avisos recién creados."""
    from .db import get_sessionmaker
    from .services.notify import deliver

    with get_sessionmaker()() as db:
        out = deliver(db, ids)
    if out["errores"] and self.request.retries < self.max_retries:
        raise self.retry()
    return out


@celery_app.task(name="studio.due_reminders")
def due_reminders_task() -> int:
    """Crea los recordatorios de fecha límite del día y los envía."""
    from sqlalchemy import select

    from .db import get_sessionmaker
    from .models import Notification
    from .services.notify import deliver, due_reminders

    with get_sessionmaker()() as db:
        n = due_reminders(db)
        db.commit()
        pending = [str(i) for i in db.scalars(select(Notification.id).where(Notification.delivery.in_(("pendiente", "error"))))]
        if pending:
            db.execute(Notification.__table__.update().where(Notification.delivery == "error").values(delivery="pendiente"))
            db.commit()
            deliver(db, pending)
    return n


@celery_app.task(name="studio.ping")
def ping() -> str:
    return "pong"


@celery_app.task(bind=True, name="studio.export", max_retries=MAX_RETRIES)
def export_task(self, job_id: str) -> str:
    from .db import get_engine
    from .models import Job
    from .services.exports import run_export
    from .storage import get_store

    with Session(get_engine()) as db:
        try:
            run_export(db, get_store(), uuid.UUID(job_id))
            return "terminado"
        except TRANSIENT as exc:
            if self.request.retries < MAX_RETRIES:
                job = db.get(Job, uuid.UUID(job_id))
                job.status = "pendiente"
                job.error = f"Reintento {self.request.retries + 1} de {MAX_RETRIES}: {exc}"[:1000]
                db.commit()
                raise self.retry(exc=exc, countdown=5 * 2 ** self.request.retries)
            return "error"
        except Exception:
            # run_export ya registró el error en el trabajo; no se reintenta.
            return "error"


def dispatch_export(job_id: uuid.UUID) -> None:
    export_task.delay(str(job_id))
