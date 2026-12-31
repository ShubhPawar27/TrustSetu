# SECURITY ASSESSMENT — TrustSetu360 × JANVISHWAS (Phase 14)

**Date:** 2026-11-27 · **Scope:** Authentication, RBAC/RLS, Evidence Storage, Disclosure Isolation, Dependency Audit, & Honest Scanner Coverage (`T-14.5`)

---

## 1. Security Posture Summary & Executed Verification

| Control Area | Verification Evidence | Result |
|---|---|---|
| **Static Security Script (`scripts/security_check.py`)** | Executed post-fix across `280` tracked files: `.gitignore` hygiene, `.env.example` safe defaults, `SESSION_SECRET`/`CSRF_SIGNING_KEY` >=32 chars, CORS explicit origin allowlist, 0 secret pattern leaks, DB role `trustsetu_app` non-superuser/non-bypassrls checks, Phase 2 lockout/invite schema, audit payload redaction | **7/7 PASSED** |
| **PostgreSQL Row-Level Security & Least-Privilege Roles** | `trustsetu_app` (`NOBYPASSRLS`) verified across tenant tables, dual-mode `review_cases` / `review_events` RLS (`0008`), `public_snapshots` / `public_snapshot_items` RLS + immutability triggers (`0009`), `janvishwas_public` read-only role on `v_janvishwas_published_ngos` / `v_janvishwas_published_items` (`0010`), plus DR drill `rls_cross_tenant_rows = 0` | **VERIFIED** |
| **Authentication, CSRF & Brute-Force Lockout** | `HttpOnly` signed session cookie (`URLSafeTimedSerializer`, 8h TTL), CSRF header verification on unsafe routes, account lockout after `5` failed login attempts (`429 ACCOUNT_LOCKED`) | **VERIFIED** |
| **Private Evidence & SSRF / Active-Content Protections** | PDF/JPG/PNG magic bytes validated; active PDF `/JavaScript`/`/JS`/`/Launch`/`/RichMedia` rejected; `storage_key` omitted from all API & audit responses; SSRF guard on external URLs | **VERIFIED** |
| **Public Disclosure Privacy & Retraction Consistency** | Deny-by-default field allowlist + PII/PAN/Aadhaar/IFSC/storage regex scanner + `extra="forbid"` + `assert_no_private_fields()`; draft/retracted -> `404`; `Cache-Control: public, max-age=0, must-revalidate` + `ETag` + post-commit cache invalidation | **VERIFIED** |
| **Observability Secret Isolation (`/ready`, `RequestIdLogFilter`)** | Simulated `ObjectStorage` outage returns `503` without DB URLs, keys, buckets, or tracebacks (`test_phase14_observability_ready_metrics_prod_logging_and_failure_isolation`); `/api/v1/admin/metrics` rejects anonymous (`401`) and NGO roles (`403`) | **VERIFIED** |
| **Frontend Dependency Audit (`npm audit --json`)** | Executed against `apps/web/package-lock.json` | **9 advisories** (see §2) |

---

## 2. Frontend `npm audit` Findings (Observed Output)

Executed `npm audit --json` in `apps/web/`: **9 total vulnerabilities** (`5 moderate`, `2 high`, `2 critical`), breaking down as:

| Package | Severity | Scope | Direct? | Remediation Available |
|---|---|---|---|---|
| `vitest`, `tinypool`, `vite-node`, `@vitest/mocker`, `vite`, `esbuild` | `2 critical`, `1 high`, `3 moderate` | **Dev/Test tooling only** (not shipped in runtime `dist/` bundle) | `vitest`, `vite` direct; others transitive | Fix available via major dev toolchain upgrade |
| `zod` (`< 4.6.6`, `GHSA-mrhx-c7xc-m3w5`) | **High** | **Production bundle (`apps/web`)** | Yes | Fix available (`zod@4.x` upgrade requires breaking validation review) |
| `react-router-dom` / `react-router` (`6.0.0–7.17.0`, `GHSA-wrjc-x8rr-h8h6`, `GHSA-337j-9hxr-rhxg`) | **Moderate** | **Production bundle (`apps/web`)** | `react-router-dom` direct | Fix available (`react-router-dom@6.30+` / `7.x`) |

Per `AGENTS.md §5`, dependencies were not bulk-upgraded during Phase 14 stabilization; upgrading `zod` and `react-router-dom` must occur in an authorized pre-pilot dependency hardening PR with full regression re-testing.

---

## 3. Unavailable Static/Dynamic Security Scanners (Honest Status)

The following external tools were **not installed** in the local Windows workstation environment and therefore **NOT_RUN**:
- `semgrep` (SAST) — **NOT_RUN**
- `gitleaks` (Git history secret scanner) — **NOT_RUN**
- `pip-audit` (Python CVE vulnerability scanner against `services/api/requirements.lock`) — **NOT_RUN**
- `trivy` (Container image CVE scanner) — **NOT_RUN**
- `ruff.exe` (Windows Defender quarantined `.venv\Scripts\RUFF.EXE`) — **NOT_RUN locally** (kept configured in `.github/workflows/ci.yml` for Linux CI)

---

## 4. Known Residual Security Risks (Pre-Pilot Action Items)

1. **Malware Scanning Disabled in Dev (`MALWARE_SCAN_POLICY=disabled`):** Uploaded files record `scan_status='not_scanned'` locally. Real-data pilot launch MUST enable ClamAV and set `MALWARE_SCAN_POLICY=clamav_required` (`D-09`).
2. **Stateless Session Token Revocation & Password Reset Transport:** `URLSafeTimedSerializer` cookies cannot be revoked server-side prior to `SESSION_TTL_SECONDS=28800` expiry; `POST /auth/request-password-reset` persists a reset token without email transport or dedicated IP rate limiting in P0 (`D-03`, `D-15`).
3. **In-Memory Rate Limiters & Brute-Force Scope:** Login lockout is per-account (`failed_login_attempts >= 5`), and rate limiters across 5 modules are in-process only; horizontal scaling or edge DoS protection requires Redis/reverse-proxy rate limiting (`D-15`, `D-22`).
4. **Placeholder Dev Credentials:** `.env.example` and `docker-compose.yml` contain explicit dev placeholders (`local-access-key`, `local-secret-change-me`, `trustsetu` DB password); production hosting requires secret rotation, TLS termination, and trusted `TRUST_PROXY_HEADERS` ingress rules (`D-22`).
5. **External Penetration Test Pending:** Formal independent penetration testing has not yet been performed and is mandatory before real NGO or citizen data launch.
