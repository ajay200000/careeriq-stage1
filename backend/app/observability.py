"""Logging, request tracing, security headers and Prometheus metrics."""

import json
import logging
import time
from uuid import uuid4

from prometheus_client import Counter, Histogram
from starlette.middleware.base import (
    BaseHTTPMiddleware,
    RequestResponseEndpoint,
)
from starlette.requests import Request
from starlette.responses import Response

from app.config import settings

REQUEST_COUNT = Counter(
    "careeriq_http_requests_total",
    "Total HTTP requests handled by CareerIQ.",
    ["method", "path", "status"],
)

REQUEST_LATENCY = Histogram(
    "careeriq_http_request_duration_seconds",
    "HTTP request latency in seconds.",
    ["method", "path"],
)

logger = logging.getLogger("careeriq.access")

_CONFIGURED = False


class JsonLogFormatter(logging.Formatter):
    """Minimal structured formatter for cloud log aggregation."""

    def format(self, record: logging.LogRecord) -> str:

        payload = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for attribute in ("request_id", "method", "path", "status", "duration_ms"):
            value = getattr(record, attribute, None)

            if value is not None:
                payload[attribute] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def configure_logging() -> None:
    """Configure application logging once."""

    global _CONFIGURED

    if _CONFIGURED:
        return

    handler = logging.StreamHandler()

    if settings.log_json:
        handler.setFormatter(JsonLogFormatter())
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s %(message)s"
            )
        )

    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        handlers=[handler],
        force=True,
    )

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("chromadb").setLevel(logging.WARNING)

    _CONFIGURED = True


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach a request ID and emit one structured access log per request."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:

        request_id = (
            request.headers.get("X-Request-ID")
            or uuid4().hex
        )

        request.state.request_id = request_id

        started = time.perf_counter()

        try:

            response = await call_next(request)

        except Exception:

            duration_ms = round(
                (time.perf_counter() - started) * 1000,
                2,
            )

            logger.exception(
                "Unhandled request error",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status": 500,
                    "duration_ms": duration_ms,
                },
            )

            raise

        duration_ms = round(
            (time.perf_counter() - started) * 1000,
            2,
        )

        response.headers["X-Request-ID"] = request_id

        if request.url.path not in {"/health", "/ready", "/metrics"}:

            logger.info(
                "HTTP request",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": duration_ms,
                },
            )

        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Apply conservative browser security headers to every response."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:

        response = await call_next(request)

        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy",
            "geolocation=(), microphone=(), camera=()",
        )
        response.headers.setdefault(
            "Cross-Origin-Opener-Policy",
            "same-origin",
        )

        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")

        if settings.enforce_https:
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )

        return response


class PrometheusMiddleware(BaseHTTPMiddleware):
    """Record request counts and latency using route templates."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:

        started = time.perf_counter()

        response = await call_next(request)

        duration = time.perf_counter() - started

        route = request.scope.get("route")
        path = getattr(route, "path", None) or "unmatched"

        REQUEST_COUNT.labels(
            method=request.method,
            path=path,
            status=str(response.status_code),
        ).inc()

        REQUEST_LATENCY.labels(
            method=request.method,
            path=path,
        ).observe(duration)

        return response
