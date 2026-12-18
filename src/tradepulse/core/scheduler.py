from __future__ import annotations

import logging
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from redis.asyncio import Redis

from tradepulse.core.config import settings
from tradepulse.core.redis import cache_set_json, check_redis_health

logger = logging.getLogger(__name__)


async def warm_assets_cache_job(redis_client: Redis | None) -> None:
    """Периодически обновляет маркер/снапшот готовности кэша активов в Redis."""
    if not await check_redis_health(redis_client):
        logger.debug("Пропуск прогрева кэша: Redis недоступен")
        return

    payload: dict[str, Any] = {"source": "apscheduler", "status": "warmed"}
    await cache_set_json(
        redis_client,
        key="tradepulse:cache:assets:heartbeat",
        value=payload,
        ttl_seconds=settings.scheduler_warm_cache_interval_seconds * 2,
    )
    logger.debug("Задача прогрева кэша активов выполнена")


def create_scheduler(redis_client: Redis | None) -> AsyncIOScheduler:
    """Создает и настраивает асинхронный планировщик APScheduler."""
    scheduler = AsyncIOScheduler(
        timezone="UTC",
        job_defaults={
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 60,
        },
    )

    scheduler.add_job(
        warm_assets_cache_job,
        trigger=IntervalTrigger(seconds=settings.scheduler_warm_cache_interval_seconds),
        kwargs={"redis_client": redis_client},
        id="warm_assets_cache",
        replace_existing=True,
    )
    return scheduler
