# MLOPS_ARCHITECTURE.md — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Phase:** 15.6 · **Status:** Implemented (Offline / Governance-Gated)

## 1. Overview

Phase 15.6 establishes an executable, lightweight, security-first MLOps foundation in `ml/src/ml/mlops/` without introducing unapproved distributed platforms (no MLflow server, Airflow, Kafka, or Kubernetes), aligned with [`docs/MLOPS.md`](file:///d:/Projects/TrustSetu360/docs/MLOPS.md) and [`AGENTS.md`](file:///d:/Projects/TrustSetu360/AGENTS.md).

## 2. Core Components

| Component | Module | Responsibility |
|---|---|---|
| Configuration & Policies | [`config.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/config.py) | Loads [`default.yaml`](file:///d:/Projects/TrustSetu360/ml/configs/mlops/default.yaml) and per-capability policies in `ml/configs/release_policies/*.json` |
| Security & RBAC | [`security.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/security.py) | Enforces `D-17` synthetic-only guard, safe artifact formats, path traversal protection, RBAC, and secret redaction |
| Experiment Tracking | [`tracking.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/tracking.py) | Records immutable run JSONs, append-only `index.jsonl`, run comparison, and spool recovery |
| Dataset Registry | [`dataset_registry.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/dataset_registry.py) | Tracks versioned datasets, split manifests, SHA-256 checksums, and synthetic provenance |
| Artifact Store | [`artifact_store.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/artifact_store.py) | Private immutable local store + optional S3/MinIO adapter with SHA-256 verification |
| Model Registry | [`model_registry.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/model_registry.py) | 9-state lifecycle state machine + append-only `lifecycle_events.jsonl` |
| Model Cards | [`model_cards.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/model_cards.py) | Generates and validates structured JSON + Markdown model cards |
| Evaluation Gates & Promotion | [`evaluation_gates.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/evaluation_gates.py), [`promotion.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/promotion.py) | Enforces technical + governance gates (`D-17`–`D-22`) and Champion/Challenger comparisons |
| Serving & Rollback | [`serving.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/serving.py), [`rollback.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/rollback.py) | Checksum-verified loading, schema compatibility, circuit breaker, deterministic fallback, and instant rollback |
| Monitoring, Drift & Alerts | [`monitoring.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/monitoring.py), [`drift.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/drift.py), [`degradation.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/degradation.py), [`alerts.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/alerts.py) | Bounded-cardinality Prometheus metrics, PSI/KS/JS/Wasserstein drift, degradation checks, and deduplicated alerts |
| Retraining, Retention & DR | [`retraining.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/retraining.py), [`retention.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/retention.py), [`backup_restore.py`](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/backup_restore.py) | Seeded retraining (no auto-promote), audit-preserving retention, and SHA-256-verified backup/restore |

## 3. Capabilities Covered

1. `proofextract` (`D-17`, `D-18` pending)
2. `explainmyalert` (`D-17`, `D-19` pending)
3. `askjanvishwas` (`D-19`, `D-20` pending)
4. `anomalylab` (`D-17`, `D-21` pending; offline research only)
