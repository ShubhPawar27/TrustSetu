"""
RULE-10: Statistical Unusual Expenditure Pattern (Deterministic Review Indicator).
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

Identifies posted transactions exceeding mean + 3 * population standard deviation
when at least 8 posted transactions exist in the grant. Strictly an indicator
requiring human review, never a fraud accusation.
"""
from __future__ import annotations

import statistics
from decimal import Decimal

from trustsetu.modules.reconciliation.fingerprints import compute_finding_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot
from trustsetu.modules.reconciliation.rules.base import (
    BaseRule,
    FindingData,
    FindingRecordData,
    RuleResult,
)


class Rule10UnusualExpenditurePattern(BaseRule):
    RULE_CODE = "RULE-10"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Unusual Expenditure Pattern Indicator"
    RULE_DESCRIPTION = (
        "Flags statistical expenditure outliers (> mean + 3*stdev) when >= 8 transactions exist "
        "for human review only."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        if len(snapshot.posted_expenditures) < 8:
            return RuleResult()

        amounts = [float(e.amount) for e in snapshot.posted_expenditures]
        mean_v = statistics.fmean(amounts)
        stdev_v = statistics.pstdev(amounts)
        if stdev_v <= 0.0:
            return RuleResult()

        threshold = Decimal(str(round(mean_v + 3.0 * stdev_v, 2))).quantize(Decimal("0.01"))
        mean_dec = Decimal(str(round(mean_v, 2))).quantize(Decimal("0.01"))

        findings: list[FindingData] = []
        for exp in snapshot.posted_expenditures:
            if exp.amount > threshold:
                diff = (exp.amount - mean_dec).quantize(Decimal("0.01"))
                fp = compute_finding_fingerprint(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    organization_id=snapshot.organization_id,
                    grant_id=snapshot.grant_id,
                    scope_data={"exp_id": exp.id, "amount": str(exp.amount), "threshold": str(threshold)},
                )
                tx_label = exp.transaction_reference or exp.id
                findings.append(
                    FindingData(
                        rule_code=self.RULE_CODE,
                        rule_version=self.RULE_VERSION,
                        finding_fingerprint=fp,
                        summary=(
                            f"Expenditure {tx_label} ({exp.amount:.2f}) is significantly above the grant "
                            f"transaction average ({mean_dec:.2f}). Statistical review indicator only, not proof of irregularity."
                        ),
                        observed_amount=exp.amount.quantize(Decimal("0.01")),
                        expected_amount=threshold,
                        difference_amount=diff,
                        severity="low",
                        data_completeness="complete",
                        calculation_details={
                            "mean_amount": f"{mean_dec:.2f}",
                            "three_sigma_threshold": f"{threshold:.2f}",
                            "sample_size": len(snapshot.posted_expenditures),
                        },
                        supporting_records=[FindingRecordData(record_role="subject", expenditure_id=exp.id)],
                    )
                )
        return RuleResult(findings=findings)
