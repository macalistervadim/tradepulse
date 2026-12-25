from typing import Literal

from pydantic import Field, RedisDsn, computed_field, field_validator
from pydantic_core import MultiHostUrl
from pydantic_settings import BaseSettings, SettingsConfigDict

LogfireSendMode = bool | Literal["if-token-present"] | None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Базовые параметры окружения
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # Параметры подключения к PostgreSQL
    POSTGRES_USER: str = "tradepulse"
    POSTGRES_PASSWORD: str = "tradepulse_password"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "tradepulse_db"

    # Параметры пула соединений
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_TIMEOUT: int = 30
    DB_ECHO: bool = False

    jwt_secret_key: str = Field(..., min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # Настройки Logfire
    logfire_token: str | None = None
    logfire_service_name: str = "tradepulse-api"
    logfire_send_to_logfire: LogfireSendMode = False

    # Настройки Sentry / Bugsink
    sentry_dsn: str | None = None
    sentry_traces_sample_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    sentry_send_default_pii: bool = False

    # Настройки Prometheus
    metrics_enabled: bool = True

    redis_url: RedisDsn = Field(default="redis://redis:6379/0")
    redis_max_connections: int = Field(default=20, ge=1, le=500)
    redis_socket_timeout_seconds: float = Field(default=1.0, gt=0)
    redis_socket_connect_timeout_seconds: float = Field(default=1.0, gt=0)
    redis_cache_ttl_seconds: int = Field(default=60, ge=1, le=86400)
    redis_enabled: bool = Field(default=True)

    scheduler_enabled: bool = Field(default=True)
    scheduler_warm_cache_interval_seconds: int = Field(default=300, ge=10, le=86400)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url(self) -> str:
        """Динамически формирует валидную строку подключения postgresql+asyncpg."""
        return str(
            MultiHostUrl.build(
                scheme="postgresql+asyncpg",
                username=self.POSTGRES_USER,
                password=self.POSTGRES_PASSWORD,
                host=self.POSTGRES_HOST,
                port=self.POSTGRES_PORT,
                path=self.POSTGRES_DB,
            )
        )

    cors_origins: str | list[str] = Field(
        default=[
            "http://localhost:3000",
            "http://localhost:5173",
        ]
    )

    celery_broker_url: RedisDsn = Field(default="redis://redis:6379/1")
    celery_result_backend: RedisDsn = Field(default="redis://redis:6379/2")
    celery_task_time_limit_seconds: int = Field(default=300, ge=10, le=3600)
    celery_task_soft_time_limit_seconds: int = Field(default=240, ge=5, le=3500)

    llm_provider: LLMProvider = Field(default="yandex_gpt")
    llm_timeout_seconds: float = Field(default=20.0, gt=1.0, le=120.0)
    llm_cache_ttl_seconds: int = Field(default=900, ge=30, le=86400)

    yandex_gpt_folder_id: str = Field(default="")
    yandex_gpt_api_key: SecretStr = Field(default=SecretStr(""))
    yandex_gpt_model_uri: str = Field(default="")
    yandex_gpt_url: str = Field(
        default="[https://llm.api.cloud.yandex.net/foundationModels/v1/completion](https://llm.api.cloud.yandex.net/foundationModels/v1/completion)"
    )

    gigachat_auth_key: SecretStr = Field(default=SecretStr(""))
    gigachat_scope: str = Field(default="GIGACHAT_API_PERS")
    gigachat_model: str = Field(default="GigaChat")
    gigachat_oauth_url: str = Field(
        default="[https://ngw.devices.sberbank.ru:9443/api/v2/oauth](https://ngw.devices.sberbank.ru:9443/api/v2/oauth)"
    )
    gigachat_chat_url: str = Field(
        default="[https://gigachat.devices.sberbank.ru/api/v1/chat/completions](https://gigachat.devices.sberbank.ru/api/v1/chat/completions)"
    )
    gigachat_verify_ssl: bool = Field(default=True)

    llm_job_result_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    
    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        """Поддерживает ввод origins строкой через запятую или списком."""
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                return value
            return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
        return value

    @field_validator("logfire_send_to_logfire", mode="before")
    @classmethod
    def parse_logfire_send_mode(cls, value: object) -> object:
        """Приводит строковые значения из .env к bool, 'if-token-present' или None."""
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on"}:
                return True
            if normalized in {"0", "false", "no", "off"}:
                return False
            if normalized == "if-token-present":
                return "if-token-present"
            if normalized in {"", "none", "null"}:
                return None
        return value


settings = Settings()  # type: ignore[call-arg]
