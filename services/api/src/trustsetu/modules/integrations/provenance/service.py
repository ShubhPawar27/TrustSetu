"""
External Reference Format Validation & Source Provenance Helper Service.

Preserves strict status boundaries:
- `NGO_SUBMITTED`: NGO-provided claim or registration ID.
- `EXTERNAL_SOURCE_OBSERVED`: Human/reviewer-verified external portal observation.
- `API_RETRIEVED`: Automated authorized API observation (never auto-posted into financial ledger).
- `REVIEWED_FOR_CONSISTENCY`: Reviewer consistency confirmation.
- `NOT_ASSESSED` / `NOT_APPLICABLE`: Unverified / context-specific non-applicability (e.g., BR-07 FCRA).
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Iterable
from datetime import datetime

from trustsetu.models.evidence import SourceRecord

_DARPAN_ID_PATTERN = re.compile(r"^[A-Z]{2}/\d{4}/\d{5,9}$")
_FCRA_REG_PATTERN = re.compile(r"^\d{9,12}$")
_CIN_PATTERN = re.compile(r"^[UL]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}$")


def check_external_identifier_format(provider_key: str, external_identifier: str) -> tuple[bool, str | None]:
    """
    Advisory format check for common Indian government NGO identifiers.
    Returns `(matches_standard_format, advisory_warning)`.
    Does NOT silently reject legitimate regional variants, but records clear guidance.
    """
    trimmed = external_identifier.strip().upper()
    if provider_key == "ngo_darpan" and not _DARPAN_ID_PATTERN.match(trimmed):
        return False, "NGO Darpan Unique IDs typically follow format STATE/YYYY/NNNNNN (e.g., MH/2023/0123456)."
    if provider_key == "fcra_online" and not _FCRA_REG_PATTERN.match(trimmed):
        return False, "FCRA registration numbers are typically 9 to 12 numeric digits."
    if provider_key == "mca21" and not _CIN_PATTERN.match(trimmed):
        return False, "MCA CIN identifiers typically follow the 21-character corporate identification format."
    return True, None


def create_provenance_source_record(
    *,
    organization_id: uuid.UUID,
    source_type: str,
    source_name: str,
    source_url: str | None,
    source_status: str,
    observed_at: datetime,
    reporting_period_start: datetime | None,
    reporting_period_end: datetime | None,
    notes: str | None,
    recorded_by: uuid.UUID,
    now: datetime,
    document_version_id: uuid.UUID | None = None,
) -> SourceRecord:
    return SourceRecord(
        id=uuid.uuid4(),
        organization_id=organization_id,
        source_type=source_type[:60],
        source_name=source_name[:255],
        source_url=source_url,
        document_version_id=document_version_id,
        source_status=source_status,
        observed_at=observed_at,
        reporting_period_start=reporting_period_start,
        reporting_period_end=reporting_period_end,
        notes=notes,
        recorded_by=recorded_by,
        created_at=now,
    )


def summarize_source_provenance_coverage(records: Iterable[SourceRecord]) -> dict[str, int]:
    counts: dict[str, int] = {
        "NGO_SUBMITTED": 0,
        "EXTERNAL_SOURCE_OBSERVED": 0,
        "API_RETRIEVED": 0,
        "REVIEWED_FOR_CONSISTENCY": 0,
        "NOT_ASSESSED": 0,
        "NOT_APPLICABLE": 0,
    }
    for r in records:
        if r.source_status in counts:
            counts[r.source_status] += 1
    return counts
