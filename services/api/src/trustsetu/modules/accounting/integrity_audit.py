"""
Deterministic Financial Integrity & Snapshot Consistency Audit (Step 09).

Rules:
- Exact Decimal arithmetic only (zero floating-point math).
- Clearly separates genuine integrity defects (currency mismatch, org mismatch,
  duplicate transaction refs, snapshot arithmetic mismatch, synthetic leak)
  from advisory/data-quality flags (zero upstream commitment, disbursements > award).
- Never classifies legitimate adjustments or refunds as fraud.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any

from trustsetu.modules.accounting.calculations import TWO_PLACES, ZERO, to_decimal_money


@dataclass(frozen=True)
class IntegrityIssue:
    code: str
    severity: str  # "error" | "warning"
    entity_type: str
    entity_id: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "message": self.message,
            "details": self.details,
        }


def audit_grant_ledger_consistency(
    *,
    grant_id: str,
    organization_id: str,
    grant_currency: str,
    award_amount: Decimal,
    start_date: date,
    end_date: date | None,
    receipts: list[dict[str, Any]],
    expenditures: list[dict[str, Any]],
    reported_metrics: dict[str, Any] | None = None,
    snapshot_items: list[dict[str, Any]] | None = None,
    environment_scope: str = "real_world",
    snapshot_status: str | None = None,
) -> list[IntegrityIssue]:
    """Run deterministic Decimal checks over a single grant and optional published snapshot."""
    issues: list[IntegrityIssue] = []
    award = to_decimal_money(award_amount)

    if award <= ZERO:
        issues.append(
            IntegrityIssue(
                code="ZERO_OR_NEGATIVE_AWARD",
                severity="warning",
                entity_type="grant",
                entity_id=grant_id,
                message="Grant award_amount is zero or negative (upstream commitment may be unavailable).",
                details={"award_amount": str(award), "currency": grant_currency},
            )
        )

    if end_date is not None and end_date < start_date:
        issues.append(
            IntegrityIssue(
                code="INVERTED_GRANT_DATES",
                severity="error",
                entity_type="grant",
                entity_id=grant_id,
                message="Grant end_date precedes start_date.",
                details={"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            )
        )

    recv_refs: Counter[str] = Counter()
    total_received = ZERO
    for r in receipts:
        rid = str(r.get("id", ""))
        rcurr = str(r.get("currency", ""))
        rorg = str(r.get("organization_id", organization_id))
        ramt = to_decimal_money(r["amount"])
        if rorg != organization_id:
            issues.append(
                IntegrityIssue(
                    code="ORG_MISMATCH_RECEIPT",
                    severity="error",
                    entity_type="funding_receipt",
                    entity_id=rid,
                    message="Funding receipt organization_id does not match grant organization_id.",
                )
            )
        if rcurr != grant_currency:
            issues.append(
                IntegrityIssue(
                    code="CURRENCY_MISMATCH_RECEIPT",
                    severity="error",
                    entity_type="funding_receipt",
                    entity_id=rid,
                    message=f"Receipt currency {rcurr} does not match grant currency {grant_currency}.",
                )
            )
        if ramt <= ZERO:
            issues.append(
                IntegrityIssue(
                    code="INVALID_RECEIPT_AMOUNT",
                    severity="error",
                    entity_type="funding_receipt",
                    entity_id=rid,
                    message="Funding receipt amount must be positive.",
                )
            )
        ref = str(r.get("reference_number") or "").strip()
        if ref:
            recv_refs[ref] += 1
        total_received = (total_received + ramt).quantize(TWO_PLACES)

    for ref, cnt in recv_refs.items():
        if cnt > 1:
            issues.append(
                IntegrityIssue(
                    code="DUPLICATE_RECEIPT_REFERENCE",
                    severity="error",
                    entity_type="grant",
                    entity_id=grant_id,
                    message=f"Duplicate funding receipt reference '{ref}' found {cnt} times.",
                )
            )

    exp_refs: Counter[str] = Counter()
    total_posted = ZERO
    for e in expenditures:
        eid = str(e.get("id", ""))
        ecurr = str(e.get("currency", ""))
        eorg = str(e.get("organization_id", organization_id))
        estatus = str(e.get("status", ""))
        eamt = to_decimal_money(e["amount"])
        if eorg != organization_id:
            issues.append(
                IntegrityIssue(
                    code="ORG_MISMATCH_EXPENDITURE",
                    severity="error",
                    entity_type="expenditure",
                    entity_id=eid,
                    message="Expenditure organization_id does not match grant organization_id.",
                )
            )
        if ecurr != grant_currency:
            issues.append(
                IntegrityIssue(
                    code="CURRENCY_MISMATCH_EXPENDITURE",
                    severity="error",
                    entity_type="expenditure",
                    entity_id=eid,
                    message=f"Expenditure currency {ecurr} does not match grant currency {grant_currency}.",
                )
            )
        if estatus != "void" and eamt <= ZERO:
            issues.append(
                IntegrityIssue(
                    code="INVALID_EXPENDITURE_AMOUNT",
                    severity="error",
                    entity_type="expenditure",
                    entity_id=eid,
                    message="Non-void expenditure amount must be positive.",
                )
            )
        tref = str(e.get("transaction_reference") or "").strip()
        if tref:
            exp_refs[tref] += 1
        if estatus == "posted":
            total_posted = (total_posted + eamt).quantize(TWO_PLACES)

    for tref, cnt in exp_refs.items():
        if cnt > 1:
            issues.append(
                IntegrityIssue(
                    code="DUPLICATE_TRANSACTION_REFERENCE",
                    severity="error",
                    entity_type="grant",
                    entity_id=grant_id,
                    message=f"Duplicate expenditure transaction_reference '{tref}' found {cnt} times.",
                )
            )

    if award > ZERO and total_received > award:
        issues.append(
            IntegrityIssue(
                code="RECEIPTS_EXCEED_AWARD",
                severity="warning",
                entity_type="grant",
                entity_id=grant_id,
                message="Total funding receipts exceed grant award_amount (review amendments or refunds).",
                details={"award_amount": str(award), "funds_received": str(total_received)},
            )
        )
    if award > ZERO and total_posted > award:
        issues.append(
            IntegrityIssue(
                code="EXPENDITURE_EXCEEDS_AWARD",
                severity="warning",
                entity_type="grant",
                entity_id=grant_id,
                message="Posted expenditures exceed grant award_amount.",
                details={"award_amount": str(award), "recognized_expenditure": str(total_posted)},
            )
        )

    expected_rem_award = (award - total_posted).quantize(TWO_PLACES)
    expected_rem_recv = (total_received - total_posted).quantize(TWO_PLACES)
    expected_undisb = (award - total_received).quantize(TWO_PLACES)

    if reported_metrics is not None:
        if reported_metrics.get("remaining_received_funds") is not None:
            got_rem_recv = to_decimal_money(reported_metrics["remaining_received_funds"])
            if got_rem_recv != expected_rem_recv:
                issues.append(
                    IntegrityIssue(
                        code="BALANCE_MISMATCH_REMAINING_RECEIVED",
                        severity="error",
                        entity_type="grant",
                        entity_id=grant_id,
                        message="Reported remaining_received_funds does not match funds_received - posted expenditure.",
                        details={"expected": str(expected_rem_recv), "reported": str(got_rem_recv)},
                    )
                )
        if reported_metrics.get("remaining_award") is not None:
            got_rem_award = to_decimal_money(reported_metrics["remaining_award"])
            if got_rem_award != expected_rem_award:
                issues.append(
                    IntegrityIssue(
                        code="BALANCE_MISMATCH_REMAINING_AWARD",
                        severity="error",
                        entity_type="grant",
                        entity_id=grant_id,
                        message="Reported remaining_award does not match award_amount - posted expenditure.",
                        details={"expected": str(expected_rem_award), "reported": str(got_rem_award)},
                    )
                )
        if reported_metrics.get("undisbursed_award") is not None:
            got_undisb = to_decimal_money(reported_metrics["undisbursed_award"])
            if got_undisb != expected_undisb:
                issues.append(
                    IntegrityIssue(
                        code="BALANCE_MISMATCH_UNDISBURSED",
                        severity="error",
                        entity_type="grant",
                        entity_id=grant_id,
                        message="Reported undisbursed_award does not match award_amount - funds_received.",
                        details={"expected": str(expected_undisb), "reported": str(got_undisb)},
                    )
                )

    if snapshot_status == "published" and environment_scope != "real_world":
        issues.append(
            IntegrityIssue(
                code="SYNTHETIC_SNAPSHOT_PUBLISHED",
                severity="error",
                entity_type="public_snapshot",
                entity_id=grant_id,
                message="Non-real_world snapshot must never be published to the public portal.",
            )
        )

    if snapshot_items:
        for item in snapshot_items:
            itype = str(item.get("item_type", ""))
            raw_amt = item.get("amount_value")
            if raw_amt is None:
                continue
            snap_amt = to_decimal_money(raw_amt)
            if itype == "funding_receipt" and snap_amt != total_received:
                issues.append(
                    IntegrityIssue(
                        code="STALE_SNAPSHOT_RECEIPT_TOTAL",
                        severity="warning",
                        entity_type="public_snapshot_item",
                        entity_id=grant_id,
                        message="Published snapshot funding_receipt differs from live ledger sum.",
                        details={"snapshot_value": str(snap_amt), "ledger_value": str(total_received)},
                    )
                )
            elif itype == "expenditure_total" and snap_amt != total_posted:
                issues.append(
                    IntegrityIssue(
                        code="STALE_SNAPSHOT_EXPENDITURE_TOTAL",
                        severity="warning",
                        entity_type="public_snapshot_item",
                        entity_id=grant_id,
                        message="Published snapshot expenditure_total differs from live posted expenditure sum.",
                        details={"snapshot_value": str(snap_amt), "ledger_value": str(total_posted)},
                    )
                )

    return issues
