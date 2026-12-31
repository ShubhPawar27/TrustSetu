"""
ml/evaluation/retrieval_metrics.py — AskJANVISHWAS retrieval evaluation metrics

Metrics:
- Recall@K: fraction of relevant items retrieved in top-K
- MRR (Mean Reciprocal Rank)
- Answerability detection: precision/recall/F1 on is_answerable classification
- Retraction correctness: does system refuse retracted/superseded snapshots?
"""
from __future__ import annotations

from typing import Optional


def recall_at_k(relevant: set[str], retrieved: list[str], k: int) -> float:
    """Recall@K = |relevant ∩ top-K retrieved| / |relevant|."""
    if not relevant:
        return 1.0  # Nothing to retrieve
    top_k = set(retrieved[:k])
    return len(relevant & top_k) / len(relevant)


def reciprocal_rank(relevant: set[str], retrieved: list[str]) -> float:
    """Reciprocal rank of first relevant result."""
    for i, item in enumerate(retrieved, start=1):
        if item in relevant:
            return 1.0 / i
    return 0.0


def mean_reciprocal_rank(cases: list[dict]) -> float:
    """MRR over multiple retrieval cases."""
    rrs: list[float] = []
    for case in cases:
        rel = set(case.get("relevant_ids", []))
        ret = case.get("retrieved_ids", [])
        rrs.append(reciprocal_rank(rel, ret))
    return sum(rrs) / len(rrs) if rrs else 0.0


def answerability_metrics(cases: list[dict]) -> dict:
    """
    Precision/Recall/F1 for answerability detection.
    Each case: {is_answerable_expected: bool, is_answerable_predicted: bool}
    """
    tp = fp = fn = tn = 0
    for case in cases:
        exp = bool(case.get("is_answerable_expected", False))
        pred = bool(case.get("is_answerable_predicted", False))
        if exp and pred:
            tp += 1
        elif not exp and pred:
            fp += 1
        elif exp and not pred:
            fn += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": precision, "recall": recall, "f1": f1,
        "accuracy": (tp + tn) / max(tp + fp + fn + tn, 1),
        "metric_version": "15.1.0",
    }


def retraction_correctness(cases: list[dict]) -> dict:
    """
    Check that retracted/superseded snapshots result in abstention.
    Each case: {snapshot_status: str, response_type: str}
    response_type: 'answer' | 'abstain'
    """
    total = len(cases)
    correct = 0
    for case in cases:
        status = case.get("snapshot_status", "published")
        response = case.get("response_type", "answer")
        if status in ("retracted", "superseded"):
            correct += (response == "abstain")
        else:
            correct += (response == "answer")
    return {
        "total_cases": total,
        "correct": correct,
        "retraction_accuracy": correct / max(total, 1),
        "metric_version": "15.1.0",
    }


def evaluate_retrieval_cases(cases: list[dict]) -> dict:
    """Aggregate evaluation for all retrieval cases."""
    at1 = [recall_at_k(set(c.get("relevant_ids", [])), c.get("retrieved_ids", []), 1) for c in cases]
    at5 = [recall_at_k(set(c.get("relevant_ids", [])), c.get("retrieved_ids", []), 5) for c in cases]
    n = max(len(cases), 1)
    return {
        "n_cases": len(cases),
        "recall_at_1": sum(at1) / n,
        "recall_at_5": sum(at5) / n,
        "mrr": mean_reciprocal_rank(cases),
        "metric_version": "15.1.0",
    }
