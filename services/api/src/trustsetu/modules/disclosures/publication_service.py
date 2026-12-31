"""
Authoritative Public Snapshot Projection, Atomic Approval, Return & Retraction Service —
TrustSetu360 × JANVISHWAS (Phase 12).

Guarantees:
- Identical public projection shared across NGO Preview, Moderator Preview, and Public JANVISHWAS API.
- Organization-level row lock + target snapshot lock during approval/retraction prevents concurrent double publication.
- Atomic supersession of previous published snapshot -> approval of new snapshot -> audit events -> commit -> post-commit cache invalidation.
- Rollback leaves any prior published snapshot completely intact.
"""
from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import get_settings
from trustsetu.core.errors import not_found, state_conflict, validation_error
from trustsetu.models.identity import Organization
from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.disclosures.cache_invalidation import invalidate_public_profile_cache
from trustsetu.modules.disclosures.provenance import resolve_and_validate_source_provenance
from trustsetu.modules.disclosures.public_field_policy import assert_safe_public_texts
from trustsetu.modules.disclosures.state_machine import validate_disclosure_transition
from trustsetu.modules.disclosures.validation import (
    evaluate_snapshot_privacy_checks,
    validate_financial_item_consistency,
    validate_reporting_period_bounds,
)


def _item_to_public_dict(item: PublicSnapshotItem) -> dict[str, Any]:
    return {
        "item_type": item.item_type,
        "label": item.label,
        "amount_value": f"{item.amount_value:.2f}" if item.amount_value is not None else None,
        "text_value": item.text_value,
        "currency": item.currency,
        "source_status": item.public_source_status,
        "source_name": item.public_source_name,
        "source_date": item.public_source_date.isoformat(),
        "source_url": item.public_source_url,
    }


def build_public_profile_projection(
    snapshot: PublicSnapshot,
    items: list[PublicSnapshotItem],
    *,
    is_preview: bool = False,
) -> dict[str, Any]:
    """
    Single authoritative read-model projection shared by NGO Preview, Moderator Preview,
    and anonymous JANVISHWAS public endpoints.
    Never queries private ledger tables and never includes storage_key or internal notes.
    """
    funding: list[dict[str, Any]] = []
    expenditure: list[dict[str, Any]] = []
    projects: list[dict[str, Any]] = []
    transparency_indicators: list[dict[str, Any]] = []
    registrations: list[dict[str, Any]] = []
    sources_seen: dict[tuple[str, str, str, str | None], dict[str, Any]] = {}

    for item in items:
        dto = _item_to_public_dict(item)
        if item.item_type in ("funding_award", "funding_receipt"):
            funding.append(dto)
        elif item.item_type in ("expenditure_total", "expenditure_category"):
            expenditure.append(dto)
        elif item.item_type == "project_summary":
            projects.append(dto)
        elif item.item_type in ("registration_reference", "fcra_reference"):
            registrations.append(dto)
            transparency_indicators.append(dto)
        else:
            transparency_indicators.append(dto)

        s_key = (
            item.public_source_name,
            item.public_source_status,
            item.public_source_date.isoformat(),
            item.public_source_url,
        )
        if s_key not in sources_seen:
            sources_seen[s_key] = {
                "source_name": item.public_source_name,
                "source_status": item.public_source_status,
                "source_date": item.public_source_date.isoformat(),
                "source_url": item.public_source_url,
            }

    pub_info: dict[str, Any] = {
        "version_number": snapshot.version_number,
        "published_at": snapshot.published_at.isoformat() if snapshot.published_at else "",
        "reporting_period_start": (
            snapshot.reporting_period_start.isoformat() if snapshot.reporting_period_start else None
        ),
        "reporting_period_end": (
            snapshot.reporting_period_end.isoformat() if snapshot.reporting_period_end else None
        ),
    }
    if is_preview:
        pub_info["status"] = snapshot.status
        pub_info["submitted_at"] = snapshot.submitted_at.isoformat() if snapshot.submitted_at else None

    return {
        "organization": {
            "id": str(snapshot.organization_id),
            "public_name": snapshot.public_name,
            "public_state": snapshot.public_state,
            "public_district": snapshot.public_district,
            "public_sector": snapshot.public_sector,
            "public_description": snapshot.public_description,
        },
        "publication": pub_info,
        "funding": funding,
        "expenditure": expenditure,
        "projects": projects,
        "transparency_indicators": transparency_indicators,
        "registrations": registrations,
        "sources": list(sources_seen.values()),
    }


async def _revalidate_snapshot_for_release(
    db: AsyncSession,
    snapshot: PublicSnapshot,
    items: list[PublicSnapshotItem],
) -> None:
    """
    Re-run allowlist, reporting period, privacy checks, source provenance, and
    financial consistency checks before submission or approval.
    """
    validate_reporting_period_bounds(snapshot.reporting_period_start, snapshot.reporting_period_end)
    assert_safe_public_texts(
        {
            "public_name": snapshot.public_name,
            "public_state": snapshot.public_state,
            "public_district": snapshot.public_district,
            "public_sector": snapshot.public_sector,
            "public_description": snapshot.public_description,
        }
    )

    if not items:
        raise validation_error(
            [
                {
                    "field": "items",
                    "code": "EMPTY_DISCLOSURE",
                    "message": "A disclosure must include at least one sourced public fact before submission or publication.",
                }
            ]
        )

    checks = evaluate_snapshot_privacy_checks(snapshot, items)
    failed = [c for c in checks if not c["passed"]]
    if failed:
        raise validation_error(
            [
                {
                    "field": "privacy_checks",
                    "code": c["check_id"],
                    "message": "; ".join(c["details"]) or c["label"],
                }
                for c in failed
            ]
        )

    for item in items:
        assert_safe_public_texts(
            {
                "label": item.label,
                "text_value": item.text_value,
                "public_source_name": item.public_source_name,
            }
        )
        frozen = await resolve_and_validate_source_provenance(
            db,
            organization_id=snapshot.organization_id,
            source_record_id=item.source_record_id,
            item_type=item.item_type,
            requested_source_name=item.public_source_name,
            requested_source_status=item.public_source_status,
            requested_source_url=item.public_source_url,
            snapshot_period_start=snapshot.reporting_period_start,
            snapshot_period_end=snapshot.reporting_period_end,
        )
        # Keep frozen source metadata aligned if still valid
        item.public_source_status = frozen.public_source_status
        item.public_source_date = frozen.public_source_date
        item.public_source_url = frozen.public_source_url

        if item.amount_value is not None:
            await validate_financial_item_consistency(
                db,
                organization_id=snapshot.organization_id,
                snapshot=snapshot,
                item_type=item.item_type,
                amount_value=Decimal(item.amount_value),
                source_status=item.public_source_status,
                label=item.label,
            )


async def approve_and_publish_snapshot(
    db: AsyncSession,
    *,
    snapshot_id: UUID,
    actor_user_id: UUID,
    expected_version: int | None,
    confirm: bool,
    request_id: str,
) -> PublicSnapshot:
    """
    Atomically approve a submitted disclosure:
    - Locks target snapshot + organization row to serialize concurrent approvals
    - Revalidates all public fields, reporting periods, privacy checks, provenance, and financials
    - Supersedes previous published snapshot (if any) BEFORE marking new snapshot published
    - Writes immutable audit events
    - Invalidates public caches ONLY after commit succeeds
    """
    if not confirm:
        raise validation_error(
            [{"field": "confirm", "code": "CONFIRMATION_REQUIRED", "message": "Explicit confirmation is required to approve publication."}]
        )

    target = (
        await db.execute(
            select(PublicSnapshot)
            .where(PublicSnapshot.id == snapshot_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if target is None or target.status == "draft":
        raise not_found("Disclosure snapshot")

    org_id = target.organization_id
    # Bind transaction-local org RLS context for internal source & financial validation
    await db.execute(
        text("SELECT set_config('app.current_org_id', :oid, true)"),
        {"oid": str(org_id)},
    )
    # Serialize concurrent publications for the same NGO
    await db.execute(
        select(Organization.id).where(Organization.id == org_id).with_for_update()
    )

    if expected_version is not None and target.version != expected_version:
        raise state_conflict(
            f"Disclosure snapshot modified concurrently (expected version {expected_version}, "
            f"current version {target.version})."
        )

    if get_settings().APP_ENV == "production" and target.environment_scope == "synthetic_demo":
        raise state_conflict(
            "Synthetic demonstration snapshots cannot be approved or published in production."
        )

    spec, _ = validate_disclosure_transition(
        current_status=target.status,
        action="approve",
        actor_role="PUBLICATION_MODERATOR",
    )

    items = list(
        (
            await db.execute(
                select(PublicSnapshotItem)
                .where(
                    PublicSnapshotItem.organization_id == org_id,
                    PublicSnapshotItem.snapshot_id == target.id,
                )
                .order_by(PublicSnapshotItem.created_at.asc(), PublicSnapshotItem.id.asc())
            )
        ).scalars().all()
    )

    await _revalidate_snapshot_for_release(db, target, items)

    now = datetime.now(tz=UTC)
    previous_pub = (
        await db.execute(
            select(PublicSnapshot)
            .where(
                PublicSnapshot.organization_id == org_id,
                PublicSnapshot.status == "published",
                PublicSnapshot.id != target.id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()

    try:
        superseded_id: str | None = None
        superseded_ver: int | None = None
        if previous_pub is not None:
            previous_pub.status = "superseded"
            previous_pub.version = previous_pub.version + 1
            previous_pub.updated_at = now
            superseded_id = str(previous_pub.id)
            superseded_ver = previous_pub.version_number
            # Flush supersession first so partial unique index (status='published') allows new row
            await db.flush()

            await record_audit_event(
                db,
                event_type="disclosure.superseded",
                entity_type="public_snapshot",
                entity_id=previous_pub.id,
                actor_user_id=actor_user_id,
                organization_id=org_id,
                change_summary={
                    "previous_status": "published",
                    "new_status": "superseded",
                    "version_number": previous_pub.version_number,
                    "superseded_by_snapshot_id": str(target.id),
                },
                request_id=request_id,
            )

        target.status = spec.target_status
        target.approved_by = actor_user_id
        target.approved_at = now
        target.published_at = now
        target.moderation_reason = None
        target.version = target.version + 1
        target.updated_at = now

        await record_audit_event(
            db,
            event_type=spec.audit_event_type,
            entity_type="public_snapshot",
            entity_id=target.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "previous_status": "submitted",
                "new_status": "published",
                "version_number": target.version_number,
                "item_count": len(items),
                "superseded_snapshot_id": superseded_id,
                "superseded_version_number": superseded_ver,
            },
            request_id=request_id,
        )
        from trustsetu.modules.integrations.notifications.service import (
            record_workflow_notification,
        )

        await record_workflow_notification(
            db,
            organization_id=org_id,
            event_type="disclosure_published",
            subject=f"JANVISHWAS disclosure v{target.version_number} published",
            payload_summary=(
                f"Disclosure snapshot v{target.version_number} approved for public display "
                f"({len(items)} items)."
            ),
            idempotency_key=f"disclosure-pub:{target.id}:v{target.version}",
            created_by=actor_user_id,
        )
        await db.flush()
        await db.commit()
    except Exception:
        from trustsetu.core.observability import get_operational_metrics

        get_operational_metrics().increment_failure("publication_failures")
        await db.rollback()
        raise

    invalidate_public_profile_cache(org_id)
    from trustsetu.modules.askjanvishwas.index_manager import get_askjanvishwas_index_manager

    get_askjanvishwas_index_manager().invalidate_organization(org_id)
    return target


async def return_submitted_snapshot(
    db: AsyncSession,
    *,
    snapshot_id: UUID,
    actor_user_id: UUID,
    reason: str,
    expected_version: int | None,
    request_id: str,
) -> PublicSnapshot:
    target = (
        await db.execute(
            select(PublicSnapshot)
            .where(PublicSnapshot.id == snapshot_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if target is None or target.status == "draft":
        raise not_found("Disclosure snapshot")

    if expected_version is not None and target.version != expected_version:
        raise state_conflict(
            f"Disclosure snapshot modified concurrently (expected version {expected_version}, "
            f"current version {target.version})."
        )

    spec, cleaned_reason = validate_disclosure_transition(
        current_status=target.status,
        action="return_for_correction",
        actor_role="PUBLICATION_MODERATOR",
        reason=reason,
    )

    now = datetime.now(tz=UTC)
    prev_status = target.status
    try:
        target.status = spec.target_status
        target.moderation_reason = cleaned_reason
        target.version = target.version + 1
        target.updated_at = now

        await record_audit_event(
            db,
            event_type=spec.audit_event_type,
            entity_type="public_snapshot",
            entity_id=target.id,
            actor_user_id=actor_user_id,
            organization_id=target.organization_id,
            change_summary={
                "previous_status": prev_status,
                "new_status": "returned",
                "version_number": target.version_number,
                "reason_length": len(cleaned_reason or ""),
            },
            request_id=request_id,
        )
        from trustsetu.modules.integrations.notifications.service import (
            record_workflow_notification,
        )

        await record_workflow_notification(
            db,
            organization_id=target.organization_id,
            event_type="disclosure_returned",
            subject=f"JANVISHWAS disclosure v{target.version_number} returned for revision",
            payload_summary=(
                f"Moderator returned disclosure snapshot v{target.version_number} "
                "to NGO Admin for updates."
            ),
            idempotency_key=f"disclosure-return:{target.id}:v{target.version}",
            created_by=actor_user_id,
        )
        await db.flush()
        await db.commit()
    except Exception:
        from trustsetu.core.observability import get_operational_metrics

        get_operational_metrics().increment_failure("publication_failures")
        await db.rollback()
        raise

    return target


async def retract_published_snapshot(
    db: AsyncSession,
    *,
    snapshot_id: UUID,
    actor_user_id: UUID,
    reason: str,
    expected_version: int | None,
    confirm: bool,
    request_id: str,
) -> PublicSnapshot:
    if not confirm:
        raise validation_error(
            [{"field": "confirm", "code": "CONFIRMATION_REQUIRED", "message": "Explicit confirmation is required to retract a publication."}]
        )

    target = (
        await db.execute(
            select(PublicSnapshot)
            .where(PublicSnapshot.id == snapshot_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if target is None or target.status == "draft":
        raise not_found("Disclosure snapshot")

    org_id = target.organization_id
    await db.execute(
        select(Organization.id).where(Organization.id == org_id).with_for_update()
    )

    if expected_version is not None and target.version != expected_version:
        raise state_conflict(
            f"Disclosure snapshot modified concurrently (expected version {expected_version}, "
            f"current version {target.version})."
        )

    spec, cleaned_reason = validate_disclosure_transition(
        current_status=target.status,
        action="retract",
        actor_role="PUBLICATION_MODERATOR",
        reason=reason,
    )

    now = datetime.now(tz=UTC)
    try:
        target.status = spec.target_status
        target.retracted_by = actor_user_id
        target.retracted_at = now
        target.moderation_reason = cleaned_reason
        target.version = target.version + 1
        target.updated_at = now

        await record_audit_event(
            db,
            event_type=spec.audit_event_type,
            entity_type="public_snapshot",
            entity_id=target.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "previous_status": "published",
                "new_status": "retracted",
                "version_number": target.version_number,
                "reason_length": len(cleaned_reason or ""),
            },
            request_id=request_id,
        )
        from trustsetu.modules.integrations.notifications.service import (
            record_workflow_notification,
        )

        await record_workflow_notification(
            db,
            organization_id=org_id,
            event_type="disclosure_retracted",
            subject=f"JANVISHWAS disclosure v{target.version_number} retracted",
            payload_summary=f"Disclosure snapshot v{target.version_number} has been retracted from public view.",
            idempotency_key=f"disclosure-retract:{target.id}:v{target.version}",
            created_by=actor_user_id,
        )
        await db.flush()
        await db.commit()
    except Exception:
        from trustsetu.core.observability import get_operational_metrics

        get_operational_metrics().increment_failure("publication_failures")
        await db.rollback()
        raise

    invalidate_public_profile_cache(org_id)
    from trustsetu.modules.askjanvishwas.index_manager import get_askjanvishwas_index_manager

    get_askjanvishwas_index_manager().invalidate_organization(org_id)
    return target
