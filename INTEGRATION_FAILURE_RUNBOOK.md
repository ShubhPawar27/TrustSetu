# INTEGRATION_FAILURE_RUNBOOK.md — Operational Failure & Circuit-Breaker Playbook

## 1. Failure Modes & Deterministic Fallbacks

| Failure Mode | System Behavior | Operator / User Action |
|---|---|---|
| **Government Portal Unapproved (`NO_PUBLIC_API`, `ACCESS_PENDING`)** | Fails closed (`403`); sync blocked cleanly; no fake data returned. | Continue authorized manual `SourceRecord` + private evidence uploads. |
| **Upstream HTTP `429`/`502`/`503`/`504` or Network Timeout** | Safe idempotent `GET` retries up to `max_retries` (exponential backoff); bounded `502`/`503`/`504` returned; prior reviewed statuses preserved untouched. | Inspect sync error code in `/admin/integrations`; re-trigger later with new `idempotency_key` if needed. |
| **Circuit Breaker Open (`CIRCUIT_BREAKER_OPEN`)** | Trips after `INTEGRATION_CIRCUIT_FAILURE_THRESHOLD` (`3`) consecutive failures; rejects further calls for `INTEGRATION_CIRCUIT_COOLDOWN_SECONDS` (`120s`), then probes via `half_open`. | Verify upstream availability; Platform Admin may click `Reset Circuit` in `/admin/integrations` after confirming recovery. |
| **External Document Checksum / Magic Mismatch** | Rejects upload (`502`) before any MinIO or DB document persistence; orphans cleaned up safely. | Re-verify official document manually and upload directly through authorized NGO Documents workflow. |
| **Webhook Signature / Replay Error** | Logged in `integration_webhook_events` (`rejected_signature` -> `401` / replay -> `409`); no state mutation triggered. | Rotate webhook signing secret if repeated invalid signatures occur; audit source IPs. |
