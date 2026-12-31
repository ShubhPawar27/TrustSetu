# ExplainMyAlert API Guide — Phase 15.3

Base prefix: `/api/v1` (cookie session auth + `X-CSRF-Token` on `POST`).

---

## Endpoints

### 1. Get or Idempotently Generate Explanation
`GET /api/v1/organizations/{organization_id}/findings/{finding_id}/explanation?language=en`

- **Auth:** `authorize_org_financial_read` + grant-scoped check if `REVIEWER`.
- **Query Params:** `language`: `"en"` (default), `"hi"`, or `"mr"`.
- **Behavior:** Assembles canonical `ExplanationContext`, computes `context_fingerprint` & `is_stale`, and returns the latest matching `FindingExplanation` version (`"reused": true`) or generates and persists an immutable version (`"version_number": 1`, `"reused": false`).

### 2. Generate / Regenerate Version or Request Optional LLM Assist
`POST /api/v1/organizations/{organization_id}/findings/{finding_id}/explanation`

- **Request Body (optional JSON):**
```json
{
  "language": "hi",
  "force_regenerate": true,
  "use_optional_llm": false
}
```
- **Governance Behavior:** While `AI_PROVIDER="disabled"` / `EXPLAINMYALERT_LLM_ENABLED=False`, setting `use_optional_llm: true` triggers fail-closed fallback and returns `"generation_method": "deterministic_fallback"` with `"fallback_reason": "provider_disabled"`.

### 3. List Immutable Explanation Versions
`GET /api/v1/organizations/{organization_id}/findings/{finding_id}/explanation/versions`

- Returns descending version history (`version_number`, `context_fingerprint`, `template_version`, `generation_method`, `fallback_reason`, `is_stale_at_generation`, `created_at`).

### 4. Explain Ingestion / CSV Validation Rejection (`RULE-06`)
`POST /api/v1/organizations/{organization_id}/inputs/explain-validation`

- **Request Body:** `{"error_code": "INVALID_CURRENCY", "message": "...", "field_name": "currency", "source_row_number": 5}`
- **Behavior:** Returns deterministic remediation guidance without mutating financial or finding tables.
