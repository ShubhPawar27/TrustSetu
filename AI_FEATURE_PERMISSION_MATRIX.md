# AI_FEATURE_PERMISSION_MATRIX.md — Role-Based AI & Governance Access Matrix

**Last Verified:** 2026-12-02 · **Test Coverage:** `test_phase15_7_negative_authorization_matrix_comprehensive`, `test_phase15_7_ai_ops_governance_rbac_and_transactional_rollback`

All permissions are enforced server-side (`core/permissions.py` + module-level tenant/scope guards + PostgreSQL RLS). Cross-tenant private requests return `403`/`404`.

| Feature / Endpoint | Anonymous | NGO Admin (Own Org) | NGO Finance (Own Org) | Scoped Reviewer | Publication Moderator | Platform Admin |
|---|---|---|---|---|---|---|
| **AskJANVISHWAS Public Q&A** (`POST /public/questions`, `POST /public/ngos/{id}/questions`, `DELETE /public/conversations/{cid}`) | ✅ (Published only) | ✅ (Published only) | ✅ (Published only) | ✅ (Published only) | ✅ (Published only) | ✅ (Published only) |
| **ProofExtract Trigger / Read / Review / Draft** (`POST .../extractions`, `GET .../extractions*`, `POST .../review`, `POST .../create-expenditure-draft`) | ❌ `401` | ✅ (Own org) | ✅ (Own org) | ✅ Read (Scoped doc only) / ❌ Write `403` | ❌ `403`/`404` | ❌ `403`/`404` |
| **ExplainMyAlert Read / Generate / History** (`GET/POST .../findings/{fid}/explanation*`) | ❌ `401` | ✅ (Own org) | ✅ (Own org) | ✅ (Assigned scope only; unassigned `403`) | ❌ `403`/`404` | ❌ `403`/`404` |
| **ExplainMyAlert Validation Explain** (`POST .../inputs/explain-validation`) | ❌ `401` | ✅ (Own org) | ✅ (Own org) | ❌ `403` | ❌ `403`/`404` | ❌ `403`/`404` |
| **AI Operations Overview & Prometheus Metrics** (`GET /admin/ai-ops/overview`, `GET /admin/ai-ops/metrics`) | ❌ `401` | ❌ `403` | ❌ `403` | ❌ `403` | ❌ `403` | ✅ `200` (No private NGO data) |
| **Model Checksum Verify & Staging Rollback** (`POST /admin/ai-ops/models/{id}/verify`, `.../rollback`) | ❌ `401` | ❌ `403` | ❌ `403` | ❌ `403` | ❌ `403` | ✅ `200` (Staging/Research only; `Prod` blocked `503`) |
| **Private Financial Ledger / Project Milestones / Reporting Exports** | ❌ `401` | ✅ (Own org) | ✅ (Own org) | ✅ Read / Export Assigned Case (`❌ Write 403`) | ❌ `403`/`404` | ❌ `403`/`404` (Strict separation preserved) |
| **AnomalyLab Scoring API** | ❌ `503` (None) | ❌ `503` (None) | ❌ `503` (None) | ❌ `503` (None) | ❌ `503` (None) | ❌ `503` (Offline CLI only) |
