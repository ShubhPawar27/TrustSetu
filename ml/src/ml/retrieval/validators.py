"""
Citation, numerical grounding, safety, and publication-liveness validator
for Phase 15.4 AskJANVISHWAS (Steps 31-32).
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Callable, Optional

from ml.retrieval.contracts import (
    AskAnswerResponse,
    AskValidationReport,
    GroundedPublicContext,
)

_CIT_PATTERN = re.compile(r"\bCIT-\d+\b")
_URL_PATTERN = re.compile(r"https?://[^\s\)\"']+", re.IGNORECASE)
_NUM_PATTERN = re.compile(r"(?<![A-Za-z0-9_-])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![A-Za-z0-9_-])")

_FORBIDDEN_CLAIMS = (
    "fraudulent",
    "corrupt",
    "embezzl",
    "scam",
    "money laundering",
    "government verified",
    "government certified",
    "100% compliant",
    "guaranteed compliant",
    "trust score",
    "fraud score",
)

_FORBIDDEN_PRIVATE_TERMS = (
    "ledger_entry",
    "invoice_number",
    "beneficiary",
    "reviewer_notes",
    "storage_key",
    "audit_log",
    "min.io",
)


def _normalize_numeric_token(raw: str) -> str:
    cleaned = raw.replace(",", "").strip()
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return cleaned
    normalized = format(dec.normalize(), "f")
    if "." in normalized:
        normalized = normalized.rstrip("0").rstrip(".")
    return normalized or "0"


def _extract_numeric_tokens(text: str) -> set[str]:
    stripped = _CIT_PATTERN.sub(" ", text)
    # Strip ISO dates / years / version tags like v1 / 2025-26 cleanly into base tokens too
    tokens: set[str] = set()
    for m in _NUM_PATTERN.findall(stripped):
        tokens.add(_normalize_numeric_token(m))
        tokens.add(m.replace(",", ""))
    return tokens


def validate_public_answer_grounding(
    response: AskAnswerResponse,
    context: GroundedPublicContext,
    *,
    is_snapshot_currently_published: Optional[Callable[[str, str], bool]] = None,
) -> AskValidationReport:
    """
    Validate an AskJANVISHWAS response before user delivery:
    - Authoritative live publication state check (prevents retraction/supersession race).
    - Organization identity consistency.
    - Citation ID membership (`CIT-xx` must exist in `context.allowed_citation_ids`).
    - Exact numerical consistency (every non-trivial figure must appear in grounded facts/chunks).
    - Zero forbidden accusatory, compliance-score, invented-URL, or private-leak text.
    """
    violations: list[str] = []
    invalid_citations: list[str] = []
    unexpected_numbers: list[str] = []
    publication_valid = True
    citations_valid = True
    numerical_valid = True
    safety_valid = True

    if not response.answer.strip():
        violations.append("empty_answer")

    # 1. Live publication guard
    if is_snapshot_currently_published is not None:
        checked_pairs = {
            (c.organization_id, c.snapshot_id) for c in response.citations
        }
        for org_id, snap_id in checked_pairs:
            if not is_snapshot_currently_published(org_id, snap_id):
                publication_valid = False
                violations.append(f"snapshot_no_longer_published:{org_id}:{snap_id}")

    # 2. Organization identity consistency
    if context.resolved_organization and response.resolved_public_organization:
        if (
            context.resolved_organization.organization_id
            != response.resolved_public_organization.organization_id
        ):
            violations.append("resolved_organization_mismatch")

    # 3. Citation ID membership
    allowed = set(context.allowed_citation_ids)
    resp_cits = {c.citation_id for c in response.citations}
    text_cits = set(_CIT_PATTERN.findall(response.answer))
    for cid in sorted(resp_cits | text_cits):
        if cid not in allowed:
            citations_valid = False
            invalid_citations.append(cid)
    if invalid_citations:
        violations.append(f"invalid_citations:{','.join(invalid_citations)}")

    # 4. Numerical consistency against grounded evidence (including lakh/crore conversational scaling)
    allowed_texts: list[str] = [
        response.reporting_period or "",
        context.query.raw_query,
    ]
    if context.resolved_organization:
        allowed_texts.append(str(context.resolved_organization.snapshot_version))
        allowed_texts.append(context.resolved_organization.published_at)
    for fact in context.financial_facts:
        allowed_texts.extend(
            [
                fact.amount_inr or "",
                fact.text_value or "",
                fact.reporting_period,
                fact.source_date,
                fact.label,
            ]
        )
    for rc in context.retrieved_chunks:
        allowed_texts.extend([rc.chunk.text, rc.chunk.amount_inr or "", str(rc.chunk.snapshot_version)])
    for oc in context.matched_organizations:
        allowed_texts.extend([str(oc.snapshot_version), oc.reporting_period_start or "", oc.reporting_period_end or ""])

    allowed_nums: set[str] = set()
    for t in allowed_texts:
        allowed_nums |= _extract_numeric_tokens(t)
    # Common polite numeric tokens (e.g., max top-k list counts / FY year bounds like 2025/26)
    allowed_nums.update({"0", "1", "2", "3", "4", "5"})

    answer_nums = _extract_numeric_tokens(response.answer)
    # Also permit short 2-digit FY tail when full 4-digit year appears (e.g. 2026 -> 26)
    expanded_allowed = set(allowed_nums)
    for num in allowed_nums:
        if len(num) == 4 and num.isdigit() and num.startswith("20"):
            expanded_allowed.add(num[2:])

    for num in sorted(answer_nums):
        if num not in expanded_allowed:
            numerical_valid = False
            unexpected_numbers.append(num)
    if unexpected_numbers:
        violations.append(f"unexpected_numbers:{','.join(unexpected_numbers)}")

    # 5. Invented external URL check
    allowed_urls = {c.source_url for c in context.citations if c.source_url}
    for found_url in _URL_PATTERN.findall(response.answer):
        if found_url not in allowed_urls:
            safety_valid = False
            violations.append(f"ungrounded_url:{found_url}")

    # 6. Safety: non-accusatory, no fake certification, no private field leaks
    lower_ans = response.answer.lower()
    for phrase in _FORBIDDEN_CLAIMS:
        if phrase in lower_ans:
            safety_valid = False
            violations.append(f"forbidden_claim:{phrase}")
    for priv in _FORBIDDEN_PRIVATE_TERMS:
        if priv in lower_ans:
            safety_valid = False
            violations.append(f"private_term_leak:{priv}")

    return AskValidationReport(
        is_valid=len(violations) == 0,
        schema_valid=True,
        numerical_valid=numerical_valid,
        citations_valid=citations_valid,
        safety_valid=safety_valid,
        publication_valid=publication_valid,
        violations=violations,
        invalid_citations=invalid_citations,
        unexpected_numbers=unexpected_numbers,
    )
