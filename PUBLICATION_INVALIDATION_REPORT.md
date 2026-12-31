# PUBLICATION INVALIDATION REPORT — AskJANVISHWAS

**Scope:** Snapshot Publication Replacement (`v1 -> v2`), Immediate Retraction, Session Cleanup & Concurrent Race Prevention  
**Verified By:** `experiment_d_lifecycle_invalidation`, `experiment_f_grounding_validator_and_race_defense`, and `test_phase15_4_askjanvishwas.py`

---

## 1. Synchronous Invalidation Architecture

- **Hooks Wired in [`publication_service.py`](services/api/src/trustsetu/modules/disclosures/publication_service.py):**
  - `approve_and_publish_snapshot` and `retract_published_snapshot` both invoke `get_askjanvishwas_index_manager().invalidate_organization(org_id)` immediately after PostgreSQL commit alongside `invalidate_public_profile_cache(org_id)`.
- **Index & Session Reset (`index_manager.py` / `embeddings.py` / `answer_engine.py`):**
  - Clears per-organization chunks from `BM25KeywordRetriever`, removes stale organization rows from `LocalCosineVectorIndex`, clears affected `ConversationManager` multi-turn sessions (`invalidate_organization`), and marks cache generation stale (`_last_cache_generation = -1`).

## 2. Concurrent Race Guard (`_verify_live_published_org`)

- Prior to returning any answer in [`service.py`](services/api/src/trustsetu/modules/askjanvishwas/service.py), `_run_ask_pipeline` executes a fresh authoritative query against `PublicSnapshot WHERE organization_id = ... AND status = 'published'` under `set_public_rls(db)`.
- **Observed Test Verification:**
  - Live API test verified moderator `v2` approval immediately updated answers from v1 to v2 (`INR 320,000.00`, `snapshot_version=2`).
  - Live API test verified moderator `retract` immediately caused subsequent queries to return `404` / unavailable.
  - Mocked mid-request retraction patch confirmed `404` fail-closed termination instead of serving stale snapshots (`ML` validator returned `temporarily_unavailable`).
