"""
TrustSetu360 × JANVISHWAS — FastAPI application entry point.

Security model: Every request on protected routes is authenticated and authorized
server-side. The browser supplies credentials and identifiers, never authority.
"""

import asyncio
import logging
import sys
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def selector_loop_factory() -> asyncio.AbstractEventLoop:
    """Explicit SelectorEventLoop factory so Uvicorn on Windows supports psycopg async cleanly."""
    return asyncio.SelectorEventLoop()

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal, engine
from trustsetu.core.errors import AppError, app_error_handler
from trustsetu.core.object_storage import get_object_storage
from trustsetu.core.observability import (
    bind_request_id,
    get_operational_metrics,
    reset_request_id,
)
from trustsetu.core.security import verify_csrf_token
from trustsetu.modules.accounting.imports_router import router as imports_router
from trustsetu.modules.accounting.router import router as accounting_router
from trustsetu.modules.admin.router import router as admin_router
from trustsetu.modules.ai_governance.router import router as ai_governance_router
from trustsetu.modules.askjanvishwas.router import router as askjanvishwas_router
from trustsetu.modules.auth.router import router as auth_router
from trustsetu.modules.disclosures.router import router as disclosure_router
from trustsetu.modules.documents.router import router as document_router
from trustsetu.modules.explainmyalert.router import router as explainmyalert_router
from trustsetu.modules.grants.router import router as grant_router
from trustsetu.modules.ingestion.router import router as ingestion_router
from trustsetu.modules.integrations.router import router as integrations_router
from trustsetu.modules.janvishwas.router import router as public_router
from trustsetu.modules.organizations.router import router as org_router
from trustsetu.modules.projects.router import router as project_router
from trustsetu.modules.proofextract.router import router as proofextract_router
from trustsetu.modules.reconciliation.router import router as reconciliation_router
from trustsetu.modules.reporting.router import router as reporting_router
from trustsetu.modules.review_cases.router import router as review_router

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: startup and shutdown."""
    logger.info(
        "TrustSetu360 API starting",
        extra={"env": settings.APP_ENV, "version": app.version},
    )
    yield
    logger.info("TrustSetu360 API shutting down")
    await engine.dispose()


app = FastAPI(
    title="TrustSetu360 × JANVISHWAS API",
    description=(
        "NGO Accountability, Financial Transparency and Public Information Platform. "
        "All authorization is server-side. See /api/v1/docs for the full contract."
    ),
    version="0.1.0",
    docs_url=None if settings.APP_ENV == "production" else "/api/v1/docs",
    redoc_url=None if settings.APP_ENV == "production" else "/api/v1/redoc",
    openapi_url=None if settings.APP_ENV == "production" else "/api/v1/openapi.json",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS — explicit allowlist; never wildcard with credentials
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Request-ID", "X-CSRF-Token", "Idempotency-Key"],
    expose_headers=["X-CSRF-Token", "X-Request-ID"],
)


# ---------------------------------------------------------------------------
# CSRF protection middleware for cookie-authenticated mutations
# ---------------------------------------------------------------------------
_CSRF_EXEMPT_PATHS = frozenset({
    "/api/v1/auth/login",
    "/api/v1/auth/request-password-reset",
    "/api/v1/auth/reset-password",
})


@app.middleware("http")
async def verify_csrf_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    if request.method in ("POST", "PATCH", "PUT", "DELETE") and request.url.path not in _CSRF_EXEMPT_PATHS:
        session_cookie = request.cookies.get(settings.SESSION_COOKIE_NAME)
        if session_cookie:
            csrf_token = request.headers.get("X-CSRF-Token")
            if not csrf_token or not verify_csrf_token(csrf_token, session_cookie):
                request_id = getattr(request.state, "request_id", str(uuid.uuid4()))
                return JSONResponse(
                    status_code=403,
                    content={
                        "error": {
                            "code": "ACCESS_DENIED",
                            "message": "Invalid or missing CSRF token.",
                        },
                        "request_id": request_id,
                    },
                    headers={"X-Request-ID": request_id},
                )
    return await call_next(request)


# ---------------------------------------------------------------------------
# Request ID & telemetry middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def attach_request_id(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    ctx_token = bind_request_id(request_id)
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if settings.APP_ENV == "production":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if not settings.ENABLE_PUBLIC_INDEXING:
            response.headers.setdefault("X-Robots-Tag", "noindex, nofollow")
        return response
    finally:
        duration_ms = (time.perf_counter() - started) * 1000.0
        get_operational_metrics().record_request(status_code=status_code, duration_ms=duration_ms)
        reset_request_id(ctx_token)


# ---------------------------------------------------------------------------
# Exception handlers — structured errors per API.md; never leak stack traces
# ---------------------------------------------------------------------------
app.add_exception_handler(AppError, app_error_handler)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    details = [
        {
            "field": ".".join(str(loc) for loc in err["loc"] if loc not in ("body", "query", "path")),
            "message": err["msg"],
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "One or more input values are invalid.",
                "details": details,
            },
            "request_id": request_id,
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    logger.exception("Unhandled exception", extra={"request_id": request_id})
    headers = {
        "X-Request-ID": request_id,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
        "Cross-Origin-Opener-Policy": "same-origin",
    }
    if settings.APP_ENV == "production":
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if not settings.ENABLE_PUBLIC_INDEXING:
        headers["X-Robots-Tag"] = "noindex, nofollow"
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred. Please contact support.",
            },
            "request_id": request_id,
        },
        headers=headers,
    )


# ---------------------------------------------------------------------------
# API routers — all under /api/v1 prefix
# ---------------------------------------------------------------------------
API_PREFIX = "/api/v1"

app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(org_router, prefix=API_PREFIX)
app.include_router(project_router, prefix=API_PREFIX)
app.include_router(grant_router, prefix=API_PREFIX)
app.include_router(accounting_router, prefix=API_PREFIX)
app.include_router(imports_router, prefix=API_PREFIX)
app.include_router(document_router, prefix=API_PREFIX)
app.include_router(reconciliation_router, prefix=API_PREFIX)
app.include_router(review_router, prefix=API_PREFIX)
app.include_router(disclosure_router, prefix=API_PREFIX)
app.include_router(public_router, prefix=API_PREFIX)
app.include_router(admin_router, prefix=API_PREFIX)
app.include_router(proofextract_router, prefix=API_PREFIX)
app.include_router(explainmyalert_router, prefix=API_PREFIX)
app.include_router(askjanvishwas_router, prefix=API_PREFIX)
app.include_router(ai_governance_router, prefix=API_PREFIX)
app.include_router(reporting_router, prefix=API_PREFIX)
app.include_router(integrations_router, prefix=API_PREFIX)
app.include_router(ingestion_router, prefix=API_PREFIX)


# ---------------------------------------------------------------------------
# Health & readiness checks — never expose secrets, DB URLs, or storage keys
# ---------------------------------------------------------------------------
@app.get("/health", include_in_schema=False)
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "trustsetu-api"}


@app.get("/ready", include_in_schema=False)
async def readiness_check() -> JSONResponse:
    checks: dict[str, str] = {"database": "unavailable", "object_storage": "unavailable"}
    metrics = get_operational_metrics()
    try:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        metrics.increment_failure("database_readiness_failures")
        logger.warning("Readiness check failed for database dependency")

    try:
        storage_ok = await asyncio.to_thread(get_object_storage().health_check)
        if storage_ok:
            checks["object_storage"] = "ok"
        else:
            metrics.increment_failure("storage_failures")
    except Exception:
        metrics.increment_failure("storage_failures")
        logger.warning("Readiness check failed for object storage dependency")

    all_ready = all(v == "ok" for v in checks.values())
    status_code = 200 if all_ready else 503
    payload: dict[str, Any] = {
        "status": "ready" if all_ready else "not_ready",
        "service": "trustsetu-api",
        "checks": checks,
    }
    return JSONResponse(status_code=status_code, content=payload)


if __name__ == "__main__":
    import selectors

    import uvicorn

    async def _serve() -> None:
        config = uvicorn.Config(
            "trustsetu.main:app",
            host="0.0.0.0",
            port=8000,
            log_level="info",
        )
        server = uvicorn.Server(config)
        await server.serve()

    if sys.platform == "win32":
        loop = asyncio.SelectorEventLoop(selectors.SelectSelector())
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(_serve())
        finally:
            loop.close()
    else:
        asyncio.run(_serve())
