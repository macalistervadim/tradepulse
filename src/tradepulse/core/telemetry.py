import logfire
from fastapi import FastAPI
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
