"""
Golden unit tests for centralized deterministic financial calculations.
Covers PRD §8.7, IMPLEMENTATION_PLAN.md §4, and Phase 6 calculation contracts.
"""

from decimal import Decimal

import pytest

from trustsetu.modules.accounting.calculations import (
    calculate_grant_financial_metrics,
    format_money_str,
    parse_api_money,
    to_decimal_money,
)


def test_parse_api_money_exact_and_rejections():
    assert parse_api_money("1200000.00") == Decimal("1200000.00")
    assert parse_api_money("0.00", allow_zero=True) == Decimal("0.00")
    assert parse_api_money(500) == Decimal("500.00")

    with pytest.raises(ValueError, match="not floats"):
        parse_api_money(100.5)

    with pytest.raises(ValueError, match="at most 2 decimal places"):
        parse_api_money("100.123")

    with pytest.raises(ValueError, match="greater than 0.00"):
        parse_api_money("0.00", allow_zero=False)

    with pytest.raises(ValueError, match="greater than or equal to 0.00"):
        parse_api_money("-1.00", allow_zero=True)

    with pytest.raises(TypeError):
        to_decimal_money(12.34)  # type: ignore[arg-type]


def test_golden_community_water_fixture_with_expenditures():
    """
    Golden fixture:
      Award: ₹12,00,000.00
      Receipts: ₹6,00,000.00 + ₹4,00,000.00 = ₹10,00,000.00
      Current Allocations: ₹6,00,000 + ₹3,50,000 + ₹1,50,000 + ₹1,00,000 = ₹12,00,000.00
      Posted Spend: ₹7,60,000.00
    Expected:
      Undisbursed Award: ₹2,00,000.00
      Remaining Award: ₹4,40,000.00
      Remaining Received Funds: ₹2,40,000.00
    """
    metrics = calculate_grant_financial_metrics(
        award_amount=Decimal("1200000.00"),
        receipts=[Decimal("600000.00"), Decimal("400000.00")],
        current_allocations=[
            Decimal("600000.00"),
            Decimal("350000.00"),
            Decimal("150000.00"),
            Decimal("100000.00"),
        ],
        posted_expenditures=[Decimal("240000.00"), Decimal("280000.00"), Decimal("240000.00")],
    )

    assert metrics.award_amount == Decimal("1200000.00")
    assert metrics.funds_received == Decimal("1000000.00")
    assert metrics.total_allocated == Decimal("1200000.00")
    assert metrics.undisbursed_award == Decimal("200000.00")
    assert metrics.unallocated_award == Decimal("0.00")
    assert metrics.recognized_expenditure == Decimal("760000.00")
    assert metrics.remaining_award == Decimal("440000.00")
    assert metrics.remaining_received_funds == Decimal("240000.00")
    assert metrics.expenditure_status == "posted_records_available"

    serialized = metrics.to_dict("INR")
    assert serialized["award_amount"] == "1200000.00"
    assert serialized["funds_received"] == "1000000.00"
    assert serialized["undisbursed_award"] == "200000.00"
    assert serialized["recognized_expenditure"] == "760000.00"
    assert serialized["remaining_award"] == "440000.00"
    assert serialized["remaining_received_funds"] == "240000.00"


def test_missing_expenditure_distinguished_from_zero():
    """
    Before expenditure records exist, recognized_expenditure and derived balances
    must be None (serialized as null), never fabricated as ₹0.00.
    """
    metrics = calculate_grant_financial_metrics(
        award_amount=Decimal("500000.00"),
        receipts=[],
        current_allocations=[Decimal("125000.55")],
        posted_expenditures=None,
    )

    assert metrics.funds_received == Decimal("0.00")
    assert metrics.undisbursed_award == Decimal("500000.00")
    assert metrics.total_allocated == Decimal("125000.55")
    assert metrics.unallocated_award == Decimal("374999.45")
    assert metrics.recognized_expenditure is None
    assert metrics.remaining_award is None
    assert metrics.remaining_received_funds is None
    assert metrics.expenditure_status == "not_recorded"
    assert format_money_str(metrics.recognized_expenditure) is None


def test_golden_correction_scenario_paise_precision_and_negative_balances():
    """
    Phase 8 Golden Correction + Paise Precision + No Negative Clamping:
    - Original ₹7,60,000.00 fixture includes ₹50,000.00 superseded and replaced by ₹45,000.00 -> ₹7,55,000.00.
    - Paise-level accuracy (e.g. ₹0.01 increments).
    - Negative remaining balances preserved honestly without silent zero clamping.
    """
    corrected_metrics = calculate_grant_financial_metrics(
        award_amount=Decimal("1200000.00"),
        receipts=[Decimal("600000.00"), Decimal("400000.00")],
        current_allocations=[Decimal("1200000.00")],
        posted_expenditures=[
            Decimal("240000.00"),
            Decimal("280000.00"),
            Decimal("140000.00"),
            Decimal("50000.00"),  # Other posted item
            Decimal("45000.00"),  # Replacement for original ₹50,000.00
        ],
    )
    assert corrected_metrics.recognized_expenditure == Decimal("755000.00")
    assert corrected_metrics.remaining_award == Decimal("445000.00")
    assert corrected_metrics.remaining_received_funds == Decimal("245000.00")
    serialized = corrected_metrics.to_dict("INR")
    assert serialized["award_utilization_pct"] == "62.92"
    assert serialized["received_utilization_pct"] == "75.50"

    # Negative balances and paise precision must never be clamped to zero
    overspent = calculate_grant_financial_metrics(
        award_amount=Decimal("1000.00"),
        receipts=[Decimal("500.25")],
        current_allocations=[Decimal("1000.00")],
        posted_expenditures=[Decimal("600.33"), Decimal("500.02")],
    )
    assert overspent.recognized_expenditure == Decimal("1100.35")
    assert overspent.remaining_award == Decimal("-100.35")
    assert overspent.remaining_received_funds == Decimal("-600.10")
