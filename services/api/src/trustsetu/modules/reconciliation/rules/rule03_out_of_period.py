"""
RULE-03: Out-of-Period Expenditure Detection.
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

Detects posted expenditures whose expense_date falls outside:
1. The configured grant evaluation period (start_date <= date <= end_date, inclusive), OR
2. The linked project period (project.start_date <= date <= project.end_date, inclusive) if present.

Expenditures without an expense_date are excluded (cannot evaluate period).
"""
from __future__ import annotations

from trustsetu.modules.reconciliation.fingerprints import compute_finding_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot
from trustsetu.modules.reconciliation.rules.base import (
    BaseRule,
    FindingData,
    FindingRecordData,
    RuleResult,
)


class Rule03OutOfPeriod(BaseRule):
    RULE_CODE = "RULE-03"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Out-of-Period Expenditure"
    RULE_DESCRIPTION = (
        "Detects posted expenditures whose expense date falls outside the "
        "configured grant or project period (start_date to end_date, inclusive)."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        period_start = snapshot.evaluation_period_start or snapshot.grant_start_date
        period_end = snapshot.evaluation_period_end or snapshot.grant_end_date

        findings: list[FindingData] = []
        for exp in snapshot.posted_expenditures:
            if exp.expense_date is None:
                continue

            reasons: list[str] = []
            if period_start is not None and exp.expense_date < period_start:
                reasons.append(
                    f"Expense date {exp.expense_date} is before grant period start {period_start}."
                )
            elif period_end is not None and exp.expense_date > period_end:
                reasons.append(
                    f"Expense date {exp.expense_date} is after grant period end {period_end}."
                )

            proj_period = (
                snapshot.project_periods.get(exp.project_id)
                if exp.project_id
                else None
            )
            if proj_period is not None:
                if exp.expense_date < proj_period.start_date:
                    reasons.append(
                        f"Expense date {exp.expense_date} is before project period start {proj_period.start_date}."
                    )
                elif proj_period.end_date is not None and exp.expense_date > proj_period.end_date:
                    reasons.append(
                        f"Expense date {exp.expense_date} is after project period end {proj_period.end_date}."
                    )

            if not reasons:
                continue

            fingerprint = compute_finding_fingerprint(
                rule_code=self.RULE_CODE,
                rule_version=self.RULE_VERSION,
                organization_id=snapshot.organization_id,
                grant_id=snapshot.grant_id,
                scope_data={"expenditure_id": exp.id},
            )

            period_start_str = period_start.isoformat() if period_start else "not set"
            period_end_str = period_end.isoformat() if period_end else "not set"
            reason_text = " ".join(reasons)

            findings.append(
                FindingData(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    finding_fingerprint=fingerprint,
                    summary=(
                        f"Expense date {exp.expense_date} falls outside the configured "
                        f"period ({period_start_str}–{period_end_str}). {reason_text}"
                    ).strip(),
                    observed_amount=None,
                    expected_amount=None,
                    difference_amount=None,
                    calculation_details={
                        "expenditure_id": exp.id,
                        "expense_date": exp.expense_date.isoformat(),
                        "grant_period_start": period_start_str,
                        "grant_period_end": period_end_str,
                        "project_period_start": (
                            proj_period.start_date.isoformat() if proj_period else None
                        ),
                        "project_period_end": (
                            proj_period.end_date.isoformat()
                            if proj_period and proj_period.end_date
                            else None
                        ),
                        "transaction_reference": exp.transaction_reference,
                        "reason": reason_text,
                    },
                    supporting_records=[
                        FindingRecordData(record_role="subject", expenditure_id=exp.id)
                    ],
                )
            )

        return RuleResult(findings=findings)
