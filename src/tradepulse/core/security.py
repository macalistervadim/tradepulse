from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

import jwt
from pwdlib import PasswordHash

from tradepulse.core.config import settings

TokenType = Literal["access", "refresh"]

_password_hasher = PasswordHash.recommended()


class TokenValidationError(Exception):
    """Ошибка проверки, подписи, срока жизни или типа JWT-токена."""


def hash_password(password: str) -> str:
    """Возвращает криптографический хеш пароля."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверяет соответствие открытого пароля сохраненному хешу."""
    return _password_hasher.verify(plain_password, hashed_password)


def _create_token(
    subject: str,
    token_type: TokenType,
    expires_delta: timedelta,
) -> str:
    """Формирует подписанный JWT-токен заданного типа."""
    now = datetime.now(UTC)
    expire_at = now + expires_delta
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "jti": str(uuid4()),
        "iat": now,
        "exp": expire_at,
    }
    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def create_access_token(user_id: int | str) -> str:
    """Создает короткоживущий access-токен."""
    return _create_token(
        subject=str(user_id),
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(user_id: int | str) -> str:
    """Создает обновляющий refresh-токен."""
    return _create_token(
        subject=str(user_id),
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(
    token: str,
    expected_type: TokenType | None = None,
) -> dict[str, Any]:
    """Декодирует JWT-токен и проверяет его валидность и тип."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError as exc:
        raise TokenValidationError("Недействительный или просроченный токен") from exc

    subject = payload.get("sub")
    token_type = payload.get("type")

    if not isinstance(subject, str) or not subject:
        raise TokenValidationError("В токене отсутствует корректный субъект (sub)")

    if expected_type is not None and token_type != expected_type:
        raise TokenValidationError(
            f"Ожидался токен типа '{expected_type}', получен '{token_type}'"
        )

    return payload
