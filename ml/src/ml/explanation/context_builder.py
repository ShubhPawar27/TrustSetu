"""
Deterministic, authorization-scoped ExplanationContext builder (Phase 15.3, Steps 3-4, 14).

Constructs a reproducible, exact-Decimal context strictly from retrieved GrantTrace
finding data and authorized supporting records, preventing untrusted text from altering
numbers or injecting storage paths.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from ml.explanation.contracts import (
    CalculationOperand,
    EvidenceCitation,
    ExplanationContext,
    FinancialCalculationBreakdown,
    RuleCode,
    SourceProvenanceRef,
    SupportingRecordRef,
)

# Neutralize control chars & normalize whitespace in untrusted strings before prompt insertion
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_STORAGE_KEY_LEAK_RE = re.compile(r"(storage_key|orgs/[^\s]+/[^\s]+|s3://|minio://|http[s]?://[^\s]*X-Amz-)", re.IGNORECASE)


def sanitize_untrusted_text(value: Optional[str], max_len: int = 300) -> str:
    """Escape control characters and redact accidental storage path patterns in untrusted record strings."""
    if not value:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub(" ", str(value)).strip()
    cleaned = _STORAGE_KEY_LEAK_RE.sub("[REDACTED_PATH]", cleaned)
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3].rstrip() + "..."
    return cleaned


def normalize_decimal_str(val: Any) -> Optional[str]:
    """Normalize numeric input to exact 2-decimal-place INR string without rounding tricks."""
    if val is None or val == "":
        return None
    if isinstance(val, float):
        raise ValueError("Floating-point monetary inputs are prohibited in ExplainMyAlert.")
    try:
        dec = Decimal(str(val).replace(",", "").strip())
    except InvalidOperation as exc:
        raise ValueError(f"Invalid Decimal financial value: {val!r}") from exc
    return f"{dec.quantize(Decimal('0.01')):.2f}"


def _build_calculation_breakdown(
    rule_code: RuleCode,
    observed_amount: Optional[str],
    expected_amount: Optional[str],
    difference_amount: Optional[str],
    calc_details: dict[str, Any],
    grant_financial_snapshot: Optional[dict[str, Any]] = None,
) -> FinancialCalculationBreakdown:
    operands: list[CalculationOperand] = []
    obs = normalize_decimal_str(observed_amount) if observed_amount is not None else None
    exp = normalize_decimal_str(expected_amount) if expected_amount is not None else None
    diff = normalize_decimal_str(difference_amount) if difference_amount is not None else None

    if rule_code == "RULE-01":
        formula = "COUNT(posted expenditures grouped by UPPER(TRIM(invoice_reference))) >= 2"
        operands.append(
            CalculationOperand(
                name="normalized_invoice_reference",
                label="Normalized Invoice Reference",
                value=sanitize_untrusted_text(calc_details.get("normalized_invoice_reference"), 120) or None,
                unit="TEXT",
                is_missing=not bool(calc_details.get("normalized_invoice_reference")),
            )
        )
        dup_cnt = calc_details.get("duplicate_count")
        operands.append(
            CalculationOperand(
                name="duplicate_count",
                label="Matching Expenditure Records",
                value=str(dup_cnt) if dup_cnt is not None else None,
                unit="COUNT",
                is_missing=dup_cnt is None,
            )
        )
        sign_conv = None
    elif rule_code == "RULE-02":
        formula = "difference = SUM(posted_category_expenditures) - SUM(current_category_allocations)"
        alloc_amt = exp or (normalize_decimal_str(calc_details.get("allocation_amount")) if calc_details.get("allocation_amount") is not None else None)
        spent_amt = obs or (normalize_decimal_str(calc_details.get("total_posted_expenditure")) if calc_details.get("total_posted_expenditure") is not None else None)
        over_amt = diff or (normalize_decimal_str(calc_details.get("overspend_amount")) if calc_details.get("overspend_amount") is not None else None)
        operands.extend([
            CalculationOperand(name="category", label="Budget Category", value=sanitize_untrusted_text(calc_details.get("category"), 120) or None, unit="TEXT", is_missing=not calc_details.get("category")),
            CalculationOperand(name="recognized_expenditure", label="Recognized Category Expenditure", value=spent_amt, unit="INR", is_missing=spent_amt is None),
            CalculationOperand(name="approved_allocation", label="Current Approved Allocation", value=alloc_amt, unit="INR", is_missing=alloc_amt is None),
            CalculationOperand(name="overspend_difference", label="Category Overspend", value=over_amt, unit="INR", is_missing=over_amt is None),
        ])
        sign_conv = "positive difference = expenditure exceeds allocation"
    elif rule_code == "RULE-03":
        formula = "expense_date < period_start OR expense_date > period_end (inclusive boundaries)"
        operands.extend([
            CalculationOperand(name="expense_date", label="Recorded Expense Date", value=calc_details.get("expense_date"), unit="ISO_DATE", is_missing=not calc_details.get("expense_date")),
            CalculationOperand(name="grant_period_start", label="Grant Period Start", value=calc_details.get("grant_period_start"), unit="ISO_DATE", is_missing=not calc_details.get("grant_period_start")),
            CalculationOperand(name="grant_period_end", label="Grant Period End", value=calc_details.get("grant_period_end"), unit="ISO_DATE", is_missing=not calc_details.get("grant_period_end")),
        ])
        if calc_details.get("project_period_start") or calc_details.get("project_period_end"):
            operands.extend([
                CalculationOperand(name="project_period_start", label="Project Period Start", value=calc_details.get("project_period_start"), unit="ISO_DATE", is_missing=not calc_details.get("project_period_start")),
                CalculationOperand(name="project_period_end", label="Project Period End", value=calc_details.get("project_period_end"), unit="ISO_DATE", is_missing=not calc_details.get("project_period_end")),
            ])
        sign_conv = None
    elif rule_code == "RULE-04":
        formula = "posted_expenditure matches configured rule -> requires >= 1 active EvidenceLink"
        exp_amt = normalize_decimal_str(calc_details.get("expenditure_amount")) if calc_details.get("expenditure_amount") is not None else None
        thresh = normalize_decimal_str(calc_details.get("evidence_requirement_threshold")) if calc_details.get("evidence_requirement_threshold") is not None else None
        operands.extend([
            CalculationOperand(name="expenditure_amount", label="Expenditure Amount", value=exp_amt, unit="INR", is_missing=exp_amt is None),
            CalculationOperand(name="evidence_requirement_threshold", label="Configured Amount Threshold", value=thresh, unit="INR", is_missing=thresh is None),
            CalculationOperand(name="evidence_state", label="Evidence Status", value=calc_details.get("evidence_state"), unit="STATUS", is_missing=not calc_details.get("evidence_state")),
            CalculationOperand(name="linked_evidence_count", label="Linked Document Versions", value=str(calc_details.get("linked_evidence_count")) if calc_details.get("linked_evidence_count") is not None else None, unit="COUNT", is_missing=calc_details.get("linked_evidence_count") is None),
        ])
        sign_conv = None
    elif rule_code == "RULE-05":
        btype = str(calc_details.get("balance_type") or "balance")
        if btype == "remaining_award":
            formula = "remaining_award = award_amount - recognized_expenditure; difference = reported_amount - calculated_amount"
        elif btype == "remaining_received_funds":
            formula = "remaining_received_funds = funds_received - recognized_expenditure; difference = reported_amount - calculated_amount"
        elif btype == "undisbursed_award":
            formula = "undisbursed_award = award_amount - funds_received; difference = reported_amount - calculated_amount"
        else:
            formula = f"{btype}: difference = reported_amount - calculated_amount"
        operands.extend([
            CalculationOperand(name="balance_type", label="Compared Balance Metric", value=btype, unit="TEXT", is_missing=False),
            CalculationOperand(name="reported_amount", label="NGO-Reported Balance", value=obs, unit="INR", is_missing=obs is None),
            CalculationOperand(name="calculated_amount", label="GrantTrace Calculated Balance", value=exp, unit="INR", is_missing=exp is None),
            CalculationOperand(name="difference", label="Difference (Reported - Calculated)", value=diff, unit="INR", is_missing=diff is None),
        ])
        if grant_financial_snapshot:
            for key, label in (
                ("award_amount", "Grant Award Amount"),
                ("funds_received", "Actual Funds Received"),
                ("recognized_expenditure", "Recognized Posted Expenditure"),
                ("remaining_award", "Calculated Remaining Award"),
                ("remaining_received_funds", "Calculated Remaining Received Funds"),
                ("undisbursed_award", "Calculated Undisbursed Award"),
            ):
                if key in grant_financial_snapshot:
                    raw_val = grant_financial_snapshot[key]
                    operands.append(
                        CalculationOperand(
                            name=key,
                            label=label,
                            value=normalize_decimal_str(raw_val) if raw_val is not None else None,
                            unit="INR",
                            is_missing=raw_val is None,
                        )
                    )
        sign_conv = "difference = reported_amount - calculated_amount (positive = reported higher than calculated)"
    else:
        formula = "Deterministic transaction schema and decimal INR precision check"
        sign_conv = None

    return FinancialCalculationBreakdown(
        currency="INR",
        observed_amount=obs,
        expected_amount=exp,
        difference_amount=diff,
        difference_sign_convention=sign_conv,
        formula=formula,
        operands=operands,
    )


def build_explanation_context(
    *,
    finding_id: str,
    organization_id: str,
    grant_id: str,
    grant_name: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    rule_code: RuleCode,
    rule_version: str,
    ruleset_version: str,
    reconciliation_run_id: str,
    evaluation_timestamp: str,
    reporting_period_start: Optional[str] = None,
    reporting_period_end: Optional[str] = None,
    project_period_start: Optional[str] = None,
    project_period_end: Optional[str] = None,
    input_fingerprint: str,
    finding_fingerprint: str,
    historical_summary: str,
    observed_amount: Optional[str] = None,
    expected_amount: Optional[str] = None,
    difference_amount: Optional[str] = None,
    calculation_details: Optional[dict[str, Any]] = None,
    supporting_records_raw: Optional[list[dict[str, Any]]] = None,
    evidence_items_raw: Optional[list[dict[str, Any]]] = None,
    source_items_raw: Optional[list[dict[str, Any]]] = None,
    grant_financial_snapshot: Optional[dict[str, Any]] = None,
    is_stale: bool = False,
    stale_reason: Optional[str] = None,
    current_financial_note: Optional[str] = None,
    evidence_store_unavailable: bool = False,
) -> ExplanationContext:
    """Assemble a canonical, scoped ExplanationContext with stable REF-xx citation IDs."""
    calc_details = dict(calculation_details or {})
    calc_breakdown = _build_calculation_breakdown(
        rule_code=rule_code,
        observed_amount=observed_amount,
        expected_amount=expected_amount,
        difference_amount=difference_amount,
        calc_details=calc_details,
        grant_financial_snapshot=grant_financial_snapshot,
    )

    sup_refs: list[SupportingRecordRef] = []
    ev_refs: list[EvidenceCitation] = []
    src_refs: list[SourceProvenanceRef] = []
    allowed_ids: list[str] = []
    seq = 1

    # Always reserve CALC-01 for the authoritative GrantTrace calculation run itself
    allowed_ids.append("CALC-01")

    for rec in (supporting_records_raw or []):
        cid = f"REF-{seq:02d}"
        seq += 1
        rtype = str(rec.get("record_type") or "expenditure")
        rid = str(rec.get("record_id") or "")
        amt_raw = rec.get("amount_inr")
        amt_norm = normalize_decimal_str(amt_raw) if amt_raw is not None else None
        nav = rec.get("navigate_path")
        # Strictly strip external URLs from navigate_path
        if nav and (str(nav).startswith("http://") or str(nav).startswith("https://")):
            nav = None
        sup_refs.append(
            SupportingRecordRef(
                citation_id=cid,
                record_role=rec.get("record_role", "supporting"),
                record_type=rtype,  # type: ignore[arg-type]
                record_id=rid,
                transaction_reference=sanitize_untrusted_text(rec.get("transaction_reference"), 80) or None,
                invoice_reference=sanitize_untrusted_text(rec.get("invoice_reference"), 80) or None,
                category=sanitize_untrusted_text(rec.get("category"), 80) or None,
                record_date=rec.get("record_date"),
                amount_inr=amt_norm,
                status=rec.get("status"),
                summary_label=sanitize_untrusted_text(rec.get("summary_label"), 160),
                navigate_path=nav,
            )
        )
        allowed_ids.append(cid)

    for ev in (evidence_items_raw or []):
        cid = f"REF-{seq:02d}"
        seq += 1
        sha = str(ev.get("sha256_checksum") or ev.get("sha256_prefix") or "")
        ev_refs.append(
            EvidenceCitation(
                citation_id=cid,
                document_version_id=str(ev.get("document_version_id") or ""),
                document_id=str(ev["document_id"]) if ev.get("document_id") else None,
                document_title=sanitize_untrusted_text(ev.get("document_title"), 120) or None,
                original_filename=sanitize_untrusted_text(ev.get("original_filename"), 120) or None,
                version_number=ev.get("version_number"),
                processing_status=ev.get("processing_status"),
                scan_status=ev.get("scan_status"),
                sha256_prefix=sha[:12] if sha else None,
                proofextract_state=ev.get("proofextract_state", "not_run"),
                proofextract_extraction_id=ev.get("proofextract_extraction_id"),
                proofextract_pipeline_version=ev.get("proofextract_pipeline_version"),
                proofextract_summary=sanitize_untrusted_text(ev.get("proofextract_summary"), 180) or None,
            )
        )
        allowed_ids.append(cid)

    for src in (source_items_raw or []):
        cid = f"REF-{seq:02d}"
        seq += 1
        src_refs.append(
            SourceProvenanceRef(
                citation_id=cid,
                source_record_id=str(src["source_record_id"]) if src.get("source_record_id") else None,
                source_name=sanitize_untrusted_text(src.get("source_name"), 120) or "Recorded Source",
                source_type=sanitize_untrusted_text(src.get("source_type"), 60) or "internal",
                source_status=sanitize_untrusted_text(src.get("source_status"), 60) or "NGO_SUBMITTED",
                observation_date=src.get("observation_date"),
            )
        )
        allowed_ids.append(cid)

    # Assemble canonical baseline limitations
    limitations: list[str] = [
        "This explanation reflects the deterministic GrantTrace evaluation snapshot captured at reconciliation time and is not a determination of fraud or misconduct.",
    ]
    if is_stale:
        limitations.append(
            stale_reason
            or "Underlying grant ledger, allocations, or reported balances changed after this reconciliation run; historical figures are preserved and may differ from current balances."
        )
    if rule_code == "RULE-01":
        limitations.append(
            "Matching normalized invoice references may represent legitimate installment payments, split vouchers, or shared supplier bills; reviewer confirmation is required."
        )
    elif rule_code == "RULE-02":
        limitations.append(
            "Categories without any current allocation row are treated as unconfigured rather than zero budget unless explicitly budgeted."
        )
    elif rule_code == "RULE-04":
        if evidence_store_unavailable:
            limitations.append(
                "Private object storage was unavailable during inspection; storage outages do not prove that supporting documents are absent."
            )
        else:
            limitations.append(
                "Evidence checks validate metadata and virus-scan status; they do not authenticate handwritten signatures, stamps, or vendor identity."
            )
        if any(e.proofextract_state in ("raw_ocr", "unconfirmed_candidate") for e in ev_refs):
            limitations.append(
                "One or more linked documents contain unconfirmed ProofExtract OCR candidates; OCR suggestions are not verified accounting facts."
            )
    elif rule_code == "RULE-05":
        limitations.append(
            "Calculated remaining_received_funds reflects posted system ledger entries minus recorded receipts and does not equal an independently verified external bank balance."
        )

    ev_cfg = bool(
        calc_details.get("evidence_requirement_threshold") is not None
        or calc_details.get("required_evidence_categories")
    )

    ctx = ExplanationContext(
        finding_id=str(finding_id),
        organization_id=str(organization_id),
        grant_id=str(grant_id),
        grant_name=sanitize_untrusted_text(grant_name, 140) or None,
        project_ids=list(project_ids or []),
        rule_code=rule_code,
        rule_version=rule_version,
        ruleset_version=ruleset_version,
        reconciliation_run_id=str(reconciliation_run_id),
        evaluation_timestamp=evaluation_timestamp,
        reporting_period_start=reporting_period_start or calc_details.get("reporting_period_start") or calc_details.get("grant_period_start"),
        reporting_period_end=reporting_period_end or calc_details.get("reporting_period_end") or calc_details.get("grant_period_end"),
        project_period_start=project_period_start or calc_details.get("project_period_start"),
        project_period_end=project_period_end or calc_details.get("project_period_end"),
        input_fingerprint=input_fingerprint,
        finding_fingerprint=finding_fingerprint,
        historical_summary=sanitize_untrusted_text(historical_summary, 400),
        calculation=calc_breakdown,
        raw_calculation_details=calc_details,
        supporting_records=sup_refs,
        evidence_references=ev_refs,
        source_references=src_refs,
        known_limitations=limitations,
        is_stale=is_stale,
        stale_reason=stale_reason,
        current_financial_note=current_financial_note,
        evidence_store_unavailable=evidence_store_unavailable,
        evidence_requirement_configured=ev_cfg,
        allowed_citation_ids=allowed_ids,
    )
    ctx.context_fingerprint = ctx.compute_context_fingerprint()
    return ctx
