# PHASE_17_READINESS.md — Production Deployment, CI/CD & Hardening Prerequisites

**Phase 16 Exit State -> Phase 17 Preparation**  
**Date:** 2026-12-02

## 1. Ready for Phase 17 Verification & Deployment Hardening

- Modular FastAPI monolith + PostgreSQL schema `0015` (`36` ORM tables, `2` public views) + MinIO private storage cleanly isolated behind RLS (`trustsetu_app`) and read-only citizen role (`janvishwas_public`).
- Clean-install DB bootstrap (`scripts/verify_clean_install.py`) and Backup/Restore DR drill (`scripts/backup_platform.py`, `scripts/restore_platform.py`).
- External integrations fail closed in production (`EXTERNAL_INTEGRATIONS_ENABLED=false`, `SYNTHETIC_BLOCKED_IN_PRODUCTION`).
- Prometheus telemetry endpoints exposed for Platform Ops (`/api/v1/admin/ai-ops/metrics`, `/api/v1/admin/integrations/metrics`).

## 2. Explicit Scope & Cutover Gates Carried Into Phase 17

| Item | Status | Phase 17 Target |
|---|---|---|
| Production PostgreSQL / MinIO / TLS / Reverse Proxy / Secret Manager | Pending Phase 17 infra build | Containerized HTTPS deployment + backup cron + secret rotation |
| Real Government Connectors (`D-16`) | Pending institutional MoU & keys | Remain disabled unless `D-16` approved + Partner credentials mounted |
| Production AI (`D-17`–`D-22`) | Pending PO/Legal/Evaluation (`NO-GO`) | Keep `AI_PROVIDER=disabled`, `auto_retrain=false`, `auto_promote=false` |
| Security VAPT / Safe-to-Host & STQC Readiness | Pending independent audit | Complete security headers, rate limits, CI/CD & penetration verification in Phase 17 |
