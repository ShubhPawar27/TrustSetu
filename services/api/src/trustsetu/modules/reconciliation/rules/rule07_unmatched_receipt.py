"""
RULE-07: Unmatched / Over-Disbursed Funding Receipt Detection.
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

Detects:
- Cumulative recorded funding receipts exceeding sanctioned/award ceiling.
- Duplicate funding receipt reference numbers within the same grant.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from trustsetu.modules.reconciliation.fingerprints import compute_finding_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot
from trustsetu.modules.reconciliation.rules.base import (
    BaseRule,
    FindingData,
    FindingRecordData,
    RuleResult,
)


class Rule07UnmatchedReceipt(BaseRule):
    RULE_CODE = "RULE-07"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Unmatched or Excess Funding Receipt"
    RULE_DESCRIPTION = (
        "Detects funding receipts whose total exceeds the grant award ceiling or share duplicate receipt references."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        if not snapshot.receipts:
            return RuleResult()

        findings: list[FindingData] = []
        total_received = sum((r.amount for r in snapshot.receipts), Decimal("0.00"))
        ceiling = snapshot.grant_sanctioned_amount if snapshot.grant_sanctioned_amount is not None else snapshot.grant_award_amount

        if ceiling > Decimal("0.00") and total_received > ceiling:
            diff = (total_received - ceiling).quantize(Decimal("0.01"))
            fp = compute_finding_fingerprint(
                rule_code=self.RULE_CODE,
                rule_version=self.RULE_VERSION,
                organization_id=snapshot.organization_id,
                grant_id=snapshot.grant_id,
                scope_data={"kind": "excess_receipts", "grant_id": snapshot.grant_id, "total": str(total_received)},
            )
            findings.append(
                FindingData(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    finding_fingerprint=fp,
                    summary=(
                        f"Total recorded funding receipts ({total_received:.2f}) exceed the grant ceiling "
                        f"({ceiling:.2f}) by {diff:.2f}. Review tranche matching and grant amendments."
                    ),
                    observed_amount=total_received.quantize(Decimal("0.01")),
                    expected_amount=ceiling.quantize(Decimal("0.01")),
                    difference_amount=diff,
                    severity="high",
                    data_completeness="complete",
                    calculation_details={
                        "total_received": f"{total_received:.2f}",
                        "grant_ceiling": f"{ceiling:.2f}",
                        "receipt_count": len(snapshot.receipts),
                    },
                    supporting_records=[
                        FindingRecordData(record_role="subject", funding_receipt_id=r.id)
                        for r in snapshot.receipts[:20]
                    ],
                )
            )

        by_ref: dict[str, list[str]] = defaultdict(list)
        amt_by_ref: dict[str, Decimal] = {}
        for r in snapshot.receipts:
            ref = (getattr(r, "reference_number", None) or "").strip().lower()
            if ref:
                by_ref[ref].append(r.id)
                amt_by_ref[ref] = r.amount

        for ref, r_ids in sorted(by_ref.items()):
            if len(r_ids) > 1:
                fp = compute_finding_fingerprint(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    organization_id=snapshot.organization_id,
                    grant_id=snapshot.grant_id,
                    scope_data={"kind": "duplicate_receipt_ref", "ref": ref, "ids": sorted(r_ids)},
                )
                findings.append(
                    FindingData(
                        rule_code=self.RULE_CODE,
                        rule_version=self.RULE_VERSION,
                        finding_fingerprint=fp,
                        summary=(
                            f"Multiple funding receipts share identical reference '{ref}'. "
                            "Review whether this represents a duplicate tranche entry."
                        ),
                        observed_amount=amt_by_ref[ref].quantize(Decimal("0.01")),
                        expected_amount=None,
                        difference_amount=None,
                        severity="medium",
                        data_completeness="complete",
                        calculation_details={"duplicate_reference": ref, "occurrence_count": len(r_ids)},
                        supporting_records=[
                            FindingRecordData(record_role="subject", funding_receipt_id=rid)
                            for rid in r_ids[:10]
                        ],
                    )
                )

        return RuleResult(findings=findings)
