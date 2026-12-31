# TrustSetu360 × JANVISHWAS — Remaining Blockers (Step 12)

**Date:** 2026-12-30 | **Production Verdict:** **`NO-GO`**

| ID | Blocker | Classification | Owner / Next Action |
|---|---|---|---|
| `B-01` | Governance decisions `D-01`–`D-22`, `PRD-D-05`, `PRD-D-16` pending | `BLOCKED_GOVERNANCE` | Formal project/product owner sign-offs |
| `B-02` | India-region staging host, TLS/WAF, KMS/S3 encryption at rest (`D-22`) | `BLOCKED_EXTERNAL` | Provision staging infrastructure (`>= 4 GB` RAM) |
| `B-03` | Live ClamAV daemon container (`clamav/clamav:1.4`) | `BLOCKED_EXTERNAL` | Launch on staging/CI host with `>= 4 GB` free RAM (`0.73 GB` free locally) |
| `B-04` | Live `docker build` for `services/api` & `apps/web` (`prod`) | `BLOCKED_RESOURCE` | Run on CI runner or staging host (`>= 4 GB` free RAM) |
| `B-05` | Privileged-role MFA (TOTP / WebAuthn) for `admin`/`reviewer`/`moderator` | `NOT_IMPLEMENTED` | Implement before production or external pilot with real NGO evidence |
| `B-06` | External government API keys / MoUs (NGO DARPAN, PFMS, FCRA, e-Anudaan, MCA CSR, API Setu, IATI subscription key) | `BLOCKED_EXTERNAL` | Obtain authorized credentials & data-sharing approvals |
| `B-07` | Consented real NGO OCR & anomaly evaluation datasets (`D-17`–`D-21`) | `BLOCKED_GOVERNANCE` | Required before promoting ProofExtract / AnomalyLab (`25.5%` recall) |
| `B-08` | Formal DPDP Act 2023 consent/grievance/retention legal review | `BLOCKED_GOVERNANCE` | Qualified legal counsel sign-off |
| `B-09` | Ruff style/test backlog (`1,559` advisories; `1,404` `E501`, `42` `S608` in `tests/`, `0` `S608` in `src/`) | `PARTIALLY_VERIFIED` | Incremental style cleanup; zero SQLi advisories in `src/` |
| `B-10` | Clean separate-machine reinstall & remote staging load test (`25+` workers, HTTP status histogram) | `NOT_RUN` | Execute on Step 13 pilot/staging machine |
