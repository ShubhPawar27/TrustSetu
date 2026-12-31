# TrustSetu360 × JANVISHWAS — AI/ML Integration Audit (Step 06B)

**Date:** 2026-12-28  
**Runtime Flags:** `AI_PROVIDER="disabled"`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`, `PROOFEXTRACT_ENABLED=false` (default; `true` only inside isolated E2E test harness).

## 1. Module-by-Module Technical Classification

| Capability | Actual Mechanism | Artifact / Manifest | Registry State (`ml_model_versions`) | Backend & Frontend Integration | Automated Tests | Classification |
|---|---|---|---|---|---|---|
| **GrantTrace (`RULE-01`..`RULE-10`)** | Deterministic Python financial rules & SHA-256 fingerprints | Code-based (`modules/reconciliation/rules/`) | Not ML | `/reconciliations/*`, `ReconciliationPage`, `FindingDetailPage` | Unit + Integration + PW J07 | **Deterministic Rule Engine (Not ML)** |
| **ProofExtract** | Native PDF (`pdfplumber`/`pypdfium2`) + optional RapidOCR `ch_PP-OCRv3` ONNX subprocess worker | `ml/artifacts/proofextract/model_manifest.json` | `proofextract_ocr` `15.2.0` (`STAGING_APPROVED`, prod `False`) | `/documents/*/extractions`, `ProofExtractPanel` | `test_proofextract_pipeline.py` + `test_phase15_2_proofextract.py` + PW J05 | **Pretrained ONNX OCR + Rules** |
| **ExplainMyAlert** | Deterministic versioned templates (`en`/`hi`/`mr`, `v15.3.0`); optional LLM disabled | `EXPLAINMYALERT_EXPERIMENT_MANIFEST.json` | `explainmyalert_grounded` `15.3.0` (`STAGING_APPROVED`, prod `False`) | `/findings/*/explanation`, `/inputs/explain-validation`, `ExplainMyAlertPanel`, `ImportsPage` | `test_explainmyalert.py` + `test_ai_provider_adapters.py` + PW J07 | **Deterministic Templates + Gated LLM Adapter** |
| **AskJANVISHWAS** | Authoritative SQL + Okapi BM25 + optional ONNX cosine vectors (`fastembed`, RRF `k=60`); optional LLM disabled | `ml/artifacts/askjanvishwas/model_manifest.json` + 2 cached ONNX models (`bge-small-en-v1.5`, `paraphrase-multilingual-MiniLM-L12-v2`) | `askjanvishwas_hybrid` `15.4.0` (`STAGING_APPROVED`, prod `False`) | `/public/questions`, `/public/ngos/{id}/questions`, `AskJanvishwasPage`, `AskAssistantPanel` | `test_askjanvishwas.py` + `test_phase15_4_askjanvishwas.py` + PW J10 | **Hybrid Retrieval (Lexical + Pretrained ONNX) + Gated LLM** |
| **AnomalyLab** | Locally trained `scikit-learn==1.9.1` `IsolationForest` (`n_estimators=300`, `16` features, `seed=42`) | `ml/artifacts/anomalylab/exp_15_5_001/` (`model.joblib`, `preprocessor.joblib`, `8/8` checksums OK) | `anomalylab_iforest` `15.5.0` (`STAGING_APPROVED`, prod `False`) | Metadata summary ONLY on `/admin/ai-ops`; operational scoring blocked (`offline_research_only`) | `test_anomalylab_phase15_5.py` + `test_step06_full_integration.py` + PW J12 | **Trained Unsupervised ML (Synthetic Research Only)** |
| **MLOps Registry & Policy Engine** | 9-state lifecycle, `SELECT FOR UPDATE`, additive SHA-256 verification fix, Prometheus text metrics | `ml/mlops/`, `modules/ai_governance/` | `4` rows in `ml_model_versions` | `/admin/ai-ops/*`, `AiOperationsPage` | `test_mlops_phase15_6.py` + `test_ai_governance.py` + PW J12 | **Platform Governance Infrastructure** |

## 2. Capabilities Not Implemented / Deferred

- **Document Classification (ML), Entity Matching (ML), Generative Summarization, Live External RAG LLM:** **NOT_IMPLEMENTED / GATED** (`AI_PROVIDER="disabled"`, pending `D-17`–`D-20`). Rule-based validations and deterministic matching (`reconciler.py`) are used instead and are **not** described as trained ML models.
- **Automated Retraining & Promotion:** Explicitly disabled (`auto_retrain_enabled=false`, `auto_promote_enabled=false`).

## 3. Privacy & External Egress Controls

- Zero private vendor invoices, ledger transactions, or PII are transmitted to any external AI provider.
- Subprocess OCR worker (`worker_adapter.py`) runs with a stripped environment.
- `verify_local_manifest_checksums()` (fixed in Step 06) validates ONNX SHA-256 checksums additively across both `"models"` + `"onnx_files"` and `"model_files"` manifests.
- Note: stored `last_integrity_check` metadata in primary `trustsetu` predates the Step 06 fix (`2026-12-02`); running `Verify SHA-256` on `/admin/ai-ops` updates it live (`verified: 2` confirmed on `test_step06_admin_summary_and_ai_ops_readiness` and PW Journey 12 HTTP `200`).
