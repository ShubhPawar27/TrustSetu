"""
ml/evaluation/proofextract_metrics.py — ProofExtract evaluation metrics

Metrics for field extraction evaluation:
- Exact match (EM): exact string equality
- Normalized match: case/whitespace/punctuation normalized
- Precision/Recall/F1: token-level
- CER (Character Error Rate): edit distance / length

Security: Operates on synthetic ground-truth annotations ONLY.
Never used on real private documents.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional


def normalize_text(text: Optional[str]) -> str:
    """Normalize text for lenient matching: lowercase, strip whitespace/punct."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFKD", str(text))
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def exact_match(predicted: Optional[str], expected: Optional[str]) -> float:
    """Return 1.0 if strings match exactly, else 0.0."""
    return 1.0 if str(predicted or "") == str(expected or "") else 0.0


def normalized_match(predicted: Optional[str], expected: Optional[str]) -> float:
    """Return 1.0 if normalized strings match, else 0.0."""
    return 1.0 if normalize_text(predicted) == normalize_text(expected) else 0.0


def token_precision_recall_f1(
    predicted: Optional[str], expected: Optional[str]
) -> dict[str, float]:
    """Token-level precision, recall, F1."""
    pred_tokens = set(normalize_text(predicted).split())
    exp_tokens = set(normalize_text(expected).split())
    if not pred_tokens and not exp_tokens:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}
    if not pred_tokens:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    if not exp_tokens:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    intersection = pred_tokens & exp_tokens
    precision = len(intersection) / len(pred_tokens)
    recall = len(intersection) / len(exp_tokens)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def character_error_rate(predicted: Optional[str], expected: Optional[str]) -> float:
    """
    CER = edit_distance(pred, exp) / len(exp).
    Returns 1.0 if expected is empty.
    """
    pred = str(predicted or "")
    exp = str(expected or "")
    if not exp:
        return 1.0 if pred else 0.0
    dist = _edit_distance(pred, exp)
    return dist / len(exp)


def _edit_distance(a: str, b: str) -> int:
    """Standard Levenshtein distance."""
    m, n = len(a), len(b)
    dp = list(range(n + 1))
    for i in range(1, m + 1):
        new_dp = [i] + [0] * n
        for j in range(1, n + 1):
            if a[i - 1] == b[j - 1]:
                new_dp[j] = dp[j - 1]
            else:
                new_dp[j] = 1 + min(dp[j], new_dp[j - 1], dp[j - 1])
        dp = new_dp
    return dp[n]


def evaluate_extraction_cases(cases: list[dict]) -> dict:
    """
    Evaluate a list of extraction cases.
    Each case: {predicted_field, expected_field, field_name, ...}
    """
    em_scores: list[float] = []
    nm_scores: list[float] = []
    f1_scores: list[float] = []
    cer_scores: list[float] = []

    for case in cases:
        pred = case.get("predicted")
        exp = case.get("expected")
        em_scores.append(exact_match(pred, exp))
        nm_scores.append(normalized_match(pred, exp))
        prf = token_precision_recall_f1(pred, exp)
        f1_scores.append(prf["f1"])
        cer_scores.append(character_error_rate(pred, exp))

    n = len(cases) or 1
    return {
        "n_cases": len(cases),
        "exact_match": sum(em_scores) / n,
        "normalized_match": sum(nm_scores) / n,
        "token_f1": sum(f1_scores) / n,
        "mean_cer": sum(cer_scores) / n,
        "metric_version": "15.1.0",
    }
