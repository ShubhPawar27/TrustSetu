# ProofExtract Evaluation Report — Phase 15.2

**Dataset Evaluated:** Unseen synthetic test split (`split="test"`, `150` total pool across unseen templates `test_layout_x`, `test_layout_y`, `test_voucher_x`; `max_per_slice=10` executed in [benchmark_results.json](file:///d:/Projects/TrustSetu360/ml/reports/proofextract/benchmark_results.json)) + Step 30 Golden Synthetic Invoice ([golden_verification.json](file:///d:/Projects/TrustSetu360/ml/reports/proofextract/golden_verification.json))  
**Hardware:** Intel Core i5-1135G7 CPU (`OMP_NUM_THREADS=2`), `7.75 GB` RAM, peak benchmark process memory `48.17 MB`.  
**Caveat:** All figures are measured strictly on synthetic unseen-template fixtures (`is_synthetic=true`) and must not be represented as real-world NGO pilot accuracy.

---

## 1. Experiment Matrix (`max_per_slice=10`)

| Experiment | Sample Count | Invoice # EM | Date NM | Vendor Token F1 | Vendor CER | Amount EM | Currency EM | Field P | Field R | Field F1 | Doc EM | Abstention Rate | High-Conf Err | p50 (ms) | p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A: Native PDF** | 10 | 1.0000 (10/10) | 1.0000 (8/8) | 1.0000 (10) | 0.0000 | 1.0000 (10/10) | 1.0000 | 0.9744 | 1.0000 | **0.9870** | **0.9000** | 0.1000 | **0.0000** | 52.50 | 355.94 |
| **B: RapidOCR Raw** | 10 | 0.6000 (10/10 denom) | 1.0000 (10/10) | 0.3175 (9) | 0.4720 | 0.8000 (10/10) | 1.0000 | 0.8966 | 0.6667 | **0.7647** | **0.2000** | 0.3000 | 0.1250 | 11919.56 | 27160.83 |
| **C: `contrast_deskew` + RapidOCR** | 10 | 0.7000 (10) | 1.0000 (10) | 0.4444 (9) | 0.4566 | 0.7000 (10) | 1.0000 | 0.9310 | 0.6923 | **0.7941** | **0.4000** | 0.6000 | 0.0833 | 5804.78 | 7010.58 |
| **D: `binarize_clean` + RapidOCR** | 10 | **0.9000** (10) | 0.9000 (10) | **0.8889** (9) | **0.1111** | **0.9000** (10) | 1.0000 | **1.0000** | **0.8974** | **0.9459** | **0.9000** | 0.3000 | **0.0000** | 5740.93 | 6269.34 |
| **E: Multipage Hybrid** | 10 | 0.9000 (10) | 1.0000 (9/9) | 0.8167 (10) | 0.2715 | 1.0000 (10/10) | 1.0000 | 0.8649 | 0.8205 | **0.8421** | **0.4000** | 0.1000 | 0.1562 | 4847.94 | 6053.98 |

---

## 2. Visual Condition Breakdown (`Experiment C — contrast_deskew`)

| Condition | n | Invoice # EM | Date NM | Vendor Token F1 | Total Amount EM | Field F1 | Doc EM | Abstention Rate | p50 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `image_clean` | 2 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 5086.17 |
| `rotated` | 1 | 1.0000 | 1.0000 | — (denom 0) | 1.0000 | 1.0000 | 1.0000 | 0.0000 | 6655.73 |
| `scanned_pdf` | 4 | 0.7500 | 1.0000 | 0.3750 | 0.5000 | 0.7407 | 0.2500 | 0.7500 | 6066.82 |
| `image_jpeg` | 2 | 0.0000 | 1.0000 | 0.2500 | 1.0000 | 0.6154 | 0.0000 | 1.0000 | 5438.80 |
| `blurred` | 1 | 1.0000 | 1.0000 | 0.0000 | 0.0000 | 0.6667 | 0.0000 | 1.0000 | 3987.75 |

---

## 3. Golden Synthetic Invoice (`SYN-INV-2026-001`) Verification

Source: [ml/reports/proofextract/golden_verification.json](file:///d:/Projects/TrustSetu360/ml/reports/proofextract/golden_verification.json)

| Variant | Status | `invoice_number` | `invoice_date` | `vendor_name` | `total_amount` | `currency` | Core 4 Ok | Exact 5/5 | Latency (ms) |
|---|---|---|---|---|---|---|---|---|---:|
| `native_pdf` | `suggested` | `SYN-INV-2026-001` | `2026-11-20` | `Example Water Equipment Supplier` | `45000.00` | `INR` | True | True | 36.73 |
| `scanned_png` | `suggested` | `SYN-INV-2026-001` | `2026-11-20` | `Example Water Equipment Supplier` | `45000.00` | `INR` | True | True | ~8000–11000 |
| `scanned_pdf` | `suggested` | `SYN-INV-2026-001` | `2026-11-20` | `ExampleWaterEquipmentSupplier` | `45000.00` | `INR` | True | False | ~5800–7000 |

---

## 4. Key Takeaways

1. **Adaptive Binarization (`binarize_clean`) Substantially Improves Degraded OCR:** On identical visual inputs, `binarize_clean` jumped Document Exact Match from `0.4000` (`contrast_deskew`) and `0.2000` (`raw`) to **`0.9000`**, reducing `incorrect_high_conf_rate` to **`0.0000`**.
2. **Fail-Closed Abstention Works on Heavy Blur & JPEG Artifacts:** `blurred` and `image_jpeg` triggers elevated `abstention_rate = 1.0`, routing ambiguous outputs cleanly to `needs_manual_review`.
3. **Production Decision Readiness:** Results support controlled internal synthetic review in development/staging; real scanned NGO field accuracy remains unmeasured until governance approves limited pilot document evaluation under `D-17`/`D-18`.
