"""
Deterministic External-vs-Internal Entity Matching & GrantTrace Financial Comparison.

Guarantees:
- All money comparisons use `decimal.Decimal` quantized to 0.01 (`NUMERIC(18,2)`).
- NEVER auto-writes to authoritative `grants`, `funding_receipts`, or `expenditures`.
- Flags exact matches vs mismatches / unrecorded entries for human verification.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from trustsetu.models.finance import Grant
from trustsetu.models.identity import Organization


@dataclass(frozen=True)
class OrgMatchOutcome:
    confidence_status: str
    reason: str


@dataclass(frozen=True)
class FinancialComparisonOutcome:
    matched_grant_id: str | None
    internal_amount_inr: Decimal | None
    variance_amount_inr: Decimal | None
    reconciliation_status: str
    discrepancy_note: str


def match_external_organization(
    *,
    internal_org: Organization,
    known_external_identifiers: set[str],
    external_identifier: str,
    external_legal_name: str,
    external_state: str | None,
) -> OrgMatchOutcome:
    """Deterministic match confidence classification between external entity and canonical NGO."""
    ext_id_norm = external_identifier.strip().upper()
    known_norm = {k.strip().upper() for k in known_external_identifiers}
    if internal_org.registration_reference:
        known_norm.add(internal_org.registration_reference.strip().upper())

    name_matches = external_legal_name.strip().lower() == internal_org.name.strip().lower()
    state_matches = (
        external_state is None
        or not external_state.strip()
        or external_state.strip().lower() == internal_org.state.strip().lower()
    )

    if ext_id_norm in known_norm and name_matches:
        return OrgMatchOutcome("exact_id_match", "External identifier and legal name match registered NGO.")
    if ext_id_norm in known_norm and not name_matches:
        return OrgMatchOutcome(
            "ambiguous_conflict",
            "External identifier matched, but legal name differs from internal NGO record; requires human review.",
        )
    if name_matches and state_matches:
        return OrgMatchOutcome(
            "candidate_name_state_match",
            "Legal name and state match candidate, but exact registration ID was not pre-linked.",
        )
    return OrgMatchOutcome("unmatched", "External record does not uniquely match registered NGO metadata.")


def _normalize_ref(raw: str | None) -> str:
    return (raw or "").strip().lower()


def compare_external_grant_or_disbursement(
    *,
    record_kind: str,
    grant_reference: str | None,
    observed_amount_inr: Decimal,
    internal_grants: Iterable[Grant],
    posted_receipt_totals_by_grant: dict[str, Decimal],
) -> FinancialComparisonOutcome:
    """
    Compare external grant/disbursement amount against authoritative internal GrantTrace records.
    Never modifies internal ledgers.
    """
    obs_amt = observed_amount_inr.quantize(Decimal("0.01"))
    grants_list = list(internal_grants)
    ref_norm = _normalize_ref(grant_reference)

    matched_grant: Grant | None = None
    if ref_norm:
        for g in grants_list:
            if (
                _normalize_ref(g.sanction_reference) == ref_norm
                or _normalize_ref(g.grant_name) == ref_norm
                or str(g.id).lower() == ref_norm
            ):
                matched_grant = g
                break

    if matched_grant is None:
        return FinancialComparisonOutcome(
            matched_grant_id=None,
            internal_amount_inr=None,
            variance_amount_inr=obs_amt,
            reconciliation_status="unrecorded_in_ledger",
            discrepancy_note=(
                f"External reference '{grant_reference or 'unspecified'}' with amount INR {obs_amt} "
                "has no matching authoritative internal grant record; flagged for human review."
            ),
        )

    gid = str(matched_grant.id)
    if record_kind == "grant_award":
        internal_amt = matched_grant.award_amount.quantize(Decimal("0.01"))
        basis = "award_amount"
    else:
        internal_amt = posted_receipt_totals_by_grant.get(gid, Decimal("0.00")).quantize(Decimal("0.01"))
        basis = "posted funds_received"

    variance = (obs_amt - internal_amt).quantize(Decimal("0.01"))
    if variance == Decimal("0.00"):
        return FinancialComparisonOutcome(
            matched_grant_id=gid,
            internal_amount_inr=internal_amt,
            variance_amount_inr=Decimal("0.00"),
            reconciliation_status="matched",
            discrepancy_note=f"External observation matches internal {basis} (INR {internal_amt}).",
        )

    return FinancialComparisonOutcome(
        matched_grant_id=gid,
        internal_amount_inr=internal_amt,
        variance_amount_inr=variance,
        reconciliation_status="amount_mismatch",
        discrepancy_note=(
            f"External observation (INR {obs_amt}) differs from internal {basis} (INR {internal_amt}) "
            f"by INR {variance}; human verification required."
        ),
    )
