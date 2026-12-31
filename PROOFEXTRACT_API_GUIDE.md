# ProofExtract API Guide — Phase 15.2

Base prefix: `/api/v1` (cookie session auth + `X-CSRF-Token` for state-changing POST requests).

**Governance Gate:** Returns `503 {"error": {"code": "DEPENDENCY_UNAVAILABLE"}}` whenever `PROOFEXTRACT_ENABLED=False` (default) or `APP_ENV="production"` without governance sign-off (`D-17`/`D-18`).

---

## Endpoints

### 1. Initiate Extraction
`POST /api/v1/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/extractions`

- **Auth:** `NGO_ADMIN` or `NGO_FINANCE` in `{organization_id}`
- **Request Body (optional):**
```json
{
  "preprocess_profile": "contrast_deskew",
  "force_reprocess": false,
  "idempotency_key": "optional-client-key"
}
```
  Allowed `preprocess_profile`: `"raw"`, `"contrast_deskew"`, `"binarize_clean"`.
- **Behavior:** Idempotently returns existing non-failed extraction for unchanged `(document_version_id, sha256, pipeline_version, preprocess_profile)` unless `force_reprocess=true` (`"reused": true`). Otherwise retrieves private object bytes, verifies SHA-256, runs isolated OCR/PDF worker, and stores `committed: false` suggestion.

### 2. List Extractions for a Document Version
`GET /api/v1/organizations/{organization_id}/documents/{document_id}/versions/{version_id}/extractions`

- **Auth:** `authorize_org_financial_read` (NGO admin/finance/scoped auditor/assigned reviewer)
- **Response:** `{"data": [DocumentExtractionDto, ...], "request_id": "..."}`

### 3. Get Extraction Detail & Correction History
`GET /api/v1/organizations/{organization_id}/extractions/{extraction_id}`

- **Auth:** `authorize_org_financial_read`
- **Response:** Returns `extracted_fields` (immutable original suggestions), `reviewed_fields` (human-confirmed overlay), `arithmetic_consistency`, `abstention_reasons`, `warnings`, `prefilled_expenditure_id`, and chronological `corrections`.

### 4. Human Field Review & Decision
`POST /api/v1/organizations/{organization_id}/extractions/{extraction_id}/review`

- **Auth:** `NGO_ADMIN` or `NGO_FINANCE`
- **Request Body:**
```json
{
  "decision": "confirm",
  "rationale": "Verified against vendor receipt",
  "field_actions": [
    {
      "field_name": "vendor_name",
      "action": "correct",
      "corrected_value": "Example Water Equipment Supplier Pvt",
      "rationale": "Corrected OCR word spacing"
    },
    { "field_name": "total_amount", "action": "accept" }
  ]
}
```
  Decisions: `"confirm"`, `"save_draft_review"`, `"reject_extraction"`.  
  Field actions: `"accept"`, `"correct"`, `"reject"`, `"mark_unavailable"`.
- **Invariants:** Never mutates `extracted_fields`; appends immutable rows to `document_extraction_corrections` and `audit_events`.

### 5. Create Unposted Draft Expenditure from Confirmed Extraction
`POST /api/v1/organizations/{organization_id}/extractions/{extraction_id}/create-expenditure-draft`

- **Auth:** `NGO_ADMIN` or `NGO_FINANCE`
- **Precondition:** Extraction must have `status == "confirmed"` and `prefilled_expenditure_id == null`.
- **Request Body:** `grant_id`, `project_id`, `transaction_reference`, `invoice_reference`, `expense_date`, `category`, `amount` (decimal INR string `> 0.00`), `currency: "INR"`, `description`.
- **Result:** Creates `Expenditure(status="draft")` + `EvidenceLink(document_version_id=...)` and sets `prefilled_expenditure_id`. **Never creates `posted` ledger rows.**
