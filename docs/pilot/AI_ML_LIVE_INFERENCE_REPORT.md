# TrustSetu360 × JANVISHWAS — AI/ML Live Inference Report (Step 08)

**Date:** 2026-12-29  
**Host Hardware:** Intel Core i5-1135G7 (`4C/8T`), `7.7 GB` RAM, CPU-only (no CUDA GPU)  
**Verification Script:** [`scripts/verify-models.ps1`](../../scripts/verify-models.ps1) → [`scripts/verify_models.py`](../../scripts/verify_models.py)  
**Safety Posture:** `AI_PROVIDER=disabled`, `auto_retrain_enabled=false`, `auto_promote_enabled=false`, `PROOFEXTRACT_ENABLED=false` (prod default).

## 1. Live Local Verification Summary (`all_ok: true`, Exit `0`)

| Module | Artifact Integrity (SHA-256) | Live Inference Result | Latency | Runtime / Mode |
|---|---|---|---|---|
| **AnomalyLab (`exp_15_5_001`)** | `8/8` verified | `decision_function` score `0.1436` (`16` features) | `65.99 ms` | Offline research only (`production_deployment_allowed=false`) |
| **AskJANVISHWAS (`15.4.0` / `15.7.0`)** | `2/2` ONNX verified | EN `answered`, HI `answered`, MR `answered`; HI/MR glossary expansion active | EN `47.2 ms`, HI `0.66 ms`, MR `0.45 ms` | CPU ONNX (`fastembed`) + BM25 + Devanagari glossary |
| **ExplainMyAlert (`15.3.0`)** | N/A (template engine) | Template version `15.3.0` active; Ollama loopback probe cleanly reports `unavailable` | `<5 ms` | Deterministic templates (zero LLM egress) |
| **ProofExtract (`15.7.0`)** | `3/3` PP-OCRv3 ONNX verified | `status=suggested` on synthetic PDF; extracted `vendor_name="Narmada Pipe Works Pvt Ltd"`, `invoice_number="INV-S08-001"`, `invoice_date="2026-10-15"`, `total_amount="24500.00"`, `currency="INR"` | `1381.2 ms` | Isolated subprocess worker (`native_pdf` / `rapidocr_onnxruntime==1.2.3`) |

## 2. Live Browser-to-Backend ProofExtract Verification

During Step 08 isolated Playwright E2E (`J06 & J07` against disposable `trustsetu_e2e_step08` + `private-evidence-e2e-step08` with `PROOFEXTRACT_ENABLED=true`):
- Uploaded `step08_eval_invoice.pdf` (`785 B`).
- Triggered `Extract Fields (AI Suggestion)` from `DocumentDetailPage` → backend executed `ml.document_ai.worker` inside a stripped-environment subprocess, persisted `document_extractions` (`291592b0-ebde-4970-83fb-aadf4e46a9ce`), returned `HTTP 200 OK` on detail & history endpoints.
- Rendered exact bounding boxes, uncalibrated heuristic confidence scores, `SUGGESTED` banner, and human-in-the-loop review controls (`Accept suggestion`, `Save Edits`, `Confirm Suggestions`, `Reject All`). Evidence: `docs/evidence/step08/screenshots/j07_proofextract_live.png`.

## 3. Optional Local Generative AI Adapter (Ollama)

- Adapter implemented in [`ml/src/ml/explanation/providers.py`](../../ml/src/ml/explanation/providers.py): `ollama_local` OpenAI-compatible loopback provider + `check_ollama_availability()` (`GET {base_url}/api/tags`, loopback-only enforcement, `<=5s` timeout, fail-closed, never raises).
- Exposed truthfully in `/api/v1/admin/ai-ops/overview` (`provider_readiness.ollama_local`) and `scripts/check-health.ps1`.
- Host probe result: **Ollama binary is not installed or running** (`available=false`, `status="unavailable"`). Zero external paid LLM APIs were invoked; `AI_PROVIDER=disabled` remains default.

## 4. Production Gates

No experimental model was promoted automatically. All AI capabilities remain gated pending Governance Decisions `D-17` through `D-22`.
