# PHASE 15.4 COMPLETION REPORT — AskJANVISHWAS

**Project:** TrustSetu360 × JANVISHWAS  
**Phase:** 15.4 — AskJANVISHWAS: Public Knowledge Retrieval, ONNX Embeddings, Hybrid RRF, Grounded Answer Generation & Citizen AI UI  
**Date:** 2026-11-29  
**Status:** Implemented & Verified (Production LLM/Rollout remains Fail-Closed Gated on D-19 / D-20)

---

## 1. Executive Summary

Phase 15.4 implements **AskJANVISHWAS**, a full-stack public transparency question-answering assistant built strictly over currently **published** JANVISHWAS public disclosure snapshots (`status = 'published'`). All financial figures remain exact `Decimal`/INR strings, every claim carries `[CIT-xx]` provenance attribution, ambiguous NGO queries return explicit clarification options, private/unpublished data requests and prompt injections fail closed, and moderator approval/retraction events synchronously invalidate retrieval state and active conversations.

No Phase 15.5 (`AnomalyLab` / unsupervised fraud modeling) work was started.

---

## 2. Architecture & Component Summary

1. **ML Retrieval & NLP Package ([`ml/src/ml/retrieval/`](ml/src/ml/retrieval/__init__.py)):**
   - `contracts.py`: Typed Pydantic v2 contracts across 17 `AskIntent` categories, 5 `AnswerabilityStatus` states, `PublicCorpusChunk`, `PublicCorpusManifest`, `FinancialFactItem`, `PublicCitation`, `AskAnswerResponse`, and `AskValidationReport`.
   - `corpus_builder.py`: Unicode NFC normalization, safe HTML/control scrub, strict `status == 'published'` filtering, provenance-bound fact chunking, restricted-pattern guard, SHA-256 manifest generation (`262` chunks across `24` synthetic published NGOs; `6` non-published snapshots excluded).
   - `query_parser.py`: Deterministic EN / HI / MR language detection, private-data & prompt-injection detector, FY/reporting-period parser, 17-class intent recognizer, and non-guessing NGO entity resolver with clarification candidates.
   - `embeddings.py`: CPU ONNX inference via `fastembed` (`0.9.1`) + `onnxruntime` (`1.32.0`) for `BAAI/bge-small-en-v1.5` (384d, MIT) and `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384d, Apache-2.0) with ONNX session warmup, explicit L2 unit normalization, ONNX SHA-256 manifest checks, inverted-posting `BM25KeywordRetriever`, pre-indexed zero-copy/`np.argpartition` `LocalCosineVectorIndex` (with OpenBLAS `build()` warmup), and Reciprocal Rank Fusion (`HybridRetriever`).
   - `prompts.py` & `validators.py`: Delimiter-framed `<UNTRUSTED_PUBLIC_CONTEXT>` / `<UNTRUSTED_USER_QUESTION>` prompt spec (`15.4.0`) + citation/numerical/safety/live-publication validator (`validate_public_answer_grounding`).
   - `answer_engine.py`: Structured public-profile extraction + hybrid retrieval + deterministic EN/HI/MR generation + strictly gated optional LLM RAG (`DisabledProvider` default) + bounded ephemeral `ConversationManager` + final live publication check right before returning.
   - `eval_v2.py`: `384`-case multilingual evaluation generator & runner (`336` EN + `24` HI + `24` MR in [`ml/datasets/evaluation/askjanvishwas_v2.json`](ml/datasets/evaluation/askjanvishwas_v2.json)) with strictly separated `en`/`hi`/`mr` metrics.

2. **FastAPI Backend Module ([`services/api/src/trustsetu/modules/askjanvishwas/`](services/api/src/trustsetu/modules/askjanvishwas/router.py)):**
   - Endpoints under `/api/v1`:
     - `POST /api/v1/public/ngos/{organization_id}/questions` (`AI_API.md §6`)
     - `POST /api/v1/public/questions`
     - `DELETE /api/v1/public/conversations/{conversation_id}`
   - Governance gates in `core/config.py`: `ASKJANVISHWAS_ENABLED=True`, `ASKJANVISHWAS_ALLOW_IN_PRODUCTION=False` (`503` in production pending D-20), `ASKJANVISHWAS_LLM_ENABLED=False`, `ASKJANVISHWAS_ALLOW_LLM_IN_PRODUCTION=False` (pending D-19), `ASKJANVISHWAS_RATE_LIMIT_PER_MIN=30`.
   - Publication/retraction lifecycle invalidation hooks wired in `disclosures/publication_service.py` on both `approve_and_publish_snapshot` and `retract_published_snapshot`.
   - OpenAPI documented routes increased from `84` to **`87`** paths.

3. **Frontend Citizen UI ([`apps/web/src/features/askjanvishwas/`](apps/web/src/features/askjanvishwas/pages/AskJanvishwasPage.tsx)):**
   - Dedicated public route `/ask` (`AskJanvishwasPage`) + top navigation link in `PublicShell.tsx`.
   - Reusable multi-turn `AskAssistantPanel` embedded on both `/ask` and `NgoTransparencyProfilePage.tsx` (`#section-ask` *"Ask about this NGO"*).
   - Displays EN/HI/MR language toggle, suggested starter prompts, grounded INR facts table, source/period/snapshot attribution badges, interactive disambiguation selector pills, clickable citations, error/429 retry recovery, and `New conversation` reset.

---

## 3. Verified Execution Evidence

| Check | Scope | Result |
|---|---|---|
| ML Evaluation Suite (`askjanvishwas_cli.py`) | 384 evaluation cases (`336` EN / `24` HI / `24` MR), 262 chunks, Exps A–F, 100/1000 NGO scale | Status acc `1.0`, Intent acc `1.0`, Recall@5 `1.0`, MRR `0.9401` (EN MRR `0.998`, HI MRR `0.5476`, MR MRR `0.6429` reported separately), Retraction `1.0`, 1,000-NGO `p95` `86.58 ms` (`24.86 ms` org-filtered), Exp D/F Passed, Exp E `BLOCKED / NOT_RUN` |
| ML Pytest Suite (`ml/tests`) | 10 test modules | **105 passed** (`180.29s`) |
| Backend AskJANVISHWAS PostgreSQL Integration (`test_phase15_4_askjanvishwas.py`) | Golden 12L/10L/7.6L, multi-turn, private/SQLi refusal, v2 replacement, retraction, race, 503 gate, 429 limit | **1/1 passed** |
| Full Backend Regression (`services/api/tests`) | All 221 backend tests (incl. ProofExtract `worker_adapter` unit tests & RapidOCR end-to-end subprocess test) | **221 passed, 0 failed** (`222.86s`) |
| Backend Static Typecheck (`mypy`) | `modules/proofextract` + `modules/askjanvishwas` (11 source files) | **0 issues** |
| Frontend Build & Lint (`eslint . --max-warnings 0`, `tsc && vite build`) | Full `apps/web` TypeScript & bundle (`813` modules) | **Exit 0, 0 warnings** |
| Frontend Vitest Suite (`apps/web/src/test/`) | 12 test files | **50 passed across 12 files** (`52.81s`) |
| Security Audit (`scripts/security_check.py`) | 546 files, `.gitignore`, `.env.example`, RBAC/audit sanitization | **7/7 PASSED** |
| Live API Smoke Suite (`scripts/verify_api_live.py`) | 10 live endpoints & OpenAPI (`87` paths) + HTTP checks on `:8000` | **10/10 PASSED** |
| Live Headless Chrome CDP E2E (`phase15_4_cdp_e2e.mjs`) | Real `chrome.exe` headless CDP vs `:5173` + `:8000` (`Community Water Access Initiative` + `v1 -> v2 -> retract` fixture, citations, follow-ups, private denial, keyboard `Tab`/`Enter`, `320px`/`375px`/`1440px`) | **ALL E2E FLOWS PASSED** (`0` page errors, `0` HTTP 5xx; note pre-existing `PublicShell` single-row nav measured `388px` min-width at `320px`/`375px`) |
