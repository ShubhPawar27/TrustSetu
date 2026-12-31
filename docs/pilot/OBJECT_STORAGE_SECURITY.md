# TrustSetu360 × JANVISHWAS — Object Storage Security Report (Step 11)

**Date:** 2026-12-30 | **Status:** **`VERIFIED`** (`minio_anon=403`, `grant1_dl=200`, `grant2_dl=403`)

- **Private Buckets:** `private-evidence` rejects anonymous HTTP GET (`403 Forbidden`). All downloads require backend authorization first.
- **File Validation:** Magic-byte signature detection, PDF dangerous-token rejection (`/JavaScript`, `/Launch`, `/RichMedia`), Pillow structural verification for JPG/PNG, filename sanitization against traversal/null bytes, SHA-256 checksum tracking, size caps (`MAX_UPLOAD_SIZE_BYTES=10 MB`, `MAX_CSV_IMPORT_SIZE_BYTES=5 MB`).
- **Universal Ingestion Hardening (Step 11):** Wired `run_malware_scan(raw_bytes)` into `POST /api/v1/organizations/{org_id}/ingestion/upload` BEFORE `parse_raw_payload()`, covering CSV, XLSX, XML, and JSON uploads fail-closed.
- **Public Disclosure Separation:** `storage_key`, signed download URLs, and raw private evidence are recursively excluded by `assert_no_private_fields()` in `public_projection.py`.
- **Remaining:** KMS encryption at rest and lifecycle retention policy automation require cloud S3 provisioning (`D-22`).
