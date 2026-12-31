"""
Versioned deterministic rule-specific explanation templates (Phase 15.3, Steps 6-12, 21).

Operates independently of external LLM providers using exact Decimal INR values
and explicit missing/zero/outage distinctions across RULE-01 through RULE-06.
Supports validated English ('en'), Hindi ('hi'), and Marathi ('mr') templates,
falling back cleanly to verified English if a requested language is unsupported.
"""
from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Optional

from ml.explanation.contracts import (
    EXPLANATION_DISCLAIMER,
    EXPLANATION_SCHEMA_VERSION,
    ExplanationContext,
    InvalidInputExplanation,
    StructuredExplanation,
)

TEMPLATE_VERSION = "15.3.0"
SUPPORTED_LANGUAGES = frozenset({"en", "hi", "mr"})


def format_inr_exact(dec_str: Optional[str]) -> str:
    """Format Decimal string with Indian digit grouping while preserving exact .00 decimals."""
    if dec_str is None or dec_str == "":
        return "Not available"
    val = Decimal(dec_str)
    neg = val < 0
    val_abs = abs(val)
    int_part, frac_part = f"{val_abs:.2f}".split(".")
    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups: list[str] = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted_int = ",".join(reversed(groups)) + "," + last3
    else:
        formatted_int = int_part
    sign = "-" if neg else ""
    return f"INR {sign}{formatted_int}.{frac_part}"


def _localized_disclaimer(language: str) -> str:
    if language == "hi":
        return (
            "यह स्पष्टीकरण नियम-आधारित समीक्षा उम्मीदवार का वर्णन करता है। "
            "यह धोखाधड़ी, कदाचार या नियामक गैर-अनुपालन स्थापित नहीं करता है। "
            f"({EXPLANATION_DISCLAIMER})"
        )
    if language == "mr":
        return (
            "हे स्पष्टीकरण नियमांवर आधारित पुनरावलोकन उमेदवाराचे वर्णन करते. "
            "हे फसवणूक, गैरवर्तन किंवा नियामक अनियमितता सिद्ध करत नाही. "
            f"({EXPLANATION_DISCLAIMER})"
        )
    return EXPLANATION_DISCLAIMER


def _build_rule01(ctx: ExplanationContext, lang: str) -> tuple[str, str, list[str]]:
    d = ctx.raw_calculation_details
    inv_ref = d.get("normalized_invoice_reference") or "unavailable"
    dup_cnt = d.get("duplicate_count") or len(ctx.supporting_records)
    exp_citations = [r.citation_id for r in ctx.supporting_records if r.record_type == "expenditure"]
    cites_str = ", ".join(exp_citations) if exp_citations else "CALC-01"

    record_snippets: list[str] = []
    for r in ctx.supporting_records[:5]:
        amt_txt = format_inr_exact(r.amount_inr) if r.amount_inr is not None else "amount unavailable"
        dt_txt = r.record_date or "date unavailable"
        tx_txt = r.transaction_reference or r.record_id
        record_snippets.append(f"{r.citation_id} ({tx_txt}, {dt_txt}, {amt_txt})")

    ev_note = (
        f"Supporting uploaded document versions linked in context: {len(ctx.evidence_references)}."
        if ctx.evidence_references
        else "No linked document version metadata was attached to the matching expenditure records in this context."
    )

    if lang == "hi":
        summary = (
            f"दो या अधिक पात्र व्यय प्रविष्टियां ({dup_cnt} रिकॉर्ड: {cites_str}) समान सामान्यीकृत चालान संदर्भ "
            f"'{inv_ref}' साझा करती हैं। नियम {ctx.rule_code} (v{ctx.rule_version}) के अंतर्गत मानव समीक्षा आवश्यक है।"
        )
    elif lang == "mr":
        summary = (
            f"दोन किंवा अधिक पात्र खर्च नोंदी ({dup_cnt} नोंदी: {cites_str}) समान मानकीकृत चलन संदर्भ "
            f"'{inv_ref}' सामायिक करतात. नियम {ctx.rule_code} (v{ctx.rule_version}) अंतर्गत मानवी तपासणी आवश्यक आहे."
        )
    else:
        summary = (
            f"{dup_cnt} eligible posted expenditure records ({cites_str}) share the same normalized invoice "
            f"reference '{inv_ref}' within this grant. The records require human review to determine whether "
            "they represent separate legitimate payments or an unintended duplicate."
        )

    reason = (
        f"GrantTrace rule {ctx.rule_code} (v{ctx.rule_version}, ruleset v{ctx.ruleset_version}) trims, "
        f"collapses whitespace, and uppercases invoice references across posted expenditures within grant {ctx.grant_id} "
        f"[CALC-01]. Records flagged: {'; '.join(record_snippets) if record_snippets else cites_str}. "
        f"{ev_note} Matching references can legitimately arise from partial installments, multi-line invoices, "
        "or shared vendor bills and do not establish misconduct or confirmed financial loss."
    )
    questions = [
        f"Do records {cites_str} (invoice '{inv_ref}') represent separate legitimate installment payments or partial deliveries under one invoice?",
        "Are supporting vendor tax invoices, delivery receipts, or bank payment proofs available for each recorded transaction?",
        "If an unintended duplicate entry occurred, should a formal reversal/superseding expenditure correction be recorded?",
    ]
    return summary, reason, questions


def _build_rule02(ctx: ExplanationContext, lang: str) -> tuple[str, str, list[str]]:
    d = ctx.raw_calculation_details
    cat = d.get("category") or "Unspecified category"
    obs_txt = format_inr_exact(ctx.calculation.observed_amount)
    exp_txt = format_inr_exact(ctx.calculation.expected_amount)
    diff_txt = format_inr_exact(ctx.calculation.difference_amount)
    period_txt = (
        f"{ctx.reporting_period_start} to {ctx.reporting_period_end}"
        if ctx.reporting_period_start and ctx.reporting_period_end
        else "evaluated grant period"
    )

    alloc_cites = [r.citation_id for r in ctx.supporting_records if r.record_type == "budget_allocation"]
    exp_cites = [r.citation_id for r in ctx.supporting_records if r.record_type == "expenditure"]
    alloc_ref = ", ".join(alloc_cites) if alloc_cites else "CALC-01"
    exp_ref = ", ".join(exp_cites) if exp_cites else "CALC-01"

    if ctx.calculation.expected_amount is None:
        summary = (
            f"Category '{cat}' shows recognized expenditure of {obs_txt}, while an applicable current budget allocation "
            "amount was unavailable in this snapshot [CALC-01]."
        )
    elif lang == "hi":
        summary = (
            f"श्रेणी '{cat}' में मान्यता प्राप्त व्यय ({obs_txt}) स्वीकृत वर्तमान बजट आवंटन ({exp_txt}) से "
            f"{diff_txt} अधिक रहा ({period_txt}) [{alloc_ref}, {exp_ref}, CALC-01]।"
        )
    elif lang == "mr":
        summary = (
            f"श्रेणी '{cat}' मध्ये नोंदवलेला खर्च ({obs_txt}) मंजूर वर्तमान अंदाजपत्रक तरतुदीपेक्षा ({exp_txt}) "
            f"{diff_txt} ने अधिक आहे ({period_txt}) [{alloc_ref}, {exp_ref}, CALC-01]."
        )
    else:
        summary = (
            f"Recognized expenditure ({obs_txt}) in category '{cat}' exceeded the applicable current budget "
            f"allocation ({exp_txt}) by {diff_txt} during {period_txt} [{alloc_ref}, {exp_ref}, CALC-01]."
        )

    reason = (
        f"GrantTrace rule {ctx.rule_code} (v{ctx.rule_version}) compares total posted expenditure for category '{cat}' "
        f"against current (is_current=TRUE) budget allocations in grant {ctx.grant_id} [CALC-01]. "
        f"Calculation: {obs_txt} - {exp_txt} = {diff_txt}. Allocation references: {alloc_ref}; "
        f"contributing expenditure references: {exp_ref}. Categories lacking an allocation row are kept distinct "
        "from a zero allocation, and this variance requires human budget-revision review rather than automatic fund freezing."
    )
    questions = [
        f"Was a budget revision or re-allocation approved for category '{cat}' to cover the {diff_txt} variance above {exp_txt}?",
        f"Are all expenditure entries in {exp_ref} classified under the intended budget category '{cat}'?",
        "Should a formal budget allocation revision be recorded before further spending in this category?",
    ]
    return summary, reason, questions


def _build_rule03(ctx: ExplanationContext, lang: str) -> tuple[str, str, list[str]]:
    d = ctx.raw_calculation_details
    exp_date = d.get("expense_date") or "unavailable"
    g_start = ctx.reporting_period_start or d.get("grant_period_start") or "not set"
    g_end = ctx.reporting_period_end or d.get("grant_period_end") or "not set"
    p_start = ctx.project_period_start or d.get("project_period_start")
    p_end = ctx.project_period_end or d.get("project_period_end")

    relation = "outside"
    if exp_date != "unavailable":
        if g_start not in ("not set", None) and exp_date < g_start:
            relation = f"before grant period start ({g_start})"
        elif g_end not in ("not set", None) and exp_date > g_end:
            relation = f"after grant period end ({g_end})"
        elif p_start and exp_date < p_start:
            relation = f"before project period start ({p_start})"
        elif p_end and exp_date > p_end:
            relation = f"after project period end ({p_end})"

    subj = ctx.supporting_records[0].citation_id if ctx.supporting_records else "CALC-01"
    amt_str = (
        f" ({format_inr_exact(ctx.supporting_records[0].amount_inr)})"
        if ctx.supporting_records and ctx.supporting_records[0].amount_inr is not None
        else ""
    )

    if lang == "hi":
        summary = (
            f"व्यय तिथि {exp_date}{amt_str} अनुमोदित अवधि ({g_start} से {g_end}) के बाहर ({relation}) है [{subj}, CALC-01]।"
        )
    elif lang == "mr":
        summary = (
            f"खर्च दिनांक {exp_date}{amt_str} मंजूर कालावधी ({g_start} ते {g_end}) बाहेर ({relation}) आहे [{subj}, CALC-01]."
        )
    else:
        summary = (
            f"Recorded expenditure date {exp_date}{amt_str} falls {relation} under configured inclusive "
            f"grant boundaries ({g_start} to {g_end}) [{subj}, CALC-01]."
        )

    proj_clause = (
        f" Linked project period boundaries: {p_start or 'not set'} to {p_end or 'not set'}."
        if p_start or p_end
        else ""
    )
    reason = (
        f"GrantTrace rule {ctx.rule_code} (v{ctx.rule_version}) verifies inclusive date bounds "
        f"(start_date <= expense_date <= end_date) [CALC-01]. Transaction [{subj}] records expense_date {exp_date}, "
        f"evaluated against grant period {g_start} to {g_end}.{proj_clause} Out-of-period dates may reflect "
        "authorized no-cost extensions, accrued prior-period commitments, or clerical date-entry errors and do not imply unlawful activity."
    )
    questions = [
        f"Was an approved grant extension or reporting-period amendment granted covering expense date {exp_date}?",
        f"Does the underlying source voucher confirm {exp_date} as the actual transaction date rather than an entry typo?",
        "Should a superseding expenditure correction adjust the recorded expense date or period allocation?",
    ]
    return summary, reason, questions


def _build_rule04(ctx: ExplanationContext, lang: str) -> tuple[str, str, list[str]]:
    d = ctx.raw_calculation_details
    ev_state = d.get("evidence_state") or "absent"
    tx_ref = d.get("transaction_reference") or (
        ctx.supporting_records[0].transaction_reference if ctx.supporting_records else ctx.finding_id
    )
    exp_amt = format_inr_exact(d.get("expenditure_amount"))
    thresh_amt = format_inr_exact(d.get("evidence_requirement_threshold")) if d.get("evidence_requirement_threshold") is not None else None
    cats = d.get("required_evidence_categories") or []
    subj = ctx.supporting_records[0].citation_id if ctx.supporting_records else "CALC-01"
    ev_cites = ", ".join(e.citation_id for e in ctx.evidence_references)

    if ctx.evidence_store_unavailable:
        state_desc = "evidence storage was temporarily unavailable at inspection time (not proof of absence)"
    elif ev_state == "quarantined":
        state_desc = f"linked document versions ({ev_cites or subj}) are currently quarantined or failed malware/integrity checks"
    elif ev_state in ("uploaded", "scanning", "awaiting_scanning"):
        state_desc = f"linked document ({ev_cites or subj}) is awaiting virus scanning or processing completion"
    elif ev_state == "not_configured" or not ctx.evidence_requirement_configured:
        state_desc = "evidence requirement threshold/category policy was not configured for this run"
    else:
        state_desc = "no active linked document version was found in private evidence records"

    policy_parts: list[str] = []
    if thresh_amt:
        policy_parts.append(f"amount > {thresh_amt}")
    if cats:
        policy_parts.append(f"categories in [{', '.join(cats)}]")
    policy_str = " OR ".join(policy_parts) if policy_parts else "configured run policy"

    if lang == "hi":
        summary = (
            f"नियम {ctx.rule_code} (v{ctx.rule_version}) के अंतर्गत लेनदेन {tx_ref} ({exp_amt}) हेतु "
            f"सहायक साक्ष्य स्थिति: {state_desc} [{subj}, CALC-01]।"
        )
    elif lang == "mr":
        summary = (
            f"नियम {ctx.rule_code} (v{ctx.rule_version}) अंतर्गत व्यवहार {tx_ref} ({exp_amt}) साठी "
            f"पुरावा स्थिती: {state_desc} [{subj}, CALC-01]."
        )
    else:
        summary = (
            f"For expenditure {tx_ref} ({exp_amt}), which triggers configured rule ({policy_str}), "
            f"{state_desc} [{subj}{(', ' + ev_cites) if ev_cites else ''}, CALC-01]."
        )

    pe_notes = [
        f"{e.citation_id} ProofExtract state={e.proofextract_state}"
        for e in ctx.evidence_references
        if e.proofextract_state and e.proofextract_state != "not_run"
    ]
    pe_str = (
        f" Document-extraction provenance: {'; '.join(pe_notes)} (OCR failures or unconfirmed fields never invalidate the underlying receipt)."
        if pe_notes
        else ""
    )

    reason = (
        f"GrantTrace rule {ctx.rule_code} (v{ctx.rule_version}) checks only expenditures matching the explicitly "
        f"configured requirement ({policy_str}) [CALC-01]. Present state is '{ev_state}'. Missing or quarantined "
        f"links do not establish that the physical voucher never existed or that the transaction is invalid.{pe_str}"
    )
    questions = [
        f"Can the NGO upload or link an active, scan-clean invoice or payment voucher for transaction {tx_ref} ({exp_amt})?",
        "If a document was quarantined or failed scanning, can a clean uncorrupted original scan be provided?",
        "Is the recorded expenditure category or policy applicability accurate for this transaction?",
    ]
    return summary, reason, questions


def _build_rule05(ctx: ExplanationContext, lang: str) -> tuple[str, str, list[str]]:
    d = ctx.raw_calculation_details
    btype = str(d.get("balance_type") or "balance")
    btype_label = btype.replace("_", " ")
    rep_txt = format_inr_exact(ctx.calculation.observed_amount)
    calc_txt = format_inr_exact(ctx.calculation.expected_amount)
    diff_raw = ctx.calculation.difference_amount
    diff_txt = format_inr_exact(diff_raw)
    period_txt = (
        f"{ctx.reporting_period_start} to {ctx.reporting_period_end}"
        if ctx.reporting_period_start and ctx.reporting_period_end
        else "reported period"
    )
    cites = ", ".join(r.citation_id for r in ctx.supporting_records) or "CALC-01"
    src_cites = ", ".join(s.citation_id for s in ctx.source_references)
    all_cites = f"{cites}{(', ' + src_cites) if src_cites else ''}, CALC-01"

    if ctx.calculation.observed_amount is None or ctx.calculation.expected_amount is None:
        summary = (
            f"Reported vs. calculated {btype_label} could not be fully compared because required balance figures were unavailable [CALC-01]."
        )
    elif lang == "hi":
        summary = (
            f"रिपोर्ट किया गया {btype_label} ({rep_txt}) और GrantTrace द्वारा परिकलित {btype_label} ({calc_txt}) "
            f"में {diff_txt} का अंतर है ({period_txt}) [{all_cites}]।"
        )
    elif lang == "mr":
        summary = (
            f"नोंदवलेली {btype_label} रक्कम ({rep_txt}) आणि GrantTrace ने काढलेली {btype_label} ({calc_txt}) "
            f"यामध्ये {diff_txt} चा फरक आहे ({period_txt}) [{all_cites}]."
        )
    else:
        summary = (
            f"Reported {btype_label} ({rep_txt}) differs from calculated {btype_label} ({calc_txt}) "
            f"by {diff_txt} (reported - calculated) for {period_txt} [{all_cites}]."
        )

    op_lines = [
        f"{op.label}: {format_inr_exact(op.value) if op.unit == 'INR' and op.value is not None else (op.value or 'Unavailable')}"
        for op in ctx.calculation.operands
    ]
    reason = (
        f"GrantTrace rule {ctx.rule_code} (v{ctx.rule_version}) performs exact Decimal comparison without tolerance "
        f"against authoritative grant calculations ({ctx.calculation.formula}) [{all_cites}]. "
        f"Snapshot values: {'; '.join(op_lines)}. "
        "Note: calculated balances reflect posted system records on the evaluation timestamp and do not assert "
        "external bank statement balances or imply intentional misstatement."
    )
    questions = [
        f"Why does the submitted {btype_label} ({rep_txt}) differ by {diff_txt} from the system-calculated total ({calc_txt})?",
        "Were unrecorded draft expenditures, pending fund tranches, or bank charges included in the submitted balance?",
        "Should pending receipts or expenditure records be posted/corrected in TrustSetu360 to reconcile the balance?",
    ]
    return summary, reason, questions


def _build_rule06(ctx: ExplanationContext, lang: str) -> tuple[str, str, list[str]]:
    d = ctx.raw_calculation_details
    err_code = d.get("error_code") or "VALIDATION_ERROR"
    field_name = d.get("field_name") or "transaction field"
    summary = (
        f"Transaction input rejected under {ctx.rule_code} (v{ctx.rule_version}) due to {err_code} "
        f"on '{field_name}' before ledger posting [CALC-01]."
    )
    reason = (
        f"TrustSetu360 enforces {ctx.rule_code} at ingestion/CSV validation time so invalid amounts, non-INR currencies, "
        "or malformed dates cannot pollute posted totals [CALC-01]."
    )
    questions = [
        f"Can the submitter correct '{field_name}' to satisfy schema requirements ({err_code}) and re-validate?",
    ]
    return summary, reason, questions


def generate_deterministic_explanation(
    ctx: ExplanationContext,
    language: str = "en",
) -> StructuredExplanation:
    """Render an authoritative, 100% deterministic, evidence-grounded StructuredExplanation."""
    lang = language if language in SUPPORTED_LANGUAGES else "en"
    fallback_reason = (
        f"Requested language '{language}' unsupported; rendered verified English explanation."
        if language != lang
        else None
    )

    if ctx.rule_code == "RULE-01":
        summary, reason, questions = _build_rule01(ctx, lang)
    elif ctx.rule_code == "RULE-02":
        summary, reason, questions = _build_rule02(ctx, lang)
    elif ctx.rule_code == "RULE-03":
        summary, reason, questions = _build_rule03(ctx, lang)
    elif ctx.rule_code == "RULE-04":
        summary, reason, questions = _build_rule04(ctx, lang)
    elif ctx.rule_code == "RULE-05":
        summary, reason, questions = _build_rule05(ctx, lang)
    else:
        summary, reason, questions = _build_rule06(ctx, lang)

    stale_warning = (
        "Historical Snapshot Warning: Grant ledger records, allocations, or reported balances changed after this "
        "reconciliation run. Values above reflect the historical evaluation snapshot, not necessarily current totals."
        if ctx.is_stale
        else None
    )

    # deterministic UUID v5 over context_fingerprint + template version + language
    det_id = str(
        uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"trustsetu:explain:{ctx.finding_id}:{ctx.context_fingerprint}:{TEMPLATE_VERSION}:{lang}",
        )
    )

    return StructuredExplanation(
        explanation_id=det_id,
        finding_id=ctx.finding_id,
        organization_id=ctx.organization_id,
        rule_code=ctx.rule_code,
        rule_version=ctx.rule_version,
        ruleset_version=ctx.ruleset_version,
        generation_method="deterministic_template",
        explanation_version=EXPLANATION_SCHEMA_VERSION,
        template_version=TEMPLATE_VERSION,
        prompt_version=None,
        language=lang,
        summary=summary,
        reason_for_finding=reason,
        financial_calculation=ctx.calculation,
        supporting_records=ctx.supporting_records,
        evidence_references=ctx.evidence_references,
        source_references=ctx.source_references,
        limitations=ctx.known_limitations,
        suggested_review_questions=questions,
        citation_ids_used=list(ctx.allowed_citation_ids),
        evaluation_timestamp=ctx.evaluation_timestamp,
        is_stale=ctx.is_stale,
        stale_warning=stale_warning,
        validation_status="passed",
        fallback_reason=fallback_reason,
        provider_name="deterministic",
        model_version=None,
        context_fingerprint=ctx.context_fingerprint,
        disclaimer=_localized_disclaimer(lang),
    )


def explain_invalid_input(
    *,
    error_code: str,
    message: str,
    field_name: Optional[str] = None,
    source_row_number: Optional[int] = None,
) -> InvalidInputExplanation:
    """Generate a deterministic explanation for ingestion/CSV RULE-06 validation failures."""
    row_ctx = f" at CSV row {source_row_number}" if source_row_number is not None else ""
    fld_ctx = f" on field '{field_name}'" if field_name else ""
    remediation_map = {
        "INVALID_AMOUNT": [
            "Provide an exact decimal INR string strictly greater than 0.00 (at most 2 decimal places).",
            "Do not use currency symbols or scientific notation inside CSV amount columns.",
        ],
        "INVALID_CURRENCY": [
            "TrustSetu360 MVP supports INR only; verify currency code equals 'INR'.",
        ],
        "INVALID_DATE": [
            "Format dates unambiguously as ISO YYYY-MM-DD (e.g., 2026-11-20).",
        ],
        "MISSING_REQUIRED_FIELD": [
            f"Populate required field '{field_name or 'value'}' before re-submitting.",
        ],
        "PRECISION_EXCEEDED": [
            "Provide monetary values with at most 2 fractional decimal digits.",
        ],
    }
    steps = remediation_map.get(
        error_code,
        ["Correct the flagged validation error and re-run CSV validation before committing."],
    )
    return InvalidInputExplanation(
        error_code=error_code,
        field_name=field_name,
        source_row_number=source_row_number,
        summary=f"Input rejected by RULE-06 validation{fld_ctx}{row_ctx} ({error_code}).",
        reason_for_rejection=message,
        remediation_steps=steps,
    )
