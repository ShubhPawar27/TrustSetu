# TrustSetu360 × JANVISHWAS — ProofExtract OCR Improvement Report (Step 07)

**Date:** 2026-12-28  
**Hardware:** `11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz` (`4` cores / `8` threads), `7.7 GB` RAM, CPU-only  
**Dataset:** `ml/datasets/proofextract_v2/annotations_v2.json` (`dev=350`, `test=150`; synthetic unseen templates, `n=10` per benchmark slice)  
**Baseline Artifact:** `ml/reports/proofextract/benchmark_results.json` (immutable)  
**Step 07 Artifact:** `ml/reports/proofextract_step07/benchmark_results.json`

## 1. Root Causes Diagnosed (Strictly on `dev` Split)

1. **PP-OCRv3 Space Dropping:** Chinese-pretrained `ch_PP-OCRv3` fused English CamelCase tokens (e.g., `SangamEquipmentPvtLtd (SYNTHETIC)` instead of `Sangam Equipment Pvt Ltd (SYNTHETIC)`), destroying token F1 and inflating CER even when every character was correct.
2. **Median Blur Punctuation Destruction:** `cv2.medianBlur(gray, 3)` eroded thin colons (`:`), periods (`.`), and hyphens (`-`) on low-res JPEGs and blurred scans, causing strict `_VENDOR_LABEL_RE` misses (`CER = 1.0`).
3. **Document-Type Heading Misses:** When OCR dropped `"Payment Voucher"` / `"Receipt"` headings, `_extract_invoice_number` skipped `_VOUCHER_NUM_PATTERNS` / `_RECEIPT_REF_PATTERNS` even when `transaction_reference` (`VCH-2024-10003`, `RCP-2026-10008`) was extracted correctly.

## 2. Implemented Engineering Changes

- [field_extractor.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/field_extractor.py) (`EXTRACTOR_VERSION = "15.7.0"`):
  - Added general `_restore_ocr_spacing()` (CamelCase + corporate suffix splitter for OCR-origin spans).
  - Relaxed colon tolerance (`[:\-;]` and no-colon `_VENDOR_NO_COLON_RE`) and fused total-label regexes (`GrandTotal`, `TotalAmount`, `NetPayable`).
  - Added voucher/receipt/transaction reference fallback patterns inside `_extract_invoice_number`.
- [cv_preprocessing.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/cv_preprocessing.py) (`CV_PREPROCESSING_VERSION = "15.7.0"`):
  - Replaced `cv2.medianBlur(gray, 3)` in `contrast_deskew` with edge-preserving `cv2.bilateralFilter(gray, 5, 40, 40)` and raised `MIN_TARGET_WIDTH` from `1100` to `1400`.

## 3. Measured Before vs After (`n=10` Unseen Test Slice)

| Experiment | `vendor_name_cer` Before | **`vendor_name_cer` After** | `vendor_f1` Before | **`vendor_f1` After** | `inv_em` Before | **`inv_em` After** | `amt_em` Before | **`amt_em` After** | `field_f1` Before | **`field_f1` After** | `doc_em` Before | **`doc_em` After** | `p50_ms` After |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Exp A (Native PDF)** | `0.0000` | **`0.0000`** | `1.0000` | **`1.0000`** | `1.00` | **`1.00`** | `1.00` | **`1.00`** | `0.9870` | **`0.9870`** | `0.90` | **`0.90`** | `45.85` |
| **Exp B (RapidOCR Raw)** | `0.4720` | **`0.0000`** | `0.3175` | **`1.0000`** | `0.60` | **`1.00`** | `0.80` | **`0.90`** | `0.7647` | **`0.9870`** | `0.20` | **`0.90`** | `13,995.08` |
| **Exp C (Contrast + Bilateral + Deskew)** | `0.4566` | **`0.0991`** | `0.4444` | **`0.8889`** | `0.70` | **`1.00`** | `0.70` | **`1.00`** | — | **`0.9744`** | — | **`0.90`** | `13,225.85` |
| **Exp D (Binarize Clean)** | — | **`0.2068`** | — | **`0.7778`** | — | **`1.00`** | — | **`0.90`** | — | **`0.9474`** | — | **`0.80`** | `12,972.89` |
| **Exp E (Multipage Hybrid)** | `0.2715` | **`0.2601`** | `0.8167` | **`0.8167`** | `0.90` | **`1.00`** | `1.00` | **`1.00`** | `0.8421` | **`0.8462`** | `0.40` | **`0.40`** | `12,515.05` |

## 4. Target Assessment & Honest Caveats

- **Target `vendor_name_cer <= 0.10`:** **ACHIEVED on synthetic `n=10` unseen test slice** for both `Exp B Raw` (`0.0000`) and `Exp C contrast_deskew` (`0.0991`).
- **Caveats (CRITICAL):**
  - Evaluated strictly on `10` synthetic English invoice/voucher templates per slice — **NOT empirical accuracy on real-world scanned NGO invoices**.
  - Hindi and Marathi Devanagari OCR remains unvalidated on real documents (`ch_PP-OCRv3` is primarily Chinese/English).
  - CPU latency (`~13.2s` median per scanned document) requires async worker queues before pilot scale.
  - Production gating (`PROOFEXTRACT_ENABLED=false` default, `D-17`/`D-18` pending) and mandatory human confirmation remain strictly enforced.
