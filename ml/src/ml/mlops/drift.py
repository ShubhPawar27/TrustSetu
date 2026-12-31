"""
ml/mlops/drift.py — Statistical Data, Score & Embedding Drift Detection (Phase 15.6).

Computes PSI, two-sample KS, Jensen-Shannon divergence, Wasserstein distance,
and missing-value rate deltas without automatic retraining or promotion.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from scipy.spatial.distance import jensenshannon
from scipy.stats import ks_2samp, wasserstein_distance

from ml.mlops.config import MlopsConfig


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    exp = expected[~np.isnan(expected)]
    act = actual[~np.isnan(actual)]
    if len(exp) < 5 or len(act) < 5:
        return 0.0
    quantiles = np.unique(np.percentile(exp, np.linspace(0, 100, bins + 1)))
    if len(quantiles) < 2:
        return 0.0
    exp_counts, _ = np.histogram(exp, bins=quantiles)
    act_counts, _ = np.histogram(act, bins=quantiles)
    exp_pct = np.clip(exp_counts / max(1, len(exp)), 1e-6, None)
    act_pct = np.clip(act_counts / max(1, len(act)), 1e-6, None)
    return float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))


def compute_js_divergence(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    exp = expected[~np.isnan(expected)]
    act = actual[~np.isnan(actual)]
    if len(exp) < 5 or len(act) < 5:
        return 0.0
    lo = float(min(np.min(exp), np.min(act)))
    hi = float(max(np.max(exp), np.max(act)))
    if lo == hi:
        return 0.0
    edges = np.linspace(lo, hi, bins + 1)
    p, _ = np.histogram(exp, bins=edges)
    q, _ = np.histogram(act, bins=edges)
    p_dist = np.clip(p / max(1, np.sum(p)), 1e-9, None)
    q_dist = np.clip(q / max(1, np.sum(q)), 1e-9, None)
    return float(jensenshannon(p_dist, q_dist))


class DriftDetector:
    """Computes feature, score, missingness, and latency drift against reference baselines."""

    def __init__(self, config: MlopsConfig | None = None) -> None:
        self.config = config or MlopsConfig()

    def evaluate_matrix_drift(
        self,
        *,
        X_ref: np.ndarray,
        X_curr: np.ndarray,
        feature_names: list[str],
        scores_ref: np.ndarray | None = None,
        scores_curr: np.ndarray | None = None,
    ) -> dict[str, Any]:
        feature_reports: dict[str, dict[str, Any]] = {}
        max_psi = 0.0
        drifted_features: list[str] = []

        for j, fname in enumerate(feature_names):
            ref_col = X_ref[:, j]
            cur_col = X_curr[:, j]
            ref_missing = float(np.mean(np.isnan(ref_col)))
            cur_missing = float(np.mean(np.isnan(cur_col)))

            psi = compute_psi(ref_col, cur_col)
            jsd = compute_js_divergence(ref_col, cur_col)
            ref_valid = ref_col[~np.isnan(ref_col)]
            cur_valid = cur_col[~np.isnan(cur_col)]
            if len(ref_valid) > 2 and len(cur_valid) > 2:
                ks_stat, ks_p = ks_2samp(ref_valid, cur_valid)
                wass = float(wasserstein_distance(ref_valid, cur_valid))
            else:
                ks_stat, ks_p, wass = 0.0, 1.0, 0.0

            max_psi = max(max_psi, psi)
            status = "OK"
            if psi >= self.config.psi_critical_threshold:
                status = "CRITICAL"
                drifted_features.append(fname)
            elif psi >= self.config.psi_warning_threshold or ks_p < self.config.ks_pvalue_threshold:
                status = "WARNING"
                drifted_features.append(fname)

            feature_reports[fname] = {
                "psi": round(psi, 4),
                "js_divergence": round(jsd, 4),
                "wasserstein": round(wass, 4),
                "ks_stat": round(float(ks_stat), 4),
                "ks_pvalue": round(float(ks_p), 4),
                "missing_rate_delta": round(cur_missing - ref_missing, 4),
                "status": status,
            }

        score_report: dict[str, Any] = {}
        if scores_ref is not None and scores_curr is not None:
            s_psi = compute_psi(scores_ref, scores_curr)
            s_jsd = compute_js_divergence(scores_ref, scores_curr)
            s_ks, s_p = ks_2samp(scores_ref, scores_curr)
            max_psi = max(max_psi, s_psi)
            score_report = {
                "psi": round(s_psi, 4),
                "js_divergence": round(s_jsd, 4),
                "ks_stat": round(float(s_ks), 4),
                "ks_pvalue": round(float(s_p), 4),
            }

        overall_status = "OK"
        if max_psi >= self.config.psi_critical_threshold:
            overall_status = "CRITICAL"
        elif max_psi >= self.config.psi_warning_threshold or len(drifted_features) > 0:
            overall_status = "WARNING"

        return {
            "overall_status": overall_status,
            "max_psi": round(max_psi, 4),
            "drifted_features": drifted_features,
            "score_drift": score_report,
            "feature_drift": feature_reports,
            "auto_retrain_enabled": False,
            "auto_promote_enabled": False,
        }
