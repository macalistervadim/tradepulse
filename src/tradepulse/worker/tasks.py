from __future__ import annotations

import logging
from typing import Any

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(
    name="tradepulse.worker.tasks.sync_market_snapshot",
    bind=True,
    autoretry_for=(ConnectionError, TimeoutError),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    max_retries=3,
)
def sync_market_snapshot(self: Any) -> dict[str, str]:
    """Периодически синхронизирует снапшот рыночных данных."""
    logger.info("Запуск фоновой задачи sync_market_snapshot", extra={"retries": self.request.retries})
    # Здесь вызываем сервисный слой / клиент рыночных данных с собственной транзакцией
    return {"status": "ok", "task": "sync_market_snapshot"}


@shared_task(
    name="tradepulse.worker.tasks.invalidate_asset_cache",
    bind=True,
    autoretry_for=(ConnectionError, TimeoutError),
    retry_kwargs={"max_retries": 3, "countdown": 5},
)
def invalidate_asset_cache(self: Any, asset_id: int) -> dict[str, Any]:
    """Инвалидирует или пересобирает кэш конкретного актива после мутации."""
    logger.info("Обновление кэша актива", extra={"asset_id": asset_id})
    return {"status": "invalidated", "asset_id": asset_id}
