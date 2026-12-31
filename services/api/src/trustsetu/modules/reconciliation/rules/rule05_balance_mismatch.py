"""
RULE-05: Balance Mismatch Detection.
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

Compares NGO-submitted reported_balances against the system-calculated values
from the existing calculations service.

This rule ONLY fires when actual reported_balances records exist for this grant.
It NEVER fabricates reported values or assumes what the NGO intended to report.

Exact Decimal comparison — no tolerance or rounding allowed unless explicitly
approved in DECISIONS.md.
"""
from __future__ import annotations

from decimal import Decimal

from trustsetu.modules.accounting.calculations import (
    TWO_PLACES,
    calculate_grant_financial_metrics,
)
from trustsetu.modules.reconciliation.fingerprints import compute_finding_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot
from trustsetu.modules.reconciliation.rules.base import (
    BaseRule,
    FindingData,
    RuleResult,
)


class Rule05BalanceMismatch(BaseRule):
    RULE_CODE = "RULE-05"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Balance Mismatch"
    RULE_DESCRIPTION = (
        "Compares NGO-reported balance values against deterministically calculated "
        "amounts. Only evaluates when reported_balances records exist for this grant."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        # No reported balances → skip entirely (do NOT fabricate findings)
        if not snapshot.reported_balances:
            return RuleResult()

        # Compute calculated metrics from snapshot data (pure — no DB)
        metrics = calculate_grant_financial_metrics(
            award_amount=snapshot.grant_award_amount,
            receipts=[r.amount for r in snapshot.receipts],
            current_allocations=[a.amount for a in snapshot.current_allocations],
            posted_expenditures=[e.amount for e in snapshot.posted_expenditures] if snapshot.posted_expenditures else None,
        )

        # Map balance_type -> calculated value
        calculated_map: dict[str, Decimal | None] = {
            "remaining_award": metrics.remaining_award,
            "remaining_received_funds": metrics.remaining_received_funds,
            "recognized_expenditure": metrics.recognized_expenditure,
            "funds_received": metrics.funds_received,
            "undisbursed_award": metrics.undisbursed_award,
        }

        findings: list[FindingData] = []
        for rb in snapshot.reported_balances:
            calculated_value = calculated_map.get(rb.balance_type)

            if calculated_value is None:
                # Cannot evaluate — insufficient financial data (e.g., no posted expenditures)
                # Do NOT fabricate a finding; note in details
                continue

            reported = rb.reported_amount.quantize(TWO_PLACES)
            calculated = calculated_value.quantize(TWO_PLACES)

            if reported == calculated:
                continue  # No discrepancy

            difference = (reported - calculated).quantize(TWO_PLACES)

            fingerprint = compute_finding_fingerprint(
                rule_code=self.RULE_CODE,
                rule_version=self.RULE_VERSION,
                organization_id=snapshot.organization_id,
                grant_id=snapshot.grant_id,
                scope_data={
                    "reported_balance_id": rb.id,
                    "balance_type": rb.balance_type,
                },
            )

            findings.append(
                FindingData(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    finding_fingerprint=fingerprint,
                    summary=(
                        f"Reported {rb.balance_type.replace('_', ' ')} of INR {reported} "
                        f"differs from the calculated amount of INR {calculated} "
                        f"by INR {abs(difference)}."
                    ),
                    observed_amount=reported,
                    expected_amount=calculated,
                    difference_amount=difference,
                    calculation_details={
                        "balance_type": rb.balance_type,
                        "reported_balance_id": rb.id,
                        "reported_amount": str(reported),
                        "calculated_amount": str(calculated),
                        "difference": str(difference),
                        "reporting_period_start": rb.reporting_period_start.isoformat() if rb.reporting_period_start else None,
                        "reporting_period_end": rb.reporting_period_end.isoformat() if rb.reporting_period_end else None,
                        "note": "Exact decimal comparison; no tolerance applied.",
                    },
                )
            )

        return RuleResult(findings=findings)
