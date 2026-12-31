# TrustSetu360 × JANVISHWAS — Remaining Security Blockers (Step 11)

**Date:** 2026-12-30

| ID | Blocker | Classification | Action Required |
|---|---|---|---|
| `SB-01` | Governance sign-offs `D-01`–`D-22`, `PRD-D-05`, `PRD-D-16` | `BLOCKED_GOVERNANCE` | Formal owner approvals |
| `SB-02` | Live ClamAV daemon container (`clamav/clamav:1.4`) | `BLOCKED_EXTERNAL` | Run on host with `>= 4 GB` free RAM (`0.80 GB` free locally) / staging (`D-22`) |
| `SB-03` | India-region staging host, TLS/WAF, KMS/S3 encryption at rest | `BLOCKED_EXTERNAL` | Infrastructure provisioning (`D-22`) |
| `SB-04` | Privileged-role MFA (TOTP / WebAuthn) | `NOT_IMPLEMENTED` | Schedule before production admin/reviewer launch |
| `SB-05` | Formal DPDP Act 2023 consent/grievance/retention legal review | `BLOCKED_GOVERNANCE` | Qualified legal counsel sign-off |
| `SB-06` | `ruff` baseline (`1,559` advisories, mostly `E501` line length + `42` `S608` inside tests) | `PARTIALLY_VERIFIED` | Incremental style cleanup |
