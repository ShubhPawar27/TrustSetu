# LEGAL_COMPLIANCE_SUMMARY.md — Privacy, Cybersecurity & Regulatory Alignment

**Project:** TrustSetu360 × JANVISHWAS  
**Date:** 2026-12-02  
**Official References Verified:** `meity.gov.in`, `cert-in.org.in`, `india.gov.in`

## 1. Digital Personal Data Protection (DPDP) Act, 2023 Alignment

| Mandate | Technical Implementation in TrustSetu360 |
|---|---|
| **Purpose Limitation & Data Minimization** | `sanitize_external_summary_dict` & `scrub_text_pii` strip raw PAN (`[A-Z]{5}\d{4}[A-Z]`), 12-digit Aadhaar-like sequences, bank IFSC codes, account numbers, and secrets before storing external observation summaries or logs. |
| **Notice & Explicit Consent** | `organization_external_references.consent_status` tracks explicit `consented` / `revoked` state with `consent_granted_by` and `consent_granted_at`; OAuth-consent integrations fail closed (`ORGANIZATION_CONSENT_REQUIRED`) unless consent is active. |
| **Security Safeguards** | Private object storage (MinIO/S3, no `storage_key` disclosure), PostgreSQL strict RLS (`FORCE ROW LEVEL SECURITY`) with fail-closed `app.current_org_id`, SSRF + DNS rebinding protection, HMAC-SHA256 webhook verification, and recursive audit redaction. |
| **Public Disclosure Boundary** | Public JANVISHWAS views and snapshots project exclusively moderator-approved metadata (`public_snapshots` / `public_snapshot_items`), never raw private ledgers, draft observations, or internal reviewer notes (`assert_no_private_fields`). |

## 2. CERT-In Directions (2022, under IT Act §70B(4)) Alignment

- **Synchronized UTC Timestamps:** All `integration_sync_runs`, `integration_webhook_events`, `notification_outbox`, `external_source_observations`, and `audit_events` persist timezone-aware UTC timestamps (`TIMESTAMPTZ`). Deployment hosts must bind NTP synchronization (`time.nplindia.org` / NIST).
- **Tamper-Resistant Audit & Log Retention:** `audit_events`, `integration_sync_runs`, `integration_webhook_events`, `external_source_observations`, and `notification_outbox` revoke `DELETE` and `TRUNCATE` privileges for runtime DB role `trustsetu_app` to support >= 185-day log retention compliance once hosted cleanly.
- **6-Hour Incident Reporting Preparedness:** Operational telemetry (`/api/v1/admin/integrations/metrics`), structured request IDs, and circuit-breaker alerts provide rapid detection of upstream security/availability anomalies.

## 3. GIGW 3.0 & WCAG 2.1 AA Alignment

- Accessible status labels (`SourceBadge`, `SourceStatusLabel`) clearly communicate provenance distinctions (`NGO submitted`, `External source observed`, `API retrieved`, `Reviewed for consistency`) with non-color text indicators and explicit error/empty states.
- Production cutover requires formal independent VAPT / Safe-to-Host clearance and designation of a Web Information Manager (WIM) prior to government hosting.
