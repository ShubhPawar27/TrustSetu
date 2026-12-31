# PHASE_17_SECURITY_READINESS.md — Pre-Deployment Security Hardening Checklist

**Phase:** 16 -> 17 Handover  
**Date:** 2026-12-02

- **Authentication & Sessions:** `HttpOnly` session cookies (`ts360_session`), CSRF HMAC token protection (`X-CSRF-Token`), brute-force lockout, minimum 32-char `SESSION_SECRET` and `CSRF_SIGNING_KEY` enforced by Pydantic config validator.
- **Authorization & Isolation:** 6 distinct roles (`NGO_ADMIN`, `NGO_FINANCE`, `REVIEWER`, `PUBLICATION_MODERATOR`, `PLATFORM_ADMIN`, `ANONYMOUS`) + strict PostgreSQL `FORCE ROW LEVEL SECURITY` (`trustsetu_app`) + explicit `404` cross-org concealment + `Platform Admin != private ledger admin`.
- **Integration Security Controls (Phase 16):**
  - HTTPS-only outbound policy outside synthetic local loopback; DNS-rebinding & metadata IP blocking (`169.254.169.254`).
  - `follow_redirects=False`, TLS `verify=True`, bounded timeouts and byte limits (`2 MB`), `circuit_state` fault isolation.
  - Zero DB plaintext secret storage (`ENV:<KEY>` references + audit payload/URL credential masking).
  - Constant-time HMAC-SHA256 webhook verification with `300s` clock-skew + delivery-ID deduplication.
- **Pending Production Hardening (Phase 17):** External TLS termination, host firewall/egress allowlisting, NTP clock sync (`CERT-In 2022`), ClamAV malware scanner activation (`MALWARE_SCAN_POLICY=clamav_required`), and formal third-party VAPT / GIGW 3.0 audit.
