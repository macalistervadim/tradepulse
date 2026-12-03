import pytest
from fastapi import FastAPI

from tradepulse.core.config import Settings
from tradepulse.core.database import engine
from tradepulse.core.telemetry import setup_logfire

pytestmark = pytest.mark.unit


def test_setup_logfire_in_test_env_without_token() -> None:
    """setup_logfire корректно работает в окружении test без внешнего токена."""
    test_app = FastAPI()
    test_settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        ENVIRONMENT="test",
        jwt_secret_key="test-secret-key-for-unit-tests-123456",
        logfire_token=None,
        logfire_send_to_logfire=False,
    )

    setup_logfire(app=test_app, engine=engine, app_settings=test_settings)
