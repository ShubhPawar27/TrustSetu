"""
RULE-09: Missing Utilization Certificate (UC) Check.
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

Evaluates strictly when grant is marked 'completed'/'closed' (with posted spend)
or explicit UC check is enabled on the snapshot, ensuring no false findings on
active early-stage grants.
"""
from __future__ import annotations

from decimal import Decimal

from trustsetu.modules.reconciliation.fingerprints import compute_finding_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot
from trustsetu.modules.reconciliation.rules.base import (
    BaseRule,
    FindingData,
    RuleResult,
)


class Rule09MissingUtilizationCertificate(BaseRule):
    RULE_CODE = "RULE-09"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Missing Utilization Certificate"
    RULE_DESCRIPTION = (
        "Checks whether completed/closed grants or explicitly UC-flagged evaluations have a linked "
        "utilization certificate document."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        if snapshot.storage_unavailable or not snapshot.posted_expenditures:
            return RuleResult()

        should_check = snapshot.require_utilization_certificate or snapshot.grant_status in ("completed", "closed")
        if not should_check or snapshot.has_utilization_certificate:
            return RuleResult()

        total_spent = sum((e.amount for e in snapshot.posted_expenditures), Decimal("0.00")).quantize(Decimal("0.01"))
        fp = compute_finding_fingerprint(
            rule_code=self.RULE_CODE,
            rule_version=self.RULE_VERSION,
            organization_id=snapshot.organization_id,
            grant_id=snapshot.grant_id,
            scope_data={"grant_id": snapshot.grant_id, "status": snapshot.grant_status, "spent": str(total_spent)},
        )
        return RuleResult(
            findings=[
                FindingData(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    finding_fingerprint=fp,
                    summary=(
                        f"Grant has {total_spent:.2f} in posted expenditure with status '{snapshot.grant_status}' "
                        "but no Utilization Certificate document is linked in the evidence repository."
                    ),
                    observed_amount=Decimal("0.00"),
                    expected_amount=total_spent,
                    difference_amount=total_spent,
                    severity="high",
                    data_completeness="partial",
                    calculation_details={
                        "grant_status": snapshot.grant_status,
                        "posted_expenditure": f"{total_spent:.2f}",
                        "has_utilization_certificate": False,
                    },
                )
            ]
        )
