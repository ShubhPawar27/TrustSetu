# ProofExtract Architecture — Phase 15.2

**System:** TrustSetu360 × JANVISHWAS  
**Module:** `ProofExtract` (`ml.document_ai` + `trustsetu.modules.proofextract`)  
**Execution Model:** CPU-only local subprocess inference + deterministic post-processing

---

## 1. End-to-End Architecture Diagram

```mermaid
flowchart TD
    UI["DocumentDetailPage + ProofExtractPanel (React/TS)"] -->|"POST/GET /api/v1/organizations/:id/..."| API["FastAPI Router + Permission + RLS Guards"]
    API -->|"Check PROOFEXTRACT_ENABLED & APP_ENV != production"| GATE["Governance Gate (D-17 / D-18)"]
    API -->|"Verify MIME, scan_status != infected/quarantined, SHA-256"| MINIO["MinIO Private Object Storage"]
    API -->|"Stripped ENV subprocess + temp file"| WORKER["ml.document_ai.worker (Isolated Process)"]
    WORKER --> GUARD["1. file_guard (magic bytes, size, page limit, SHA-256)"]
    GUARD --> CLASS["2. classifier (per-page native_text vs ocr)"]
    CLASS -->|"native_text pages"| NAT["3a. native_pdf (pdfplumber/pdfminer)"]
    CLASS -->|"ocr pages / PNG / JPEG"| CV["3b. cv_preprocessing + ocr_engine (RapidOCR ONNX CPU)"]
    NAT --> LAY["4. layout_analyzer (bounding-box lines & sections)"]
    CV --> LAY
    LAY --> EXT["5. field_extractor (multi-strategy label/pattern/table)"]
    EXT --> NORM["6. normalization (Decimal INR, ISO YYYY-MM-DD, ref clean)"]
    NORM --> VAL["7. validator (arithmetic & line-item checks)"]
    VAL --> CONF["8. confidence (uncalibrated heuristic + abstention gate)"]
    CONF -->|"ExtractionResult JSON (committed=False)"| SVC["proofextract/service.py"]
    SVC -->|"Persist suggestion + audit"| DB[("PostgreSQL: document_extractions")]
    UI -->|"Human review & edit/confirm"| REV["review_extraction() -> document_extraction_corrections"]
    REV -->|"Explicit confirmed only"| DRAFT["Expenditures (status='draft') + EvidenceLink"]
```

---

## 2. Boundary & Data Flow Contracts

1. **Private Storage Boundary:** Only FastAPI accesses MinIO credentials and `storage_key`. The worker receives temporary file bytes and returns JSON stdout (`committed=False`).
2. **Database Boundary:**
   - `document_extractions`: stores suggestion payload (`extracted_fields`), `reviewed_fields`, `arithmetic_consistency`, `abstention_reasons`, SHA-256 `input_sha256`, and model/pipeline versions.
   - `document_extraction_corrections`: append-only table protected by PostgreSQL RLS (`organization_id = app.current_org_id`) and `REVOKE UPDATE, DELETE ON document_extraction_corrections FROM trustsetu_app`.
3. **Human-Confirmation Boundary:** No ledger entry or posted expenditure is created automatically. Explicit `create-expenditure-draft` requires `status='confirmed'` and inserts `Expenditure(status='draft')` plus `EvidenceLink(document_version_id=...)`.

---

## 3. Pipeline Stages & Key Modules

| Stage | Module | Responsibility |
|---|---|---|
| Input Security | [file_guard.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/file_guard.py) | Rejects spoofed MIME types, HTML/SVG/URL payloads, corrupted streams, >25 MB files, >20 pages |
| Page Routing | [classifier.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/classifier.py) | Routes PDFs per page (`native_text` if extractable text >= 35 chars, else `ocr`) |
| Native Extraction | [native_pdf.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/native_pdf.py) | Extracts character bounding boxes cleanly via `pdfplumber` |
| CV Preprocessing | [cv_preprocessing.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/cv_preprocessing.py) | Profiles: `raw`, `contrast_deskew` (width cap `1600px`, CLAHE, deskew, sharpen), `binarize_clean` (adaptive thresholding) |
| OCR Engine | [ocr_engine.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/ocr_engine.py) | Verifies ONNX SHA-256 checksums against `model_manifest.json`; runs `rapidocr-onnxruntime` with timeout enforcement & `90/180/270` fallback when needed |
| Layout & Fields | [layout_analyzer.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/layout_analyzer.py), [field_extractor.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/field_extractor.py) | Clusters spans into reading lines, separates header/line-items/totals, extracts 6 key invoice/receipt fields |
| Normalization & Math | [normalization.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/normalization.py), [validator.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/validator.py) | Exact `Decimal` INR parsing, rejects non-INR foreign totals cleanly, enforces ISO `YYYY-MM-DD`, validates subtotal + tax = total |
