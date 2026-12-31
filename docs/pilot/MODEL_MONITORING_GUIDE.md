# TrustSetu360 × JANVISHWAS — Model Monitoring & Operations Guide (Step 07)

**Date:** 2026-12-28

- **Monitoring Endpoints (`PLATFORM_ADMIN` only):**
  - `GET /api/v1/admin/ai-ops/overview` — Live capability gate decisions, `provider_readiness`, `anomalylab_evaluation` (`exp_15_5_001`), registered `ml_model_versions`, and recent lifecycle events.
  - `POST /api/v1/admin/ai-ops/models/{model_id}/verify` — Runs live SHA-256 verification across additive manifest layouts (`models`, `onnx_files`, `model_files`, `checksums`, `files`).
  - `POST /api/v1/admin/ai-ops/models/{model_id}/rollback` — Transactional `SELECT ... FOR UPDATE` rollback between non-revoked versions with automatic AskJANVISHWAS cache invalidation.
  - `GET /api/v1/admin/ai-ops/metrics` — Bounded-cardinality Prometheus metrics text (`text/plain`).
- **Drift Detection (`ml/src/ml/anomaly/mlops.py`):** Computes per-feature PSI + KS statistic and score-distribution drift offline without auto-retraining (`auto_retrain_enabled=false`, `auto_promote_enabled=false`).
- **Alert Thresholds (Proposed Staging SLOs):** Checksum failure `>= 1` → immediate block (`fail-closed`); ProofExtract OCR p95 > `20s` → scale worker pool; AskJANVISHWAS `p95` > `250ms` → inspect cache/index size; Score PSI `>= 0.25` → schedule offline human review.
- **ClamAV Fail-Closed Check (`D-09`):** When `MALWARE_SCAN_POLICY=clamav_required`, unreachable `clamd` returns HTTP `503 DEPENDENCY_UNAVAILABLE` and detected malware returns HTTP `422 MALWARE_DETECTED` (`services/api/src/trustsetu/core/file_validation.py`).
