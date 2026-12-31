"""
ml/tests/test_features_and_splitting.py — Feature engineering & leakage-free splitting tests
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest
from ml.features.financial_features import FeatureEngineer, FEATURE_VERSION
from ml.pipelines.splitter import OrgGroupedSplitter, DocumentTemplateSplitter


def _sample_records():
    grants = [
        {"grant_id": "G1", "award_amount": "100000.00", "start_date": "2023-01-01", "end_date": "2023-12-31"},
        {"grant_id": "G2", "award_amount": "0.00", "start_date": "2023-01-01", "end_date": "2023-01-01"},
    ]
    allocs = [
        {"allocation_id": "A1", "grant_id": "G1", "allocated_amount": "40000.00"},
        {"allocation_id": "A_ZERO", "grant_id": "G2", "allocated_amount": "0.00"},
    ]
    receipts = [{"grant_id": "G1", "received_amount": "80000.00"}]
    exps = [
        {
            "expenditure_id": "E1", "grant_id": "G1", "org_id": "O1", "allocation_id": "A1",
            "category": "salaries", "amount": "10000.00", "expenditure_date": "2023-02-01",
            "status": "posted", "invoice_reference": "INV-1",
        },
        {
            "expenditure_id": "E2", "grant_id": "G1", "org_id": "O1", "allocation_id": "A1",
            "category": "salaries", "amount": "15000.00", "expenditure_date": "2023-02-15",
            "status": "posted", "invoice_reference": None,
        },
        {
            "expenditure_id": "E3", "grant_id": "G1", "org_id": "O1", "allocation_id": "A1",
            "category": "salaries", "amount": "20000.00", "expenditure_date": "2023-04-01",
            "status": "posted", "invoice_reference": "INV-3",
        },
        {
            "expenditure_id": "E_SUP", "grant_id": "G1", "org_id": "O1", "allocation_id": "A1",
            "category": "salaries", "amount": "5000.00", "expenditure_date": "2023-01-15",
            "status": "superseded", "invoice_reference": "INV-0",
        },
    ]
    return grants, allocs, receipts, exps


class TestFeatureEngineer:
    def test_compute_all_12_features(self) -> None:
        grants, allocs, receipts, exps = _sample_records()
        eng = FeatureEngineer().fit(exps, grants, receipts, allocations=allocs)
        feats = eng.transform_one(exps[1], grants[0], Decimal("80000.00"), exps, allocation=allocs[0])

        assert feats["feature_version"] == FEATURE_VERSION
        assert feats["F01_log_amount"] is not None
        assert feats["F02_category_deviation"] is not None
        # Cumulative spent on A1 up to 2023-02-15 is E1 (10000) + E2 (15000) = 25000 (E3 is future 2023-04-01, E_SUP is superseded)
        assert feats["F03_allocation_utilization"] == pytest.approx(25000.0 / 40000.0)
        assert feats["F04_receipt_coverage"] == pytest.approx(0.8)
        assert feats["F05_days_since_grant_start"] == 45.0
        assert feats["F06_normalized_day_of_period"] == pytest.approx(45.0 / 364.0)
        # Prior 30 days before 2023-02-15: E1 (2023-02-01) + E_SUP (2023-01-15 -> wait, cutoff is Jan 16)
        assert feats["F07_transaction_frequency_30d"] == 1.0
        assert feats["F08_has_invoice"] == 0.0
        assert feats["F09_is_round_amount"] == 1.0
        assert feats["F10_category_code"] == 0.0
        assert feats["F11_correction_rate_org"] == pytest.approx(0.25)
        assert feats["F12_amount_to_grant_ratio"] == pytest.approx(0.15)

    def test_undefined_ratios_return_none(self) -> None:
        grants, allocs, receipts, exps = _sample_records()
        eng = FeatureEngineer().fit(exps, grants, receipts, allocations=allocs)
        zero_exp = {
            "expenditure_id": "EZ", "grant_id": "G2", "org_id": "O_NEW", "allocation_id": "A_ZERO",
            "category": "unseen_category", "amount": "0.00", "expenditure_date": "2023-01-01",
            "status": "posted", "invoice_reference": None,
        }
        feats = eng.transform_one(zero_exp, grants[1], Decimal("0"), [zero_exp], allocation=allocs[1])
        assert feats["F01_log_amount"] is None
        assert feats["F02_category_deviation"] is None
        assert feats["F03_allocation_utilization"] is None
        assert feats["F04_receipt_coverage"] is None
        assert feats["F06_normalized_day_of_period"] is None
        assert feats["F12_amount_to_grant_ratio"] is None
        assert feats["F10_category_code"] == 6.0  # unknown category mapped cleanly


class TestSplitting:
    def test_org_grouped_zero_leakage(self) -> None:
        org_ids = [f"org_{i}" for i in range(50)]
        records = [{"expenditure_id": f"e_{i}_{j}", "org_id": oid} for i, oid in enumerate(org_ids) for j in range(4)]

        splitter = OrgGroupedSplitter(seed=42)
        assignment = splitter.split_orgs(org_ids)
        splits = splitter.apply_to_records(records, assignment)
        leakage = splitter.verify_no_leakage(splits)

        assert leakage["leakage_detected"] is False
        assert leakage["train_val_overlap_count"] == 0
        assert leakage["train_test_overlap_count"] == 0
        assert leakage["val_test_overlap_count"] == 0
        assert sum(len(v) for v in splits.values()) == len(records)

    def test_split_checksums_deterministic(self) -> None:
        org_ids = [f"org_{i}" for i in range(20)]
        records = [{"expenditure_id": f"e_{i}", "org_id": oid} for i, oid in enumerate(org_ids)]
        s1 = OrgGroupedSplitter(seed=99)
        s2 = OrgGroupedSplitter(seed=99)
        c1 = s1.compute_split_checksums(s1.apply_to_records(records, s1.split_orgs(org_ids)))
        c2 = s2.compute_split_checksums(s2.apply_to_records(records, s2.split_orgs(org_ids)))
        assert c1 == c2

    def test_template_splitter(self) -> None:
        families = [f"template_{i}" for i in range(10)]
        ts = DocumentTemplateSplitter(seed=42)
        mapping = ts.split_templates(families)
        assert set(mapping.keys()) == set(families)
        assert set(mapping.values()).issubset({"train", "val", "test"})
