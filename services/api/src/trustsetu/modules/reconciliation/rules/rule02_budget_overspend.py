"""
RULE-02: Budget Category Overspend Detection.
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

Detects when recognized posted expenditures in a budget category exceed the
sum of current (is_current=True) budget allocations for that category within
the grant.

Only evaluates categories that have at least one current allocation. Categories
with posted expenditures but no current allocation are NOT flagged (allocation
absence is not treated as zero budget unless explicitly configured).
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from trustsetu.modules.accounting.calculations import TWO_PLACES, ZERO
from trustsetu.modules.reconciliation.fingerprints import compute_finding_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot
from trustsetu.modules.reconciliation.rules.base import (
    BaseRule,
    FindingData,
    FindingRecordData,
    RuleResult,
)


class Rule02BudgetOverspend(BaseRule):
    RULE_CODE = "RULE-02"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Budget Category Overspend"
    RULE_DESCRIPTION = (
        "Detects posted expenditures in a budget category that exceed the current "
        "approved allocation for that category within the grant."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        # Aggregate current (is_current=True) allocations per category
        category_alloc_ids: dict[str, list[str]] = defaultdict(list)
        category_alloc_total: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for alloc in snapshot.current_allocations:
            if alloc.is_current:
                category_alloc_ids[alloc.category].append(alloc.id)
                category_alloc_total[alloc.category] = (
                    category_alloc_total[alloc.category] + alloc.amount
                ).quantize(TWO_PLACES)

        # Sum posted expenditures by category
        category_spend: dict[str, list[tuple[str, Decimal]]] = defaultdict(list)
        for exp in snapshot.posted_expenditures:
            category_spend[exp.category].append((exp.id, exp.amount))

        findings: list[FindingData] = []
        for category in sorted(category_alloc_total.keys()):
            alloc_amount = category_alloc_total[category]
            alloc_ids = sorted(category_alloc_ids[category])
            spend_entries = category_spend.get(category, [])
            if not spend_entries:
                continue

            total_spent = sum((amt for _, amt in spend_entries), ZERO).quantize(TWO_PLACES)
            if total_spent <= alloc_amount:
                continue

            overspend = (total_spent - alloc_amount).quantize(TWO_PLACES)
            exp_ids = sorted(eid for eid, _ in spend_entries)

            fingerprint = compute_finding_fingerprint(
                rule_code=self.RULE_CODE,
                rule_version=self.RULE_VERSION,
                organization_id=snapshot.organization_id,
                grant_id=snapshot.grant_id,
                scope_data={
                    "category": category,
                    "allocation_ids": alloc_ids,
                },
            )

            records = [
                FindingRecordData(record_role="subject", budget_allocation_id=aid)
                for aid in alloc_ids
            ] + [
                FindingRecordData(record_role="supporting", expenditure_id=eid)
                for eid in exp_ids
            ]

            findings.append(
                FindingData(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    finding_fingerprint=fingerprint,
                    summary=(
                        f"Recognized expenditure of INR {total_spent} in category '{category}' "
                        f"exceeds the current category allocation of INR {alloc_amount} "
                        f"by INR {overspend}."
                    ),
                    observed_amount=total_spent,
                    expected_amount=alloc_amount,
                    difference_amount=overspend,
                    calculation_details={
                        "category": category,
                        "allocation_id": alloc_ids[0] if len(alloc_ids) == 1 else None,
                        "allocation_ids": alloc_ids,
                        "allocation_amount": str(alloc_amount),
                        "total_posted_expenditure": str(total_spent),
                        "overspend_amount": str(overspend),
                        "expenditure_count": len(spend_entries),
                        "expenditure_ids": exp_ids,
                    },
                    supporting_records=records,
                )
            )

        return RuleResult(findings=findings)
