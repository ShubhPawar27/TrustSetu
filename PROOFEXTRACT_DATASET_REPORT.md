# PROOFEXTRACT_DATASET_REPORT.md — Synthetic Document & Annotation Readiness

**Version:** `15.1.0` · **Generators:** `DocumentGenerator`, `AnnotationGenerator` · **Preprocessor:** `ml/src/ml/document_ai/preprocessor.py`

---

## 1. Corpus Summary (`documents_manifest.json`)

- **Total Generated Documents:** `100` synthetic PDFs (`seed=42`)
- **Watermark Policy:** 100% of generated documents embed `"SYNTHETIC TEST DOCUMENT"` (both vector PDFs via `fpdf2` and simulated scans via `numpy` + Pillow).
- **Document Type Distribution:**
  - `invoice`: `31`
  - `grant_agreement`: `27`
  - `project_report`: `22`
  - `payment_voucher`: `20`
- **Scan Simulation Mix:** ~30% rasterized with Gaussian noise, slight rotation (`[-1.5°, +1.5°]`), and blur (`simulated_scan_good` / `simulated_scan_poor`); `bounding_boxes` explicitly omitted (`null`) on simulated scans.

---

## 2. Preprocessing & Splitting Verification

- **Preprocessing Pipeline (`preprocess-documents`):** `100 / 100` documents validated PDF magic bytes (`%PDF`), passed size (`<= 10 MB`) and page (`<= 50`) caps, extracted page counts via `pypdf`, and rendered grayscale autocontrast/noise-filtered PNGs (`1240px` target width, `preprocessing_version="15.1.0"`). Zero failures.
- **Template-Grouped Split (`split --strategy template-grouped`):** Partitioned annotations across `template_family` (`71` train, `15` val, `14` test) so shared invoice/voucher layouts never cross splits.
- **ProofExtract Readiness Verdict:** **READY FOR PHASE 15.2 BASELINE IMPLEMENTATION** on synthetic documents (`ml/datasets/raw/documents/` & `annotations/`). Production deployment and real NGO PDF processing remain **BLOCKED** pending `D-17` and `D-18` (OCR engine selection, licensing, and sandbox approval).
