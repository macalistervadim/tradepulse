import time
import uuid

import sentry_sdk
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.types import ASGIApp

from tradepulse.core.metrics import observe_http_request


def _resolve_route_pattern(request: Request) -> str:
    """Возвращает шаблон маршрута FastAPI (например, /api/v1/assets/{id}) или путь запроса."""
    route = request.scope.get("route")
    route_path = getattr(route, "path", None)
    if isinstance(route_path, str) and route_path:
        return route_path
    return request.url.path


class RequestErrorGroupingMiddleware(BaseHTTPMiddleware):
    """Привязывает контекст запроса и группирует исключения по методу, маршруту и типу ошибки."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        route_pattern = _resolve_route_pattern(request)

        with sentry_sdk.new_scope() as scope:
            scope.set_tag("request_id", request_id)
            scope.set_tag("http.method", request.method)
            scope.set_tag("http.route", route_pattern)
            scope.set_context(
                "http_request",
                {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "route": route_pattern,
                },
            )

            try:
                response = await call_next(request)
            except Exception as exc:
                scope.fingerprint = [
                    "tradepulse-request-error",
                    request.method,
                    route_pattern,
                    type(exc).__qualname__,
                ]
                sentry_sdk.capture_exception(exc)
                raise

        response.headers["X-Request-ID"] = request_id
        return response


class PrometheusMetricsMiddleware(BaseHTTPMiddleware):
    """Записывает счетчик и длительность HTTP-запросов для Prometheus."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        if request.url.path == "/metrics":
            return await call_next(request)

        started_at = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            route_pattern = _resolve_route_pattern(request)
            elapsed = time.perf_counter() - started_at
            observe_http_request(
                method=request.method,
                route=route_pattern,
                status_code=status_code,
                duration_seconds=elapsed,
            )
