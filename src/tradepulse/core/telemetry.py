from typing import Any

import logfire
import sentry_sdk
from fastapi import FastAPI
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration
from sqlalchemy.ext.asyncio import AsyncEngine

from tradepulse.core.config import LogfireSendMode, Settings


def setup_logfire(
    app: FastAPI,
    engine: AsyncEngine,
    app_settings: Settings,
) -> None:
    """Настраивает Logfire и подключает инструментирование FastAPI и SQLAlchemy."""
    should_send: LogfireSendMode = (
        False
        if app_settings.ENVIRONMENT == "test"
        else app_settings.logfire_send_to_logfire
    )

    logfire.configure(
        token=app_settings.logfire_token,
        service_name=app_settings.logfire_service_name,
        environment=app_settings.ENVIRONMENT,
        send_to_logfire=should_send,
        console=False,
    )
    logfire.instrument_fastapi(app)
    logfire.instrument_sqlalchemy(
        engine=engine.sync_engine,
        skip_dep_check=True,
    )


def _make_before_send(
    send_default_pii: bool,
) -> Any:
    """Формирует хук before_send с учетом настройки отправки PII."""

    def before_send(
        event: dict[str, Any], hint: dict[str, Any]
    ) -> dict[str, Any] | None:
        del hint
        if not send_default_pii:
            event.pop("user", None)
            request_data = event.get("request")
            if isinstance(request_data, dict):
                headers = request_data.get("headers")
                if isinstance(headers, dict):
                    headers.pop("authorization", None)
                    headers.pop("Authorization", None)
                    headers.pop("cookie", None)
                    headers.pop("Cookie", None)
        return event

    return before_send


def setup_sentry(app_settings: Settings) -> None:
    """Инициализирует Sentry SDK (совместимый с Sentry и self-hosted Bugsink)."""
    if app_settings.ENVIRONMENT == "test" or not app_settings.sentry_dsn:
        return

    sentry_sdk.init(
        dsn=app_settings.sentry_dsn,
        environment=app_settings.ENVIRONMENT,
        traces_sample_rate=app_settings.sentry_traces_sample_rate,
        before_send=_make_before_send(app_settings.sentry_send_default_pii),
        integrations=[
            StarletteIntegration(),
            FastApiIntegration(),
        ],
    )
