# ProofExtract Model & Pipeline Card — Phase 15.2

- **System Name:** TrustSetu360 ProofExtract (`PIPELINE_VERSION = "15.2.0"`, `EXTRACTOR_VERSION = "15.2.0"`)
- **OCR Model:** `rapidocr_onnxruntime==1.2.3` (`rapidocr-ppocrv3-onnx-1.2.3`) running on `onnxruntime==1.32.0` (CPU)
- **Model Architecture:** DBNet text detector (`ch_PP-OCRv3_det_infer.onnx`) + AngleCls orientation classifier (`ch_ppocr_mobile_v2.0_cls_infer.onnx`) + PP-OCRv3 CRNN/SVTR recognizer (`ch_PP-OCRv3_rec_infer.onnx`)
- **Licenses:** Apache-2.0 (RapidOCR code, ONNX Runtime, and PP-OCRv3 ONNX model weights)
- **Model Manifest & Checksums:** Verified before every OCR run in [model_manifest.json](file:///d:/Projects/TrustSetu360/ml/artifacts/proofextract/model_manifest.json):
  - `ch_PP-OCRv3_det_infer.onnx`: `2,432,880` bytes (`sha256: 3439588c030faea393a54515f51e983d8e155b19a2e8aba7891934c1cf0de526`)
  - `ch_PP-OCRv3_rec_infer.onnx`: `10,690,752` bytes (`sha256: 897a3ededb38fee0dae2c1ccee38241f37df202c9509e3abca02e9217c5ee615`)
  - `ch_ppocr_mobile_v2.0_cls_infer.onnx`: `585,532` bytes (`sha256: e47acedf663230f8863ff1ab0e64dd2d82b838fceb5957146dab185a89d6215c`)

## Intended Use

- Assist NGO finance staff (`NGO_ADMIN`, `NGO_FINANCE`) by suggesting structured draft fields (`invoice_number`, `invoice_date`, `vendor_name`, `subtotal`, `total_amount`, `currency`) extracted from uploaded financial PDFs, PNGs, and JPEGs.
- Support human review, field editing, rejection, and explicit prefill into unposted `status='draft'` expenditures linked to the immutable `document_version_id`.

## Out-of-Scope / Prohibited Uses

- Fully automated ledger posting without human confirmation (`D-18`).
- Grant eligibility scoring, NGO fraud scoring, trustworthiness ratings, or automated audit findings.
- Extraction on unapproved production environments prior to governance sign-off on `D-17` and `D-18`.

## Quantitative Evaluation (Synthetic Unseen Templates Only)

Source: [ml/reports/proofextract/benchmark_results.json](file:///d:/Projects/TrustSetu360/ml/reports/proofextract/benchmark_results.json) (`max_per_slice=10`, CPU-only i5-1135G7, `OMP_NUM_THREADS=2`):

- **Native PDF (`experiment_a_native_pdf`, `n=10`):** Field F1 `0.9870`, Document EM `0.9000`, Abstention `0.1000`, High-Conf Error `0.0000`, p50 `52.50 ms`.
- **Visual OCR with `binarize_clean` (`experiment_d_ocr_binarize_clean`, `n=10`):** Field F1 `0.9459`, Document EM `0.9000`, Abstention `0.3000`, High-Conf Error `0.0000`, p50 `5740.93 ms`, p95 `6269.34 ms`.
- **Visual OCR with `contrast_deskew` (`experiment_c_ocr_contrast_deskew`, `n=10`):** Field F1 `0.7941`, Document EM `0.4000`, Abstention `0.6000`, High-Conf Error `0.0833`, p50 `5804.78 ms`, p95 `7010.58 ms`.
- **Raw OCR without CV (`experiment_b_ocr_raw`, `n=10`):** Field F1 `0.7647`, Document EM `0.2000`, High-Conf Error `0.1250`, p50 `11919.56 ms`, p95 `27160.83 ms`.

## Known Limitations & Biases

1. Synthetic dataset caveat: Benchmarks were measured exclusively on synthetically generated English invoices, vouchers, and receipts (`is_synthetic=true`). Real-world scanned NGO bills containing regional scripts, rubber stamps, torn edges, or dense multi-line tables are not yet evaluated.
2. Word spacing loss: Certain font renderers (`ch_PP-OCRv3_rec`) occasionally merge adjacent capitalized words into a single token (observed directly on Golden scanned PDF vendor `"ExampleWaterEquipmentSupplier"`).
3. Uncalibrated confidence: RapidOCR recognition scores are raw heuristic CTC confidences, not calibrated probabilities.
4. Foreign currency & ambiguous dates: Non-INR currency totals (e.g., `USD`) and slash dates like `04/05/2026` trigger explicit abstention / manual review rather than silent guessing.
