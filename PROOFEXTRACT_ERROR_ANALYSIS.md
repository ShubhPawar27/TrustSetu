# ProofExtract Error Analysis — Phase 15.2

Every error mode documented below was directly observed during execution of [benchmark_results.json](file:///d:/Projects/TrustSetu360/ml/reports/proofextract/benchmark_results.json) and [golden_verification.json](file:///d:/Projects/TrustSetu360/ml/reports/proofextract/golden_verification.json).

---

## 1. Observed Failure Modes & Root Causes

| Mode | Observed Symptom | Affected Slice / Example | Root Cause | Pipeline Mitigation |
|---|---|---|---|---|
| **1. Inter-word space collapse in OCR recognition** | `vendor_name` extracted as `"ExampleWaterEquipmentSupplier"` instead of `"Example Water Equipment Supplier"` | `golden_invoice_2026_001_scanned.pdf` (150 DPI render + `contrast_deskew`); also lowered `vendor_name_token_f1` to `0.3750` on `scanned_pdf` in Experiment C | RapidOCR DBNet merged tightly kerned capitalized header words into one bounding box, and CTC decoder omitted spaces without a post-dictionary splitter | Human edit/correction UI highlights extracted vendor for quick spacing correction; `binarize_clean` improved `vendor_name_token_f1` to **`0.8889`** (`CER = 0.1111`) |
| **2. JPEG & Low-DPI Scanned Number Confusion** | `invoice_number_em = 0.0000` on `image_jpeg` (`n=2`), `total_amount_em = 0.5000` on `scanned_pdf` (`n=4`) in Experiment C | `condition_breakdown_experiment_c` (`image_jpeg`, `scanned_pdf`) | DCT ringing artifacts around alphanumeric hyphens/digits caused missed characters or misread invoice suffixes; `contrast_deskew` left low-contrast background texture | Abstention gate caught `100%` of `image_jpeg` failures (`abstention_rate = 1.0`); `Experiment D (binarize_clean)` eliminated ringing and raised `invoice_number_em` & `total_amount_em` to **`0.9000`** |
| **3. Heavy Gaussian Blur Loss of Total/Vendor** | `vendor_name_token_f1 = 0.0`, `total_amount_em = 0.0` | `blurred` (`n=1`) in Experiment C | High blur degraded small table row numerals below DBNet detection threshold | Confidence/validator marked document `needs_manual_review` (`abstention_rate = 1.0`, `incorrect_high_conf_rate = 0.0`) |
| **4. Unnormalized Rotation Slowdown in Raw Mode** | `p95_latency_ms = 27,160.83 ms` in `Experiment B (raw)` | Unresized rotated/high-res visual fixtures | Without CV width capping (`MAX_TARGET_WIDTH = 1600`) and deskew, 90/180/270-deg fallback re-ran full high-res detection | `contrast_deskew` & `binarize_clean` resize to `<=1600px` and deskew upfront, cutting p95 from `27,160 ms` to **`6,269 ms`** |
| **5. Multipage Cross-Page Header Interference** | `doc_em = 0.4000` and `incorrect_high_conf_rate = 0.1562` in `Experiment E` | `multipage_hybrid` (`n=10`) | Secondary annexure pages in hybrid PDFs occasionally introduced competing candidate dates or reference numbers when page 1 text was noisy | Layout scoring prioritizes explicit invoice/total anchors (`Total Amount`, `Grand Total`), and all suggestions require human confirmation |

---

## 2. Guardrail Verification

- Across `Experiment A (native_pdf)` and `Experiment D (binarize_clean)`, **`incorrect_high_conf_rate = 0.0000`**, confirming that no false extraction was marked high-confidence in those runs.
- In `test_proofextract_pipeline.py`, arithmetic contradiction (`subtotal + tax != total`), non-INR foreign currency (`USD`), missing totals, and conflicting amounts deterministically force `needs_manual_review` and surface human-readable `abstention_reasons` and warnings.
