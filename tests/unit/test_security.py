import pytest

from tradepulse.core.security import (
    TokenValidationError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)

pytestmark = pytest.mark.unit


def test_password_hashing_and_verification() -> None:
    """Хеш отличается от исходного пароля и корректно проверяется."""
    raw_password = "SuperSecretPassword123!"
    hashed = hash_password(raw_password)

    assert hashed != raw_password
    assert verify_password(raw_password, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_access_and_refresh_token_lifecycle() -> None:
    """Выпуск и декодирование access/refresh токенов с проверкой типа."""
    access = create_access_token(user_id=42)
    refresh = create_refresh_token(user_id=42)

    access_payload = decode_token(access, expected_type="access")
    refresh_payload = decode_token(refresh, expected_type="refresh")

    assert access_payload["sub"] == "42"
    assert access_payload["type"] == "access"
    assert refresh_payload["sub"] == "42"
    assert refresh_payload["type"] == "refresh"

    # Нельзя использовать refresh-токен там, где ожидается access-токен
    with pytest.raises(TokenValidationError):
        decode_token(refresh, expected_type="access")


def test_invalid_token_raises_error() -> None:
    """Поврежденная строка токена вызывает TokenValidationError."""
    with pytest.raises(TokenValidationError):
        decode_token("not.a.valid.jwt", expected_type="access")
