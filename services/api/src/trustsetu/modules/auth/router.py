"""
Authentication router — login, logout, current user, password management.
Contracts: POST /auth/login, POST /auth/logout, GET /auth/me,
           POST /auth/change-password, POST /auth/request-password-reset,
           POST /auth/reset-password

Security:
- Cookie-based HttpOnly Secure SameSite=Lax session.
- CSRF token returned in response header and verified on state-changing requests.
- Generic error message prevents account enumeration.
- Brute-force protection: 5 failures → account locked for 15 minutes.
- Password hash NEVER returned.
- All auth events recorded in audit_events.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import get_settings
from trustsetu.core.database import get_db
from trustsetu.core.errors import AppError, auth_required, session_expired
from trustsetu.core.permissions import active_membership_filters
from trustsetu.core.security import (
    create_csrf_token,
    create_session_token,
    decode_session_token,
    generate_secure_token,
    hash_password,
    verify_password,
)
from trustsetu.models.identity import (
    Organization,
    OrganizationMembership,
    PlatformRole,
    ReviewerAssignment,
    User,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Authentication"])
settings = get_settings()

INVALID_CREDENTIALS_MSG = (
    "The email address or password is incorrect. Please check and try again."
)
ACCOUNT_LOCKED_MSG = (
    "This account has been temporarily locked due to multiple failed sign-in attempts. "
    "Please try again later or reset your password."
)

# Brute-force settings
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15
PASSWORD_RESET_TTL_HOURS = 2


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def _password_nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Password must not be empty.")
        return v


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _strong_password(cls, v: str) -> str:
        if len(v) < 10:
            raise ValueError("New password must be at least 10 characters.")
        return v


class RequestPasswordResetRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _strong_password(cls, v: str) -> str:
        if len(v) < 10:
            raise ValueError("New password must be at least 10 characters.")
        return v


class UserIdentity(BaseModel):
    """Sanitized user identity — no password hash, no internal session details."""
    id: str
    email: str
    display_name: str
    platform_roles: list[str]
    organization_memberships: list[dict[str, Any]]
    reviewer_assignments: list[dict[str, Any]]


class MeResponse(BaseModel):
    data: UserIdentity
    request_id: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _build_identity(user: User, db: AsyncSession) -> UserIdentity:
    """Build a sanitized identity response for the current user."""
    # Platform roles (active only)
    roles_result = await db.execute(
        select(PlatformRole)
        .where(PlatformRole.user_id == user.id, PlatformRole.revoked_at.is_(None))
    )
    platform_roles = [r.role for r in roles_result.scalars().all()]

    # Organization memberships (active only)
    memberships_result = await db.execute(
        select(OrganizationMembership, Organization)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id == user.id,
            *active_membership_filters(),
        )
    )
    org_memberships = [
        {
            "organization_id": str(m.organization_id),
            "organization_name": org.name,
            "role": m.role,
        }
        for m, org in memberships_result.all()
    ]

    # Reviewer assignments (active only) with resolved names (never raw truncated IDs)
    assignments_result = await db.execute(
        select(ReviewerAssignment)
        .where(
            ReviewerAssignment.reviewer_user_id == user.id,
            ReviewerAssignment.revoked_at.is_(None),
        )
    )
    assignments = list(assignments_result.scalars().all())
    org_name_map: dict[UUID, str] = {}
    grant_name_map: dict[UUID, str] = {}
    project_name_map: dict[UUID, str] = {}
    if assignments:
        from trustsetu.models.finance import Grant, Project

        org_ids = {a.organization_id for a in assignments}
        grant_ids = {a.grant_id for a in assignments if a.grant_id is not None}
        project_ids = {a.project_id for a in assignments if a.project_id is not None}
        if org_ids:
            org_rows = (
                await db.execute(select(Organization.id, Organization.name).where(Organization.id.in_(org_ids)))
            ).all()
            org_name_map = dict(org_rows)
        if grant_ids:
            grant_rows = (
                await db.execute(select(Grant.id, Grant.grant_name).where(Grant.id.in_(grant_ids)))
            ).all()
            grant_name_map = dict(grant_rows)
        if project_ids:
            proj_rows = (
                await db.execute(select(Project.id, Project.name).where(Project.id.in_(project_ids)))
            ).all()
            project_name_map = dict(proj_rows)

    reviewer_assignments = [
        {
            "organization_id": str(a.organization_id),
            "organization_name": org_name_map.get(a.organization_id, "Assigned Organization"),
            "scope_type": a.scope_type,
            "grant_id": str(a.grant_id) if a.grant_id else None,
            "grant_name": grant_name_map.get(a.grant_id) if a.grant_id else None,
            "project_id": str(a.project_id) if a.project_id else None,
            "project_name": project_name_map.get(a.project_id) if a.project_id else None,
        }
        for a in assignments
    ]

    return UserIdentity(
        id=str(user.id),
        email=str(user.email),
        display_name=user.display_name,
        platform_roles=platform_roles,
        organization_memberships=org_memberships,
        reviewer_assignments=reviewer_assignments,
    )


async def get_current_user(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """
    FastAPI dependency: resolve and return the authenticated user.
    Raises 401 if session is missing, invalid or expired.
    """
    session_cookie = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not session_cookie:
        raise auth_required()

    user_id = decode_session_token(session_cookie)
    if not user_id:
        raise session_expired()

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or user.status != "active":
        raise auth_required()

    return user


def _is_account_locked(user: User) -> bool:
    """Check whether the account is currently locked due to failed attempts."""
    if user.locked_until is None:
        return False
    now = datetime.now(tz=UTC)
    locked_until = user.locked_until
    if locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=UTC)
    return now < locked_until


async def _record_failed_login(user: User, db: AsyncSession, request_id: str) -> None:
    """Increment failed attempts; lock account after MAX_FAILED_ATTEMPTS."""
    user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
    user.updated_at = datetime.now(tz=UTC)
    if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
        user.locked_until = datetime.now(tz=UTC) + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
        logger.warning(
            "Account locked due to failed attempts",
            extra={"user_id": str(user.id), "request_id": request_id},
        )
    db.add(user)
    await record_audit_event(
        db,
        event_type="user.login_failed",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=None,
        change_summary={
            "failed_login_attempts": user.failed_login_attempts,
            "locked": user.failed_login_attempts >= MAX_FAILED_ATTEMPTS,
        },
        request_id=request_id,
    )


async def _clear_failed_login(user: User, db: AsyncSession, request_id: str) -> None:
    """Clear failed login attempts and lockout on successful auth."""
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = datetime.now(tz=UTC)
    user.updated_at = datetime.now(tz=UTC)
    db.add(user)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/auth/login", response_model=dict, status_code=200)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Verify credentials and issue a session cookie.
    Returns sanitized identity and sets HttpOnly session cookie.
    Generic error message prevents account enumeration.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    # Look up user by email (CITEXT comparison is case-insensitive)
    result = await db.execute(
        select(User).where(User.email == body.email.lower())
    )
    user = result.scalar_one_or_none()

    # Constant-time failure path — same message regardless of whether email exists
    if user is None:
        logger.warning(
            "Failed login — no such user",
            extra={"email_domain": body.email.split("@")[-1], "request_id": request_id},
        )
        raise AppError(
            status_code=401,
            code="INVALID_CREDENTIALS",
            message=INVALID_CREDENTIALS_MSG,
        )

    # Check lockout first (before bcrypt to avoid timing oracle)
    if _is_account_locked(user):
        raise AppError(
            status_code=429,
            code="ACCOUNT_LOCKED",
            message=ACCOUNT_LOCKED_MSG,
        )

    if not verify_password(body.password, user.password_hash):
        await _record_failed_login(user, db, request_id)
        await db.commit()
        raise AppError(
            status_code=401,
            code="INVALID_CREDENTIALS",
            message=INVALID_CREDENTIALS_MSG,
        )

    if user.status != "active":
        raise AppError(
            status_code=401,
            code="INVALID_CREDENTIALS",
            message=INVALID_CREDENTIALS_MSG,
        )

    await _clear_failed_login(user, db, request_id)

    session_token = create_session_token(str(user.id))
    csrf_token = create_csrf_token(session_token)

    # Set session cookie — HttpOnly Secure SameSite=Lax
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=session_token,
        httponly=True,
        secure=settings.APP_ENV != "development",
        samesite="lax",
        max_age=settings.SESSION_TTL_SECONDS,
        path="/",
    )

    # Return CSRF token in header (not in body — SPA reads from header)
    response.headers["X-CSRF-Token"] = csrf_token

    await record_audit_event(
        db,
        event_type="user.login",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        request_id=request_id,
    )

    identity = await _build_identity(user, db)
    await db.commit()

    logger.info(
        "User signed in",
        extra={"user_id": str(user.id), "request_id": request_id},
    )

    return {
        "data": identity.model_dump(),
        "request_id": request_id,
    }


@router.post("/auth/logout", status_code=204)
async def logout(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Clear the session cookie and record audit event if user is authenticated."""
    request_id = getattr(request.state, "request_id", "unknown")
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        httponly=True,
        secure=settings.APP_ENV != "development",
        samesite="lax",
        path="/",
    )

    session_cookie = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if session_cookie:
        user_id = decode_session_token(session_cookie)
        if user_id:
            try:
                user_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
                await record_audit_event(
                    db,
                    event_type="user.logout",
                    entity_type="user",
                    entity_id=user_uuid,
                    actor_user_id=user_uuid,
                    request_id=request_id,
                )
                await db.commit()
            except Exception as exc:
                logger.warning(
                    "Failed to record logout audit event",
                    extra={"request_id": request_id, "error_type": type(exc).__name__},
                )


@router.get("/auth/me", response_model=MeResponse)
async def get_me(
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MeResponse:
    """Return the current authenticated user's identity and permissions."""
    request_id = getattr(request.state, "request_id", "unknown")
    session_cookie = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if session_cookie:
        response.headers["X-CSRF-Token"] = create_csrf_token(session_cookie)
    identity = await _build_identity(current_user, db)
    return MeResponse(data=identity, request_id=request_id)


@router.post("/auth/change-password", status_code=200)
async def change_password(
    body: ChangePasswordRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Change the authenticated user's own password.
    Requires the current password to prevent session hijacking.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    if not verify_password(body.current_password, current_user.password_hash):
        raise AppError(
            status_code=400,
            code="INVALID_CURRENT_PASSWORD",
            message="The current password is incorrect.",
        )

    current_user.password_hash = hash_password(body.new_password)
    current_user.updated_at = datetime.now(tz=UTC)
    # Invalidate any pending reset token
    current_user.password_reset_token = None
    current_user.password_reset_expires = None
    db.add(current_user)

    await record_audit_event(
        db,
        event_type="user.password_changed",
        entity_type="user",
        entity_id=current_user.id,
        actor_user_id=current_user.id,
        request_id=request_id,
    )
    await db.commit()

    logger.info("Password changed", extra={"user_id": str(current_user.id)})
    return {"message": "Password changed successfully.", "request_id": request_id}


@router.post("/auth/request-password-reset", status_code=200)
async def request_password_reset(
    body: RequestPasswordResetRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Generate a password reset token.
    Always returns the same response to prevent account enumeration.
    Token is stored server-side; in production it would be emailed.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    result = await db.execute(
        select(User).where(User.email == body.email.lower())
    )
    user = result.scalar_one_or_none()

    # Always return success to prevent enumeration
    if user is not None and user.status == "active":
        token = generate_secure_token(32)
        user.password_reset_token = token
        user.password_reset_expires = datetime.now(tz=UTC) + timedelta(hours=PASSWORD_RESET_TTL_HOURS)
        user.updated_at = datetime.now(tz=UTC)
        db.add(user)

        await record_audit_event(
            db,
            event_type="user.password_reset_requested",
            entity_type="user",
            entity_id=user.id,
            actor_user_id=None,
            request_id=request_id,
        )
        await db.commit()
        logger.info(
            "Password reset token generated",
            extra={"user_id": str(user.id), "request_id": request_id},
        )

    return {
        "message": "If this email address is registered and active, a reset link has been sent.",
        "request_id": request_id,
    }


@router.post("/auth/reset-password", status_code=200)
async def reset_password(
    body: ResetPasswordRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Reset password using a valid, unexpired reset token.
    Token is consumed on use (single-use).
    """
    request_id = getattr(request.state, "request_id", "unknown")

    result = await db.execute(
        select(User).where(User.password_reset_token == body.token)
    )
    user = result.scalar_one_or_none()

    invalid_msg = "This reset link is invalid or has expired. Please request a new one."

    if user is None:
        raise AppError(status_code=400, code="INVALID_RESET_TOKEN", message=invalid_msg)

    now = datetime.now(tz=UTC)
    expires = user.password_reset_expires
    if expires is None:
        raise AppError(status_code=400, code="INVALID_RESET_TOKEN", message=invalid_msg)
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if now > expires:
        raise AppError(status_code=400, code="INVALID_RESET_TOKEN", message=invalid_msg)

    user.password_hash = hash_password(body.new_password)
    user.password_reset_token = None
    user.password_reset_expires = None
    user.failed_login_attempts = 0
    user.locked_until = None
    user.updated_at = now
    db.add(user)

    await record_audit_event(
        db,
        event_type="user.password_reset",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=None,
        request_id=request_id,
    )
    await db.commit()

    logger.info("Password reset completed", extra={"user_id": str(user.id)})
    return {"message": "Password has been reset successfully.", "request_id": request_id}
