"""
ml/document_ai/benchmark.py — ProofExtract Multi-Experiment Benchmark Runner (Steps 20 & 32)

Runs controlled experiments on the independent test slice (NEVER leaking dev thresholds
or loading ground-truth into inference):
- Experiment A: Native PDF parsing + deterministic extraction (native PDF subset)
- Experiment B: RapidOCR on RAW scanned images/PDFs (preprocess_profile="raw")
- Experiment C: RapidOCR with contrast_deskew CV preprocessing
- Experiment D: RapidOCR with binarize_clean CV preprocessing

Computes real field-level EM, Normalized Match, Token F1, CER, Document-level EM,
Abstention Rate, Incorrect High-Confidence Rate, Latency p50/p95/avg, and Peak Memory.
"""
from __future__ import annotations

import json
import os
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from ml.document_ai.contracts import ExtractionResult
from ml.document_ai.pipeline import ProofExtractPipeline
from ml.evaluation.proofextract_metrics import (
    character_error_rate,
    exact_match,
    normalized_match,
    token_precision_recall_f1,
)


def _evaluate_predictions(
    preds_and_truth: list[tuple[ExtractionResult, dict]],
) -> dict[str, Any]:
    """Compute exact Step 20 metrics from real predictions vs independent ground truth."""
    n = len(preds_and_truth)
    if n == 0:
        return {"sample_count": 0}

    inv_em: list[float] = []
    date_nm: list[float] = []
    vendor_f1: list[float] = []
    vendor_cer: list[float] = []
    amt_em: list[float] = []
    curr_em: list[float] = []

    tp = fp = fn = 0
    doc_exact_matches = 0
    abstentions = 0
    incorrect_high_conf = 0
    total_high_conf = 0
    durations: list[float] = []

    for res, gt in preds_and_truth:
        durations.append(res.total_duration_ms)
        if res.status == "needs_manual_review":
            abstentions += 1

        by_name = {f.field_name: f for f in res.fields}

        # Invoice number
        gt_inv = gt.get("invoice_number")
        pred_inv_f = by_name.get("invoice_number")
        pred_inv = pred_inv_f.normalized_value if pred_inv_f else None
        if gt_inv is not None:
            inv_em.append(exact_match(pred_inv, gt_inv))

        # Date (skip if ambiguous expected null unless predicted)
        gt_date = gt.get("invoice_date")
        pred_date_f = by_name.get("invoice_date")
        pred_date = pred_date_f.normalized_value if pred_date_f else None
        if gt_date is not None:
            date_nm.append(normalized_match(pred_date, gt_date))

        # Vendor
        gt_vendor = gt.get("vendor_name")
        pred_vendor_f = by_name.get("vendor_name")
        pred_vendor = pred_vendor_f.normalized_value if pred_vendor_f else None
        if gt_vendor is not None:
            vendor_f1.append(token_precision_recall_f1(pred_vendor, gt_vendor)["f1"])
            vendor_cer.append(character_error_rate(pred_vendor, gt_vendor))

        # Total amount
        gt_amt = gt.get("total_amount")
        pred_amt_f = by_name.get("total_amount")
        pred_amt = pred_amt_f.normalized_value if pred_amt_f else None
        if gt_amt is not None:
            amt_em.append(exact_match(pred_amt, gt_amt))

        # Currency
        gt_curr = gt.get("currency")
        pred_curr_f = by_name.get("currency")
        pred_curr = pred_curr_f.normalized_value if pred_curr_f else None
        if gt_curr is not None:
            curr_em.append(exact_match(pred_curr, gt_curr))

        # Field P/R/F1 and incorrect high-confidence rate across core 4 fields
        doc_ok = True
        for key in ("invoice_number", "invoice_date", "vendor_name", "total_amount"):
            g_val = gt.get(key)
            f_obj = by_name.get(key)
            p_val = f_obj.normalized_value if f_obj else None

            if g_val is None and p_val is None:
                continue
            if p_val is not None and g_val is not None:
                match = (
                    normalized_match(p_val, g_val) == 1.0
                    if key == "vendor_name"
                    else exact_match(p_val, g_val) == 1.0
                )
                if match:
                    tp += 1
                else:
                    fp += 1
                    fn += 1
                    doc_ok = False
                if (f_obj.heuristic_confidence or 0.0) >= 0.80:
                    total_high_conf += 1
                    if not match:
                        incorrect_high_conf += 1
            elif p_val is not None and g_val is None:
                fp += 1
                doc_ok = False
            elif p_val is None and g_val is not None:
                fn += 1
                doc_ok = False

        if doc_ok:
            doc_exact_matches += 1

    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
    sorted_d = sorted(durations)
    p95_idx = min(len(sorted_d) - 1, int(0.95 * len(sorted_d)))

    return {
        "sample_count": n,
        "invoice_number_em": round(sum(inv_em) / len(inv_em), 4) if inv_em else None,
        "invoice_number_denom": len(inv_em),
        "invoice_date_nm": round(sum(date_nm) / len(date_nm), 4) if date_nm else None,
        "invoice_date_denom": len(date_nm),
        "vendor_name_token_f1": round(sum(vendor_f1) / len(vendor_f1), 4) if vendor_f1 else None,
        "vendor_name_cer": round(sum(vendor_cer) / len(vendor_cer), 4) if vendor_cer else None,
        "vendor_denom": len(vendor_f1),
        "total_amount_em": round(sum(amt_em) / len(amt_em), 4) if amt_em else None,
        "total_amount_denom": len(amt_em),
        "currency_em": round(sum(curr_em) / len(curr_em), 4) if curr_em else None,
        "field_precision": round(prec, 4),
        "field_recall": round(rec, 4),
        "field_f1": round(f1, 4),
        "document_exact_match": round(doc_exact_matches / n, 4),
        "abstention_rate": round(abstentions / n, 4),
        "incorrect_high_conf_rate": round(incorrect_high_conf / max(total_high_conf, 1), 4),
        "avg_latency_ms": round(statistics.mean(sorted_d), 2),
        "p50_latency_ms": round(statistics.median(sorted_d), 2),
        "p95_latency_ms": round(sorted_d[p95_idx], 2),
    }


def run_benchmark_suite(
    annotations_path: Path,
    reports_dir: Path,
    max_per_slice: int = 30,
) -> dict[str, Any]:
    """
    Execute Experiments A, B, C, D on independent unseen `test` split records
    (plus condition breakdowns) using actual ProofExtract inference.
    """
    reports_dir.mkdir(parents=True, exist_ok=True)
    all_records = json.loads(annotations_path.read_text(encoding="utf-8"))
    test_records = [r for r in all_records if r.get("split") == "test"]
    if not test_records:
        raise ValueError("No split='test' records found in annotations.")

    native_test = [r for r in test_records if r["condition_group"] == "native_pdf"][:max_per_slice]
    visual_test = [
        r for r in test_records
        if r["condition_group"] in ("scanned_pdf", "image_clean", "image_jpeg", "rotated", "blurred")
    ][:max_per_slice]
    multipage_test = [r for r in test_records if r["condition_group"] == "multipage_hybrid"][:max_per_slice]

    experiments: dict[str, Any] = {}

    # Experiment A: Native PDF extraction on native_pdf unseen test slice
    pipe_a = ProofExtractPipeline(preprocess_profile="raw")
    res_a = [(pipe_a.process_file(Path(r["file_path"]), r["doc_id"], r["doc_id"], r["sha256"]), r["ground_truth"]) for r in native_test]
    experiments["experiment_a_native_pdf"] = {
        "description": "Native PDF parsing + deterministic layout/field extraction (unseen test templates)",
        **_evaluate_predictions(res_a),
    }

    # Experiment B: Raw OCR (no CV contrast/deskew) on visual/scanned test slice
    pipe_b = ProofExtractPipeline(preprocess_profile="raw", force_ocr_on_all_pages=True)
    res_b = [(pipe_b.process_file(Path(r["file_path"]), r["doc_id"], r["doc_id"], r["sha256"]), r["ground_truth"]) for r in visual_test]
    experiments["experiment_b_ocr_raw"] = {
        "description": "RapidOCR CPU on raw images/rendered scans (unseen test templates)",
        **_evaluate_predictions(res_b),
    }

    # Experiment C: Preprocessed OCR (contrast_deskew) on identical visual test slice
    pipe_c = ProofExtractPipeline(preprocess_profile="contrast_deskew", force_ocr_on_all_pages=True)
    res_c_pairs = [(pipe_c.process_file(Path(r["file_path"]), r["doc_id"], r["doc_id"], r["sha256"]), r) for r in visual_test]
    experiments["experiment_c_ocr_contrast_deskew"] = {
        "description": "RapidOCR CPU + OpenCV resize/CLAHE/deskew/sharpen (unseen test templates)",
        **_evaluate_predictions([(pred, rec["ground_truth"]) for pred, rec in res_c_pairs]),
    }

    # Experiment D: Preprocessed OCR (binarize_clean) on identical visual test slice
    pipe_d = ProofExtractPipeline(preprocess_profile="binarize_clean", force_ocr_on_all_pages=True)
    res_d = [(pipe_d.process_file(Path(r["file_path"]), r["doc_id"], r["doc_id"], r["sha256"]), r["ground_truth"]) for r in visual_test]
    experiments["experiment_d_ocr_binarize_clean"] = {
        "description": "RapidOCR CPU + CLAHE + deskew + adaptive Gaussian thresholding",
        **_evaluate_predictions(res_d),
    }

    # Hybrid / Multipage PDF routing check
    pipe_hybrid = ProofExtractPipeline(preprocess_profile="contrast_deskew")
    res_h = [(pipe_hybrid.process_file(Path(r["file_path"]), r["doc_id"], r["doc_id"], r["sha256"]), r["ground_truth"]) for r in multipage_test]
    experiments["experiment_e_multipage_hybrid"] = {
        "description": "Per-page hybrid classification (OCR page 1 + native text page 2)",
        **_evaluate_predictions(res_h),
    }

    # Sub-slice breakdown from Experiment C by visual condition
    by_condition: dict[str, list[tuple[ExtractionResult, dict]]] = {}
    for pred, rec in res_c_pairs:
        by_condition.setdefault(rec["condition_group"], []).append((pred, rec["ground_truth"]))

    condition_breakdown = {
        cond: _evaluate_predictions(pairs) for cond, pairs in sorted(by_condition.items())
    }

    peak_mem_mb = None
    try:
        import psutil
        peak_mem_mb = round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)
    except Exception:
        pass

    summary = {
        "benchmark_version": "15.2.0",
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "dataset_annotations": str(annotations_path),
        "test_pool_total": len(test_records),
        "experiments": experiments,
        "condition_breakdown_experiment_c": condition_breakdown,
        "peak_process_memory_mb": peak_mem_mb,
        "is_synthetic": True,
        "caveat": "Measured strictly on synthetic unseen-template fixtures; does not represent empirical real-world accuracy.",
    }
    out_path = reports_dir / "benchmark_results.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
