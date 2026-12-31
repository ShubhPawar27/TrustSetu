"""
RULE-01: Duplicate Invoice Reference Detection.
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

Detects multiple posted expenditures that share the same normalized invoice reference.
Normalization: strip whitespace, uppercase, collapse internal whitespace.
Blank/None invoice references are excluded.
Superseded expenditures are excluded (snapshot only contains posted status).
"""
from __future__ import annotations

import re
from collections import defaultdict

from trustsetu.modules.reconciliation.fingerprints import compute_finding_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import ReconciliationInputSnapshot
from trustsetu.modules.reconciliation.rules.base import (
    BaseRule,
    FindingData,
    FindingRecordData,
    RuleResult,
)

_WHITESPACE_RE = re.compile(r"\s+")


def _normalize_invoice_ref(ref: str | None) -> str | None:
    """Normalize an invoice reference for comparison. Returns None for blank/missing."""
    if not ref:
        return None
    normalized = _WHITESPACE_RE.sub(" ", ref.strip()).upper()
    return normalized if normalized else None


class Rule01DuplicateInvoice(BaseRule):
    RULE_CODE = "RULE-01"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Duplicate Invoice Reference"
    RULE_DESCRIPTION = (
        "Detects multiple posted expenditure records that share the same normalized "
        "invoice reference within a grant."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        # Group posted expenditures by normalized invoice reference
        groups: dict[str, list[str]] = defaultdict(list)
        for exp in snapshot.posted_expenditures:
            normalized = _normalize_invoice_ref(exp.invoice_reference)
            if normalized:
                groups[normalized].append(exp.id)

        findings: list[FindingData] = []
        for normalized_ref, exp_ids in groups.items():
            if len(exp_ids) < 2:
                continue

            # Deterministic fingerprint for this duplicate group
            fingerprint = compute_finding_fingerprint(
                rule_code=self.RULE_CODE,
                rule_version=self.RULE_VERSION,
                organization_id=snapshot.organization_id,
                grant_id=snapshot.grant_id,
                scope_data={
                    "normalized_invoice_reference": normalized_ref,
                    "expenditure_ids": sorted(exp_ids),
                },
            )

            # All matching expenditures are 'subject' records
            records = [
                FindingRecordData(record_role="subject", expenditure_id=exp_id)
                for exp_id in sorted(exp_ids)
            ]

            findings.append(
                FindingData(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    finding_fingerprint=fingerprint,
                    summary=(
                        f"Multiple expenditure records ({len(exp_ids)}) share invoice reference "
                        f"'{normalized_ref}'. Review for potential duplicate recording."
                    ),
                    observed_amount=None,
                    expected_amount=None,
                    difference_amount=None,
                    calculation_details={
                        "normalized_invoice_reference": normalized_ref,
                        "duplicate_count": len(exp_ids),
                        "expenditure_ids": sorted(exp_ids),
                    },
                    supporting_records=records,
                )
            )

        return RuleResult(findings=findings)
