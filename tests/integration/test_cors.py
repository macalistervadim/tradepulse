import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.integration


async def test_cors_preflight_allows_configured_origin(
    async_client: AsyncClient,
) -> None:
    """Preflight-запрос OPTIONS с разрешенного origin возвращает корректные CORS-заголовки."""
    allowed_origin = "http://localhost:3000"
    response = await async_client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": allowed_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == allowed_origin
    assert response.headers.get("access-control-allow-credentials") == "true"


async def test_cors_rejects_untrusted_origin_header(async_client: AsyncClient) -> None:
    """Запрос с незнакомого origin не получает заголовок доступа для этого origin."""
    untrusted_origin = "[https://evil.example.com](https://evil.example.com)"
    response = await async_client.get(
        "/health",
        headers={"Origin": untrusted_origin},
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") != untrusted_origin
