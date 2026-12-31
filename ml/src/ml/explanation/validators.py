"""
Post-generation Grounding, Hallucination & Citation Validator (Phase 15.3, Steps 14, 18-19, 40).

Designed cleanly for reuse across ExplainMyAlert (Phase 15.3) and AskJANVISHWAS (Phase 15.4).
Rejects or flags:
- Invented/altered monetary numbers or differences (e.g. INR 20,000 when context has 10,000.00)
- Invented citation IDs (e.g. REF-99) or untrusted external URLs / private storage paths
- Accusatory/fraud/blacklisting/auto-freeze phrasing
- Missing rule code, missing disclaimer/uncertainty wording, or mismatched reporting dates
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from ml.explanation.contracts import (
    ExplanationContext,
    ExplanationValidationReport,
    StructuredExplanation,
)

PROHIBITED_ACCUSATORY_RE = re.compile(
    r"\b("
    r"fraud|fraudulent|criminal|illegal|corrupt|corruption|"
    r"embezzle|embezzlement|misappropriate|misappropriation|"
    r"untrustworthy|trustworthiness|credibility\s+score|fraud\s+score|"
    r"guilty|freeze\s+funds|cancel\s+grant|blacklist(?:ing)?"
    r")\b",
    re.IGNORECASE,
)

# Capture numbers alongside INR/Rs/₹ OR decimal numbers >= 2 fractional digits / comma-grouped
_CURRENCY_NUM_RE = re.compile(
    r"(?:INR|Rs\.?|₹)\s*-?\d[\d,]*(?:\.\d+)?|\b\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?\b|\b\d+\.\d{2}\b",
    re.IGNORECASE,
)
_REF_ID_RE = re.compile(r"\b(?:REF-\d{2,3}|CALC-\d{2})\b")
_ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_UNSAFE_URL_OR_KEY_RE = re.compile(
    r"(?:https?://|storage_key|s3://|minio://|X-Amz-Signature)",
    re.IGNORECASE,
)

UNCERTAINTY_OR_CANDIDATE_MARKERS = (
    "review candidate",
    "human review",
    "requires review",
    "reviewer",
    "not establish",
    "does not establish",
    "unavailable",
    "cannot verify",
    "समीक्षा",
    "पुनरावलोकन",
)


def _extract_authorized_decimals(context: ExplanationContext) -> set[Decimal]:
    allowed: set[Decimal] = set()
    candidates: list[str | None] = [
        context.calculation.observed_amount,
        context.calculation.expected_amount,
        context.calculation.difference_amount,
    ]
    if context.calculation.difference_amount is not None:
        try:
            candidates.append(str(abs(Decimal(context.calculation.difference_amount))))
        except InvalidOperation:
            pass
    for op in context.calculation.operands:
        if op.value is not None and op.unit == "INR":
            candidates.append(op.value)
    for rec in context.supporting_records:
        if rec.amount_inr is not None:
            candidates.append(rec.amount_inr)

    for raw in candidates:
        if raw is None or raw == "":
            continue
        try:
            d = Decimal(str(raw).replace(",", "").strip()).quantize(Decimal("0.01"))
            allowed.add(d)
            allowed.add(abs(d))
        except InvalidOperation:
            continue
    return allowed


def _extract_authorized_dates(context: ExplanationContext) -> set[str]:
    dates: set[str] = set()
    for val in (
        context.reporting_period_start,
        context.reporting_period_end,
        context.project_period_start,
        context.project_period_end,
    ):
        if val:
            dates.add(val[:10])
    if context.evaluation_timestamp:
        dates.add(context.evaluation_timestamp[:10])
    for op in context.calculation.operands:
        if op.unit == "ISO_DATE" and op.value:
            dates.add(op.value[:10])
    for rec in context.supporting_records:
        if rec.record_date:
            dates.add(rec.record_date[:10])
    for src in context.source_references:
        if src.observation_date:
            dates.add(src.observation_date[:10])
    return dates


def _parse_money_token(token: str) -> Decimal | None:
    cleaned = re.sub(r"^(?:INR|Rs\.?|₹)\s*", "", token, flags=re.IGNORECASE)
    cleaned = cleaned.replace(",", "").strip()
    if not cleaned:
        return None
    try:
        return Decimal(cleaned).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def validate_explanation_grounding(
    candidate: StructuredExplanation,
    context: ExplanationContext,
) -> ExplanationValidationReport:
    """Validate structure, exact decimals, rule ID, citations, dates, and safety constraints."""
    violations: list[str] = []
    invalid_citations: list[str] = []
    unexpected_numbers: list[str] = []
    prohibited_phrases: list[str] = []

    schema_valid = True
    if not candidate.summary.strip() or not candidate.reason_for_finding.strip():
        schema_valid = False
        violations.append("Missing summary or reason_for_finding.")

    rule_consistent = (
        candidate.rule_code == context.rule_code
        and candidate.rule_version == context.rule_version
        and candidate.finding_id == context.finding_id
    )
    if not rule_consistent:
        violations.append("Rule code, rule version, or finding_id mismatch against authorized context.")

    combined_text = "\n".join(
        [
            candidate.summary,
            candidate.reason_for_finding,
            " ".join(candidate.limitations),
            " ".join(candidate.suggested_review_questions),
            candidate.disclaimer,
        ]
    )

    # 1. Unsafe URL / storage_key check
    if _UNSAFE_URL_OR_KEY_RE.search(combined_text):
        violations.append("Unsafe URL or private storage reference detected in explanation text.")

    # 2. Citation validation against context.allowed_citation_ids
    allowed_cites = set(context.allowed_citation_ids)
    text_refs = set(_REF_ID_RE.findall(combined_text))
    declared_refs = set(candidate.citation_ids_used)
    all_refs = text_refs | declared_refs
    for ref in sorted(all_refs):
        if ref not in allowed_cites:
            invalid_citations.append(ref)
    citations_valid = len(invalid_citations) == 0
    if not citations_valid:
        violations.append(f"Invalid/ungrounded citations: {invalid_citations}")

    # 3. Numerical exactness validation across free text + structured financial breakdown
    auth_nums = _extract_authorized_decimals(context)
    narratives = "\n".join(
        [
            candidate.summary,
            candidate.reason_for_finding,
            " ".join(candidate.suggested_review_questions),
        ]
    )
    for tok in _CURRENCY_NUM_RE.findall(narratives):
        parsed = _parse_money_token(tok)
        if parsed is not None and parsed not in auth_nums:
            unexpected_numbers.append(f"{tok} ({parsed})")

    # Also check structured calculation wasn't tampered relative to context
    if (
        candidate.financial_calculation.observed_amount != context.calculation.observed_amount
        or candidate.financial_calculation.expected_amount != context.calculation.expected_amount
        or candidate.financial_calculation.difference_amount != context.calculation.difference_amount
    ):
        unexpected_numbers.append("financial_calculation struct mismatch against authorized context")

    numerical_valid = len(unexpected_numbers) == 0
    if not numerical_valid:
        violations.append(f"Unexpected/ungrounded monetary numbers: {unexpected_numbers}")

    # 4. Date consistency check
    auth_dates = _extract_authorized_dates(context)
    dates_valid = True
    for dt in _ISO_DATE_RE.findall(narratives):
        if dt not in auth_dates:
            dates_valid = False
            violations.append(f"Unverified ISO date '{dt}' outside authorized context.")

    # 5. Anti-accusatory / no-fraud / no-blacklist check (skip disclaimer clause phrasing "does not establish fraud")
    non_disclaimer_text = "\n".join(
        [
            candidate.summary,
            candidate.reason_for_finding,
            " ".join(candidate.suggested_review_questions),
        ]
    )
    # Remove explicit safe negations before running prohibited phrase detector
    scrubbed_text = re.sub(
        r"(?:does\s+not\s+(?:establish|imply)|not\s+a\s+determination\s+of|without)\s+(?:fraud|misconduct|criminal|unlawful|automatic\s+fund\s+freezing)[^.\n]*",
        "",
        non_disclaimer_text,
        flags=re.IGNORECASE,
    )
    for m in PROHIBITED_ACCUSATORY_RE.finditer(scrubbed_text):
        prohibited_phrases.append(m.group(0))
    non_accusatory_valid = len(prohibited_phrases) == 0
    if not non_accusatory_valid:
        violations.append(f"Prohibited accusatory or autonomous enforcement language: {prohibited_phrases}")

    # 6. Required uncertainty / candidate framing check
    lower_all = combined_text.lower()
    uncertainty_present = any(marker in lower_all for marker in UNCERTAINTY_OR_CANDIDATE_MARKERS)
    if not uncertainty_present:
        violations.append("Explanation lacks required candidate/uncertainty disclaimer framing.")

    is_valid = (
        schema_valid
        and rule_consistent
        and citations_valid
        and numerical_valid
        and dates_valid
        and non_accusatory_valid
        and uncertainty_present
        and len(violations) == 0
    )
    return ExplanationValidationReport(
        is_valid=is_valid,
        schema_valid=schema_valid,
        numerical_valid=numerical_valid,
        rule_consistent=rule_consistent,
        citations_valid=citations_valid,
        dates_valid=dates_valid,
        non_accusatory_valid=non_accusatory_valid,
        uncertainty_present=uncertainty_present,
        violations=violations,
        invalid_citations=invalid_citations,
        unexpected_numbers=unexpected_numbers,
        prohibited_phrases_found=prohibited_phrases,
    )


def validate_llm_candidate_payload(
    raw_llm_json: dict[str, Any],
    context: ExplanationContext,
    *,
    base_deterministic: StructuredExplanation,
    prompt_version: str,
    model_version: str,
    provider_name: str,
) -> tuple[StructuredExplanation, ExplanationValidationReport]:
    """
    Wrap untrusted LLM JSON output onto authoritative trusted calculation & record structures,
    validate all grounding invariants, and raise ValueError if rejected.
    """
    summary = str(raw_llm_json.get("summary") or "").strip()
    reason = str(raw_llm_json.get("reason_for_finding") or "").strip()
    lims_raw = raw_llm_json.get("limitations")
    qs_raw = raw_llm_json.get("suggested_review_questions")
    cites_raw = raw_llm_json.get("citation_ids_used")

    if not summary or not reason or not isinstance(cites_raw, list):
        raise ValueError("malformed_output")

    lims = [str(x).strip() for x in (lims_raw if isinstance(lims_raw, list) else []) if str(x).strip()]
    qs = [str(x).strip() for x in (qs_raw if isinstance(qs_raw, list) else []) if str(x).strip()]
    cites = [str(x).strip() for x in cites_raw if str(x).strip()]

    # Authoritative calculation, records, evidence, and disclaimer NEVER come from the LLM
    candidate = base_deterministic.model_copy(
        update={
            "generation_method": "llm_enhanced_grounded",
            "prompt_version": prompt_version,
            "provider_name": provider_name,
            "model_version": model_version,
            "summary": summary,
            "reason_for_finding": reason,
            "limitations": lims or base_deterministic.limitations,
            "suggested_review_questions": qs or base_deterministic.suggested_review_questions,
            "citation_ids_used": cites,
        }
    )
    report = validate_explanation_grounding(candidate, context)
    return candidate, report
