# AI_ARCHITECTURE_REVIEW.md — TrustSetu360 × JANVISHWAS

**Date:** 2026-11-27 · **Phase:** Phase 15.1 · **Scope:** Architectural alignment review of `ml/` data engineering foundation against `PRD.md`, `AGENTS.md`, `docs/AI_ML_ARCHITECTURE.md`, and `AI_READINESS_REPORT.md`

---

## 1. Architectural Compliance Summary

| Principle | Status | Verification |
|---|---|---|
| **P0 Core Zero-AI Isolation** | **PASS** | `services/api/src/trustsetu/core/config.py` retains `AI_PROVIDER = "disabled"` and `AI_API_KEY = ""`. No imports from `ml/` exist in `services/api/` or `apps/web/`. |
| **Isolated ML Runtime (`ml/`)** | **PASS** | Standalone `ml/` package (`ml/pyproject.toml`, `ml/requirements.txt`, `ml/requirements.lock`) running CPU-only Python 3.13 without TensorFlow, PyTorch, HuggingFace Transformers, hosted LLM SDKs, Redis, Kafka, or vector DBs. |
| **No Automated Fraud / Trust Scores** | **PASS** | `AnomalyFeatureRecord` and `AnomalyResearchDatasetBuilder` emit strictly labelled scenario tags (`ordinary`, `injected_anomaly`, `legitimate_unusual`, `unknown`), never fraud probabilities or NGO trustworthiness scores. |
| **Human-in-the-Loop Financial Boundary** | **PASS** | `ml/` has no database write access, no MinIO credentials, and no API ledger mutation hooks. ProofExtract readiness prepares synthetic document/annotation fixtures only. |
| **Public vs. Private Data Separation** | **PASS** | `PublicCorpusBuilder` filters exclusively `status == "published"` records and strips `EXCLUDED_FIELDS` (`storage_key`, `internal_notes`, `reviewer_notes`, `private_doc_ref`, `source_records`, `finding_records`, `expenditure_details`). |
| **Synthetic Data Labelling** | **PASS** | `SyntheticRecord` Pydantic base (`ml/src/ml/contracts/schemas.py`) rejects `is_synthetic=False`. All PDFs embed `"SYNTHETIC TEST DOCUMENT"` watermarks; NGO registration codes use fictional `SYNTH/{STATE}/{YEAR}/{SEQ}` patterns. |

---

## 2. Component Boundary Map

1. **Contracts (`ml/src/ml/contracts/schemas.py`):** 13 canonical Pydantic v2 schemas enforcing UUID formats, `Decimal` monetary precision, `INR` currency lock, `SHA-256` 64-hex checksums, and `is_synthetic=True`.
2. **Generators (`ml/src/ml/generators/`):** Seeded deterministic generators (`NGOGenerator`, `FinancialGenerator`, `CorrectionGenerator`, `DocumentGenerator`, `AnnotationGenerator`, `AnomalyInjector`, `golden_fixture.py`).
3. **Preprocessing (`ml/src/ml/preprocessing/`, `ml/src/ml/document_ai/`):** Typed normalization, superseded-chain preservation, `pypdf`/Pillow grayscale page rendering with PDF magic-byte (`%PDF`) and size/page caps (`10 MB`, `50 pages`).
4. **Feature Engineering (`ml/src/ml/features/financial_features.py`):** 12 candidate features fit exclusively on the training split, with `None` for undefined denominators (`0` allocation, `0` award, zero MAD) and strict causal date cutoffs (`expenditure_date <= exp_date`).
5. **Splitting & Validation (`ml/src/ml/pipelines/`):** `OrgGroupedSplitter` (70/15/15 org-level separation), `DocumentTemplateSplitter` (template-family separation), and fail-closed `FinancialDatasetValidator`.
6. **Evaluation & MLOps (`ml/src/ml/evaluation/`, `experiments/`, `registry/`):** Metric suites across ProofExtract, ExplainMyAlert, AskJANVISHWAS, AnomalyLab, and MLOps, backed by local JSON manifests and SHA-256 registry verification.

---

## 3. Approved Boundaries Still Gated (Not Implemented in 15.1)

- Model training, OCR model inference endpoints, external LLM API integrations, and production `services/api/` routes remain **not implemented** and gated on Phase 15.2+ and governance approvals `D-17`–`D-21`.
