from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tradepulse.api.middleware import (
    PrometheusMetricsMiddleware,
    RequestErrorGroupingMiddleware,
)
from tradepulse.api.v1.assets import router as assets_router
from tradepulse.api.v1.auth import router as auth_router
from tradepulse.core.config import settings
from tradepulse.core.database import engine, get_db_session
from tradepulse.core.logger import logger, setup_logging
from tradepulse.core.metrics import render_prometheus_metrics
from tradepulse.core.redis import check_redis_health, create_redis_client
from tradepulse.core.telemetry import setup_logfire, setup_sentry
from tradepulse.core.scheduler import create_scheduler

DBSessionDep = Annotated[AsyncSession, Depends(get_db_session)]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    setup_logging(env=settings.environment)
    logger.info("Инициализация сервиса TradePulse", version="0.1.0")

    # Проверка доступности базы данных при старте
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("Успешное подключение к пулу PostgreSQL")
    except Exception as exc:
        logger.error("Не удалось подключиться к PostgreSQL", error=str(exc))
        raise

    # Инициализация и проверка Redis (кэш не должен валить старт при временном сбое)
    redis_client = create_redis_client() if settings.redis_enabled else None
    app.state.redis = redis_client

    if redis_client is not None:
        if await check_redis_health(redis_client):
            logger.info("Успешное подключение к пулу Redis")
        else:
            logger.warning("Redis недоступен при старте, работаем в режиме фолбэка")

    # Инициализация планировщика APScheduler (если включен в настройках)
    scheduler = None
    if settings.scheduler_enabled:
        scheduler = create_scheduler(redis_client)
        scheduler.start()
        logger.info("Планировщик APScheduler запущен")

    try:
        yield
    finally:
        # Корректное закрытие соединений при остановке (от задач к БД)
        if scheduler is not None:
            scheduler.shutdown(wait=False)
            logger.info("Планировщик APScheduler остановлен")

        if redis_client is not None:
            await redis_client.aclose()
            logger.info("Соединение с Redis закрыто")

        await engine.dispose()
        logger.info("Пул соединений с PostgreSQL закрыт")


app = FastAPI(
    title="TradePulse API",
    lifespan=lifespan,
)

setup_sentry(settings)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Request-ID"],
)
app.add_middleware(RequestErrorGroupingMiddleware)
app.add_middleware(PrometheusMetricsMiddleware)

setup_logfire(app=app, engine=engine, app_settings=settings)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(assets_router, prefix="/api/v1")


@app.get("/health")
async def healthcheck(
    db: DBSessionDep,
) -> dict[str, str]:
    # Выполняем проверочный неблокирующий SQL-запрос через выданную сессию
    result = await db.execute(text("SELECT version();"))
    db_version = result.scalar() or "unknown"

    logger.debug("Проверка здоровья сервиса и БД пройдена")
    return {
        "status": "ok",
        "database": "connected",
        "postgres_version": str(db_version),
    }


@app.get("/metrics")
async def metrics_endpoint() -> Response:
    """Отдает метрики приложения в формате Prometheus."""
    if not settings.metrics_enabled:
        raise HTTPException(status_code=404, detail="Metrics disabled")

    payload, content_type = render_prometheus_metrics()
    return Response(content=payload, media_type=content_type)
