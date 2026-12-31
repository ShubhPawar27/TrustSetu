"""
Unit tests for GrantTrace deterministic SHA-256 fingerprinting.
Verifies order-independence, exact Decimal serialization, and sensitivity to mutations.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from trustsetu.modules.reconciliation.fingerprints import (
    compute_finding_fingerprint,
    compute_input_fingerprint,
)


def test_input_fingerprint_deterministic_and_list_order_independent():
    snap_a = {
        "organization_id": "11111111-1111-1111-1111-111111111111",
        "grant_id": "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa",
        "ruleset_version": "1.0.0",
        "grant_award_amount": Decimal("1200000.00"),
        "grant_start_date": date(2026, 4, 1),
        "grant_end_date": None,
        "posted_expenditures": [
            {"id": "exp-2", "amount": Decimal("280000.00")},
            {"id": "exp-1", "amount": Decimal("240000.00")},
        ],
    }
    snap_b = {
        "posted_expenditures": [
            {"amount": Decimal("240000.00"), "id": "exp-1"},
            {"amount": Decimal("280000.00"), "id": "exp-2"},
        ],
        "grant_end_date": None,
        "grant_start_date": date(2026, 4, 1),
        "grant_award_amount": Decimal("1200000.00"),
        "ruleset_version": "1.0.0",
        "grant_id": UUID("AAAAAAAA-1111-AAAA-AAAA-AAAAAAAAAAAA"),
        "organization_id": UUID("11111111-1111-1111-1111-111111111111"),
    }

    fp_a = compute_input_fingerprint(snap_a)
    fp_b = compute_input_fingerprint(snap_b)

    assert len(fp_a) == 64
    assert fp_a == fp_b


def test_input_fingerprint_changes_on_any_financial_or_ruleset_delta():
    base = {
        "organization_id": "11111111-1111-1111-1111-111111111111",
        "grant_id": "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa",
        "ruleset_version": "1.0.0",
        "grant_award_amount": Decimal("1200000.00"),
        "posted_expenditures": [{"id": "exp-1", "amount": Decimal("240000.00")}],
    }
    fp_base = compute_input_fingerprint(base)

    changed_amount = {
        **base,
        "posted_expenditures": [{"id": "exp-1", "amount": Decimal("240000.01")}],
    }
    assert compute_input_fingerprint(changed_amount) != fp_base

    changed_ruleset = {**base, "ruleset_version": "1.0.1"}
    assert compute_input_fingerprint(changed_ruleset) != fp_base

    # Explicit null vs non-null difference
    with_null = {**base, "reported_amount": None}
    with_zero = {**base, "reported_amount": Decimal("0.00")}
    assert compute_input_fingerprint(with_null) != compute_input_fingerprint(with_zero)


def test_finding_fingerprint_uniqueness_and_determinism():
    fp1 = compute_finding_fingerprint(
        "RULE-01",
        "1.0.0",
        "11111111-1111-1111-1111-111111111111",
        "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa",
        {"normalized_invoice_reference": "INV-01", "expenditure_ids": ["b", "a"]},
    )
    fp2 = compute_finding_fingerprint(
        "RULE-01",
        "1.0.0",
        "11111111-1111-1111-1111-111111111111",
        "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa",
        {"expenditure_ids": ["a", "b"], "normalized_invoice_reference": "INV-01"},
    )
    fp_diff_rule = compute_finding_fingerprint(
        "RULE-02",
        "1.0.0",
        "11111111-1111-1111-1111-111111111111",
        "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa",
        {"normalized_invoice_reference": "INV-01", "expenditure_ids": ["a", "b"]},
    )

    assert len(fp1) == 64
    assert fp1 == fp2
    assert fp1 != fp_diff_rule
