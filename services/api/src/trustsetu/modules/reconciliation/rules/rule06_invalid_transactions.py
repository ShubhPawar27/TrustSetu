"""
RULE-06: Invalid Transaction (via ingestion validation).
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

RULE-06 is enforced at ingestion time (Phases 8 and 9 validators) and does
not require a separate reconciliation-time scan. Invalid transactions are
rejected before they reach 'posted' status.

This rule is included in the registry for completeness and to confirm that
the reconciliation coverage spans all six rules. It produces zero findings
during reconciliation by design.

Decision: D-P10-02 — RULE-06 enforced via ingestion validation.
"""
from __future__ import annotations

from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot
from trustsetu.modules.reconciliation.rules.base import BaseRule, RuleResult


class Rule06InvalidTransactions(BaseRule):
    RULE_CODE = "RULE-06"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Invalid Transaction (Ingestion-Enforced)"
    RULE_DESCRIPTION = (
        "Validates that all posted expenditures passed ingestion-time checks "
        "(Phase 8/9 validators). This rule produces zero findings during "
        "reconciliation because invalid records are rejected at import time "
        "and never reach 'posted' status. See D-P10-02."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        # By design: zero findings. Validation is enforced at ingestion.
        # All records in snapshot.posted_expenditures have already passed validators.
        return RuleResult()
