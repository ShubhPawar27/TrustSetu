# Multi-Format Data Ingestion Architecture — TrustSetu360 × JANVISHWAS

**Module:** [`services/api/src/trustsetu/modules/ingestion/`](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ingestion/)

## 1. End-to-End Pipeline

```
Source (REST API / CSV / XLSX / JSON / IATI XML / PDF / Manual JSON)
  │
  ▼ [parsers.py] Bounded size (64 MB max), XXE <!ENTITY blocked, zip-bomb cell cap (50k), privilege columns stripped
  │
  ▼ [service.py: stage_ingestion_batch()]
  ├─ Schema validation & NUMERIC(18,2) decimal parsing + Indian FY derivation (Apr–Mar)
  ├─ SHA-256 canonical payload hashing (`payload_sha256`) & cross-batch deduplication
  ├─ preview_only=True  → returns preview counts + failed_report WITHOUT DB writes (`status='previewed'`)
  └─ preview_only=False → persists `ingestion_batches` + immutable `raw_ingestion_records`
  │
  ▼ [service.py: commit_ingestion_batch()]
  ├─ Enforces target organization `environment_scope` & RLS context (`set_rls_context` / `integration_admin_mode`)
  ├─ Creates `source_records` provenance row with `import_batch_id`, `file_checksum`, `license_info`, `data_origin`
  ├─ Materializes normalized `organizations`, `funding_agencies`, `projects`, `grants`, `grant_installments`,
  │  `funding_receipts`, and `expenditures`
  └─ Records immutable `audit_events` entry (`ingestion.batch_committed`)
  │
  ├─ [Errors]    `GET /api/v1/organizations/{org_id}/ingestion/batches/{batch_id}/errors` → formula-safe UTF-8 BOM CSV
  └─ [Rollback]  `POST /api/v1/organizations/{org_id}/ingestion/batches/{batch_id}/rollback` → marks raw rows rolled back & voids unposted drafts
```

## 2. Format Support & Security Controls

| Format | Parser Implementation | Security Bounds |
|---|---|---|
| `csv` | Python stdlib `csv.DictReader` (`utf-8-sig`) | Field length cap (`MAX_INGEST_BYTES`), formula-injection neutralization on export |
| `xlsx` | Bounded OOXML parser (`zipfile` + `xml.etree.ElementTree`, no unsafe macros/external links) | Rejects missing workbook parts, >50,000 cells, >64 MB zip bomb payloads |
| `json` | `json.loads` accepting arrays or `{data/records/rows/results/items/projects}` wrappers | Key sanitization, strips reserved identity/role columns (`FORBIDDEN_FIELDS`) |
| `xml` | Streaming `ET.iterparse` supporting native **IATI 2.03** `<iati-activity>` (country filter `IN`, up to 20 txns/activity) & generic XML | Rejects `<!ENTITY` / XXE declarations; allowlist-checked HTTPS redirects only |
| `pdf` | Bounded `pypdf` metadata & first-pages text inspection for permitted attachments | Never executes JS; stages metadata & snippet for human verification only |
| `manual` | Structured JSON record list validation | Strict Pydantic validation & tenant RLS context |

## 3. Idempotency & Auditability

- **Batch Idempotency:** Duplicate submissions sharing `idempotency_key` return the existing batch (`reused: true`) cleanly without duplicating rows.
- **Record Deduplication:** Canonical SHA-256 of normalized payloads (`payload_sha256`) detects identical rows already committed inside the same organization and `environment_scope`.
- **Immutable Raw Audit:** Every ingested input row remains inspectable in `raw_ingestion_records` linked to its materialized entity ID and `source_record_id`.
