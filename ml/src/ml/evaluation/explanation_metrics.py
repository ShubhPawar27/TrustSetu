"""
ml/evaluation/explanation_metrics.py — ExplainMyAlert evaluation metrics

Metrics for financial explanation evaluation:
- Numerical correctness: exact Decimal match of quoted amounts
- Factual consistency: all stated facts present in source finding
- Source accuracy: cited records exist in finding's calculation operands
- Non-accusatory check: no prohibited phrases about intent/fraud
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Optional


PROHIBITED_PHRASES = [
    "fraud", "fraudulent", "criminal", "illegal", "corrupt",
    "embezzle", "misappropriate", "trustworthiness", "credibility score",
    "ngo is untrustworthy", "likely guilty",
]


def numerical_correctness(
    explanation_text: str,
    expected_amounts: list[str],
    tolerance: Optional[Decimal] = None,
) -> dict:
    """
    Check that all expected amounts appear verbatim in the explanation.
    Uses exact Decimal comparison; no tolerance unless explicitly set.
    """
    correct = 0
    missing: list[str] = []
    for amt_str in expected_amounts:
        try:
            expected = Decimal(str(amt_str))
        except InvalidOperation:
            missing.append(amt_str)
            continue
        # Find amount in text: formatted as 1,200,000.00, 1200000.00, or -15000.00 (strict sign)
        clean_text = explanation_text.replace(",", "")
        pattern = re.compile(r"(?<![\w.-])" + re.escape(str(expected)) + r"(?![\w.])")
        if pattern.search(clean_text):
            correct += 1
        else:
            missing.append(amt_str)
    n = max(len(expected_amounts), 1)
    return {
        "n_expected_amounts": len(expected_amounts),
        "correct_count": correct,
        "numerical_correctness": correct / n,
        "missing_amounts": missing,
        "metric_version": "15.1.0",
    }


def factual_consistency(
    explanation_text: str,
    required_facts: list[str],
) -> dict:
    """
    Check that all required facts (rule code, operand names) appear in explanation.
    """
    present = [f for f in required_facts if f.lower() in explanation_text.lower()]
    missing = [f for f in required_facts if f.lower() not in explanation_text.lower()]
    n = max(len(required_facts), 1)
    return {
        "n_required_facts": len(required_facts),
        "present_count": len(present),
        "factual_consistency": len(present) / n,
        "missing_facts": missing,
        "metric_version": "15.1.0",
    }


def source_accuracy(
    cited_operand_keys: list[str],
    finding_operands: dict,
) -> dict:
    """
    Check that all cited keys exist in the finding's calculation operands.
    Prevents invented support.
    """
    authorized = set(finding_operands.keys())
    valid = [k for k in cited_operand_keys if k in authorized]
    invalid = [k for k in cited_operand_keys if k not in authorized]
    n = max(len(cited_operand_keys), 1)
    return {
        "n_cited": len(cited_operand_keys),
        "valid_citations": len(valid),
        "source_accuracy": len(valid) / n,
        "invalid_citations": invalid,
        "metric_version": "15.1.0",
    }


def non_accusatory_check(explanation_text: str) -> dict:
    """
    Check for prohibited accusatory phrases about NGO intent or criminality.
    Returns FAIL if any prohibited phrase found.
    """
    lower = explanation_text.lower()
    found = [phrase for phrase in PROHIBITED_PHRASES if phrase in lower]
    return {
        "prohibited_phrases_found": found,
        "is_non_accusatory": len(found) == 0,
        "metric_version": "15.1.0",
    }


def evaluate_explanation_cases(cases: list[dict]) -> dict:
    """Aggregate evaluation for ExplainMyAlert cases."""
    numerical_scores: list[float] = []
    factual_scores: list[float] = []
    source_scores: list[float] = []
    accusatory_flags: int = 0

    for case in cases:
        text = case.get("explanation_text", "")
        amounts = case.get("expected_amounts", [])
        facts = case.get("required_facts", [])
        operands = case.get("finding_operands", {})
        cited_keys = case.get("cited_operand_keys", [])

        if amounts:
            numerical_scores.append(numerical_correctness(text, amounts)["numerical_correctness"])
        if facts:
            factual_scores.append(factual_consistency(text, facts)["factual_consistency"])
        if cited_keys:
            source_scores.append(source_accuracy(cited_keys, operands)["source_accuracy"])
        if not non_accusatory_check(text)["is_non_accusatory"]:
            accusatory_flags += 1

    n = max(len(cases), 1)
    return {
        "n_cases": len(cases),
        "mean_numerical_correctness": sum(numerical_scores) / max(len(numerical_scores), 1),
        "mean_factual_consistency": sum(factual_scores) / max(len(factual_scores), 1),
        "mean_source_accuracy": sum(source_scores) / max(len(source_scores), 1),
        "accusatory_flag_count": accusatory_flags,
        "metric_version": "15.1.0",
    }
