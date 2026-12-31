# TrustSetu360 × JANVISHWAS — Complete AI/ML Module Inventory (Step 07)

**Date:** 2026-12-28  
**Runtime Controls:** `AI_PROVIDER="disabled"`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`

| Capability | Category | Implementation Location | Artifacts / Dependencies | Website Integration | Status |
|---|---|---|---|---|---|
| **ProofExtract OCR** | Pretrained ONNX + Rules | `ml/src/ml/document_ai/`, `modules/proofextract/` | `rapidocr_onnxruntime==1.2.3` (`ch_PP-OCRv3`), `pdfplumber`, `pypdfium2`, `opencv-python` | `DocumentDetailPage` / `ProofExtractPanel` (`PROOFEXTRACT_ENABLED=false` default) | **PARTIALLY_VERIFIED** (synthetic `n=10` improved; `D-17`/`D-18` pending) |
| **AnomalyLab** | Trained Unsupervised ML (+ Research Supervised) | `ml/src/ml/anomaly/`, `run_step07_anomalylab_eval.py` | `ml/artifacts/anomalylab/exp_15_5_001/model.joblib`, `preprocessor.joblib` (`8/8` SHA-256) | Metadata only on `/admin/ai-ops` (`offline_research_only`) | **PARTIALLY_VERIFIED** (`exp_15_7_002` compared 6 models; `D-17`/`D-21` pending) |
| **AskJANVISHWAS** | Hybrid Retrieval (Lexical + Pretrained ONNX) | `ml/src/ml/retrieval/`, `modules/askjanvishwas/` | `bge-small-en-v1.5` & `paraphrase-multilingual-MiniLM-L12-v2` ONNX + Devanagari glossary | `AskJanvishwasPage` (`/ask`), `AskAssistantPanel` | **VERIFIED** (dev/test; prod `D-20` pending) |
| **ExplainMyAlert** | Rule-Based Templates + Gated LLM Adapter | `ml/src/ml/explanation/`, `modules/explainmyalert/` | `EXPLAINMYALERT_EXPERIMENT_MANIFEST.json` (`v15.3.0`) | `FindingDetailPage` / `ExplainMyAlertPanel`, `ImportsPage` (`Explain`) | **VERIFIED** (deterministic; LLM off pending `D-19`) |
| **GrantTrace Reconciliation** | Deterministic Calculation / Rule Engine | `modules/reconciliation/rules/` (`RULE-01`..`10`) | Pure Python + `NUMERIC(18,2)` + SHA-256 fingerprints | `ReconciliationPage`, `FindingDetailPage` | **VERIFIED** (NOT ML) |
| **Document Classification** | Rule-Based Heuristic | `ml/src/ml/document_ai/classifier.py` | Deterministic keyword/layout heuristics | Inside ProofExtract pipeline | **VERIFIED** (NOT trained ML) |
| **Duplicate Detection** | Deterministic Exact + Fingerprint | `rule01_duplicate_invoice.py`, `rule08_duplicate_document.py`, SHA-256 | PostgreSQL + exact hashes | `ReconciliationPage`, `DocumentsPage`, `ImportsPage` | **VERIFIED** (NOT trained ML) |
| **Entity Matching** | Deterministic Normalization / Fuzzy | `modules/integrations/matching/reconciler.py`, `query_parser.py` | `SequenceMatcher` + canonical ID matching | `SourcesPage`, `AskJanvishwasPage` | **VERIFIED** (NOT trained ML) |
| **Financial Risk Scoring** | Explicitly Prohibited (`S-04`) | None | None | None | **NOT_APPLICABLE** (No NGO fraud/trustworthiness score allowed) |
| **Document Summarization (GenAI)** | Generative AI | Disabled (`OpenAICompatibleProvider` adapter only) | None (`AI_API_KEY` empty) | Disabled | **NOT_IMPLEMENTED** / **BLOCKED** (`D-19`) |
| **MLOps Registry & Monitoring** | Platform Engineering | `ml/src/ml/mlops/`, `modules/ai_governance/` | `ml_model_versions`, `ml_model_events`, Prometheus metrics text | `/admin/ai-ops` (`AiOperationsPage`) | **VERIFIED** |
