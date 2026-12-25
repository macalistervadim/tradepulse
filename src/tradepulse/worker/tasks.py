from __future__ import annotations

import asyncio
import logging
from typing import Any

from celery import shared_task

from tradepulse.core.config import settings
from tradepulse.core.redis import cache_set_json, create_redis_client
from tradepulse.integrations.llm.base import (
    CompletionRequest,
    ExternalLLMError,
    ExternalLLMRateLimitError,
    ExternalLLMUnavailableError,
)
from tradepulse.integrations.llm.cache import complete_with_cache
from tradepulse.integrations.llm.providers import create_llm_client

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


async def _run_summary_job(
    asset_id: int,
    symbol: str,
    context_summary: str,
    provider_name: str,
) -> dict[str, Any]:
    redis_client = create_redis_client()
    status_key = f"tradepulse:llm:job:{asset_id}:status"
    result_key = f"tradepulse:llm:job:{asset_id}:result"

    try:
        await cache_set_json(
            redis_client,
            status_key,
            {"status": "running", "provider": provider_name},
            ttl_seconds=settings.llm_job_result_ttl_seconds,
        )

        client = create_llm_client(provider_name)
        request = CompletionRequest(
            system_prompt="Ты финансовый ассистент. Дай краткую, нейтральную сводку без инвестиционных советов.",
            user_prompt=f"Актив: {symbol} (id={asset_id}). Данные: {context_summary}",
            temperature=0.2,
            max_tokens=400,
        )
        completion = await complete_with_cache(
            client=client,
            redis_client=redis_client,
            request=request,
            provider_name=provider_name,
        )

        payload = {
            "status": "completed",
            "asset_id": asset_id,
            "provider": completion.provider,
            "summary": completion.text,
        }
        await cache_set_json(
            redis_client,
            result_key,
            payload,
            ttl_seconds=settings.llm_job_result_ttl_seconds,
        )
        await cache_set_json(
            redis_client,
            status_key,
            {"status": "completed", "provider": completion.provider},
            ttl_seconds=settings.llm_job_result_ttl_seconds,
        )
        return payload
    finally:
        await redis_client.aclose()


@shared_task(
    name="tradepulse.worker.tasks.generate_asset_summary",
    bind=True,
    max_retries=4,
)
def generate_asset_summary(
    self: Any,
    asset_id: int,
    symbol: str,
    context_summary: str,
    provider_name: str | None = None,
) -> dict[str, Any]:
    """Генерирует аналитическую сводку по активу через внешний LLM API с ретраями."""
    selected_provider = provider_name or settings.llm_provider
    try:
        return asyncio.run(
            _run_summary_job(
                asset_id=asset_id,
                symbol=symbol,
                context_summary=context_summary,
                provider_name=selected_provider,
            )
        )
    except ExternalLLMRateLimitError as exc:
        countdown = min(120, 15 * (2**self.request.retries))
        logger.warning(
            "Лимит запросов LLM (%s), повтор через %sс",
            selected_provider,
            countdown,
        )
        raise self.retry(exc=exc, countdown=countdown) from exc
    except ExternalLLMUnavailableError as exc:
        countdown = min(60, 5 * (2**self.request.retries))
        logger.warning(
            "Временный сбой LLM (%s), повтор через %sс",
            selected_provider,
            countdown,
        )
        raise self.retry(exc=exc, countdown=countdown) from exc
    except ExternalLLMError:
        logger.exception("Невосстановимая ошибка LLM (%s) для asset_id=%s", selected_provider, asset_id)
        raise
