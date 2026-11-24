"""Unit tests for structured API error responses."""

from fastapi import status
from trustsetu.core.errors import (
    AppError,
    access_denied,
    auth_required,
    duplicate_resource,
    file_too_large,
    import_already_committed,
    invalid_file_type,
    not_found,
    session_expired,
    state_conflict,
    validation_error,
)


def test_error_attributes():
    err = not_found("Organization")
    assert err.status_code == status.HTTP_404_NOT_FOUND
    assert err.code == "RESOURCE_NOT_FOUND"
    assert "Organization not found" in err.message


def test_auth_errors():
    err = auth_required()
    assert err.status_code == status.HTTP_401_UNAUTHORIZED
    assert err.code == "AUTH_REQUIRED"

    err2 = session_expired()
    assert err2.status_code == status.HTTP_401_UNAUTHORIZED
    assert err2.code == "SESSION_EXPIRED"


def test_access_denied():
    err = access_denied("Custom denial reason")
    assert err.status_code == status.HTTP_403_FORBIDDEN
    assert err.code == "ACCESS_DENIED"
    assert err.message == "Custom denial reason"


def test_validation_error():
    details = [{"field": "amount", "code": "INVALID_AMOUNT", "message": "Must be > 0"}]
    err = validation_error(details)
    assert err.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert err.code == "VALIDATION_ERROR"
    assert err.details == details


def test_conflict_errors():
    err = state_conflict("Already in progress")
    assert err.status_code == status.HTTP_409_CONFLICT
    assert err.code == "STATE_CONFLICT"

    err_dup = duplicate_resource("Record exists")
    assert err_dup.status_code == status.HTTP_409_CONFLICT
    assert err_dup.code == "DUPLICATE_RESOURCE"

    err_imp = import_already_committed()
    assert err_imp.status_code == status.HTTP_409_CONFLICT
    assert err_imp.code == "IMPORT_ALREADY_COMMITTED"


def test_file_upload_errors():
    err = file_too_large()
    assert err.status_code == status.HTTP_413_CONTENT_TOO_LARGE
    assert err.code == "FILE_TOO_LARGE"

    err_type = invalid_file_type(["application/pdf", "image/png"])
    assert err_type.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    assert err_type.code == "INVALID_FILE_TYPE"
    assert "application/pdf" in err_type.message
