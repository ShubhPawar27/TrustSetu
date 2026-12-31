"""
Step 09 Financial Integrity & Discrepancy Regression Tests.

Covers:
1. Exact Community Water Access Initiative arithmetic (1,200,000 / 1,000,000 / 760,000 / 240,000)
   proving draft (40,000) and void (4,250.50) records are excluded from recognized expenditure.
2. Pure Decimal rejection of floats and exact balance verification.
3. Detection of currency mismatches, org mismatches, duplicate references, inverted dates,
   stale snapshots, and synthetic snapshot leakage.
4. Partial-release & legitimate adjustment handling without mislabeling as fraud.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from trustsetu.modules.accounting.calculations import (
    calculate_grant_financial_metrics,
    to_decimal_money,
)
from trustsetu.modules.accounting.integrity_audit import audit_grant_ledger_consistency


def test_cwai_exact_golden_balance_and_no_20k_discrepancy() -> None:
    """Verify exact CWAI math: 1,000,000 - 760,000 = 240,000 (NOT 780,000)."""
    receipts = [
        {"id": "r1", "organization_id": "cwai", "currency": "INR", "amount": Decimal("600000.00"), "reference_number": "NEFT-JJSC-2026-001"},
        {"id": "r2", "organization_id": "cwai", "currency": "INR", "amount": Decimal("400000.00"), "reference_number": "NEFT-JJSC-2026-042"},
    ]
    expenditures = [
        {"id": "e1", "organization_id": "cwai", "currency": "INR", "amount": Decimal("240000.00"), "status": "posted", "transaction_reference": "TXN-1"},
        {"id": "e2", "organization_id": "cwai", "currency": "INR", "amount": Decimal("280000.00"), "status": "posted", "transaction_reference": "TXN-2"},
        {"id": "e3", "organization_id": "cwai", "currency": "INR", "amount": Decimal("140000.00"), "status": "posted", "transaction_reference": "TXN-3"},
        {"id": "e4", "organization_id": "cwai", "currency": "INR", "amount": Decimal("60000.00"), "status": "posted", "transaction_reference": "TXN-4"},
        {"id": "e5", "organization_id": "cwai", "currency": "INR", "amount": Decimal("40000.00"), "status": "posted", "transaction_reference": "TXN-5"},
        # Excluded draft & void rows
        {"id": "e6", "organization_id": "cwai", "currency": "INR", "amount": Decimal("25000.00"), "status": "draft", "transaction_reference": "TXN-6"},
        {"id": "e7", "organization_id": "cwai", "currency": "INR", "amount": Decimal("15000.00"), "status": "draft", "transaction_reference": "TXN-7"},
        {"id": "e8", "organization_id": "cwai", "currency": "INR", "amount": Decimal("4250.50"), "status": "void", "transaction_reference": "TXN-8"},
    ]

    metrics = calculate_grant_financial_metrics(
        award_amount=Decimal("1200000.00"),
        receipts=[r["amount"] for r in receipts],
        current_allocations=[Decimal("1200000.00")],
        posted_expenditures=[e["amount"] for e in expenditures if e["status"] == "posted"],
    )
    assert metrics.award_amount == Decimal("1200000.00")
    assert metrics.funds_received == Decimal("1000000.00")
    assert metrics.recognized_expenditure == Decimal("760000.00")
    assert metrics.remaining_award == Decimal("440000.00")
    assert metrics.remaining_received_funds == Decimal("240000.00")
    assert metrics.undisbursed_award == Decimal("200000.00")
    assert metrics.to_dict("INR")["commitment_status"] == "available"

    issues = audit_grant_ledger_consistency(
        grant_id="g-cwai",
        organization_id="cwai",
        grant_currency="INR",
        award_amount=Decimal("1200000.00"),
        start_date=date(2026, 4, 1),
        end_date=date(2027, 3, 31),
        receipts=receipts,
        expenditures=expenditures,
        reported_metrics=metrics.to_dict("INR"),
        snapshot_items=[
            {"item_type": "funding_receipt", "amount_value": Decimal("1000000.00")},
            {"item_type": "expenditure_total", "amount_value": Decimal("760000.00")},
        ],
        environment_scope="real_world",
        snapshot_status="published",
    )
    assert issues == []


def test_detects_currency_duplicate_balance_stale_snapshot_and_synthetic_leak() -> None:
    issues = audit_grant_ledger_consistency(
        grant_id="g-bad",
        organization_id="org-1",
        grant_currency="INR",
        award_amount=Decimal("500000.00"),
        start_date=date(2026, 5, 1),
        end_date=date(2026, 4, 1),
        receipts=[
            {"id": "r1", "organization_id": "org-1", "currency": "USD", "amount": Decimal("100000.00"), "reference_number": "DUP-R"},
            {"id": "r2", "organization_id": "org-2", "currency": "INR", "amount": Decimal("50000.00"), "reference_number": "DUP-R"},
        ],
        expenditures=[
            {"id": "e1", "organization_id": "org-1", "currency": "USD", "amount": Decimal("10000.00"), "status": "posted", "transaction_reference": "DUP-E"},
            {"id": "e2", "organization_id": "org-1", "currency": "INR", "amount": Decimal("10000.00"), "status": "posted", "transaction_reference": "DUP-E"},
        ],
        reported_metrics={
            "remaining_received_funds": "999999.00",
            "remaining_award": "1.00",
            "undisbursed_award": "2.00",
        },
        snapshot_items=[
            {"item_type": "expenditure_total", "amount_value": Decimal("780000.00")},
        ],
        environment_scope="synthetic_demo",
        snapshot_status="published",
    )
    codes = {i.code for i in issues}
    assert "INVERTED_GRANT_DATES" in codes
    assert "CURRENCY_MISMATCH_RECEIPT" in codes
    assert "ORG_MISMATCH_RECEIPT" in codes
    assert "DUPLICATE_RECEIPT_REFERENCE" in codes
    assert "CURRENCY_MISMATCH_EXPENDITURE" in codes
    assert "DUPLICATE_TRANSACTION_REFERENCE" in codes
    assert "BALANCE_MISMATCH_REMAINING_RECEIVED" in codes
    assert "BALANCE_MISMATCH_REMAINING_AWARD" in codes
    assert "BALANCE_MISMATCH_UNDISBURSED" in codes
    assert "STALE_SNAPSHOT_EXPENDITURE_TOTAL" in codes
    assert "SYNTHETIC_SNAPSHOT_PUBLISHED" in codes


def test_partial_release_and_no_float_money_allowed() -> None:
    with pytest.raises(TypeError):
        to_decimal_money(123.45)  # type: ignore[arg-type]

    metrics = calculate_grant_financial_metrics(
        award_amount=Decimal("1000000.00"),
        receipts=[Decimal("350000.00")],
        current_allocations=[Decimal("600000.00")],
        posted_expenditures=None,
    )
    assert metrics.undisbursed_award == Decimal("650000.00")
    assert metrics.recognized_expenditure is None
    assert metrics.remaining_received_funds is None
    assert metrics.expenditure_status == "not_recorded"


def test_zero_award_is_warning_not_error_for_incomplete_upstream_iati() -> None:
    issues = audit_grant_ledger_consistency(
        grant_id="g-iati-zero",
        organization_id="iati-org",
        grant_currency="USD",
        award_amount=Decimal("0.00"),
        start_date=date(2025, 1, 1),
        end_date=None,
        receipts=[],
        expenditures=[],
    )
    assert len(issues) == 1
    assert issues[0].code == "ZERO_OR_NEGATIVE_AWARD"
    assert issues[0].severity == "warning"

    zero_metrics = calculate_grant_financial_metrics(
        award_amount=Decimal("0.00"),
        receipts=[],
        current_allocations=[],
        posted_expenditures=None,
    )
    assert zero_metrics.to_dict("USD")["commitment_status"] == "commitment_unavailable"


def test_clamav_fail_closed_and_quarantine_behavior(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify ClamAV INSTREAM policy fails closed when unavailable and rejects FOUND payloads."""
    from types import SimpleNamespace

    from trustsetu.core import file_validation
    from trustsetu.core.errors import AppError

    # 1. disabled -> never falsely claims 'clean'
    monkeypatch.setattr(
        file_validation,
        "get_settings",
        lambda: SimpleNamespace(MALWARE_SCAN_POLICY="disabled", CLAMAV_HOST="127.0.0.1", CLAMAV_PORT=3310),
    )
    proc_st, scan_st, scanned_at = file_validation.run_malware_scan(b"hello")
    assert (proc_st, scan_st, scanned_at) == ("ready", "not_scanned", None)

    # 2. clamav_required + daemon unreachable -> 503 DEPENDENCY_UNAVAILABLE
    monkeypatch.setattr(
        file_validation,
        "get_settings",
        lambda: SimpleNamespace(MALWARE_SCAN_POLICY="clamav_required", CLAMAV_HOST="127.0.0.1", CLAMAV_PORT=3310),
    )

    def _fail_connect(*_args, **_kwargs):
        raise OSError("connection refused")

    monkeypatch.setattr(file_validation.socket, "create_connection", _fail_connect)
    with pytest.raises(AppError) as exc_info:
        file_validation.run_malware_scan(b"payload")
    assert exc_info.value.status_code == 503

    # 3. clamav_required + EICAR/FOUND -> 422 MALWARE_DETECTED
    class _FakeSock:
        def __init__(self, reply: bytes) -> None:
            self._reply = reply

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def sendall(self, _b: bytes) -> None:
            return None

        def recv(self, _n: int) -> bytes:
            return self._reply

    monkeypatch.setattr(file_validation.socket, "create_connection", lambda *_a, **_kw: _FakeSock(b"stream: Eicar-Test-Signature FOUND\x00"))
    with pytest.raises(AppError) as inf_exc:
        file_validation.run_malware_scan(b"fake-eicar")
    assert inf_exc.value.status_code == 422
    assert inf_exc.value.code == "VALIDATION_ERROR"

    # 4. clamav_required + OK -> clean + timestamp
    monkeypatch.setattr(file_validation.socket, "create_connection", lambda *_a, **_kw: _FakeSock(b"stream: OK\x00"))
    p_ok, s_ok, ts_ok = file_validation.run_malware_scan(b"benign")
    assert p_ok == "ready"
    assert s_ok == "clean"
    assert ts_ok is not None
