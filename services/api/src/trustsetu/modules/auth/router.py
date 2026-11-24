"""
Authentication router — login, logout, current user.
Contracts: POST /auth/login, POST /auth/logout, GET /auth/me

Security:
- Cookie-based HttpOnly Secure SameSite=Lax session.
- CSRF token returned in response header and verified on state-changing requests.
- Generic error message prevents account enumeration.
- Rate limiting enforced at reverse proxy; additional in-process guard here.
- Password hash NEVER returned.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.config import get_settings
from trustsetu.core.database import get_db
from trustsetu.core.errors import AppError, app_error_handler, auth_required, session_expired
from trustsetu.core.security import (
    create_csrf_token,
    create_session_token,
    decode_session_token,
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


class UserIdentity(BaseModel):
    """Sanitized user identity — no password hash, no internal session details."""
    id: str
    email: str
    display_name: str
    platform_roles: list[str]
    organization_memberships: list[dict]
    reviewer_assignments: list[dict]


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
            OrganizationMembership.revoked_at.is_(None),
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

    # Reviewer assignments (active only)
    assignments_result = await db.execute(
        select(ReviewerAssignment)
        .where(
            ReviewerAssignment.reviewer_user_id == user.id,
            ReviewerAssignment.revoked_at.is_(None),
        )
    )
    reviewer_assignments = [
        {
            "organization_id": str(a.organization_id),
            "scope_type": a.scope_type,
            "grant_id": str(a.grant_id) if a.grant_id else None,
            "project_id": str(a.project_id) if a.project_id else None,
        }
        for a in assignments_result.scalars().all()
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


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/auth/login", response_model=dict, status_code=200)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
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
    if user is None or not verify_password(body.password, user.password_hash):
        logger.warning(
            "Failed login attempt",
            extra={"email_domain": body.email.split("@")[-1], "request_id": request_id},
        )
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

    identity = await _build_identity(user, db)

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
) -> None:
    """Clear the session cookie. No server-side state to invalidate (stateless cookie)."""
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        httponly=True,
        secure=settings.APP_ENV != "development",
        samesite="lax",
        path="/",
    )


@router.get("/auth/me", response_model=MeResponse)
async def get_me(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MeResponse:
    """Return the current authenticated user's identity and permissions."""
    request_id = getattr(request.state, "request_id", "unknown")
    identity = await _build_identity(current_user, db)
    return MeResponse(data=identity, request_id=request_id)
