# INTEGRATION_ARCHITECTURE.md — TrustSetu360 × JANVISHWAS (Phase 16)

**Version:** 1.0 · **Date:** 2026-12-02 · **Status:** Implemented (Offline / Synthetic Contract Verified; Live Govt Providers Gated on `D-16`)

## 1. Architectural Pattern: Modular Policy-Enforced Integration Subsystem

Rather than building standalone external integration microservices, TrustSetu360 embeds a clean domain module under `services/api/src/trustsetu/modules/integrations/` communicating with core PostgreSQL/MinIO/Audit/Disclosure layers through transactional internal service calls:

```mermaid
flowchart TB
    UI[Admin Integration Ops & NGO/Reviewer Sources UI] -->|HTTPS + Session/CSRF| API[integrations/router.py]
    API --> POLICY[policies/engine.py - Fail-Closed D-16 / Consent / Circuit / Rate]
    POLICY --> ADAPTER[providers/adapters.py - FailClosedGovt / SyntheticGov]
    ADAPTER --> HTTP[clients/http_client.py + security/ssrf.py]
    HTTP -. Synthetic loopback ONLY in non-prod .-> MOCK[Synthetic HTTP Contract Server]
    ADAPTER --> VALID[validation/external_validator.py - Decimal / Magic / PII Scrub]
    VALID --> MATCH[matching/reconciler.py - Org & GrantTrace Compare Read-Only]
    MATCH --> SYNC[synchronization/service.py]
    SYNC --> DB[(PostgreSQL RLS Tables: 0015)]
    SYNC --> MINIO[(Private MinIO Storage)]
    API --> WH[security/webhooks.py - HMAC-SHA256 + Replay Guard]
    SYNC --> NOTIF[notifications/service.py - Outbox / Local Capture / SMS Disabled]
```

## 2. Subpackage Ownership

| Subpackage | Responsibility |
|---|---|
| `contracts/` | Pydantic DTO contracts (`ExternalOrgProfileContract`, `ExternalGrantContract`, `ExternalFinancialObservationContract`, `ExternalDocumentNoticeContract`, `AdapterSyncPayload`) |
| `providers/` | Official discovery catalog (`DEFAULT_PROVIDER_CATALOG`) + `FailClosedGovernmentAdapter` + `SyntheticGovAdapter` |
| `authentication/` | `ENV:<KEY>` secret ref resolution (`resolve_secret_reference`) & header/URL masking (`mask_url_credentials`) |
| `policies/` | Fail-closed Policy Engine (`evaluate_provider_execution`), `D-16` block, prod synthetic ban, consent, circuit cooldown, sliding rate limit |
| `clients/` | Bounded `httpx.AsyncClient` (`follow_redirects=False`, TLS `verify=True`, response byte cap, idempotent GET backoff, circuit state recorder) |
| `security/` | DNS-rebinding/SSRF guard (`validate_outbound_url`) + HMAC-SHA256 webhook verifier (`verify_webhook_signature`) |
| `validation/` | Schema validator, PAN/Aadhaar/IFSC/bank-key PII scrubbing, PDF/image magic-byte & SHA-256 verification |
| `matching/` | Deterministic entity matching & read-only `Decimal` comparison vs authoritative `grants` / `funding_receipts` |
| `provenance/` | Reference format advisories (`ngo_darpan`, `fcra_online`, `mca21`) & `SourceRecord` creation (`API_RETRIEVED`) |
| `synchronization/` | Idempotent concurrency-locked (`SELECT ... FOR UPDATE`) transaction coordinator with observation supersession |
| `notifications/` | Persistent `notification_outbox` supporting `local_capture`, SMTP hook, and disabled fail-closed SMS gate |
| `monitoring/` | Bounded-cardinality Prometheus exposition & in-process integration telemetry |

## 3. Authoritative Financial Boundary

External financial observations (`external_source_observations`) **never** insert, update, or delete authoritative rows in `grants`, `funding_receipts`, `budget_allocations`, or `expenditures`. Variances are surfaced to authorized NGO/Reviewer actors for human confirmation (`human_review_status`).
