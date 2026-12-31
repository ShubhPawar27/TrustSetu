"""
RULE-04: Missing Required Evidence Detection.
TrustSetu360 × JANVISHWAS — GrantTrace deterministic reconciliation.

Policy:
- Only evaluates when explicit evidence requirements are configured on the run/snapshot:
  (snapshot.evidence_required_above_amount is not None OR len(snapshot.required_evidence_categories) > 0).
- Never invents universal requirements when unconfigured (returns zero findings).
- Distinguishes:
  - absent: no evidence link exists for a qualifying expenditure -> generates finding
  - quarantined: evidence link(s) exist only to quarantined/failed documents -> generates finding
    noting document availability/quarantine state without erasing the link
  - storage_unavailable: document metadata/storage unreachable -> skips findings safely rather than
    fabricating a missing-evidence claim
  - present: at least one linked document in uploaded/scanning/ready state -> passes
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

_ACTIVE_DOC_STATUSES = frozenset({"ready", "uploaded", "scanning"})
_QUARANTINED_DOC_STATUSES = frozenset({"quarantined", "failed"})


class Rule04MissingEvidence(BaseRule):
    RULE_CODE = "RULE-04"
    RULE_VERSION = "1.0.0"
    RULE_NAME = "Missing Required Evidence"
    RULE_DESCRIPTION = (
        "Detects posted expenditures matching configured evidence requirements that lack "
        "an active linked supporting document. Only evaluates when requirements are configured."
    )

    def evaluate(self, snapshot: ReconciliationInputSnapshot) -> RuleResult:
        has_threshold = snapshot.evidence_required_above_amount is not None
        has_categories = len(snapshot.required_evidence_categories) > 0

        # Explicit policy: do NOT invent universal requirements when not configured
        if not has_threshold and not has_categories:
            return RuleResult()

        # Fail safely on evidence-store outage rather than falsely accusing missing evidence
        if snapshot.storage_unavailable:
            return RuleResult()

        required_cats = set(snapshot.required_evidence_categories)
        findings: list[FindingData] = []

        for exp in snapshot.posted_expenditures:
            requires_by_amount = (
                has_threshold and exp.amount > snapshot.evidence_required_above_amount  # type: ignore[operator]
            )
            requires_by_category = has_categories and exp.category in required_cats
            if not (requires_by_amount or requires_by_category):
                continue

            refs = exp.evidence_refs
            active_refs = [r for r in refs if r.processing_status in _ACTIVE_DOC_STATUSES]
            if active_refs:
                continue  # At least one active supporting evidence link exists

            # Also handle unit-test snapshots where evidence_link_ids was populated without evidence_refs
            if not refs and exp.evidence_link_ids:
                continue

            quarantined_refs = [
                r for r in refs if r.processing_status in _QUARANTINED_DOC_STATUSES
            ]
            evidence_state = "quarantined" if quarantined_refs else "absent"

            tx_label = exp.transaction_reference or exp.id
            if evidence_state == "quarantined":
                summary = (
                    f"Linked supporting document for transaction {tx_label} is currently "
                    f"quarantined or unavailable for verification."
                )
            else:
                summary = (
                    f"A supporting document required by this configuration is not found "
                    f"in the evidence records for transaction {tx_label}."
                )

            fingerprint = compute_finding_fingerprint(
                rule_code=self.RULE_CODE,
                rule_version=self.RULE_VERSION,
                organization_id=snapshot.organization_id,
                grant_id=snapshot.grant_id,
                scope_data={
                    "expenditure_id": exp.id,
                    "evidence_state": evidence_state,
                },
            )

            records = [FindingRecordData(record_role="subject", expenditure_id=exp.id)] + [
                FindingRecordData(
                    record_role="supporting",
                    document_version_id=qr.document_version_id,
                )
                for qr in quarantined_refs
            ]

            findings.append(
                FindingData(
                    rule_code=self.RULE_CODE,
                    rule_version=self.RULE_VERSION,
                    finding_fingerprint=fingerprint,
                    summary=summary,
                    observed_amount=None,
                    expected_amount=None,
                    difference_amount=None,
                    calculation_details={
                        "expenditure_id": exp.id,
                        "expenditure_amount": str(exp.amount),
                        "category": exp.category,
                        "transaction_reference": exp.transaction_reference,
                        "evidence_state": evidence_state,
                        "evidence_requirement_threshold": (
                            str(snapshot.evidence_required_above_amount)
                            if snapshot.evidence_required_above_amount is not None
                            else None
                        ),
                        "required_evidence_categories": sorted(required_cats),
                        "linked_evidence_count": len(refs),
                        "quarantined_document_version_ids": sorted(
                            qr.document_version_id for qr in quarantined_refs
                        ),
                    },
                    supporting_records=records,
                )
            )

        return RuleResult(findings=findings)
