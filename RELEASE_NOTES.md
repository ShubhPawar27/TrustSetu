# TrustSetu360 × JANVISHWAS — Pre-Pilot Release Notes (`v0.1.0`)

**Date:** 2026-12-30 | **Stage:** Pre-Pilot Release Candidate (**Production Verdict: `NO-GO`** pending `D-01`–`D-22`, `PRD-D-05`, `PRD-D-16`)

## Included & Verified
- Core NGO Accountability, GrantTrace deterministic reconciliation (`RULE-01`–`RULE-10`), Reviewer Workflows, Disclosures & Moderation, and `JANVISHWAS` Public Transparency Portal (`NYAYASETU` excluded).
- Alembic `0020` PostgreSQL `16` schema (`46` business tables, `33` RLS tables, `trustsetu_app` least-privilege role).
- `commitment_unavailable` display across backend, UI, and CSV exports; currency-aware synthetic seed fix; read-only `source_records` uniqueness audit.
- Hardened universal ingestion malware scanning (`CSV/XLSX/XML/JSON`), ProofExtract pre-inference scan gate, API `Permissions-Policy`/`COOP`/prod `HSTS`, Nginx `CSP`, pinned `clamav/clamav:1.4` & staging Compose blueprints.
- Local AI/ML modules (`ProofExtract 15.7`, `AskJANVISHWAS EN/HI/MR 8/8 probes`, `ExplainMyAlert 15.3`, `AnomalyLab` offline research `exp_15_5_001` / `exp_15_7_002`).
- Complete Windows PowerShell 5.1 lifecycle scripts (`setup`, `start`, `stop`, `restart`, `check-health`, `verify-installation`, `backup`, `restore`, `run-tests`, `verify-models`).

## Known Limitations
- Production AI & external gov APIs remain fail-closed (`AI_PROVIDER=disabled`).
- Live ClamAV daemon requires `>= 4 GB` free RAM (not started on local `8 GB` host).
- Privileged-role MFA (`TOTP`/`WebAuthn`) is not yet implemented.
- Real consented NGO OCR/anomaly evaluation sets remain unavailable (`D-17`–`D-21`).
