# Phase 15.2 Completion Report — ProofExtract Document Intelligence

**Date:** 2026-11-27  
**Project:** TrustSetu360 × JANVISHWAS  
**Scope:** Phase 15.2 — ProofExtract Intelligent Document Processing, OCR, Computer Vision, Structured Field Extraction, Benchmarking, and Gated Application Integration  
**Governance Status:** Synthetic/research evaluation complete; **production ProofExtract remains DISABLED by default (`PROOFEXTRACT_ENABLED=False`, `AI_PROVIDER="disabled"`) and hard-blocked in `APP_ENV="production"` pending governance decisions `D-17` and `D-18`.**

---

## 1. Executive Summary

Phase 15.2 delivered a real, CPU-executable ProofExtract pipeline spanning isolated ML workers, OpenCV preprocessing, RapidOCR ONNX inference, native PDF parsing, deterministic financial normalization and arithmetic checks, Postgres migration `0011`, controlled FastAPI endpoints, human review/correction auditability, unposted `status='draft'` expenditure prefill, and React document-detail UI integration.

No dummy OCR outputs, fabricated confidences, or fake field values were used anywhere in the pipeline, tests, or benchmarks. All metrics reported in [PROOFEXTRACT_EXPERIMENT_MANIFEST.json](file:///d:/Projects/TrustSetu360/PROOFEXTRACT_EXPERIMENT_MANIFEST.json) and [ml/reports/proofextract/benchmark_results.json](file:///d:/Projects/TrustSetu360/ml/reports/proofextract/benchmark_results.json) come from actual pipeline execution against synthetic unseen-template fixtures.

---

## 2. Delivered Components

| Layer | Key Artifacts | Verification |
|---|---|---|
| **ML Inference Package (`ml/src/ml/document_ai/`)** | `contracts.py`, `file_guard.py`, `classifier.py`, `native_pdf.py`, `cv_preprocessing.py`, `ocr_engine.py`, `layout_analyzer.py`, `normalization.py`, `field_extractor.py`, `validator.py`, `confidence.py`, `pipeline.py`, `worker.py` | 88 ML pytest tests pass (`28.91s`), incl. real RapidOCR CPU inference, SHA-256 artifact checks, and fail-closed timeouts |
| **Synthetic Dataset V2 & Golden Invoice** | 500 template-grouped multi-format documents (`350` dev / `150` unseen test) + Golden Synthetic Invoice `SYN-INV-2026-001` (`native_pdf`, `scanned_pdf`, `scanned_png`) | `expand-dataset` (77.64s) & `verify-golden` executed |
| **Benchmark & Evaluation** | `benchmark.py`, `proofextract_cli.py`, `ml/reports/proofextract/benchmark_results.json` | 5 experiments (`A`–`E`, `--max-per-slice 10`) executed on unseen `test` split |
| **Database Migration (`0011`)** | [0011_phase15_2_proofextract.py](file:///d:/Projects/TrustSetu360/services/api/alembic/versions/0011_phase15_2_proofextract.py), `document_extractions`, `document_extraction_corrections` | `alembic upgrade head` -> `0011 (head)`; RLS + `REVOKE DELETE/UPDATE` on `trustsetu_app` verified |
| **Backend API (`services/api/src/trustsetu/modules/proofextract/`)** | `schemas.py`, `worker_adapter.py`, `service.py`, `router.py`, registered in `main.py` (`81` OpenAPI paths total) | `mypy` clean (`0` errors / `82` files); `3/3` Phase 15.2 integration tests (`22.06s`) + core regression suite |
| **Frontend (`apps/web/src/`)** | [ProofExtractPanel.tsx](file:///d:/Projects/TrustSetu360/apps/web/src/components/ProofExtractPanel.tsx), [DocumentDetailPage.tsx](file:///d:/Projects/TrustSetu360/apps/web/src/pages/ngo/DocumentDetailPage.tsx), [api.ts](file:///d:/Projects/TrustSetu360/apps/web/src/lib/api.ts) | `eslint --max-warnings 0`, `tsc --noEmit`, `vite build` (`809` modules), `vitest` (`45/45` across 10 files) |

---

## 3. Benchmark Results Summary (Synthetic Unseen Templates, `max_per_slice=10`)

Measured by `python -m ml.scripts.proofextract_cli run-benchmark --max-per-slice 10` (`OMP_NUM_THREADS=2`):

| Experiment | Scope | Field F1 | Doc EM | Abstention Rate | High-Conf Error Rate | p50 (ms) | p95 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| **A: Native PDF** | `native_pdf` (`n=10`) | 0.9870 | 0.9000 | 0.1000 | 0.0000 | 52.50 | 355.94 |
| **B: Raw RapidOCR** | Visual slice (`n=10`) | 0.7647 | 0.2000 | 0.3000 | 0.1250 | 11919.56 | 27160.83 |
| **C: `contrast_deskew` + RapidOCR** | Visual slice (`n=10`) | 0.7941 | 0.4000 | 0.6000 | 0.0833 | 5804.78 | 7010.58 |
| **D: `binarize_clean` + RapidOCR** | Visual slice (`n=10`) | 0.9459 | 0.9000 | 0.3000 | 0.0000 | 5740.93 | 6269.34 |
| **E: Multipage Hybrid** | `multipage_hybrid` (`n=10`) | 0.8421 | 0.4000 | 0.1000 | 0.1562 | 4847.94 | 6053.98 |

---

## 4. Safety, Privacy & Governance Verification

- **Fail-Closed Defaults:** `PROOFEXTRACT_ENABLED=False` and `PROOFEXTRACT_ALLOW_IN_PRODUCTION=False` in [config.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/core/config.py); `APP_ENV="production"` returns HTTP `503 DEPENDENCY_UNAVAILABLE`.
- **Worker Isolation:** Private document bytes retrieved from MinIO by backend service, SHA-256 verified, and passed to an OS subprocess with stripped environment (zero DB URLs, session secrets, CSRF keys, or MinIO credentials). `storage_key` never appears in API DTOs or logs.
- **Immutable History & Human-in-the-Loop:** `document_extractions.extracted_fields` remains untouched after review; every accept/correct/reject/confirm is logged append-only in `document_extraction_corrections` and `audit_events`. Draft expenditure creation produces `status='draft'` + `EvidenceLink` only after explicit human confirmation (`status == 'confirmed'`).
- **Scope Boundary:** Phase 15.3 (ExplainMyAlert, AskJANVISHWAS, AnomalyLab) was not started.
