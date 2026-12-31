# ASKJANVISHWAS ARCHITECTURE

**Version:** 15.4.0 · **Date:** 2026-11-29  
**Module Roots:** [`ml/src/ml/retrieval/`](ml/src/ml/retrieval/__init__.py), [`services/api/src/trustsetu/modules/askjanvishwas/`](services/api/src/trustsetu/modules/askjanvishwas/router.py), [`apps/web/src/features/askjanvishwas/`](apps/web/src/features/askjanvishwas/pages/AskJanvishwasPage.tsx)

---

## 1. End-to-End Request Flow

1. **Citizen Input (`apps/web`):** User asks via `/ask` or `/ngos/:organizationId#section-ask`. Frontend sends `POST /api/v1/public/ngos/{orgId}/questions` (pinned) or `POST /api/v1/public/questions` (discovery).
2. **Governance & Abuse Guard (`askjanvishwas/service.py`):**
   - Verifies `ASKJANVISHWAS_ENABLED=True` and blocks `APP_ENV="production"` unless `ASKJANVISHWAS_ALLOW_IN_PRODUCTION=True` (Decision D-20 -> HTTP `503 GOVERNANCE_APPROVAL_REQUIRED`).
   - Enforces per-IP sliding-window rate limit (`30 req/min` -> HTTP `429 RATE_LIMITED` + `Retry-After`).
   - Enforces length cap (`2..500` chars) and `Cache-Control: no-store`.
3. **Public Read Scope & Synchronization (`index_manager.py`):**
   - On pinned routes, strictly calls `get_published_snapshot_and_items(db, organization_id)` under `set_public_rls(db)` (returns HTTP `404` for drafts, returned, superseded, or retracted NGOs).
   - Engine corpus is loaded strictly from `PublicSnapshot WHERE status = 'published'` and projected through `build_enhanced_public_profile`, attaching authoritative `snap.status`.
   - `approve_and_publish_snapshot` and `retract_published_snapshot` in `disclosures/publication_service.py` synchronously call `get_askjanvishwas_index_manager().invalidate_organization(org_id)`.
4. **NLP Parsing & Safe Disambiguation (`query_parser.py`):**
   - Unicode NFC cleanup, EN/HI/MR detection, private-data & injection rules (`PRIVATE_DATA_REQUEST`, `UNSUPPORTED_REQUEST`), FY/date recognition, 17-class intent classification, and non-guessing entity matching (tie -> explicit `clarification_choices`).
5. **Structured Extraction + Hybrid Retrieval (`embeddings.py`, `answer_engine.py`):**
   - Authoritative `Decimal`/INR financial & metadata facts extracted directly from the published profile alongside Reciprocal Rank Fusion (`rrf_k=60`) over `BM25KeywordRetriever` and CPU ONNX `LocalCosineVectorIndex`.
6. **Generation, Grounding Validation & Race Defense (`validators.py`):**
   - Default deterministic EN/HI/MR generator (`hybrid_deterministic` / `structured_deterministic`).
   - Optional RAG (`llm_enabled`) defaults to `DisabledProvider` (pending D-19); any LLM output failing `validate_public_answer_grounding` falls back automatically to deterministic output.
   - Final live DB query (`_verify_live_published_org`) revalidates `PublicSnapshot.status == 'published'` right before returning.
   - `assert_no_private_fields` runs recursively on the response envelope.
