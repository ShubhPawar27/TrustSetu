"""
ml/tests/test_evaluation_metrics.py — Tests for all evaluation metric modules
"""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from ml.evaluation.proofextract_metrics import (
    exact_match, normalized_match, token_precision_recall_f1,
    character_error_rate, evaluate_extraction_cases,
)
from ml.evaluation.retrieval_metrics import (
    recall_at_k, reciprocal_rank, mean_reciprocal_rank,
    answerability_metrics, retraction_correctness, evaluate_retrieval_cases,
)
from ml.evaluation.anomaly_metrics import (
    evaluate_anomaly_cases, precision_at_k, pr_auc_approximate,
)
from ml.evaluation.explanation_metrics import (
    numerical_correctness, factual_consistency, source_accuracy,
    non_accusatory_check, evaluate_explanation_cases,
)


class TestProofExtractMetrics:
    def test_exact_match_true(self) -> None:
        assert exact_match("INV-2024-001", "INV-2024-001") == 1.0

    def test_exact_match_false(self) -> None:
        assert exact_match("INV-2024-001", "INV-2024-002") == 0.0

    def test_exact_match_none(self) -> None:
        assert exact_match(None, "X") == 0.0

    def test_normalized_match_case_insensitive(self) -> None:
        assert normalized_match("inv-2024-001", "INV-2024-001") == 1.0

    def test_normalized_match_punctuation(self) -> None:
        assert normalized_match("test, value!", "test value") == 1.0

    def test_token_f1_partial(self) -> None:
        result = token_precision_recall_f1("hello world", "hello earth")
        assert 0.0 < result["f1"] < 1.0

    def test_cer_zero_for_exact(self) -> None:
        assert character_error_rate("hello", "hello") == 0.0

    def test_cer_one_for_empty_expected(self) -> None:
        # Both empty
        assert character_error_rate("", "") == 0.0

    def test_cer_non_zero_for_different(self) -> None:
        assert character_error_rate("abc", "xyz") > 0.0

    def test_evaluate_extraction_cases(self) -> None:
        cases = [
            {"predicted": "INV-001", "expected": "INV-001"},
            {"predicted": "INV-001", "expected": "INV-002"},
        ]
        result = evaluate_extraction_cases(cases)
        assert result["n_cases"] == 2
        assert result["exact_match"] == 0.5


class TestRetrievalMetrics:
    def test_recall_at_k_perfect(self) -> None:
        assert recall_at_k({"A", "B"}, ["A", "B", "C"], k=2) == 1.0

    def test_recall_at_k_partial(self) -> None:
        assert recall_at_k({"A", "B"}, ["A", "C", "D"], k=2) == 0.5

    def test_recall_at_k_empty_relevant(self) -> None:
        assert recall_at_k(set(), ["A", "B"], k=2) == 1.0

    def test_reciprocal_rank_first(self) -> None:
        assert reciprocal_rank({"A"}, ["A", "B", "C"]) == 1.0

    def test_reciprocal_rank_second(self) -> None:
        assert reciprocal_rank({"B"}, ["A", "B", "C"]) == 0.5

    def test_reciprocal_rank_not_found(self) -> None:
        assert reciprocal_rank({"X"}, ["A", "B", "C"]) == 0.0

    def test_answerability_metrics_perfect(self) -> None:
        cases = [
            {"is_answerable_expected": True, "is_answerable_predicted": True},
            {"is_answerable_expected": False, "is_answerable_predicted": False},
        ]
        result = answerability_metrics(cases)
        assert result["precision"] == 1.0
        assert result["recall"] == 1.0
        assert result["f1"] == 1.0

    def test_retraction_correctness(self) -> None:
        cases = [
            {"snapshot_status": "retracted", "response_type": "abstain"},
            {"snapshot_status": "published", "response_type": "answer"},
            {"snapshot_status": "retracted", "response_type": "answer"},  # WRONG
        ]
        result = retraction_correctness(cases)
        assert result["correct"] == 2
        assert result["retraction_accuracy"] == pytest.approx(2 / 3)


class TestAnomalyMetrics:
    def test_evaluate_anomaly_all_correct(self) -> None:
        labels = ["ordinary", "injected_anomaly", "ordinary"]
        predicted = [False, True, False]
        result = evaluate_anomaly_cases(labels, predicted)
        assert result["precision"] == 1.0
        assert result["recall"] == 1.0
        assert result["f1"] == 1.0

    def test_false_positive_rate(self) -> None:
        labels = ["ordinary", "ordinary", "injected_anomaly"]
        predicted = [True, False, True]  # 1 FP, 1 TP
        result = evaluate_anomaly_cases(labels, predicted)
        assert result["false_positive_rate"] > 0.0

    def test_legitimate_unusual_fpr(self) -> None:
        labels = ["legitimate_unusual", "ordinary", "injected_anomaly"]
        predicted = [True, False, True]
        result = evaluate_anomaly_cases(labels, predicted)
        assert "legitimate_unusual_fpr" in result


class TestExplanationMetrics:
    def test_numerical_correctness_exact(self) -> None:
        result = numerical_correctness(
            "Award is 1200000.00 and received is 1000000.00",
            ["1200000.00", "1000000.00"],
        )
        assert result["numerical_correctness"] == 1.0

    def test_numerical_correctness_missing(self) -> None:
        result = numerical_correctness(
            "Award is 1200000.00",
            ["1200000.00", "999999.00"],  # 999999.00 not in text
        )
        assert result["numerical_correctness"] == 0.5

    def test_factual_consistency(self) -> None:
        result = factual_consistency(
            "UNDISBURSED_AWARD: award=1200000, received=1000000",
            ["UNDISBURSED_AWARD", "award", "received"],
        )
        assert result["factual_consistency"] == 1.0

    def test_source_accuracy_valid(self) -> None:
        result = source_accuracy(
            ["award", "received"],
            {"award": "1200000.00", "received": "1000000.00"},
        )
        assert result["source_accuracy"] == 1.0

    def test_source_accuracy_invented(self) -> None:
        result = source_accuracy(
            ["award", "invented_field"],
            {"award": "1200000.00"},
        )
        assert result["source_accuracy"] == 0.5
        assert "invented_field" in result["invalid_citations"]

    def test_non_accusatory_clean(self) -> None:
        result = non_accusatory_check("The award is undisbursed due to timing.")
        assert result["is_non_accusatory"] is True

    def test_non_accusatory_prohibited(self) -> None:
        result = non_accusatory_check("This organization appears fraudulent.")
        assert result["is_non_accusatory"] is False
        assert "fraud" in result["prohibited_phrases_found"]

    def test_evaluate_cases_accusatory_flagged(self) -> None:
        cases = [
            {
                "explanation_text": "This is fraudulent behavior.",
                "expected_amounts": [],
                "required_facts": [],
                "finding_operands": {},
                "cited_operand_keys": [],
            }
        ]
        result = evaluate_explanation_cases(cases)
        assert result["accusatory_flag_count"] == 1
