from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

HTTP_REQUESTS_TOTAL = Counter(
    "tradepulse_http_requests_total",
    "Total number of HTTP requests processed by TradePulse API.",
    labelnames=("method", "route", "status"),
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "tradepulse_http_request_duration_seconds",
    "HTTP request duration in seconds.",
    labelnames=("method", "route"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)


def observe_http_request(
    method: str,
    route: str,
    status_code: int,
    duration_seconds: float,
) -> None:
    """Фиксирует счетчик и длительность HTTP-запроса в метриках Prometheus."""
    status_str = str(status_code)
    HTTP_REQUESTS_TOTAL.labels(method=method, route=route, status=status_str).inc()
    HTTP_REQUEST_DURATION_SECONDS.labels(method=method, route=route).observe(
        duration_seconds
    )


def render_prometheus_metrics() -> tuple[bytes, str]:
    """Формирует payload метрик в текстовом формате Prometheus."""
    return generate_latest(), CONTENT_TYPE_LATEST
