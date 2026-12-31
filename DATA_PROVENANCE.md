# Data Provenance & Attribution Architecture — TrustSetu360 × JANVISHWAS

## 1. Provenance Distinction Rules (`DESIGN.md` & `DECISIONS.md`)

TrustSetu360 enforces strict semantic separation between:
1. **Submitted / Self-Declared** (`NGO_SUBMITTED`) — Uploaded or entered by NGO personnel.
2. **Retrieved from Public Open Source** (`API_RETRIEVED` / `EXTERNAL_SOURCE_OBSERVED`) — Pulled via approved REST/XML connectors (`World Bank`, `IATI`, `UN SDG`). Does **not** constitute an official Indian statutory audit certification.
3. **Human-Reviewed for Consistency** (`REVIEWED_FOR_CONSISTENCY` + `human_review_status` in `verified_match` / `discrepancy_noted` / `not_verified`) — Recorded by an authorized institutional reviewer via `PATCH /api/v1/organizations/{org_id}/sources/{source_id}/review`.
4. **Synthetic Demonstration** (`SYNTHETIC_DEMO`) — Fictional simulation records; explicitly flagged and excluded from JANVISHWAS in production.

## 2. Record-Level Traceability Fields (`source_records`, migration `0018`)

Every ingested or manually recorded source provenance item preserves:
- `source_type`, `source_name`, `source_url` (SSRF-validated HTTP/HTTPS public host only)
- `source_status` (`NGO_SUBMITTED`, `REVIEWED_FOR_CONSISTENCY`, `EXTERNAL_SOURCE_OBSERVED`, `API_RETRIEVED`, `NOT_ASSESSED`, `NOT_APPLICABLE`)
- `dataset_identifier` & `external_record_id` (e.g. World Bank project ID `P168590` or IATI activity identifier)
- `import_batch_id` & `file_checksum` (`SHA-256`) linking back to `ingestion_batches` and `raw_ingestion_records`
- `transformation_history` (JSONB array timestamping normalization steps)
- `license_info` (e.g. `Creative Commons Attribution 4.0 (CC BY 4.0)`)
- `data_origin` & `environment_scope` (`real_world` vs `synthetic_demo`)
- `human_review_status` (`unreviewed` / `pending_review` / `verified_match` / `discrepancy_noted` / `not_verified`)

## 3. Immutable Binary Integrity

All uploaded documents (`documents` + `document_versions`) store private object storage `storage_key` (never returned in API responses) alongside lowercase 64-character hex `sha256_checksum`. Checksums prove byte-level immutability across downloads (`X-Document-SHA256`), never authenticity of external issuer claims.
