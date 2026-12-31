"""
ml/tests/test_preprocessing.py — Tests for financial preprocessing
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from ml.preprocessing.financial_preprocessor import FinancialPreprocessor


def _make_exp(**kwargs) -> dict:
    base = {
        "expenditure_id": "12345678-1234-4123-8123-000000000001",
        "grant_id": "12345678-1234-4123-8123-000000000002",
        "project_id": "12345678-1234-4123-8123-000000000003",
        "org_id": "12345678-1234-4123-8123-000000000004",
        "category": "salaries",
        "amount": "50000.00",
        "currency": "INR",
        "expenditure_date": "2023-03-15",
        "description": "Test",
        "status": "posted",
        "is_synthetic": True,
        "dataset_version": "15.1.0",
    }
    base.update(kwargs)
    return base


class TestFinancialPreprocessor:
    def test_valid_record(self) -> None:
        p = FinancialPreprocessor()
        result = p.preprocess_expenditure(_make_exp())
        assert result is not None
        assert result["expenditure_id"] == "12345678-1234-4123-8123-000000000001"
        assert result["amount"] == "50000.00"
        assert result["status"] == "posted"

    def test_invalid_category_normalized(self) -> None:
        p = FinancialPreprocessor()
        result = p.preprocess_expenditure(_make_exp(category="unknown_cat"))
        assert result is not None
        assert result["category"] == "other"
        assert len(p.warnings) > 0

    def test_negative_amount_fails(self) -> None:
        p = FinancialPreprocessor()
        result = p.preprocess_expenditure(_make_exp(amount="-100"))
        assert result is None
        assert len(p.errors) > 0

    def test_non_synthetic_fails(self) -> None:
        p = FinancialPreprocessor()
        result = p.preprocess_expenditure(_make_exp(is_synthetic=False))
        assert result is None

    def test_non_inr_currency_fails(self) -> None:
        p = FinancialPreprocessor()
        result = p.preprocess_expenditure(_make_exp(currency="USD"))
        assert result is None

    def test_batch_processing(self) -> None:
        p = FinancialPreprocessor()
        records = [_make_exp(expenditure_id=f"12345678-1234-4123-8123-{i:012d}") for i in range(10)]
        # Add one invalid
        records.append(_make_exp(amount="-500"))
        results = p.preprocess_expenditures_batch(records)
        assert len(results) == 10  # Only valid records

    def test_grant_totals_decimal(self) -> None:
        p = FinancialPreprocessor()
        expenditures = [
            {"grant_id": "G1", "amount": "760000.00", "status": "posted"},
        ]
        receipts = [{"grant_id": "G1", "received_amount": "1000000.00"}]
        grants = [{"grant_id": "G1", "award_amount": "1200000.00"}]
        totals = p.compute_grant_totals(expenditures, receipts, grants)
        assert len(totals) == 1
        t = totals[0]
        assert t["total_spent"] == "760000.00"
        assert t["total_received"] == "1000000.00"
        assert t["remaining_award"] == "440000.00"
        assert t["remaining_received"] == "240000.00"
        assert t["undisbursed"] == "200000.00"

    def test_grant_totals_excludes_superseded(self) -> None:
        p = FinancialPreprocessor()
        expenditures = [
            {"grant_id": "G1", "amount": "760000.00", "status": "posted"},
            {"grant_id": "G1", "amount": "100000.00", "status": "superseded"},  # Must NOT be counted
        ]
        receipts = [{"grant_id": "G1", "received_amount": "1000000.00"}]
        grants = [{"grant_id": "G1", "award_amount": "1200000.00"}]
        totals = p.compute_grant_totals(expenditures, receipts, grants)
        assert totals[0]["total_spent"] == "760000.00"  # Only posted
