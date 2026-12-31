"""
GrantTrace rule registry — TrustSetu360 × JANVISHWAS.

RULESET_VERSION is recorded on every rule_run for reproducibility.
Incrementing this version invalidates previous input fingerprints,
causing re-evaluation even for unchanged financial data.
"""
from __future__ import annotations

from trustsetu.modules.reconciliation.rules.base import BaseRule
from trustsetu.modules.reconciliation.rules.rule01_duplicate_invoice import Rule01DuplicateInvoice
from trustsetu.modules.reconciliation.rules.rule02_budget_overspend import Rule02BudgetOverspend
from trustsetu.modules.reconciliation.rules.rule03_out_of_period import Rule03OutOfPeriod
from trustsetu.modules.reconciliation.rules.rule04_missing_evidence import Rule04MissingEvidence
from trustsetu.modules.reconciliation.rules.rule05_balance_mismatch import Rule05BalanceMismatch
from trustsetu.modules.reconciliation.rules.rule06_invalid_transactions import (
    Rule06InvalidTransactions,
)
from trustsetu.modules.reconciliation.rules.rule07_unmatched_receipt import Rule07UnmatchedReceipt
from trustsetu.modules.reconciliation.rules.rule08_duplicate_document import Rule08DuplicateDocument
from trustsetu.modules.reconciliation.rules.rule09_missing_uc import (
    Rule09MissingUtilizationCertificate,
)
from trustsetu.modules.reconciliation.rules.rule10_unusual_pattern import (
    Rule10UnusualExpenditurePattern,
)

# Decision D-P10-03: RULESET_VERSION = "1.0.0"
RULESET_VERSION = "1.0.0"

# Ordered list of rules evaluated in every reconciliation run.
# Order matters for display but not for correctness (rules are independent).
RULES: list[BaseRule] = [
    Rule01DuplicateInvoice(),
    Rule02BudgetOverspend(),
    Rule03OutOfPeriod(),
    Rule04MissingEvidence(),
    Rule05BalanceMismatch(),
    Rule06InvalidTransactions(),
    Rule07UnmatchedReceipt(),
    Rule08DuplicateDocument(),
    Rule09MissingUtilizationCertificate(),
    Rule10UnusualExpenditurePattern(),
]
