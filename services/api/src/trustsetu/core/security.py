"""
Password hashing and session token utilities.

Security rules:
- Use bcrypt via passlib; never store plaintext passwords.
- Session tokens are signed with ItsDangerous; never trust unsigned values.
- CSRF tokens are separate signed values.
- Never log or return password hashes.
"""

import secrets
from datetime import datetime, timezone

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from passlib.context import CryptContext

from trustsetu.core.config import get_settings

settings = get_settings()

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

_session_serializer = URLSafeTimedSerializer(
    secret_key=settings.SESSION_SECRET,
    salt="session",
)

_csrf_serializer = URLSafeTimedSerializer(
    secret_key=settings.CSRF_SIGNING_KEY,
    salt="csrf",
)


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

def hash_password(plaintext: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return _pwd_context.hash(plaintext)


def verify_password(plaintext: str, hashed: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return _pwd_context.verify(plaintext, hashed)


# ---------------------------------------------------------------------------
# Session tokens
# ---------------------------------------------------------------------------

def create_session_token(user_id: str) -> str:
    """Create a signed session token for the given user ID."""
    return _session_serializer.dumps({"uid": user_id, "iat": datetime.now(tz=timezone.utc).isoformat()})


def decode_session_token(token: str) -> str | None:
    """
    Decode and verify a session token.
    Returns the user_id string, or None if invalid or expired.
    Never raises; always returns None on failure.
    """
    try:
        data = _session_serializer.loads(token, max_age=settings.SESSION_TTL_SECONDS)
        return str(data["uid"])
    except (SignatureExpired, BadSignature, KeyError, Exception):
        return None


# ---------------------------------------------------------------------------
# CSRF tokens
# ---------------------------------------------------------------------------

def create_csrf_token(session_token: str) -> str:
    """Create a CSRF token tied to the session."""
    return _csrf_serializer.dumps({"session": session_token[:16]})


def verify_csrf_token(csrf_token: str, session_token: str) -> bool:
    """Verify a CSRF token matches the session."""
    try:
        data = _csrf_serializer.loads(csrf_token, max_age=settings.SESSION_TTL_SECONDS)
        return data.get("session") == session_token[:16]
    except (SignatureExpired, BadSignature, Exception):
        return False


def generate_secure_token(nbytes: int = 32) -> str:
    """Generate a URL-safe random token (for idempotency keys etc.)."""
    return secrets.token_urlsafe(nbytes)
