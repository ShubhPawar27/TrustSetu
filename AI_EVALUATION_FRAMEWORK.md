# AI_EVALUATION_FRAMEWORK.md — Evaluation Suites & Metrics Catalog

**Version:** `15.1.0` · **Package:** `ml/src/ml/evaluation/`

No models have been trained or benchmarked on production data in Phase 15.1. This framework provides deterministic, tested metric implementations and frozen synthetic evaluation suites ready for Phase 15.2+ baseline evaluation.

---

## 1. Capability Evaluation Matrix

| Capability | Module (`ml/src/ml/evaluation/`) | Implemented Metrics | Eval Dataset Location |
|---|---|---|---|
| **ProofExtract (P1)** | `proofextract_metrics.py` | `exact_match`, `normalized_match`, `token_precision_recall_f1`, `character_error_rate` (Levenshtein), `evaluate_extraction_cases` | `ml/datasets/evaluation/proofextract_cases.json` + `ml/datasets/raw/annotations/` |
| **ExplainMyAlert (P1)** | `explanation_metrics.py` | `numerical_correctness` (exact Decimal regex), `factual_consistency`, `source_accuracy` (operand allowlist), `non_accusatory_check`, `evaluate_explanation_cases` | `ml/datasets/evaluation/explain_my_alert_cases.json` (`27` cases) + `golden_fixture.json` |
| **AskJANVISHWAS (P1)** | `retrieval_metrics.py` | `recall_at_k`, `reciprocal_rank`, `mean_reciprocal_rank`, `answerability_metrics`, `retraction_correctness`, `evaluate_retrieval_cases` | `ml/datasets/evaluation/askjanvishwas_qa.json` (`200` cases) + `public_corpus/corpus.json` (`25` entries) |
| **AnomalyLab (P2)** | `anomaly_metrics.py` | `_binary_prf`, `precision_at_k`, `pr_auc_approximate`, `legitimate_unusual_fpr`, `evaluate_anomaly_cases` | `ml/datasets/evaluation/anomaly_lab/` (`3,646` rows across 3 splits) |
| **MLOps** | `mlops_metrics.py` | `measure_latency` (`p50`, `p95`, `max`), `check_reproducibility` (SHA-256 parity), `verify_artifact_checksums`, `get_process_memory_mb` | `ml/datasets/manifests/manifest_*.json` + `ml/registry/registry_index.json` |

---

## 2. Hard Safety & Accuracy Rules in Evaluation

- **Zero Tolerance for Invented Support:** `source_accuracy` penalizes any cited operand key absent from `finding_operands`; `numerical_correctness` compares exact Decimal representations.
- **Non-Accusatory Language Guard:** `non_accusatory_check` flags `PROHIBITED_PHRASES` (`fraud`, `fraudulent`, `criminal`, `corrupt`, `trustworthiness`, etc.).
- **Retraction Enforcement:** `retraction_correctness` requires `response_type == "abstain"` whenever `snapshot_status` is `retracted` or `superseded`.
