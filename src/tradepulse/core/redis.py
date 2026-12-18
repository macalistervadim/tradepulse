from __future__ import annotations

import json
import logging
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from tradepulse.core.config import settings

logger = logging.getLogger(__name__)


def create_redis_client() -> Redis:
    """Создает асинхронный клиент Redis с пулом соединений и таймаутами."""
    return Redis.from_url(
        str(settings.redis_url),
        encoding="utf-8",
        decode_responses=True,
        max_connections=settings.redis_max_connections,
        socket_timeout=settings.redis_socket_timeout_seconds,
        socket_connect_timeout=settings.redis_socket_connect_timeout_seconds,
        health_check_interval=30,
    )


async def check_redis_health(client: Redis | None) -> bool:
    """Проверяет доступность Redis командой PING."""
    if client is None or not settings.redis_enabled:
        return False
    try:
        return bool(await client.ping())
    except RedisError as exc:
        logger.warning("Redis healthcheck failed: %s", exc)
        return False


async def cache_get_json(client: Redis | None, key: str) -> Any | None:
    """Читает JSON-значение из кэша; при ошибке Redis возвращает None (cache miss)."""
    if client is None or not settings.redis_enabled:
        return None
    try:
        raw = await client.get(key)
    except RedisError as exc:
        logger.warning("Redis GET failed for key=%s: %s", key, exc)
        return None

    if raw is None:
        return None

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("Corrupted JSON in Redis cache for key=%s", key)
        return None


async def cache_set_json(
    client: Redis | None,
    key: str,
    value: Any,
    ttl_seconds: int | None = None,
) -> None:
    """Сохраняет JSON-значение в кэш с TTL; сбой записи не прерывает основной сценарий."""
    if client is None or not settings.redis_enabled:
        return
    ttl = ttl_seconds if ttl_seconds is not None else settings.redis_cache_ttl_seconds
    try:
        payload = json.dumps(value, ensure_ascii=False, default=str)
        await client.set(name=key, value=payload, ex=ttl)
    except (RedisError, TypeError) as exc:
        logger.warning("Redis SET failed for key=%s: %s", key, exc)


async def cache_delete(client: Redis | None, *keys: str) -> None:
    """Инвалидирует один или несколько ключей кэша."""
    if client is None or not settings.redis_enabled or not keys:
        return
    try:
        await client.delete(*keys)
    except RedisError as exc:
        logger.warning("Redis DELETE failed for keys=%s: %s", keys, exc)
