# TrustSetu360 × JANVISHWAS — ProofExtract OCR Accuracy Report (Step 09)

**Date:** 2026-12-30  
**Status:** **`PARTIALLY_VERIFIED`** *(synthetic English verified; real scanned EN/HI/MR NGO invoices remain **`INSUFFICIENT_DATA`** pending `D-17`/`D-18`)*

## 1. Benchmark Metrics (Synthetic `n=10` Unseen Test Slice)

Source: `ml/reports/proofextract_step07/benchmark_results.json` (`rapidocr_onnxruntime==1.2.3`, PP-OCRv3 ONNX `3/3` SHA-256 verified):

| Experiment | Vendor CER *(Target `<=0.10`)* | Vendor F1 | Invoice # EM | Total Amt EM *(Target `>=0.98`)* | Field F1 | Doc EM | p50 Latency |
|---|---|---|---|---|---|---|---|
| Exp B (`RapidOCR Raw`) | `0.4720` → **`0.0000`** | `0.3175` → **`1.0000`** | `0.60` → **`1.00`** | `0.80` → `0.90` | `0.7647` → **`0.9870`** | `0.20` → **`0.90`** | `13,995.08 ms` |
| Exp C (`contrast_deskew + bilateral`) | `0.4566` → **`0.0991`** | `0.4444` → **`0.8889`** | `0.70` → **`1.00`** | `0.70` → **`1.00`** | `0.9744` | **`0.90`** | `13,225.85 ms` |
| Exp D (`binarize_clean`) | `0.2068` | — | — | — | `0.9474` | `0.80` | — |
| Exp E (`multipage_hybrid`) | `0.2715` → `0.2601` | — | `0.90` → **`1.00`** | — | `0.8421` → `0.8462` | `0.40` | — |

## 2. Step 09 Live Execution Evidence

- **Isolated Playwright E2E (`J06 & J07`):** Uploaded `step08_eval_invoice.pdf` → executed isolated subprocess worker → persisted `document_extractions` → displayed exact bounding boxes, uncalibrated heuristic confidences, `SUGGESTED` banner, and human-in-the-loop review actions (`j07_proofextract_live.png`). Runtime telemetry observed on `/admin/ai-ops`: **`Samples: 1 · p50: 6521.64 ms · p95: 6521.64 ms`**.
- **Proposed Targets Assessment:**
  - `Vendor-name CER <= 10%`: **Met on synthetic `Exp B` (`0.00%`) & `Exp C` (`9.91%`)**; **NOT YET PROVEN** on real NGO scans.
  - `Financial amount EM >= 98%`: **Met on synthetic `Exp C` (`100%`)**, missed on `Exp B` (`90%`); **NOT YET PROVEN** on real NGO scans.
- **Safety:** Never auto-commits extracted amounts to posted expenditures; `PROOFEXTRACT_ENABLED=false` in production default.
