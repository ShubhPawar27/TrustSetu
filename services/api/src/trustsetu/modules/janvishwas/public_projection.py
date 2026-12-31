"""
Public JANVISHWAS Profile Projection & Fail-Closed Privacy Boundary (Phase 13).

Guarantees:
- Derives strictly from approved `published` snapshots via Phase 12 `build_public_profile_projection`.
- Adds structured `reporting_period` (`API.md §11`), `publication.snapshot_id`, and neutral
  descriptive availability/freshness indicators (never trust/fraud scores or government seals).
- Recursively verifies zero restricted keys appear in any serialized public response.
"""
from __future__ import annotations

from typing import Any

from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.disclosures.publication_service import build_public_profile_projection

FORBIDDEN_PUBLIC_RESPONSE_KEYS = frozenset(
    {
        "storage_key",
        "password_hash",
        "submitted_by",
        "approved_by",
        "retracted_by",
        "moderation_reason",
        "fraud_score",
        "trust_score",
        "trustworthiness_score",
        "corruption_rank",
        "source_record_id",
        "contact_email",
        "transaction_reference",
        "invoice_reference",
        "internal_note",
    }
)


def assert_no_private_fields(payload: Any, *, path: str = "root") -> None:
    """Fail closed if any restricted private key slips into a public JANVISHWAS payload."""
    if isinstance(payload, dict):
        for k, v in payload.items():
            key_lower = str(k).lower()
            if key_lower in FORBIDDEN_PUBLIC_RESPONSE_KEYS:
                raise RuntimeError(
                    f"Privacy boundary violation: forbidden key '{k}' detected at {path}"
                )
            assert_no_private_fields(v, path=f"{path}.{k}")
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            assert_no_private_fields(item, path=f"{path}[{idx}]")


def _format_period_label(start: str | None, end: str | None) -> str:
    if start and end:
        return f"{start} to {end}"
    if start:
        return f"From {start}"
    if end:
        return f"Through {end}"
    return "Reporting period not specified"


def _has_indicator(items: list[dict[str, Any]], keyword: str) -> bool:
    kw = keyword.lower()
    return any(kw in str(it.get("label", "")).lower() for it in items)


def build_enhanced_public_profile(
    snapshot: PublicSnapshot,
    items: list[PublicSnapshotItem],
) -> dict[str, Any]:
    """
    Assemble the complete, privacy-checked JANVISHWAS public profile projection
    directly from a currently `published` snapshot and its frozen items.
    """
    base = build_public_profile_projection(snapshot, items, is_preview=False)
    pub = dict(base["publication"])
    pub["snapshot_id"] = str(snapshot.id)

    period_start = pub.get("reporting_period_start")
    period_end = pub.get("reporting_period_end")
    period_label = _format_period_label(period_start, period_end)

    indicators: list[dict[str, Any]] = list(base.get("transparency_indicators", []))
    pub_date_str = (snapshot.published_at or snapshot.created_at).date().isoformat()

    # Append neutral disclosure availability / freshness descriptors when not explicitly provided
    if not _has_indicator(indicators, "funding information"):
        indicators.append(
            {
                "item_type": "disclosure_availability",
                "label": "Funding Information Availability",
                "amount_value": None,
                "text_value": (
                    "Approved funding summary items disclosed."
                    if base["funding"]
                    else "Not available in current published snapshot."
                ),
                "currency": None,
                "source_status": "NGO_SUBMITTED" if base["funding"] else "NOT_ASSESSED",
                "source_name": "JANVISHWAS Snapshot Completeness Descriptor",
                "source_date": pub_date_str,
                "source_url": None,
            }
        )

    if not _has_indicator(indicators, "expenditure information"):
        indicators.append(
            {
                "item_type": "disclosure_availability",
                "label": "Expenditure Information Availability",
                "amount_value": None,
                "text_value": (
                    "Approved expenditure summary items disclosed."
                    if base["expenditure"]
                    else "Not available in current published snapshot."
                ),
                "currency": None,
                "source_status": "NGO_SUBMITTED" if base["expenditure"] else "NOT_ASSESSED",
                "source_name": "JANVISHWAS Snapshot Completeness Descriptor",
                "source_date": pub_date_str,
                "source_url": None,
            }
        )

    if not _has_indicator(indicators, "project summar"):
        indicators.append(
            {
                "item_type": "disclosure_availability",
                "label": "Project Summaries Availability",
                "amount_value": None,
                "text_value": (
                    f"{len(base['projects'])} approved project summary item(s) published."
                    if base["projects"]
                    else "Not available in current published snapshot."
                ),
                "currency": None,
                "source_status": "NGO_SUBMITTED" if base["projects"] else "NOT_ASSESSED",
                "source_name": "JANVISHWAS Snapshot Completeness Descriptor",
                "source_date": pub_date_str,
                "source_url": None,
            }
        )

    has_fcra = any(
        it.get("item_type") == "fcra_reference"
        or "fcra" in str(it.get("label", "")).lower()
        for it in (list(base.get("registrations", [])) + indicators)
    )
    if not has_fcra:
        indicators.append(
            {
                "item_type": "disclosure_availability",
                "label": "FCRA Information Status",
                "amount_value": None,
                "text_value": "FCRA information not assessed in this disclosure; absence does not imply non-compliance.",
                "currency": None,
                "source_status": "NOT_ASSESSED",
                "source_name": "JANVISHWAS Snapshot Completeness Descriptor",
                "source_date": pub_date_str,
                "source_url": None,
            }
        )

    projection = {
        "organization": base["organization"],
        "publication": pub,
        "reporting_period": {
            "start_date": period_start,
            "end_date": period_end,
            "label": period_label,
        },
        "funding": base["funding"],
        "expenditure": base["expenditure"],
        "projects": base["projects"],
        "transparency_indicators": indicators,
        "registrations": base.get("registrations", []),
        "sources": base.get("sources", []),
    }
    assert_no_private_fields(projection)
    return projection
