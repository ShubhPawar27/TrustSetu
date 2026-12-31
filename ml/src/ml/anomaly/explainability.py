"""
ml/anomaly/explainability.py — Feature-perturbation & descriptive explainability for AnomalyLab.

Uses exact feature values, train-split median/IQR/MAD context, and leave-one-feature-out
(median replacement) perturbation on the fitted model. Never invents attributions, never claims
causation, and always surfaces legitimate alternative explanations.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from ml.anomaly.features_v2 import AnomalyFeaturePipeline

LEGITIMATE_ALTERNATIVES: dict[str, str] = {
    "F01_transaction_amount": "Authorized bulk procurement, multi-month equipment purchase, or emergency relief disbursement.",
    "F02_log_amount": "Large capital expenditure within an approved project milestone.",
    "F04_amount_to_hist_median_ratio": "Seasonal grant surge or higher-cost vendor tier in a rural district.",
    "F05_hist_amount_deviation": "Category heterogeneity across different NGO programme scales.",
    "F06_rolling_tx_frequency_30d": "Clustered field-camp settlement or end-of-quarter voucher batching.",
    "F07_award_utilization": "Final milestone drawdown near grant completion.",
    "F08_received_fund_utilization": "Advance expenditure pre-financed prior to next donor tranche.",
    "F09_budget_category_utilization": "Approved budget reallocation or single-line capital outlay.",
    "F11_days_since_grant_start": "Scheduled late-stage infrastructure or audit payment.",
    "F12_days_until_grant_end": "Legitimate grant close-out settlement before reporting deadline.",
    "F14_prev_matching_invoice_count": "Split tranche payment against one master vendor invoice.",
    "F15_has_evidence_or_invoice": "Invoice reference pending clerical entry or covered by consolidated voucher.",
    "F16_hist_correction_frequency": "Proactive accounting hygiene and transparent superseding corrections.",
}


def explain_record(
    model: Any,
    pipeline: AnomalyFeaturePipeline,
    X_raw_row: np.ndarray,
    X_scaled_row: np.ndarray,
    meta: dict[str, Any],
    top_k: int = 5,
) -> dict[str, Any]:
    """Compute exact perturbation-based feature contributions in scaled space."""
    x_2d = X_scaled_row.reshape(1, -1)
    base_score = float(-model.decision_function(x_2d)[0])

    # In RobustScaler space, train median maps to ~0.0; compute exact scaled median from pipeline
    scaled_medians = pipeline.sklearn_pipeline.transform(
        np.asarray([[pipeline.train_medians[f] for f in pipeline.feature_names]], dtype=np.float64)
    )[0]

    contributions: list[dict[str, Any]] = []
    for j, fname in enumerate(pipeline.feature_names):
        perturbed = x_2d.copy()
        perturbed[0, j] = scaled_medians[j]
        pert_score = float(-model.decision_function(perturbed)[0])
        delta = base_score - pert_score  # Positive => this feature pushed score higher (more unusual)
        raw_val = None if np.isnan(X_raw_row[j]) else round(float(X_raw_row[j]), 4)
        contributions.append(
            {
                "feature": fname,
                "raw_value": raw_val,
                "train_median": round(float(pipeline.train_medians[fname]), 4),
                "train_iqr": round(float(pipeline.train_iqrs[fname]), 4),
                "perturbation_score_delta": round(delta, 6),
                "direction": "increases_unusualness" if delta > 0 else "reduces_or_neutral",
                "legitimate_alternative": LEGITIMATE_ALTERNATIVES.get(
                    fname, "Legitimate operational variation within NGO programme context."
                ),
            }
        )

    contributions.sort(key=lambda d: abs(d["perturbation_score_delta"]), reverse=True)
    top = contributions[:top_k]

    return {
        "expenditure_id": meta["expenditure_id"],
        "amount_inr": meta["amount_inr"],
        "category": meta["category"],
        "anomaly_score": round(base_score, 6),
        "top_contributors": top,
        "limitations": [
            "Perturbation deltas measure statistical score sensitivity, not causal mechanisms.",
            "High unusualness does not imply fraud, misconduct, or non-compliance.",
        ],
    }
