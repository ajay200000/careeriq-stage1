"""CareerIQ FastAPI application entry point."""

import hmac
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import database
from app.api.auth import router as auth_router
from app.api.career import router as career_router
from app.api.documents import router as documents_router
from app.api.evaluation import router as evaluation_router
from app.api.rag import router as rag_router
from app.config import settings
from app.observability import (
    PrometheusMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
    configure_logging,
)
from app.rag.vector_store import get_collection

configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application resources."""

    database.initialize_database()

    yield


app = FastAPI(
    title=settings.app_name,
    description="AI-powered Career Intelligence Backend",
    version=settings.version,
    lifespan=lifespan,
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)


if settings.allowed_origins:

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-ID",
        ],
    )


if settings.allowed_hosts:

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=list(settings.allowed_hosts),
    )

# Middleware added last runs first.
app.add_middleware(PrometheusMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestContextMiddleware)


@app.get("/")
async def root():
    return {
        "message": "CareerIQ API is running",
        "version": settings.version,
    }


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "careeriq-api",
    }


@app.get("/ready", include_in_schema=False)
def readiness_check():
    """Report whether the database and vector store are usable."""

    checks: dict[str, object] = {
        "status": "ready",
        "service": "careeriq-api",
        "version": settings.version,
    }

    healthy = True

    try:

        database.ping()

        checks["database"] = "ok"

    except Exception:  # noqa: BLE001 - report any failure as not ready

        checks["database"] = "unavailable"
        healthy = False

    try:

        checks["vector_store"] = "ok"
        checks["indexed_chunks"] = get_collection().count()

    except Exception:  # noqa: BLE001 - report any failure as not ready

        checks["vector_store"] = "unavailable"
        healthy = False

    if not healthy:

        checks["status"] = "not_ready"

        return JSONResponse(
            status_code=503,
            content=checks,
        )

    return checks


@app.get("/metrics", include_in_schema=False)
def metrics_endpoint(request: Request):
    """Expose Prometheus metrics.

    Set ``CAREERIQ_METRICS_TOKEN`` to require a bearer token.
    """

    if settings.metrics_token:

        supplied = request.headers.get("X-Metrics-Token", "")

        authorization = request.headers.get("Authorization", "")

        if authorization.lower().startswith("bearer "):
            supplied = authorization[7:]

        if not hmac.compare_digest(supplied, settings.metrics_token):

            raise HTTPException(
                status_code=401,
                detail="Metrics token required.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )


app.include_router(
    auth_router,
    prefix="/api/v1",
)

app.include_router(
    documents_router,
    prefix="/api/v1",
)

app.include_router(
    rag_router,
    prefix="/api/v1",
)

app.include_router(
    career_router,
    prefix="/api/v1",
)

app.include_router(
    evaluation_router,
    prefix="/api/v1",
)
