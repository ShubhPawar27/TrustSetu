"""
ml/evaluation/anomaly_metrics.py — AnomalyLab evaluation metrics

Metrics for anomaly detection research (P2, offline only):
- Precision/Recall/F1 on injected anomaly labels
- PR-AUC approximation
- False positive rate (legitimate_unusual flagged as anomaly)

Labels: ordinary | injected_anomaly | legitimate_unusual | unknown
NO fraud/not-fraud labels from review outcomes.
"""
from __future__ import annotations

from typing import Optional


def _binary_prf(
    labels: list[str], predicted_anomaly: list[bool], positive_label: str = "injected_anomaly"
) -> dict:
    tp = fp = fn = tn = 0
    for label, pred in zip(labels, predicted_anomaly):
        actual_pos = label == positive_label
        if actual_pos and pred:
            tp += 1
        elif not actual_pos and pred:
            fp += 1
        elif actual_pos and not pred:
            fn += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": precision, "recall": recall, "f1": f1,
        "false_positive_rate": fpr,
        "metric_version": "15.1.0",
    }


def precision_at_k(labels: list[str], scores: list[float], k: int, positive_label: str = "injected_anomaly") -> float:
    """Precision@K: fraction of top-K scored items that are truly anomalous."""
    if not scores:
        return 0.0
    ranked = sorted(zip(scores, labels), reverse=True)[:k]
    return sum(1 for _, label in ranked if label == positive_label) / k


def pr_auc_approximate(
    labels: list[str], scores: list[float], positive_label: str = "injected_anomaly", n_thresholds: int = 100
) -> float:
    """
    Approximate PR-AUC by computing precision/recall at n_thresholds.
    Returns area under the precision-recall curve.
    """
    if not scores:
        return 0.0
    thresholds = sorted(set(scores), reverse=True)
    if len(thresholds) > n_thresholds:
        step = len(thresholds) // n_thresholds
        thresholds = thresholds[::step]

    points: list[tuple[float, float]] = []
    for thresh in thresholds:
        preds = [s >= thresh for s in scores]
        metrics = _binary_prf(labels, preds, positive_label)
        points.append((metrics["recall"], metrics["precision"]))

    # Sort by recall for AUC computation
    points = sorted(set(points))
    if not points:
        return 0.0
    auc = 0.0
    for i in range(1, len(points)):
        r_prev, p_prev = points[i - 1]
        r_curr, p_curr = points[i]
        auc += (r_curr - r_prev) * (p_prev + p_curr) / 2
    return max(0.0, auc)


def evaluate_anomaly_cases(
    labels: list[str],
    predicted_anomaly: list[bool],
    scores: Optional[list[float]] = None,
) -> dict:
    """Full anomaly evaluation."""
    prf = _binary_prf(labels, predicted_anomaly)
    result = {**prf, "n_records": len(labels)}
    if scores:
        result["pr_auc_approximate"] = pr_auc_approximate(labels, scores)
        result["precision_at_10"] = precision_at_k(labels, scores, min(10, len(labels)))
    # Legitimate unusual FPR (should be low for a good system)
    legit_unusual = [l == "legitimate_unusual" for l in labels]
    n_legit = sum(legit_unusual)
    if n_legit > 0:
        legit_flagged = sum(1 for lu, pred in zip(legit_unusual, predicted_anomaly) if lu and pred)
        result["legitimate_unusual_fpr"] = legit_flagged / n_legit
    return result
