# ASKJANVISHWAS SECURITY REPORT

**Scope:** Data Privacy, Prompt-Injection Resistance, Public Snapshot Boundary, Abuse Controls & Audit Minimization  
**Verified By:** [`ml/tests/test_askjanvishwas.py`](ml/tests/test_askjanvishwas.py), [`services/api/tests/integration/test_phase15_4_askjanvishwas.py`](services/api/tests/integration/test_phase15_4_askjanvishwas.py), [`scripts/security_check.py`](scripts/security_check.py)

---

## 1. Security Controls Verified

1. **Strict `published`-Only Public Boundary (`status = 'published'`):**
   - Pinned route `POST /api/v1/public/ngos/{org_id}/questions` calls `get_published_snapshot_and_items` under `set_public_rls(db)` and returns HTTP `404` for drafts, submitted, returned, approved-unpublished, superseded, and retracted organizations.
   - Never accepts user-supplied `snapshot_id` as an access token.
2. **Zero Private Key / Field Leakage (`assert_no_private_fields`):**
   - Recursively blocks forbidden keys (`storage_key`, `password_hash`, `submitted_by`, `approved_by`, `retracted_by`, `moderation_reason`, `fraud_score`, `trust_score`, `source_record_id`, `contact_email`, `transaction_reference`, `invoice_reference`, `internal_note`) before serialization.
   - `corpus_builder.assert_public_chunk_safe` fails closed on private patterns during chunking.
3. **Private-Data, SQLi, & Prompt-Injection Defense:**
   - Refuses requests for bank account numbers, IFSC, Aadhaar, vendor invoices, bank balances, internal reviewer notes, `SELECT *` SQLi payloads, and system-prompt override attempts (`status = 'unsupported_question'`, HTTP `200`).
4. **Abuse, Production Gate & Privacy Logging:**
   - `APP_ENV="production"` enforces D-20 (`ASKJANVISHWAS_ALLOW_IN_PRODUCTION=False` -> HTTP `503 GOVERNANCE_APPROVAL_REQUIRED`).
   - Per-IP sliding-window rate limiter (`ASKJANVISHWAS_RATE_LIMIT_PER_MIN=30` -> HTTP `429` + `Retry-After`).
   - Structured logs emit only `request_id`, `intent`, `status`, `language`, `generation_method`, `latency_ms` — never raw citizen question text or private fields.
   - Response headers apply `Cache-Control: no-store`.
5. **Repository Audit (`scripts/security_check.py`):** 7/7 checks passed across 546 scanned files; zero secrets or unapproved endpoints found.
6. **Live Headless Browser E2E Verification (`phase15_4_cdp_e2e.mjs`):** Real headless Chrome CDP execution verified zero exposure of private UTR references (`UTR-`), safe `Outside Public Scope` refusal UI, immediate `v1 -> v2` snapshot refresh, and immediate HTTP `404` abstention after moderator retraction.
