# PUBLICATION_PRIVACY_ASSESSMENT.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Phase:** 12 Security & Privacy Controls

---

## 1. Threat Model & Mitigations

| Threat / Failure Mode | Defense-in-Depth Control | Verification Evidence |
|---|---|---|
| Unapproved draft, returned, or retracted snapshot exposed publicly | Dual-mode RLS (`public_snapshots_isolation` + `public_snapshot_items_isolation` allowing anonymous access strictly when `status = 'published'`); `/public/ngos*` filters `status = 'published'`; `approve` commits before cache invalidation | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract` (AT-13/AT-14), `test_postgresql_rls_immutability_triggers_and_revoke_delete` |
| Private NGO ledger details, draft expenditures, contact emails, or object storage keys leaked in public profiles | `public_field_policy.py` deny-by-default allowlists (`ALLOWED_PUBLIC_ORG_FIELDS`, `ALLOWED_ITEM_TYPES`); `_RESTRICTED_PATTERNS` blocks PAN, Aadhaar, IFSC, bank accounts, `storage_key`, presigned URLs, and internal notes; `PublicSnapshotPreview` & `janvishwas/router.py` read exclusively from `public_snapshots`/`public_snapshot_items` | `test_disclosure_policy_and_state.py`, `test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards` |
| Moderator inspecting private NGO vouchers, raw ledger, or storage blobs | Moderator routes (`/moderation/disclosures*`) query only `public_snapshots` / `public_snapshot_items` / `organizations.name`; `PUBLICATION_MODERATOR` receives `404` on `/organizations/{org_id}/expenditures`, `/documents`, and `/disclosures` | `test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards` |
| False verification claims / status escalation / quarantined evidence provenance | `provenance.py` requires same-org `SourceRecord` (`source_records_org_id_uq`), blocks quarantined `DocumentVersion`, blocks escalating `NGO_SUBMITTED` → `REVIEWED_FOR_CONSISTENCY`, and freezes provenance fields onto `public_snapshot_items` | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract` |
| SSRF or MinIO presigned URL exfiltration via `public_source_url` | `validate_public_source_url` enforces `http(s)://`, rejects credentials, `localhost`, `.local`/`.internal`, private/link-local IPs, and `X-Amz-*` query params | `test_disclosure_policy_and_state.py`, `test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards` |
| Unauthorized financial exaggeration or zero/missing conflation | `validation.py` calls `accounting/calculations.py` (`Decimal` exact math excluding `draft` expenditures); blocks amounts exceeding verified totals and requires `disclosure_availability` text instead of `0` when spend is absent | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract`, `test_phase12_rbac_cross_tenant_privacy_ssrf_and_financial_guards` |
| Stale cache serving retracted or superseded public profile | Private/moderation routes emit `Cache-Control: private, no-store, max-age=0`; public routes cache projected DTOs with 30s bounded TTL and call synchronous `invalidate_public_profile_cache(org_id)` immediately after commit on approve/supersede/retract | `test_golden_disclosure_lifecycle_v1_return_publish_v2_supersede_and_retract` |
| Trustworthiness / fraud rating leakage (`FR-10.7`) | Explicitly rejected by `_RESTRICTED_PATTERNS` and excluded from all schemas and UI | `test_disclosure_policy_and_state.py` |

## 2. Open Pre-Pilot Governance Approvals

- `D-06`: Legal/governance confirmation of exact public verification status phrasing.
- `D-07`: External privacy & legal review sign-off on `PUBLIC_FIELD_ALLOWLIST.md` before live citizen deployment.
- `D-12`: Final retention and legal takedown/retraction SLA policy approval.
