"""
ml/anomaly/mlops.py — Offline MLOps drift & provenance helpers (Phase 15.6 preparation).

Provides PSI and two-sample KS distribution drift checks without automatic retraining or promotion.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from scipy.stats import ks_2samp


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index (PSI) between reference (train) and current (test/time-forward)."""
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


def compute_drift_report(
    X_ref: np.ndarray,
    X_curr: np.ndarray,
    feature_names: list[str],
    scores_ref: np.ndarray,
    scores_curr: np.ndarray,
) -> dict[str, Any]:
    feature_drift: dict[str, dict[str, float]] = {}
    for j, fname in enumerate(feature_names):
        psi = compute_psi(X_ref[:, j], X_curr[:, j])
        ref_v = X_ref[:, j][~np.isnan(X_ref[:, j])]
        cur_v = X_curr[:, j][~np.isnan(X_curr[:, j])]
        ks_stat, ks_p = ks_2samp(ref_v, cur_v) if (len(ref_v) > 2 and len(cur_v) > 2) else (0.0, 1.0)
        feature_drift[fname] = {
            "psi": round(psi, 4),
            "ks_stat": round(float(ks_stat), 4),
            "ks_pvalue": round(float(ks_p), 4),
        }

    score_psi = compute_psi(scores_ref, scores_curr)
    s_ks, s_p = ks_2samp(scores_ref, scores_curr)
    return {
        "score_drift": {
            "psi": round(score_psi, 4),
            "ks_stat": round(float(s_ks), 4),
            "ks_pvalue": round(float(s_p), 4),
        },
        "feature_drift": feature_drift,
        "auto_retrain_enabled": False,
        "auto_promote_enabled": False,
    }
