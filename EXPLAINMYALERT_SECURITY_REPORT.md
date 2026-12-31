# ExplainMyAlert Security & Privacy Report — Phase 15.3

**Verification Evidence:** `test_phase15_3_golden_explainmyalert_workflow_and_security` ([test_phase15_3_explainmyalert.py](file:///d:/Projects/TrustSetu360/services/api/tests/integration/test_phase15_3_explainmyalert.py)), `test_explainmyalert.py`, `scripts/security_check.py` (`7/7` passed across `481` files, zero secrets).

---

## 1. Access Control & Tenant Isolation

- **Fail-Closed Gate:** `EXPLAINMYALERT_ENABLED` gate returns `503 DEPENDENCY_UNAVAILABLE` when disabled; `EXPLAINMYALERT_LLM_ENABLED=False` and `AI_PROVIDER="disabled"` block external LLM transmission (`APP_ENV="production"` additionally blocked via `EXPLAINMYALERT_ALLOW_LLM_IN_PRODUCTION=False` pending `D-19`).
- **Route Authorization ([router.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/explainmyalert/router.py)):**
  - Anonymous -> HTTP `401 AUTH_REQUIRED`.
  - Cross-organization NGO / `PLATFORM_ADMIN` / `PUBLICATION_MODERATOR` -> HTTP `404` concealment.
  - `REVIEWER` -> Checked twice: `authorize_org_financial_read` at org level AND explicit grant-scope verification (`authorize_org_financial_read(..., grant_id=grant.id)`), preventing unassigned reviewers from reading findings or explanations.
- **PostgreSQL Hardening (`0012_phase15_3_explainmyalert.py`):**
  - Composite FK `(["organization_id", "finding_id"], ["findings.organization_id", "findings.id"])`.
  - `ALTER TABLE finding_explanations ENABLE ROW LEVEL SECURITY` + `FORCE ROW LEVEL SECURITY` scoped to `app.current_org_id`.
  - `GRANT SELECT, INSERT` and `REVOKE UPDATE, DELETE` on `trustsetu_app` verified directly (`ProgrammingError` on attempted `DELETE`).

---

## 2. Privacy & Abuse Protections

- **Zero Leakage of Restricted Fields:** Context builder never queries `ReviewEvent(event_type="note")` (internal reviewer working notes) and never includes MinIO `storage_key` or signed URLs (`"storage_key" not in exp_resp.text`).
- **Public Portal Isolation:** Citizen JANVISHWAS routes (`modules/janvishwas/`) never read `finding_explanations`; explanations remain private derived financial metadata.
- **Abuse Controls & Sanitized Audit Logs:** In-memory sliding-window rate limiter (`EXPLAINMYALERT_MAX_REQUESTS_PER_10_MIN = 60` per org -> HTTP `429`), and `audit_events` logs only safe IDs, versions, generation method, and `fallback_reason`.
