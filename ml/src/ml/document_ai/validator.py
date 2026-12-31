"""
ml/document_ai/validator.py — Deterministic Field Validation & Arithmetic Consistency (Step 17)

Validates extracted financial candidates using exact Decimal math.
Never fabricates missing subtotal/tax/discount values and never treats
arithmetic inconsistency as fraud.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from ml.document_ai.contracts import (
    ArithmeticConsistencyResult,
    ExtractedFieldCandidate,
)

MAX_FIELD_LENGTH = 200
ROUNDING_TOLERANCE = Decimal("0.01")


def validate_extracted_fields(
    fields: list[ExtractedFieldCandidate],
) -> tuple[list[ExtractedFieldCandidate], ArithmeticConsistencyResult]:
    """Validate individual field bounds and check exact Decimal invoice arithmetic."""
    by_name: dict[str, ExtractedFieldCandidate] = {f.field_name: f for f in fields}

    for f in fields:
        if f.normalized_value and len(f.normalized_value) > MAX_FIELD_LENGTH:
            f.validation_status = "invalid"
            f.warnings.append(f"Normalized value exceeds {MAX_FIELD_LENGTH} chars.")

    # Arithmetic check: requires subtotal AND total_amount at minimum (never fabricate tax/discount)
    sub_f = by_name.get("subtotal")
    disc_f = by_name.get("discount")
    tax_f = by_name.get("tax_amount")
    tot_f = by_name.get("total_amount")

    if (
        not sub_f or sub_f.validation_status != "valid" or sub_f.normalized_value is None
        or not tot_f or tot_f.validation_status not in ("valid", "ambiguous") or tot_f.normalized_value is None
    ):
        return fields, ArithmeticConsistencyResult(
            checked=False,
            consistent=None,
            subtotal=sub_f.normalized_value if sub_f else None,
            discount=disc_f.normalized_value if disc_f else None,
            tax_amount=tax_f.normalized_value if tax_f else None,
            observed_total=tot_f.normalized_value if tot_f else None,
            reason="Insufficient operands (requires both valid subtotal and total_amount).",
        )

    sub = Decimal(sub_f.normalized_value)
    disc = Decimal(disc_f.normalized_value) if (disc_f and disc_f.validation_status == "valid" and disc_f.normalized_value) else Decimal("0.00")
    tax = Decimal(tax_f.normalized_value) if (tax_f and tax_f.validation_status == "valid" and tax_f.normalized_value) else Decimal("0.00")
    obs_tot = Decimal(tot_f.normalized_value)

    expected = (sub - disc + tax).quantize(Decimal("0.01"))
    delta = (obs_tot - expected).quantize(Decimal("0.01"))
    consistent = abs(delta) <= ROUNDING_TOLERANCE

    if not consistent:
        if tot_f.validation_status == "valid":
            tot_f.validation_status = "inconsistent_arithmetic"
        tot_f.warnings.append(
            f"Arithmetic mismatch: subtotal ({sub}) - discount ({disc}) + tax ({tax}) = {expected}, "
            f"but extracted total is {obs_tot} (delta {delta}). Requires human review."
        )

    return fields, ArithmeticConsistencyResult(
        checked=True,
        consistent=consistent,
        subtotal=f"{sub:.2f}",
        discount=f"{disc:.2f}" if (disc_f and disc_f.normalized_value) else None,
        tax_amount=f"{tax:.2f}" if (tax_f and tax_f.normalized_value) else None,
        expected_total=f"{expected:.2f}",
        observed_total=f"{obs_tot:.2f}",
        delta=f"{delta:.2f}",
        reason="Exact Decimal arithmetic check passed." if consistent else "Observed total differs from subtotal - discount + tax.",
    )
