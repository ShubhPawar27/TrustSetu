"""
Source Provenance Validation & Freeze Helpers — TrustSetu360 × JANVISHWAS (Phase 12).

Ensures:
- Every public snapshot item references an authorized SourceRecord in the same organization.
- NGO users cannot upgrade or inflate SourceRecord.source_status via display overrides.
- Reporting period applicability between SourceRecord and PublicSnapshot is verified.
- Approved source display metadata is frozen onto PublicSnapshotItem at creation/approval.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.errors import validation_error
from trustsetu.models.evidence import DocumentVersion, SourceRecord
from trustsetu.modules.disclosures.public_field_policy import (
    ALLOWED_PUBLIC_SOURCE_STATUSES,
    assert_safe_public_texts,
    validate_public_source_url,
)


@dataclass(frozen=True)
class FrozenSourceMetadata:
    source_record_id: UUID
    public_source_name: str
    public_source_status: str
    public_source_date: datetime
    public_source_url: str | None


async def resolve_and_validate_source_provenance(
    db: AsyncSession,
    *,
    organization_id: UUID,
    source_record_id: UUID,
    item_type: str,
    requested_source_name: str | None,
    requested_source_status: str | None,
    requested_source_url: str | None,
    snapshot_period_start: date | None,
    snapshot_period_end: date | None,
) -> FrozenSourceMetadata:
    """
    Validate same-organization SourceRecord ownership, status non-escalation,
    reporting-period overlap, and safe public URLs.
    """
    src = (
        await db.execute(
            select(SourceRecord).where(
                SourceRecord.id == source_record_id,
                SourceRecord.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if src is None:
        raise validation_error(
            [
                {
                    "field": "source_record_id",
                    "code": "SOURCE_RECORD_NOT_FOUND",
                    "message": "Referenced source record does not exist in this organization.",
                }
            ]
        )

    # Check linked DocumentVersion isn't quarantined/infected if present
    if src.document_version_id is not None:
        dv = (
            await db.execute(
                select(DocumentVersion).where(
                    DocumentVersion.organization_id == organization_id,
                    DocumentVersion.id == src.document_version_id,
                )
            )
        ).scalar_one_or_none()
        if dv is not None and (dv.processing_status == "quarantined" or dv.scan_status == "infected"):
            raise validation_error(
                [
                    {
                        "field": "source_record_id",
                        "code": "QUARANTINED_SOURCE_EVIDENCE",
                        "message": "Source record references quarantined evidence and cannot be published.",
                    }
                ]
            )

    # Check reporting-period overlap when both snapshot and source specify bounds
    if (
        snapshot_period_start is not None
        and snapshot_period_end is not None
        and src.reporting_period_start is not None
        and src.reporting_period_end is not None
    ):
        src_start = src.reporting_period_start.date()
        src_end = src.reporting_period_end.date()
        if src_end < snapshot_period_start or src_start > snapshot_period_end:
            raise validation_error(
                [
                    {
                        "field": "source_record_id",
                        "code": "SOURCE_PERIOD_MISMATCH",
                        "message": (
                            f"Source reporting period ({src_start.isoformat()} to {src_end.isoformat()}) "
                            f"does not overlap disclosure period ({snapshot_period_start.isoformat()} to {snapshot_period_end.isoformat()})."
                        ),
                    }
                ]
            )

    # Prevent inflating source verification status
    derived_status = src.source_status
    if requested_source_status is not None:
        if requested_source_status not in ALLOWED_PUBLIC_SOURCE_STATUSES:
            raise validation_error(
                [
                    {
                        "field": "public_source_status",
                        "code": "INVALID_SOURCE_STATUS",
                        "message": "Unsupported public source status.",
                    }
                ]
            )
        # Only allow NOT_APPLICABLE explicitly on fcra_reference / disclosure_availability / transparency_indicator
        # when NGO explicitly declares non-applicability; never allow NGO to upgrade NGO_SUBMITTED -> REVIEWED_FOR_CONSISTENCY
        if requested_source_status != derived_status:
            allow_na = (
                requested_source_status == "NOT_APPLICABLE"
                and item_type in ("fcra_reference", "disclosure_availability", "transparency_indicator")
            )
            if not allow_na:
                raise validation_error(
                    [
                        {
                            "field": "public_source_status",
                            "code": "SOURCE_STATUS_ESCALATION_FORBIDDEN",
                            "message": (
                                f"Cannot override authoritative source status '{derived_status}' "
                                f"to '{requested_source_status}'."
                            ),
                        }
                    ]
                )
            derived_status = "NOT_APPLICABLE"

    effective_name = (requested_source_name or src.source_name).strip()
    if not effective_name:
        raise validation_error(
            [
                {
                    "field": "public_source_name",
                    "code": "SOURCE_NAME_REQUIRED",
                    "message": "A public source name is required.",
                }
            ]
        )

    effective_url = validate_public_source_url(
        requested_source_url if requested_source_url is not None else src.source_url
    )
    assert_safe_public_texts({"public_source_name": effective_name})

    return FrozenSourceMetadata(
        source_record_id=src.id,
        public_source_name=effective_name,
        public_source_status=derived_status,
        public_source_date=src.observed_at,
        public_source_url=effective_url,
    )
