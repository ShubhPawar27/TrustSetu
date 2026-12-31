# TrustSetu360 × JANVISHWAS — Authentication Security (Step 11)

**Date:** 2026-12-30 | **Status:** **`VERIFIED`** *(optional privileged-role MFA: `NOT_IMPLEMENTED`)*

- **Password Hashing:** `passlib` `CryptContext(schemes=["bcrypt"], deprecated="auto")`; plaintext passwords never stored or logged (`services/api/src/trustsetu/core/security.py`).
- **Session Management:** Signed `URLSafeTimedSerializer` (`salt="session"`), `SESSION_TTL_SECONDS=28800` (`8h`), `HttpOnly`, `SameSite=Lax`, `Secure` in non-dev environments.
- **CSRF Protection:** Separate `CSRF_SIGNING_KEY` (`salt="csrf"`) bound to session token prefix, enforced via middleware on all cookie-authenticated mutations (`POST`/`PATCH`/`PUT`/`DELETE`).
- **Brute-Force & Enumeration Protection:** Generic `INVALID_CREDENTIALS_MSG`, 5 failed logins → 15-minute lockout (`ACCOUNT_LOCKED` `429`), constant-style failure path, audit events (`user.login`, `user.login_failed`, `user.logout`, `user.password_changed`, `user.password_reset_requested`, `user.password_reset`).
- **Password Reset:** `generate_secure_token(32)`, single-use, `2h` expiry.
- **MFA Status:** Optional TOTP/WebAuthn MFA for `PLATFORM_ADMIN` / `PUBLICATION_MODERATOR` / reviewers is **`NOT_IMPLEMENTED`** (recommended Step 12+ hardening before production launch).
