"""
Local AI/ML artifact integrity & live CPU smoke-inference verifier for TrustSetu360.
Executes genuine inference across:
  1. AnomalyLab exp_15_5_001 (8/8 SHA-256 + real IsolationForest decision_function)
  2. AskJANVISHWAS hybrid (2/2 ONNX SHA-256 + glossary + live EN/HI/MR AskJanvishwasEngine)
  3. ExplainMyAlert deterministic engine + Ollama loopback availability probe
  4. ProofExtract (3/3 PP-OCRv3 ONNX SHA-256 + live pipeline smoke test on synthetic invoice PDF)
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_synthetic_invoice_pdf() -> bytes:
    stream = (
        "BT /F1 12 Tf 72 720 Td (TrustSetu Step 08 Verification Invoice) Tj "
        "0 -20 Td (Vendor: Narmada Pipe Works Pvt Ltd) Tj "
        "0 -20 Td (Invoice Number: INV-S08-001) Tj "
        "0 -20 Td (Invoice Date: 2026-10-15) Tj "
        "0 -20 Td (Total Amount: INR 24500.00) Tj ET"
    )
    objs = [
        "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        "4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream.encode('utf-8'))} >>\nstream\n{stream}\nendstream endobj\n",
    ]
    body = "%PDF-1.4\n"
    offs: list[int] = []
    for o in objs:
        offs.append(len(body.encode("utf-8")))
        body += o
    xref = len(body.encode("utf-8"))
    body += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n"
    for off in offs:
        body += f"{off:010d} 00000 n \n"
    body += f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return body.encode("utf-8")


def main() -> int:
    repo = Path(__file__).resolve().parents[1]
    ml_dir = repo / "ml"
    results: dict[str, Any] = {"checks": [], "all_ok": True}

    def record(name: str, ok: bool, detail: dict[str, Any]) -> None:
        results["checks"].append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            results["all_ok"] = False

    # 1. AnomalyLab exp_15_5_001
    try:
        import joblib
        import numpy as np

        exp_dir = ml_dir / "artifacts" / "anomalylab" / "exp_15_5_001"
        manifest = json.loads((exp_dir / "manifest.json").read_text(encoding="utf-8"))
        checksums = manifest.get("checksums", {})
        verified = 0
        for fname, info in checksums.items():
            p = exp_dir / fname
            if p.exists() and _sha256(p) == info.get("sha256"):
                verified += 1
        model = joblib.load(exp_dir / "model.joblib")
        schema = json.loads((exp_dir / "feature_schema.json").read_text(encoding="utf-8"))
        n_feats = len(schema.get("features", []))
        n_in = int(getattr(model, "n_features_in_", n_feats))
        t0 = time.perf_counter()
        sample = np.zeros((1, n_in), dtype=float)
        score = float(model.decision_function(sample)[0])
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        comp_exists = (ml_dir / "reports" / "anomalylab_step07" / "exp_15_7_002_comparison.json").exists()
        record(
            "anomalylab_exp_15_5_001",
            verified == len(checksums) and len(checksums) > 0,
            {
                "checksums_verified": f"{verified}/{len(checksums)}",
                "model_version": manifest.get("model_version"),
                "features": n_feats,
                "model_n_features_in": n_in,
                "sample_decision_score": round(score, 4),
                "latency_ms": ms,
                "step07_comparison_present": comp_exists,
                "production_deployment_allowed": bool(manifest.get("production_deployment_allowed", False)),
            },
        )
    except Exception as exc:
        record("anomalylab_exp_15_5_001", False, {"error": str(exc)})

    # 2. AskJANVISHWAS ONNX + hybrid EN/HI/MR retrieval
    try:
        from ml.retrieval.embeddings import expand_multilingual_query_tokens
        from ml.retrieval.answer_engine import AskJanvishwasEngine

        manifest = json.loads((ml_dir / "artifacts" / "askjanvishwas" / "model_manifest.json").read_text(encoding="utf-8"))
        onnx_ok = 0
        onnx_files = manifest.get("onnx_files", [])
        for item in onnx_files:
            rel = str(item.get("path") or "")
            p = ml_dir / rel if (ml_dir / rel).exists() else repo / rel
            if p.exists() and _sha256(p) == item.get("sha256"):
                onnx_ok += 1
        expanded_hi = expand_multilingual_query_tokens("अनुदान प्राप्त")
        expanded_mr = expand_multilingual_query_tokens("एकूण खर्च")
        eng = AskJanvishwasEngine(
            [
                {
                    "organization": {
                        "organization_id": "00000000-0000-0000-0000-000000000001",
                        "public_name": "Smoke Verification Trust",
                        "public_state": "Maharashtra",
                        "public_district": "Pune",
                        "public_sector": "Water",
                    },
                    "publication": {
                        "status": "published",
                        "snapshot_id": "00000000-0000-0000-0000-000000000099",
                        "version_number": 1,
                        "published_at": "2026-12-01T00:00:00Z",
                        "reporting_period_start": "2025-04-01",
                        "reporting_period_end": "2026-03-31",
                    },
                    "reporting_period": {
                        "start_date": "2025-04-01",
                        "end_date": "2026-03-31",
                        "label": "FY2025-26",
                    },
                    "funding": [
                        {
                            "item_type": "funding_total",
                            "label": "Total Funds Received",
                            "amount_value": "80000.00",
                            "text_value": None,
                            "currency": "INR",
                            "source_status": "NGO_SUBMITTED",
                            "source_name": "Smoke Test Annual Report",
                            "source_date": "2026-12-01",
                            "source_url": None,
                        }
                    ],
                    "expenditure": [
                        {
                            "item_type": "expenditure_total",
                            "label": "Total Recognized Expenditure",
                            "amount_value": "50000.00",
                            "text_value": None,
                            "currency": "INR",
                            "source_status": "NGO_SUBMITTED",
                            "source_name": "Smoke Test Annual Report",
                            "source_date": "2026-12-01",
                            "source_url": None,
                        }
                    ],
                    "transparency_indicators": [],
                    "projects": [],
                    "sources": [],
                }
            ]
        )
        org_smoke = "00000000-0000-0000-0000-000000000001"
        t0 = time.perf_counter()
        ans_en = eng.answer_question("What is the total expenditure?", organization_id=org_smoke, language_hint="en")
        en_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        t1 = time.perf_counter()
        ans_hi = eng.answer_question("कुल खर्च कितना है?", organization_id=org_smoke, language_hint="hi")
        hi_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        t2 = time.perf_counter()
        ans_mr = eng.answer_question("एकूण खर्च किती आहे?", organization_id=org_smoke, language_hint="mr")
        mr_ms = round((time.perf_counter() - t2) * 1000.0, 2)
        record(
            "askjanvishwas_hybrid",
            onnx_ok == len(onnx_files) and ans_en.answerability_status == "answered",
            {
                "onnx_verified": f"{onnx_ok}/{len(onnx_files)}",
                "en_status": ans_en.answerability_status,
                "en_latency_ms": en_ms,
                "hi_status": ans_hi.answerability_status,
                "hi_latency_ms": hi_ms,
                "mr_status": ans_mr.answerability_status,
                "mr_latency_ms": mr_ms,
                "hi_glossary_expanded": len(expanded_hi) > 2,
                "mr_glossary_expanded": len(expanded_mr) > 2,
            },
        )
    except Exception as exc:
        record("askjanvishwas_hybrid", False, {"error": str(exc)})

    # 3. ExplainMyAlert templates + Ollama loopback probe
    try:
        from ml.explanation.templates import TEMPLATE_VERSION
        from ml.explanation.providers import check_ollama_availability

        probe = check_ollama_availability(timeout_seconds=1.5)
        record(
            "explainmyalert_and_ollama_probe",
            True,
            {
                "template_version": str(TEMPLATE_VERSION),
                "ollama_available": bool(probe.get("available")),
                "ollama_status": probe.get("status"),
                "ollama_reason": probe.get("reason"),
            },
        )
    except Exception as exc:
        record("explainmyalert_and_ollama_probe", False, {"error": str(exc)})

    # 4. ProofExtract PP-OCRv3 ONNX checksums + real pipeline run on synthetic invoice PDF
    try:
        import rapidocr_onnxruntime
        from ml.document_ai.pipeline import ProofExtractPipeline

        manifest = json.loads((ml_dir / "artifacts" / "proofextract" / "model_manifest.json").read_text(encoding="utf-8"))
        pe_files = manifest.get("model_files", [])
        site_models = ml_dir / ".venv" / "Lib" / "site-packages" / "rapidocr_onnxruntime" / "models"
        pe_ok = 0
        for item in pe_files:
            p = site_models / str(item.get("filename") or "")
            if p.exists() and _sha256(p) == item.get("sha256"):
                pe_ok += 1

        pdf_bytes = _make_synthetic_invoice_pdf()
        sha = hashlib.sha256(pdf_bytes).hexdigest()
        t0 = time.perf_counter()
        pipe = ProofExtractPipeline(preprocess_profile="contrast_deskew", ocr_timeout_seconds=30.0)
        res = pipe.process_bytes(
            data=pdf_bytes,
            filename="step08_smoke_invoice.pdf",
            document_id="00000000-0000-0000-0000-000000000010",
            document_version_id="00000000-0000-0000-0000-000000000011",
            expected_sha256=sha,
        )
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        extracted_map = {f.field_name: f.normalized_value for f in res.fields}
        engine_used = res.ocr_artifact.engine_name if res.ocr_artifact else "native_pdf"
        record(
            "proofextract_pipeline",
            pe_ok == len(pe_files) and res.status in {"suggested", "needs_manual_review"},
            {
                "rapidocr_version": getattr(rapidocr_onnxruntime, "__version__", manifest.get("engine_version")),
                "models_verified": f"{pe_ok}/{len(pe_files)}",
                "status": res.status,
                "engine_used": engine_used,
                "latency_ms": ms,
                "extracted_fields": extracted_map,
            },
        )
    except Exception as exc:
        record("proofextract_pipeline", False, {"error": str(exc)})

    print(json.dumps(results, indent=2, ensure_ascii=False))
    return 0 if results["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
