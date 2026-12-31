# MODEL_RUNTIME_INTEGRATION_REPORT.md — Model Registry, Checksum Verification, Concurrency & Serving

**Last Verified:** 2026-12-02 · **Migrations:** `0013_model_registry.py` · **Tests:** `test_mlops_phase15_7_concurrency.py` (`2/2`), `test_mlops_phase15_6.py` (`7/7`), `test_phase15_7_full_integration.py` (`7/7`)

---

## 1. Registered Models & Verified Artifact Inventory

Seeded idempotently into PostgreSQL `ml_model_versions` (`ensure_bootstrap_models`) with immutable audit trail in `ml_model_events`:

| `model_id` | Version | Capability | Framework / Engine | Lifecycle State | Checksum Manifest (`SHA-256`) | Prod Allowed | Fallback Target |
|---|---|---|---|---|---|---|---|
| `proofextract_ocr` | `15.2.0` | `proofextract` | `rapidocr_onnxruntime==1.2.3` | `STAGING_APPROVED` | `ml/artifacts/proofextract/model_manifest.json` | `False` (`NO-GO`) | `native_pdf_only` |
| `explainmyalert_grounded` | `15.3.0` | `explainmyalert` | `deterministic_template` | `STAGING_APPROVED` | `EXPLAINMYALERT_EXPERIMENT_MANIFEST.json` | `False` (`NO-GO`) | `deterministic_templates` |
| `askjanvishwas_hybrid` | `15.4.0` | `askjanvishwas` | `fastembed+onnxruntime==1.32.0` | `STAGING_APPROVED` | `ml/artifacts/askjanvishwas/model_manifest.json` | `False` (`NO-GO`) | `deterministic_keyword_search` |
| `anomalylab_iforest` | `15.5.0` | `anomalylab` | `scikit-learn==1.9.1` | `VALIDATED` | `ml/artifacts/anomalylab/exp_15_5_001/manifest.json` | `False` (`NO-GO`) | `deterministic_granttrace_only` |

Verified live against `POST /api/v1/admin/ai-ops/models/anomalylab_iforest/verify` (`8/8` artifact files SHA-256 verified both in pytest and in live Edge CDP UI).

---

## 2. Transactional Registry & Concurrency Hardening

1. **PostgreSQL (`0013_model_registry.py`):**
   - `ml_model_versions` stores `(model_id, version)` unique metadata; `trustsetu_app` has `SELECT, INSERT, UPDATE` (`DELETE`/`TRUNCATE` revoked).
   - `ml_model_events` has auto-incrementing `sequence_number` and `ml_events_immutable` `BEFORE UPDATE OR DELETE` PostgreSQL trigger verified by `test_phase15_7_ai_ops_governance_rbac_and_transactional_rollback` (`DBAPIError` raised on `DELETE`).
   - `rollback_model_version_db()` executes under `SELECT ... FOR UPDATE`, rejects `REVOKED`/`RETIRED` targets (`409`), validates `feature_schema_version` compatibility, re-verifies target SHA-256 checksums before switching state, blocks `PRODUCTION_APPROVED`/`ACTIVE` while `D-17`–`D-22` remain pending (`503 GOVERNANCE_APPROVAL_REQUIRED`), and flushes `MlModelVersion` before appending `MlModelEvent` rows atomically.
2. **File-Based MLOps Registry (`ml/src/ml/mlops/io_utils.py`):**
   - `atomic_write_text()` writes to a same-directory temp file, `fsync()`s descriptor, and swaps via `os.replace()`.
   - `lock_for()` combines a per-path `threading.RLock()` + depth counter with cross-process `FileLock`, preventing self-deadlocks across nested `RollbackManager._rollback -> transition_state` calls while blocking concurrent multi-thread/multi-process writers cleanly (`test_mlops_phase15_7_concurrency.py`).
   - `append_chained_jsonl()` & `verify_chained_jsonl()` compute `prev_event_sha256` -> `event_sha256` digests on `lifecycle_events.jsonl` and dataset registries.
3. **Private Object Storage (`MinIOArtifactStore`):**
   - Verified directly against live `trustsetu360-db-1` MinIO `:9000` (`test_phase15_7_live_minio_artifact_store_roundtrip`), confirming S3 upload, download, SHA-256 digest verification, and `ArtifactIntegrityError` on tampered hashes.

---

## 3. Serving & Cache Invalidation Behavior

- Rolling back an `askjanvishwas*` model invokes `get_askjanvishwas_index_manager().invalidate_all()` so stale engines/embeddings are never served post-rollback.
- Lazy exports in `ml/src/ml/mlops/__init__.py` and optional `numpy` import guard in `ml/src/ml/retrieval/embeddings.py` allow `services/api/.venv` (which omits `numpy`/`scipy`/`sklearn`) to verify MinIO artifacts and run pure-Python BM25/structured Q&A cleanly without `ModuleNotFoundError`.
