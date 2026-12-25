from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from tradepulse.core.config import settings

celery_app = Celery(
    "tradepulse",
    broker=str(settings.celery_broker_url),
    backend=str(settings.celery_result_backend),
    include=["tradepulse.worker.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True,
    task_time_limit=settings.celery_task_time_limit_seconds,
    task_soft_time_limit=settings.celery_task_soft_time_limit_seconds,
    result_expires=3600,
    beat_schedule={
        "sync-market-snapshot-every-5-minutes": {
            "task": "tradepulse.worker.tasks.sync_market_snapshot",
            "schedule": crontab(minute="*/5"),
        },
    },
)
