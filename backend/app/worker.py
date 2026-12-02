"""Procesos en segundo plano (Celery + Redis).

En la Parte 1 solo existe la tarea de verificación. Las exportaciones PPTX/PDF
se agregan en la Parte 5 como tareas de este mismo worker.
"""

from __future__ import annotations

from celery import Celery

from .config import get_settings

settings = get_settings()
celery_app = Celery("studio", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=600,
    task_soft_time_limit=540,
    broker_connection_retry_on_startup=True,
)


@celery_app.task(name="studio.ping")
def ping() -> str:
    return "pong"
