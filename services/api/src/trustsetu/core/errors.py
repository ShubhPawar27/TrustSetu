"""
Structured error responses — consistent with API.md §1.1.
Never leak stack traces, SQL, secrets or storage paths.
"""

from typing import Any

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class AppError(HTTPException):
    """Base application error with structured API error body."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(status_code=status_code, detail=message, headers=headers)
        self.code = code
        self.message = message
        self.details = details
        self.app_headers = headers


# ---------------------------------------------------------------------------
# Standard error constructors
# ---------------------------------------------------------------------------

def not_found(entity: str = "Resource") -> AppError:
    return AppError(
        status_code=status.HTTP_404_NOT_FOUND,
        code="RESOURCE_NOT_FOUND",
        message=f"{entity} not found.",
    )


def access_denied(message: str = "You do not have permission to perform this action.") -> AppError:
    return AppError(
        status_code=status.HTTP_403_FORBIDDEN,
        code="ACCESS_DENIED",
        message=message,
    )


def auth_required() -> AppError:
    return AppError(
        status_code=status.HTTP_401_UNAUTHORIZED,
        code="AUTH_REQUIRED",
        message="Authentication is required.",
    )


def session_expired() -> AppError:
    return AppError(
        status_code=status.HTTP_401_UNAUTHORIZED,
        code="SESSION_EXPIRED",
        message="Your session has expired. Please sign in again.",
    )


def validation_error(details: list[dict[str, Any]]) -> AppError:
    return AppError(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="VALIDATION_ERROR",
        message="One or more input values are invalid.",
        details=details,
    )


def state_conflict(message: str) -> AppError:
    return AppError(
        status_code=status.HTTP_409_CONFLICT,
        code="STATE_CONFLICT",
        message=message,
    )


def duplicate_resource(message: str) -> AppError:
    return AppError(
        status_code=status.HTTP_409_CONFLICT,
        code="DUPLICATE_RESOURCE",
        message=message,
    )


def file_too_large() -> AppError:
    return AppError(
        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        code="FILE_TOO_LARGE",
        message="The uploaded file exceeds the maximum allowed size.",
    )


def invalid_file_type(allowed: list[str]) -> AppError:
    return AppError(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        code="INVALID_FILE_TYPE",
        message=f"Unsupported file type. Allowed types: {', '.join(allowed)}.",
    )


def import_already_committed() -> AppError:
    return AppError(
        status_code=status.HTTP_409_CONFLICT,
        code="IMPORT_ALREADY_COMMITTED",
        message="This import batch has already been committed and cannot be changed.",
    )


# ---------------------------------------------------------------------------
# FastAPI exception handler for AppError
# ---------------------------------------------------------------------------

async def app_error_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, AppError):
        raise exc
    request_id = getattr(request.state, "request_id", "unknown")
    body: dict[str, Any] = {
        "error": {
            "code": exc.code,
            "message": exc.message,
        },
        "request_id": request_id,
    }
    if exc.details:
        body["error"]["details"] = exc.details
    return JSONResponse(status_code=exc.status_code, content=body, headers=exc.app_headers)
