# TrustSetu360 × JANVISHWAS — Audit Logging & Monitoring Report (Step 11)

**Date:** 2026-12-30 | **Status:** **`VERIFIED`**

- **Correlation IDs:** `attach_request_id` middleware attaches `X-Request-ID` to every response (including `global_exception_handler` `500`s) and binds it to structured logs (`JsonLogFormatter` in production).
- **Append-Only Audit Trail:** `audit_events` captures login/logout/failures/lockouts, password changes/resets, profile edits, grants/receipts/expenditures, document uploads/downloads, review decisions, disclosure publication/retraction, admin actions, model integrity checks/rollbacks, and integrations. `DELETE` revoked from `trustsetu_app`.
- **Operational & AI Telemetry:** `get_operational_metrics()` records latency & failures (`database_readiness_failures`, `storage_failures`); `/api/v1/admin/ai-ops/metrics` exports bounded-cardinality Prometheus metrics (`PLATFORM_ADMIN` only).
- **Health & Readiness:** `/health` (`200`) and `/ready` (`200` when DB + MinIO healthy, `503` otherwise) never leak secrets, URLs, or storage keys.
