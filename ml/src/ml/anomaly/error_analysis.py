"""
ml/anomaly/error_analysis.py — Error analysis & GrantTrace comparison for AnomalyLab.
"""
from __future__ import annotations

from typing import Any

import numpy as np


def analyze_errors(
    labels: list[str],
    scores: np.ndarray,
    threshold: float,
    X_raw: np.ndarray,
    meta_rows: list[dict[str, Any]],
    feature_names: list[str],
) -> dict[str, Any]:
    """Inspect FP, FN, legitimate_unusual, sparse history, rare categories, and GrantTrace overlap."""
    preds = scores >= threshold
    idx_f06 = feature_names.index("F06_rolling_tx_frequency_30d")
    idx_f14 = feature_names.index("F14_prev_matching_invoice_count")
    idx_f15 = feature_names.index("F15_has_evidence_or_invoice")

    fps: list[dict[str, Any]] = []
    fns: list[dict[str, Any]] = []
    legit_flagged: list[dict[str, Any]] = []

    sparse_total = sparse_fn = 0
    rare_cat_total = rare_cat_fp = 0
    gt_like_overlap = gt_like_total = 0

    for i, (lbl, pred, sc, meta) in enumerate(zip(labels, preds, scores, meta_rows)):
        is_pos = lbl == "injected_anomaly"
        is_sparse = bool(X_raw[i, idx_f06] <= 1.0)
        is_rare_cat = meta["category"] in ("admin", "other")
        # Deterministic rule-like signal (missing invoice or prior matching invoice)
        gt_signal = bool(X_raw[i, idx_f15] < 0.5 or X_raw[i, idx_f14] > 0.0)
        if gt_signal:
            gt_like_total += 1
            if pred:
                gt_like_overlap += 1

        if is_pos and is_sparse:
            sparse_total += 1
            if not pred:
                sparse_fn += 1
        if (not is_pos) and is_rare_cat:
            rare_cat_total += 1
            if pred:
                rare_cat_fp += 1

        row_info = {
            "expenditure_id": meta["expenditure_id"],
            "label": lbl,
            "scenario_code": meta["scenario_code"],
            "category": meta["category"],
            "amount_inr": meta["amount_inr"],
            "score": round(float(sc), 6),
            "has_invoice": meta["has_invoice"],
        }
        if pred and not is_pos:
            if len(fps) < 15:
                fps.append(row_info)
            if lbl == "legitimate_unusual":
                legit_flagged.append(row_info)
        elif (not pred) and is_pos:
            if len(fns) < 15:
                fns.append(row_info)

    fn_by_scenario: dict[str, int] = {}
    for i, (lbl, pred, meta) in enumerate(zip(labels, preds, meta_rows)):
        if lbl == "injected_anomaly" and not pred:
            sc_code = meta["scenario_code"]
            fn_by_scenario[sc_code] = fn_by_scenario.get(sc_code, 0) + 1

    return {
        "false_positive_samples": fps,
        "false_negative_samples": fns,
        "fn_by_scenario": fn_by_scenario,
        "legitimate_unusual_flagged_samples": legit_flagged[:10],
        "sparse_history_positives": {"total": sparse_total, "false_negatives": sparse_fn},
        "rare_category_negatives": {"total": rare_cat_total, "false_positives": rare_cat_fp},
        "granttrace_rule_signal_comparison": {
            "rule_signal_records": gt_like_total,
            "model_flagged_within_rule_signal": gt_like_overlap,
            "note": "Descriptive overlap with invoice-missing/duplicate heuristics only; GrantTrace rules are not treated as fraud ground truth.",
        },
    }
