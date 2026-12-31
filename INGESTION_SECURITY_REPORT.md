# Universal Ingestion Security Verification Report — Phase 17.1

**Scope:** Multi-format ingestion adapters (`CSV`, `XLSX`, `JSON`, `XML`, `PDF`, `manual`, `rest_api`) implemented in [`parsers.py`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ingestion/parsers.py), [`service.py`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ingestion/service.py), [`router.py`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ingestion/router.py), and [`accounting/router.py`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/accounting/router.py).

---

## 1. Security Controls Matrix & Test Verification

| Threat Vector / Requirement | Implemented Control | Negative Test Verification (`test_phase17_1_hardening.py`) | Status |
|---|---|---|---|
| **File-Size Limits** | Bounded streaming read `await file.read(MAX_INGEST_BYTES + 1)` rejecting payloads `> 64 MB` before full buffering; `5 MB` cap on P0 CSV imports | Tested boundary cap & empty-file rejection (`validate_magic_bytes`) | **PASS** |
| **File-Signature (Magic-Byte) Validation** | `validate_magic_bytes()` validates `PK\x03\x04` for XLSX, `%PDF-` for PDF, UTF-8 text + root syntax for CSV/JSON/XML; rejects `MZ`/`ELF`/`%PDF-`/`PK`/`PNG`/`JPEG`/null bytes in text formats | `MZ` PE header & `PK` ZIP spoofed as CSV/JSON rejected (`ValueError`) | **PASS** |
| **Archive Expansion (Zip-Bomb) Limits** | `_read_zip_member_bounded()` counts **actual decompressed bytes** (`<= MAX_INGEST_BYTES * 2`) alongside header sizes & `MAX_XLSX_CELLS = 50,000` | Verified bounded reader & cell ceiling | **PASS** |
| **Macro-Enabled Spreadsheets** | Rejects `xl/vbaProject.bin`, `.xlsm` / `.xltm` extensions, and unsafe formula functions (`CMD`, `HYPERLINK`, `WEBSERVICE`) without ever evaluating workbook formulas | Crafted XLSX containing `xl/vbaProject.bin` rejected (`ValueError: Macro-enabled`) | **PASS** |
| **XML XXE & Entity Expansion Protection** | `defusedxml.ElementTree` (`forbid_dtd=True`, `forbid_entities=True`, `forbid_external=True`) across both `parse_xml_bytes` and `parse_xlsx_bytes`, plus unconditional `<!DOCTYPE` & `<!ENTITY` rejection | External entity XXE & remote `<!DOCTYPE SYSTEM>` payloads rejected | **PASS** |
| **CSV Formula-Injection Protection** | Input rejection (`_neutralize_formula_value`) on non-numeric `=`, `+`, `-`, `@`, `\t`, `\r` prefixes; output neutralization (`sanitize_csv_cell`) on **all** CSV exports (`build_failed_records_csv`, `export_expenditures`, `reporting/router.py`) | `=CMD|'/C calc'!A0` CSV & `+cmd|calc` JSON rejected; failed-row CSV prefixes escaped | **PASS** |
| **JSON Nesting Depth Limits** | Iterative `_check_json_depth()` enforcing `MAX_JSON_DEPTH = 16` for both JSON uploads and manual structured batches | 25-level nested JSON bomb rejected cleanly (`ValueError`) | **PASS** |
| **PDF & OCR Worker Isolation** | `parse_pdf_bytes` enforces magic bytes & rejects `/JavaScript`, `/JS`, `/Launch`, `/RichMedia`; P1 OCR runs strictly in isolated worker subprocess (`test_phase15_2_scanned_png_rapidocr_end_to_end`) | PDF script rejection + RapidOCR worker subprocess verified | **PASS** |
| **Malicious Filename Rejection** | `sanitize_ingest_filename()` strips traversal (`..`, `/`, `\`), null bytes, strips unsafe characters, blocks `.exe`/`.xlsm`/`.ps1`/`.sh`, and checks extension vs declared format | `../../../evil.xlsm` rejected (`ValueError`) | **PASS** |
| **Preview vs. Commit Isolation & Idempotency** | `preview_only=true` validates in-memory without DB mutation; `idempotency_key` deduplicates retries; SHA-256 `payload_sha256` flags duplicates across committed batches | Verified `preview_only`, duplicate upload detection, & idempotency replay | **PASS** |
| **Tenant Isolation & Cross-Org IDOR** | `commit_ingestion_batch()` & `rollback_ingestion_batch()` enforce `expected_organization_id` check + org RLS **before** touching any row | Org B commit on Org A batch returns `404` before mutation | **PASS** |
| **Financial Immutability vs. Rollback** | Generic batch rollback raises `409 STATE_CONFLICT` if any committed expenditure became `posted`/`superseded`, or if a committed grant has active receipts/allocations/posted expenditures; raw staging audit rows remain non-deleted (`REVOKE DELETE`) | Batch rollback refused `409` after expenditure transitioned to `posted` | **PASS** |
