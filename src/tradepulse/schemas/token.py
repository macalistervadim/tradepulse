from pydantic import BaseModel, Field


class TokenPair(BaseModel):
    """Пара access- и refresh-токенов аутентификации."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    """Запрос на обновление пары токенов по refresh-токену."""

    refresh_token: str = Field(..., min_length=1)
