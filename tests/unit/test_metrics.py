import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from tradepulse.api.middleware import PrometheusMetricsMiddleware
from tradepulse.core.metrics import render_prometheus_metrics

pytestmark = pytest.mark.unit


async def test_prometheus_metrics_middleware_records_request() -> None:
    """Middleware фиксирует счетчик и длительность запроса в метриках Prometheus."""
    test_app = FastAPI()
    test_app.add_middleware(PrometheusMetricsMiddleware)

    @test_app.get("/api/v1/ping")
    async def ping() -> dict[str, str]:
        return {"status": "ok"}

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/ping")

    assert response.status_code == 200
    payload, content_type = render_prometheus_metrics()
    assert "text/plain" in content_type
    text = payload.decode("utf-8")
    assert "tradepulse_http_requests_total" in text
    assert "tradepulse_http_request_duration_seconds" in text
