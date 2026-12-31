"""
ml/anomaly/baselines.py — Statistical Baselines (Z-score, IQR, MAD) for AnomalyLab.

Fit strictly on train split, grouped by category (with global fallback).
Handles zero variance and zero MAD explicitly without NaN/Inf explosions.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass
class CategoryStats:
    mean: float
    std: float
    q1: float
    q3: float
    iqr: float
    median: float
    mad: float


def _compute_stats(vals: np.ndarray) -> CategoryStats:
    mean = float(np.mean(vals))
    std = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
    q1, med, q3 = [float(x) for x in np.percentile(vals, [25.0, 50.0, 75.0])]
    iqr = float(q3 - q1)
    mad = float(np.median(np.abs(vals - med)))
    return CategoryStats(mean=mean, std=std, q1=q1, q3=q3, iqr=iqr, median=med, mad=mad)


class StatisticalBaselineSuite:
    """Category-conditioned Z-score, IQR, and MAD baselines on log1p(amount)."""

    def __init__(self) -> None:
        self.cat_stats: dict[str, CategoryStats] = {}
        self.global_stats: CategoryStats | None = None

    def fit(self, log_amounts: np.ndarray, categories: list[str]) -> "StatisticalBaselineSuite":
        valid = ~np.isnan(log_amounts)
        self.global_stats = _compute_stats(log_amounts[valid])
        by_cat: dict[str, list[float]] = {}
        for v, c in zip(log_amounts, categories):
            if not np.isnan(v):
                by_cat.setdefault(c, []).append(float(v))
        self.cat_stats = {
            c: _compute_stats(np.asarray(arr, dtype=np.float64))
            for c, arr in by_cat.items()
            if len(arr) >= 5
        }
        return self

    def score(self, log_amounts: np.ndarray, categories: list[str]) -> dict[str, np.ndarray]:
        if self.global_stats is None:
            raise RuntimeError("StatisticalBaselineSuite must be fit() before score()")
        n = len(log_amounts)
        z_scores = np.zeros(n, dtype=np.float64)
        iqr_scores = np.zeros(n, dtype=np.float64)
        mad_scores = np.zeros(n, dtype=np.float64)

        for i, (val, cat) in enumerate(zip(log_amounts, categories)):
            if np.isnan(val):
                continue
            st = self.cat_stats.get(cat, self.global_stats)
            # A. Z-score (zero variance -> 0.0)
            z_scores[i] = abs(val - st.mean) / st.std if st.std > 1e-12 else 0.0
            # B. IQR upper/lower excess normalized by IQR (zero IQR -> 0.0)
            if st.iqr > 1e-12:
                if val > st.q3:
                    iqr_scores[i] = (val - st.q3) / st.iqr
                elif val < st.q1:
                    iqr_scores[i] = (st.q1 - val) / st.iqr
                else:
                    iqr_scores[i] = 0.0
            else:
                iqr_scores[i] = 0.0
            # C. Modified Z-score via MAD (zero MAD -> 0.0)
            mad_scores[i] = (0.6745 * abs(val - st.median) / st.mad) if st.mad > 1e-12 else 0.0

        return {
            "z_score": z_scores,
            "iqr": iqr_scores,
            "mad": mad_scores,
        }
