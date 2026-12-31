# OCR Engine & PDF Stack Comparison — Phase 15.2

**Host Hardware Verified:** Windows 11 (64-bit), 11th Gen Intel Core i5-1135G7 @ 2.40 GHz (4 cores / 8 logical), `~7.75 GB` RAM, NVIDIA GeForce MX350 (CUDA not configured), Disk `279.92 GB` free (`D:`).

---

## 1. Candidate Evaluation Matrix

| Candidate | Execution Profile | License | Dependencies / Footprints | Status on Host | Decision |
|---|---|---|---|---|---|
| **`rapidocr-onnxruntime==1.2.3` + `onnxruntime==1.32.0`** | Pure CPU ONNX (`DBNet + AngleCls + PP-OCRv3`), x86_64/arm64 | Apache-2.0 (code + ONNX weights) | ~13.7 MB model files, ~180 MB runtime footprint | Installed & verified in `ml/.venv` | **Selected** (Experimental Baseline) |
| **`pdfplumber==0.11.11` + `pdfminer.six==20260107` + `pypdfium2==5.15.2`** | Deterministic PDF text + BSD/Apache PDF page rendering | MIT / Apache-2.0 | Pure Python + PDFium C binary | Installed & verified in `ml/.venv` | **Selected** (Native PDF + Render) |
| **`tesseract` / `pytesseract`** | External OS binary (`tesseract.exe`) + LSTM OCR | Apache-2.0 | Requires external OS installer | `tesseract` binary **not installed** on PATH | Rejected as baseline (unavailable in standard Python `.venv` & host) |
| **`paddleocr` (full framework)** | PaddlePaddle runtime | Apache-2.0 | Heavy framework (~1.5–2 GB RAM/disk, Windows ABI conflicts with Py3.13) | Not installed | Rejected; RapidOCR runs identical PP-OCRv3 ONNX weights cleanly |
| **`easyocr`** | PyTorch + CRAFT + CRNN | Apache-2.0 | Requires full `torch` CPU/CUDA stack (~1–2 GB) | Not installed | Deferred (excessive footprint on 7.75 GB CPU laptop) |
| **`PyMuPDF` (`fitz`)** | Native C PDF renderer | **AGPL-3.0** | Copyleft AGPL licensing restriction | Not installed | Rejected (license risk vs `pypdfium2`) |
| **Cloud Vision / Hosted LLMs** | External HTTPS API calls | Proprietary / External | Transmits private NGO invoices outside sovereign host | Explicitly disallowed by `D-17`/`SECURITY.md` | Rejected (privacy & governance restriction) |

---

## 2. Empirical Baseline Observations (RapidOCR CPU + Preprocessing Profiles)

From controlled execution in [ml/reports/proofextract/benchmark_results.json](file:///d:/Projects/TrustSetu360/ml/reports/proofextract/benchmark_results.json):

- **Native PDF (`pdfplumber`) vs Visual OCR:** Native digital PDFs achieved `p50=52.50 ms` and `0.9870` Field F1 without invoking ONNX inference. Per-page routing in `classifier.py` avoids unnecessary OCR latency whenever digital text is already present.
- **Value of OpenCV Preprocessing:** Running `rapidocr-onnxruntime` directly on raw scans (`Experiment B`) produced `p50=11,919.56 ms` and `0.20` Doc EM. Resizing to `<=1600px` width + CLAHE + deskew + adaptive Gaussian thresholding (`Experiment D: binarize_clean`) cut p50 latency to `5,740.93 ms` (over **2× faster**) and raised Document Exact Match from `0.20` to `0.90` (`Field F1 = 0.9459`).
