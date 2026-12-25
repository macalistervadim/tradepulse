from __future__ import annotations

import hashlib

from redis.asyncio import Redis

from tradepulse.core.config import settings
from tradepulse.core.redis import cache_get_json, cache_set_json
from tradepulse.integrations.llm.base import CompletionRequest, CompletionResult, LLMClient


async def complete_with_cache(
    client: LLMClient,
    redis_client: Redis | None,
    request: CompletionRequest,
    provider_name: str,
) -> CompletionResult:
    """Возвращает закэшированный ответ LLM или обращается к провайдеру."""
    digest = hashlib.sha256(
        f"{provider_name}:{request.system_prompt}:{request.user_prompt}".encode("utf-8")
    ).hexdigest()
    cache_key = f"tradepulse:llm:{provider_name}:{digest}"

    cached = await cache_get_json(redis_client, cache_key)
    if isinstance(cached, dict) and "text" in cached:
        return CompletionResult(provider=provider_name, text=str(cached["text"]))

    result = await client.complete(request)
    await cache_set_json(
        redis_client,
        key=cache_key,
        value={"provider": result.provider, "text": result.text},
        ttl_seconds=settings.llm_cache_ttl_seconds,
    )
    return result
