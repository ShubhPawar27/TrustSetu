"""
TrustSetu360 × JANVISHWAS — FastAPI application entry point.

Security model: Every request on protected routes is authenticated and authorized
server-side. The browser supplies credentials and identifiers, never authority.
"""

import logging
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from trustsetu.core.config import get_settings
from trustsetu.core.database import engine
from trustsetu.core.errors import AppError, app_error_handler
from trustsetu.modules.auth.router import router as auth_router
from trustsetu.modules.organizations.router import router as org_router
from trustsetu.modules.projects.router import router as project_router
from trustsetu.modules.grants.router import router as grant_router
from trustsetu.modules.accounting.router import router as accounting_router
from trustsetu.modules.documents.router import router as document_router
from trustsetu.modules.reconciliation.router import router as reconciliation_router
from trustsetu.modules.review_cases.router import router as review_router
from trustsetu.modules.disclosures.router import router as disclosure_router
from trustsetu.modules.janvishwas.router import router as public_router
from trustsetu.modules.admin.router import router as admin_router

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
    docs_url="/api/v1/docs",
    redoc_url="/api/v1/redoc",
    openapi_url="/api/v1/openapi.json",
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
    allow_headers=["Content-Type", "X-Request-ID", "X-CSRF-Token"],
)


# ---------------------------------------------------------------------------
# Request ID middleware — attaches a correlation ID to every request/response
# ---------------------------------------------------------------------------
@app.middleware("http")
async def attach_request_id(request: Request, call_next: any) -> Response:
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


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
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred. Please contact support.",
            },
            "request_id": request_id,
        },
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
app.include_router(document_router, prefix=API_PREFIX)
app.include_router(reconciliation_router, prefix=API_PREFIX)
app.include_router(review_router, prefix=API_PREFIX)
app.include_router(disclosure_router, prefix=API_PREFIX)
app.include_router(public_router, prefix=API_PREFIX)
app.include_router(admin_router, prefix=API_PREFIX)


# ---------------------------------------------------------------------------
# Health check — does not expose sensitive config
# ---------------------------------------------------------------------------
@app.get("/health", include_in_schema=False)
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "trustsetu-api"}
