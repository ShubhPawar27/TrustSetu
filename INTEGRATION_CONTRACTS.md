# INTEGRATION_CONTRACTS.md — Canonical External Schemas & API Routes

**Module:** `services/api/src/trustsetu/modules/integrations/`  
**Migration:** `0015_phase16_external_integrations.py`

## 1. Normalized Inbound Adapter Payload (`AdapterSyncPayload`)

| Field | Type | Validation / Invariants |
|---|---|---|
| `records_received` | `int` | Count returned by upstream adapter |
| `cursor_token` | `str | null` | Opaque pagination/incremental cursor |
| `response_sha256` | `str (64 hex)` | Computed SHA-256 of raw response bytes |
| `org_profiles[]` | `ExternalOrgProfileContract` | `external_record_id`, `external_identifier`, `legal_name`, `observed_at` |
| `grants[]` | `ExternalGrantContract` | `approved_amount_inr`: `Decimal >= 0` quantized to `0.01` (`NUMERIC(18,2)`) |
| `financial_observations[]` | `ExternalFinancialObservationContract` | `observed_amount_inr`: exact INR `Decimal(18,2)`; `record_kind` in `{grant_award, disbursement_observation}` |
| `document_notices[]` | `ExternalDocumentNoticeContract` | `mime_type` in `{application/pdf, image/jpeg, image/png}`; magic-byte & `expected_sha256` checked before MinIO storage |

## 2. REST API Endpoints (`/api/v1`)

### Platform Admin Governance (`/admin/integrations/*` — `PLATFORM_ADMIN` Only; Zero Private Ledger Access)
- `GET /admin/integrations/overview`: Discovery catalog, `D-16` governance flags, recent operational sync runs (counts/errors only), webhook log, notification outbox, telemetry.
- `GET /admin/integrations/providers`: Full catalog state.
- `PATCH /admin/integrations/providers/{provider_key}`: Update timeout/rate/notes/circuit reset or non-prod synthetic toggle; rejects enabling unapproved govt providers (`403`).
- `POST /admin/integrations/providers/{provider_key}/health-check`: Policy-gated bounded health probe.
- `GET /admin/integrations/metrics`: Bounded-cardinality Prometheus exposition (`text/plain`).
- `POST /admin/integrations/notifications/dispatch`: Test notification outbox (`local_capture` / fail-closed SMS).
- `POST /admin/integrations/providers/{provider_key}/webhooks/inbound`: Cryptographic HMAC-SHA256 webhook receiver with replay deduplication.

### Tenant-Scoped NGO & Scoped Reviewer (`/organizations/{org_id}/integrations/*`)
- `GET /organizations/{org_id}/integrations/providers` (`NGO_ADMIN`, `NGO_FINANCE`, scoped `REVIEWER`)
- `GET /organizations/{org_id}/integrations/references` & `POST .../references` (`NGO_ADMIN`, `NGO_FINANCE` write)
- `PATCH /organizations/{org_id}/integrations/references/{ref_id}/consent` (`consented` / `revoked`)
- `POST /organizations/{org_id}/integrations/sync` (Idempotent sync via `idempotency_key`)
- `GET /organizations/{org_id}/integrations/sync-runs` & `GET .../observations` (Grant-scoped filtered for Reviewers)
- `POST /organizations/{org_id}/integrations/observations/{observation_id}/review` (`acknowledged`, `disputed`, `reconciled`)
