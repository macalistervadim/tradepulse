import pytest
import sentry_sdk
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from tradepulse.api.middleware import RequestErrorGroupingMiddleware

pytestmark = pytest.mark.unit


async def test_request_error_grouping_middleware_sets_request_id_and_fingerprint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Middleware пробрасывает X-Request-ID и задает группировку при необработанном исключении."""
    captured_fingerprints: list[list[str] | None] = []

    def fake_capture_exception(exc: BaseException) -> None:
        del exc
        current_scope = sentry_sdk.get_isolation_scope()
        captured_fingerprints.append(current_scope.fingerprint)

    monkeypatch.setattr(sentry_sdk, "capture_exception", fake_capture_exception)

    test_app = FastAPI()
    test_app.add_middleware(RequestErrorGroupingMiddleware)

    @test_app.get("/api/v1/assets/{asset_id}")
    async def broken_asset_endpoint(asset_id: int) -> dict[str, int]:
        raise RuntimeError(f"boom for {asset_id}")

    transport = ASGITransport(app=test_app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get(
            "/api/v1/assets/42",
            headers={"X-Request-ID": "req-test-123"},
        )

    assert response.status_code == 500
    assert response.headers.get("x-request-id") == "req-test-123"
    assert captured_fingerprints == [
        [
            "tradepulse-request-error",
            "GET",
            "/api/v1/assets/{asset_id}",
            "RuntimeError",
        ]
    ]
