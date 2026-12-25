from __future__ import annotations

from redis.asyncio import Redis

from tradepulse.core.config import settings
from tradepulse.worker.tasks import generate_asset_summary


async def enqueue_asset_summary(
    redis_client: Redis | None,
    asset_id: int,
    symbol: str,
    context_summary: str,
) -> str:
    """Ставит задачу генерации сводки с защитой от дублей в рамках короткого окна."""
    lock_key = f"tradepulse:llm:lock:{asset_id}"
    if redis_client is not None:
        acquired = await redis_client.set(lock_key, "1", nx=True, ex=60)
        if not acquired:
            return f"deduplicated:asset:{asset_id}"

    async_result = generate_asset_summary.delay(
        asset_id=asset_id,
        symbol=symbol,
        context_summary=context_summary,
        provider_name=settings.llm_provider,
    )
    return str(async_result.id)
