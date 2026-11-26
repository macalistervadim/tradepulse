import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


async def test_register_login_me_and_refresh_flow(async_client: AsyncClient) -> None:
    """Полный сквозной сценарий: регистрация -> вход -> /me -> обновление токенов."""
    # 1. Регистрация
    register_resp = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "Trader@TradePulse.IO",
            "username": "trader_one",
            "password": "StrongPassword123!",
        },
    )
    assert register_resp.status_code == 201
    user_data = register_resp.json()
    assert user_data["email"] == "trader@tradepulse.io"
    assert user_data["username"] == "trader_one"
    assert "hashed_password" not in user_data

    # Повторная регистрация с тем же email возвращает 409 Conflict
    dup_resp = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "trader@tradepulse.io",
            "username": "another_user",
            "password": "StrongPassword123!",
        },
    )
    assert dup_resp.status_code == 409

    # 2. Вход с неверным паролем возвращает 401 Unauthorized
    bad_login_resp = await async_client.post(
        "/api/v1/auth/login",
        json={
            "login": "trader@tradepulse.io",
            "password": "WrongPassword!",
        },
    )
    assert bad_login_resp.status_code == 401

    # 3. Успешный вход по email
    login_resp = await async_client.post(
        "/api/v1/auth/login",
        json={
            "login": "trader@tradepulse.io",
            "password": "StrongPassword123!",
        },
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()
    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"]
    assert tokens["refresh_token"]

    # 4. Запрос /me без токена возвращает 401, с токеном — профиль пользователя
    unauthorized_me = await async_client.get("/api/v1/auth/me")
    assert unauthorized_me.status_code == 401

    me_resp = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["id"] == user_data["id"]

    # 5. Обновление пары токенов через refresh_token
    refresh_resp = await async_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    new_tokens = refresh_resp.json()
    assert new_tokens["access_token"]
    assert new_tokens["refresh_token"]


async def test_protected_assets_endpoint_requires_auth(
    async_client: AsyncClient,
) -> None:
    """Анонимный запрос к защищенному маршруту /api/v1/assets/AAPL возвращает 401."""
    resp = await async_client.get("/api/v1/assets/AAPL")
    assert resp.status_code == 401
