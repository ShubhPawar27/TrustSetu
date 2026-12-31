# INTEGRATION_MONITORING_AND_SLOS.md — Telemetry & Service Objectives

## 1. Bounded-Cardinality Telemetry (`/api/v1/admin/integrations/metrics`)

- `trustsetu_integration_sync_total{provider,operation,status}` (counter)
- `trustsetu_integration_latency_ms_avg{provider}` (gauge)
- `trustsetu_notification_outbox_total{channel,status}` (counter)

All Prometheus labels use strictly bounded enum/key strings; organization UUIDs, monetary amounts, secrets, and endpoint URLs are excluded.

## 2. Target Non-Production / Pilot Operational SLOs

| Indicator | Target Bound | Enforcement Mechanism |
|---|---|---|
| Outbound HTTP connect/read timeout | `<= 5,000 ms` default (cap `30,000 ms`) | `httpx.Timeout` per-provider |
| Max external payload size | `<= 2 MB` JSON / `10 MB` verified PDF/image | `INTEGRATION_MAX_RESPONSE_BYTES` / `MAX_UPLOAD_SIZE_BYTES` |
| Circuit-breaker trip threshold | `3` consecutive transport/5xx failures (`120s` cooldown) | Persistent `integration_providers.circuit_state` |
| Webhook clock-skew tolerance | `<= 300s` + unique `(provider_key, direction, delivery_id)` | `verify_webhook_signature` |
