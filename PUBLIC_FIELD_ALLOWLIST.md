# PUBLIC_FIELD_ALLOWLIST.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Policy:** Deny-by-Default (`D-07`, `modules/disclosures/public_field_policy.py`)

---

## 1. Organization Metadata Allowlist (`ALLOWED_PUBLIC_ORG_FIELDS`)

Only the following fields from `public_snapshots` may appear on `/api/v1/public/ngos*` and `public_preview`:
- `public_name`
- `public_state`
- `public_district`
- `public_sector`
- `public_description`
- `reporting_period_start`
- `reporting_period_end`
- Snapshot publication metadata (`version_number`, `published_at`)

**Explicitly Excluded Organization & Private Fields (Never Published):**
- `organizations.contact_email`, `organizations.created_by`, internal `profile_status`
- `expenditures.*` raw transaction rows, voucher descriptions, `transaction_reference`, `invoice_reference`
- `budget_allocations.*` internal line items, `funding_receipts.*` bank/UTR references
- `documents.*`, `document_versions.storage_key`, presigned download URLs, `sha256_checksum` paths
- `review_cases.*`, `review_events.*` (especially internal reviewer `note` events)
- `audit_events.*`, user emails, UUIDs of approvers/submitters, fraud/trustworthiness scores

## 2. Public Snapshot Item Types Allowlist (`ALLOWED_ITEM_TYPES`)

| Category | Allowed `item_type` | Value Rule |
|---|---|---|
| Monetary (INR) | `funding_award` | Exact `NUMERIC(18,2)` >= 0, `INR` only; bounded by verified `total_awarded` |
| Monetary (INR) | `funding_receipt` | Exact `NUMERIC(18,2)` >= 0, `INR` only; bounded by verified `total_received` |
| Monetary (INR) | `expenditure_total` | Exact `NUMERIC(18,2)` >= 0, `INR` only; bounded by posted `recognized_expenditure` |
| Monetary (INR) | `expenditure_category` | Exact `NUMERIC(18,2)` >= 0, `INR` only; bounded by category & posted total |
| Hybrid | `project_summary` | Either nonblank public `text_value` OR exact `INR` amount |
| Text Indicator | `registration_reference` | Public self-declared registration identifier text |
| Text Indicator | `fcra_reference` | Public FCRA disclosure reference (when explicitly authorized by NGO) |
| Text Indicator | `disclosure_availability` | Neutral missing/unavailable status statement (never substituted as `0`) |
| Text Indicator | `transparency_indicator` | Public governance/reporting freshness indicator |

## 3. Public Source Status Allowlist (`ALLOWED_PUBLIC_SOURCE_STATUSES`)

- `NGO_SUBMITTED`
- `REVIEWED_FOR_CONSISTENCY`
- `EXTERNAL_SOURCE_OBSERVED`
- `NOT_ASSESSED`
- `NOT_APPLICABLE`

Server-side invariant: `resolve_and_validate_source_provenance` blocks any request attempting to escalate `public_source_status` above the authoritative `SourceRecord.source_status` or attach a quarantined `DocumentVersion`.

## 4. Restricted Pattern Scanner & SSRF Guards (`public_field_policy.py`)

`assert_safe_public_texts` fails closed (`422 RESTRICTED_PUBLIC_CONTENT`) if any public name, description, label, text value, or source name contains:
- Indian PAN format (`[A-Z]{5}\d{4}[A-Z]`)
- 12-digit personal/Aadhaar-like identifiers (`\d{4}[\s-]?\d{4}[\s-]?\d{4}`)
- Bank IFSC codes (`[A-Z]{4}0[A-Z0-9]{6}`)
- Bank account / routing / beneficiary PII / credential keywords (`bank account`, `ifsc code`, `ts360_session`, `password_hash`, etc.)
- Private object storage markers (`storage_key`, `x-amz-signature`, `x-amz-credential`, `/organizations/<uuid>/documents/`)
- Prohibited scoring or internal notes (`reviewer internal note`, `fraud score`, `trust score`, `trustworthiness rating`)

`validate_public_source_url` enforces `http://` or `https://` only, bans embedded credentials, bans `localhost`, `.local`, `.internal`, link-local/private IP literals, and signed MinIO/S3 query parameters.
