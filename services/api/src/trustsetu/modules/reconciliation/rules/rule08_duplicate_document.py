"""
RULE-08: Duplicate Supporting Document Reference Across Expenditures.
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

Detects when the exact same uploaded document version is linked to multiple
distinct expenditure transactions with different transaction/invoice references
without multi-line allocation confirmation.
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


class Rule08DuplicateDocument(BaseRule):
    RULE_CODE = "RULE-08"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Duplicate Document Reference"
    RULE_DESCRIPTION = (
        "Detects a single document version linked across multiple separate posted expenditure "
        "records with distinct invoice/transaction references."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        if not snapshot.posted_expenditures or snapshot.storage_unavailable:
            return RuleResult()

        doc_to_exps: dict[str, list[tuple[str, Decimal, str]]] = defaultdict(list)
        for exp in snapshot.posted_expenditures:
            ref_key = (exp.invoice_reference or exp.transaction_reference or exp.id).strip().lower()
            for er in exp.evidence_refs:
                doc_to_exps[er.document_version_id].append((exp.id, exp.amount, ref_key))

        findings: list[FindingData] = []
        for dv_id, entries in sorted(doc_to_exps.items()):
            distinct_refs = {ref for _, _, ref in entries}
            if len(entries) > 1 and len(distinct_refs) > 1:
                total_amt = sum((amt for _, amt, _ in entries), Decimal("0.00")).quantize(Decimal("0.01"))
                fp = compute_finding_fingerprint(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    organization_id=snapshot.organization_id,
                    grant_id=snapshot.grant_id,
                    scope_data={"document_version_id": dv_id, "exp_ids": sorted(eid for eid, _, _ in entries)},
                )
                recs = [FindingRecordData(record_role="supporting", document_version_id=dv_id)]
                for eid, _, _ in entries[:10]:
                    recs.append(FindingRecordData(record_role="subject", expenditure_id=eid))
                findings.append(
                    FindingData(
                        rule_code=self.RULE_CODE,
                        rule_version=self.RULE_VERSION,
                        finding_fingerprint=fp,
                        summary=(
                            f"A single supporting document version is linked across {len(entries)} distinct "
                            "expenditure references. Reviewer check recommended to confirm split billing."
                        ),
                        observed_amount=total_amt,
                        expected_amount=None,
                        difference_amount=None,
                        severity="medium",
                        data_completeness="complete",
                        calculation_details={
                            "document_version_id": dv_id,
                            "linked_expenditure_count": len(entries),
                            "distinct_references": sorted(distinct_refs),
                        },
                        supporting_records=recs,
                    )
                )
        return RuleResult(findings=findings)
