"""
NGO Disclosure Draft Preparation, Fact Selection, Item CRUD & Submission Service —
TrustSetu360 × JANVISHWAS (Phase 12).
"""
from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.errors import not_found, state_conflict, validation_error
from trustsetu.models.evidence import SourceRecord
from trustsetu.models.finance import Project
from trustsetu.models.identity import Organization
from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.accounting.calculations import get_organization_financial_summary
from trustsetu.modules.disclosures.provenance import resolve_and_validate_source_provenance
from trustsetu.modules.disclosures.public_field_policy import assert_safe_public_texts
from trustsetu.modules.disclosures.publication_service import _revalidate_snapshot_for_release
from trustsetu.modules.disclosures.repository import set_org_disclosure_rls
from trustsetu.modules.disclosures.schemas import (
    CreateDisclosureItemRequest,
    CreateDisclosureRequest,
    UpdateDisclosureItemRequest,
    UpdateDisclosureRequest,
)
from trustsetu.modules.disclosures.state_machine import (
    EDITABLE_STATUSES,
    validate_disclosure_transition,
)
from trustsetu.modules.disclosures.validation import (
    parse_and_validate_item_values,
    validate_financial_item_consistency,
    validate_reporting_period_bounds,
)


async def create_disclosure_draft(
    db: AsyncSession,
    *,
    org_id: UUID,
    actor_user_id: UUID,
    body: CreateDisclosureRequest,
    request_id: str,
) -> PublicSnapshot:
    await set_org_disclosure_rls(db, str(actor_user_id), str(org_id))

    org = (
        await db.execute(
            select(Organization).where(Organization.id == org_id).with_for_update()
        )
    ).scalar_one_or_none()
    if org is None:
        raise not_found("Organization")

    public_name = (body.public_name or org.name).strip()
    public_state = (body.public_state or org.state).strip()
    public_district = (body.public_district or org.district).strip()
    public_sector = (body.public_sector or org.sector).strip()
    public_description = (
        body.public_description.strip()
        if body.public_description is not None and body.public_description.strip()
        else (org.description.strip() if body.public_description is None and org.description else None)
    )

    if not public_name or not public_state or not public_district or not public_sector:
        raise validation_error(
            [{"field": "public_name", "code": "REQUIRED_FIELDS", "message": "Public name, state, district, and sector cannot be blank."}]
        )

    validate_reporting_period_bounds(body.reporting_period_start, body.reporting_period_end)
    assert_safe_public_texts(
        {
            "public_name": public_name,
            "public_state": public_state,
            "public_district": public_district,
            "public_sector": public_sector,
            "public_description": public_description,
        }
    )

    max_ver = int(
        (
            await db.execute(
                select(func.coalesce(func.max(PublicSnapshot.version_number), 0)).where(
                    PublicSnapshot.organization_id == org_id
                )
            )
        ).scalar_one()
    )
    next_version = max_ver + 1
    now = datetime.now(tz=UTC)

    snapshot = PublicSnapshot(
        id=uuid.uuid4(),
        organization_id=org_id,
        version_number=next_version,
        status="draft",
        public_name=public_name,
        public_state=public_state,
        public_district=public_district,
        public_sector=public_sector,
        public_description=public_description,
        reporting_period_start=body.reporting_period_start,
        reporting_period_end=body.reporting_period_end,
        environment_scope=org.environment_scope,
        financial_year=body.financial_year.strip() if body.financial_year else None,
        funding_category=body.funding_category.strip() if body.funding_category else None,
        version=1,
        created_at=now,
        updated_at=now,
    )
    db.add(snapshot)

    try:
        await db.flush()
        await record_audit_event(
            db,
            event_type="disclosure.draft_created",
            entity_type="public_snapshot",
            entity_id=snapshot.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "version_number": next_version,
                "status": "draft",
                "reporting_period_start": (
                    body.reporting_period_start.isoformat() if body.reporting_period_start else None
                ),
                "reporting_period_end": (
                    body.reporting_period_end.isoformat() if body.reporting_period_end else None
                ),
            },
            request_id=request_id,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return snapshot


async def update_disclosure_draft(
    db: AsyncSession,
    *,
    org_id: UUID,
    snapshot_id: UUID,
    actor_user_id: UUID,
    body: UpdateDisclosureRequest,
    request_id: str,
) -> PublicSnapshot:
    await set_org_disclosure_rls(db, str(actor_user_id), str(org_id))

    snapshot = (
        await db.execute(
            select(PublicSnapshot)
            .where(
                PublicSnapshot.organization_id == org_id,
                PublicSnapshot.id == snapshot_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if snapshot is None:
        raise not_found("Disclosure snapshot")

    if body.expected_version is not None and snapshot.version != body.expected_version:
        raise state_conflict(
            f"Disclosure modified concurrently (expected version {body.expected_version}, current {snapshot.version})."
        )

    if snapshot.status not in EDITABLE_STATUSES:
        raise state_conflict(
            f"Cannot edit disclosure snapshot in '{snapshot.status}' status. Only 'draft' or 'returned' disclosures are editable."
        )

    new_name = body.public_name.strip() if body.public_name is not None else snapshot.public_name
    new_state = body.public_state.strip() if body.public_state is not None else snapshot.public_state
    new_district = body.public_district.strip() if body.public_district is not None else snapshot.public_district
    new_sector = body.public_sector.strip() if body.public_sector is not None else snapshot.public_sector
    new_desc = (
        (body.public_description.strip() or None)
        if body.public_description is not None
        else snapshot.public_description
    )
    new_start = (
        body.reporting_period_start
        if "reporting_period_start" in body.model_fields_set
        else snapshot.reporting_period_start
    )
    new_end = (
        body.reporting_period_end
        if "reporting_period_end" in body.model_fields_set
        else snapshot.reporting_period_end
    )

    if not new_name or not new_state or not new_district or not new_sector:
        raise validation_error(
            [{"field": "public_name", "code": "REQUIRED_FIELDS", "message": "Public identity fields must not be blank."}]
        )

    validate_reporting_period_bounds(new_start, new_end)
    assert_safe_public_texts(
        {
            "public_name": new_name,
            "public_state": new_state,
            "public_district": new_district,
            "public_sector": new_sector,
            "public_description": new_desc,
        }
    )

    now = datetime.now(tz=UTC)
    try:
        snapshot.public_name = new_name
        snapshot.public_state = new_state
        snapshot.public_district = new_district
        snapshot.public_sector = new_sector
        snapshot.public_description = new_desc
        snapshot.reporting_period_start = new_start
        snapshot.reporting_period_end = new_end
        snapshot.version = snapshot.version + 1
        snapshot.updated_at = now

        await record_audit_event(
            db,
            event_type="disclosure.draft_updated",
            entity_type="public_snapshot",
            entity_id=snapshot.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "version_number": snapshot.version_number,
                "status": snapshot.status,
                "updated_fields": sorted(body.model_fields_set - {"expected_version"}),
            },
            request_id=request_id,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return snapshot


async def add_disclosure_item(
    db: AsyncSession,
    *,
    org_id: UUID,
    snapshot_id: UUID,
    actor_user_id: UUID,
    body: CreateDisclosureItemRequest,
    request_id: str,
) -> PublicSnapshotItem:
    await set_org_disclosure_rls(db, str(actor_user_id), str(org_id))

    snapshot = (
        await db.execute(
            select(PublicSnapshot)
            .where(
                PublicSnapshot.organization_id == org_id,
                PublicSnapshot.id == snapshot_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if snapshot is None:
        raise not_found("Disclosure snapshot")

    if snapshot.status not in EDITABLE_STATUSES:
        raise state_conflict(
            f"Cannot add items to disclosure in '{snapshot.status}' status."
        )

    assert_safe_public_texts({"label": body.label, "text_value": body.text_value})
    amount_dec, text_val, currency = parse_and_validate_item_values(
        item_type=body.item_type,
        raw_amount=body.amount_value,
        raw_text=body.text_value,
        raw_currency=body.currency,
    )

    frozen = await resolve_and_validate_source_provenance(
        db,
        organization_id=org_id,
        source_record_id=body.source_record_id,
        item_type=body.item_type,
        requested_source_name=body.public_source_name,
        requested_source_status=body.public_source_status,
        requested_source_url=body.public_source_url,
        snapshot_period_start=snapshot.reporting_period_start,
        snapshot_period_end=snapshot.reporting_period_end,
    )

    if amount_dec is not None:
        await validate_financial_item_consistency(
            db,
            organization_id=org_id,
            snapshot=snapshot,
            item_type=body.item_type,
            amount_value=amount_dec,
            source_status=frozen.public_source_status,
            label=body.label,
        )

    now = datetime.now(tz=UTC)
    item = PublicSnapshotItem(
        id=uuid.uuid4(),
        organization_id=org_id,
        snapshot_id=snapshot.id,
        item_type=body.item_type,
        label=body.label,
        amount_value=amount_dec,
        text_value=text_val,
        currency=currency,
        source_record_id=frozen.source_record_id,
        public_source_name=frozen.public_source_name,
        public_source_status=frozen.public_source_status,
        public_source_date=frozen.public_source_date,
        public_source_url=frozen.public_source_url,
        created_at=now,
    )
    db.add(item)

    try:
        snapshot.updated_at = now
        snapshot.version = snapshot.version + 1
        await db.flush()
        await record_audit_event(
            db,
            event_type="disclosure.item_added",
            entity_type="public_snapshot_item",
            entity_id=item.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "snapshot_id": str(snapshot.id),
                "item_type": item.item_type,
                "source_record_id": str(item.source_record_id),
                "source_status": item.public_source_status,
            },
            request_id=request_id,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return item


async def update_disclosure_item(
    db: AsyncSession,
    *,
    org_id: UUID,
    snapshot_id: UUID,
    item_id: UUID,
    actor_user_id: UUID,
    body: UpdateDisclosureItemRequest,
    request_id: str,
) -> PublicSnapshotItem:
    await set_org_disclosure_rls(db, str(actor_user_id), str(org_id))

    snapshot = (
        await db.execute(
            select(PublicSnapshot)
            .where(
                PublicSnapshot.organization_id == org_id,
                PublicSnapshot.id == snapshot_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if snapshot is None:
        raise not_found("Disclosure snapshot")

    if snapshot.status not in EDITABLE_STATUSES:
        raise state_conflict(f"Cannot modify items on snapshot in '{snapshot.status}' status.")

    item = (
        await db.execute(
            select(PublicSnapshotItem)
            .where(
                PublicSnapshotItem.organization_id == org_id,
                PublicSnapshotItem.snapshot_id == snapshot_id,
                PublicSnapshotItem.id == item_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if item is None:
        raise not_found("Disclosure item")

    new_type = body.item_type or item.item_type
    new_label = body.label.strip() if body.label is not None else item.label
    if not new_label:
        raise validation_error(
            [{"field": "label", "code": "LABEL_NONBLANK", "message": "Item label must not be blank."}]
        )

    raw_amt = (
        body.amount_value
        if "amount_value" in body.model_fields_set
        else (f"{item.amount_value:.2f}" if item.amount_value is not None else None)
    )
    raw_txt = (
        body.text_value
        if "text_value" in body.model_fields_set
        else item.text_value
    )
    raw_curr = body.currency if body.currency is not None else item.currency

    assert_safe_public_texts({"label": new_label, "text_value": raw_txt})
    amount_dec, text_val, currency = parse_and_validate_item_values(
        item_type=new_type,
        raw_amount=raw_amt,
        raw_text=raw_txt,
        raw_currency=raw_curr,
    )

    frozen = await resolve_and_validate_source_provenance(
        db,
        organization_id=org_id,
        source_record_id=body.source_record_id or item.source_record_id,
        item_type=new_type,
        requested_source_name=(
            body.public_source_name
            if "public_source_name" in body.model_fields_set
            else item.public_source_name
        ),
        requested_source_status=(
            body.public_source_status
            if "public_source_status" in body.model_fields_set
            else item.public_source_status
        ),
        requested_source_url=(
            body.public_source_url
            if "public_source_url" in body.model_fields_set
            else item.public_source_url
        ),
        snapshot_period_start=snapshot.reporting_period_start,
        snapshot_period_end=snapshot.reporting_period_end,
    )

    if amount_dec is not None:
        await validate_financial_item_consistency(
            db,
            organization_id=org_id,
            snapshot=snapshot,
            item_type=new_type,
            amount_value=amount_dec,
            source_status=frozen.public_source_status,
            label=new_label,
        )

    now = datetime.now(tz=UTC)
    try:
        item.item_type = new_type
        item.label = new_label
        item.amount_value = amount_dec
        item.text_value = text_val
        item.currency = currency
        item.source_record_id = frozen.source_record_id
        item.public_source_name = frozen.public_source_name
        item.public_source_status = frozen.public_source_status
        item.public_source_date = frozen.public_source_date
        item.public_source_url = frozen.public_source_url

        snapshot.version = snapshot.version + 1
        snapshot.updated_at = now

        await record_audit_event(
            db,
            event_type="disclosure.item_updated",
            entity_type="public_snapshot_item",
            entity_id=item.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "snapshot_id": str(snapshot.id),
                "item_type": item.item_type,
            },
            request_id=request_id,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return item


async def remove_disclosure_item(
    db: AsyncSession,
    *,
    org_id: UUID,
    snapshot_id: UUID,
    item_id: UUID,
    actor_user_id: UUID,
    request_id: str,
) -> None:
    await set_org_disclosure_rls(db, str(actor_user_id), str(org_id))

    snapshot = (
        await db.execute(
            select(PublicSnapshot)
            .where(
                PublicSnapshot.organization_id == org_id,
                PublicSnapshot.id == snapshot_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if snapshot is None:
        raise not_found("Disclosure snapshot")

    if snapshot.status not in EDITABLE_STATUSES:
        raise state_conflict(f"Cannot remove items on snapshot in '{snapshot.status}' status.")

    item = (
        await db.execute(
            select(PublicSnapshotItem)
            .where(
                PublicSnapshotItem.organization_id == org_id,
                PublicSnapshotItem.snapshot_id == snapshot_id,
                PublicSnapshotItem.id == item_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if item is None:
        raise not_found("Disclosure item")

    now = datetime.now(tz=UTC)
    try:
        removed_type = item.item_type
        await db.delete(item)
        snapshot.version = snapshot.version + 1
        snapshot.updated_at = now
        await record_audit_event(
            db,
            event_type="disclosure.item_removed",
            entity_type="public_snapshot_item",
            entity_id=item_id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "snapshot_id": str(snapshot_id),
                "item_type": removed_type,
            },
            request_id=request_id,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise


async def submit_disclosure_snapshot(
    db: AsyncSession,
    *,
    org_id: UUID,
    snapshot_id: UUID,
    actor_user_id: UUID,
    confirm: bool,
    expected_version: int | None,
    request_id: str,
) -> PublicSnapshot:
    if not confirm:
        raise validation_error(
            [{"field": "confirm", "code": "CONFIRMATION_REQUIRED", "message": "Explicit confirmation is required to submit a disclosure."}]
        )

    await set_org_disclosure_rls(db, str(actor_user_id), str(org_id))

    snapshot = (
        await db.execute(
            select(PublicSnapshot)
            .where(
                PublicSnapshot.organization_id == org_id,
                PublicSnapshot.id == snapshot_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if snapshot is None:
        raise not_found("Disclosure snapshot")

    if expected_version is not None and snapshot.version != expected_version:
        raise state_conflict(
            f"Disclosure modified concurrently (expected version {expected_version}, current {snapshot.version})."
        )

    prev_status = snapshot.status
    spec, _ = validate_disclosure_transition(
        current_status=prev_status,
        action="submit",
        actor_role="NGO_ADMIN",
    )

    items = list(
        (
            await db.execute(
                select(PublicSnapshotItem)
                .where(
                    PublicSnapshotItem.organization_id == org_id,
                    PublicSnapshotItem.snapshot_id == snapshot.id,
                )
                .order_by(PublicSnapshotItem.created_at.asc(), PublicSnapshotItem.id.asc())
            )
        ).scalars().all()
    )

    await _revalidate_snapshot_for_release(db, snapshot, items)

    now = datetime.now(tz=UTC)
    audit_event = (
        "disclosure.resubmitted" if prev_status == "returned" else spec.audit_event_type
    )
    try:
        snapshot.status = spec.target_status
        snapshot.submitted_by = actor_user_id
        snapshot.submitted_at = now
        snapshot.moderation_reason = None
        snapshot.version = snapshot.version + 1
        snapshot.updated_at = now

        await record_audit_event(
            db,
            event_type=audit_event,
            entity_type="public_snapshot",
            entity_id=snapshot.id,
            actor_user_id=actor_user_id,
            organization_id=org_id,
            change_summary={
                "previous_status": prev_status,
                "new_status": "submitted",
                "version_number": snapshot.version_number,
                "item_count": len(items),
            },
            request_id=request_id,
        )
        from trustsetu.modules.integrations.notifications.service import (
            record_workflow_notification,
        )

        await record_workflow_notification(
            db,
            organization_id=org_id,
            event_type="disclosure_submitted",
            subject=f"JANVISHWAS disclosure v{snapshot.version_number} submitted for moderation",
            payload_summary=(
                f"Disclosure snapshot v{snapshot.version_number} submitted for moderation "
                f"({len(items)} items)."
            ),
            idempotency_key=f"disclosure-submit:{snapshot.id}:v{snapshot.version}",
            created_by=actor_user_id,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    return snapshot


async def get_eligible_facts_catalog(
    db: AsyncSession,
    *,
    org_id: UUID,
    period_start: date | None = None,
    period_end: date | None = None,
) -> dict[str, Any]:
    """
    Assemble organization's verified calculation facts, project summaries, registration ref,
    and authorized SourceRecords so NGO Admins can prepare truthful disclosures.
    """
    validate_reporting_period_bounds(period_start, period_end)

    org = (
        await db.execute(select(Organization).where(Organization.id == org_id))
    ).scalar_one_or_none()
    if org is None:
        raise not_found("Organization")

    summary = await get_organization_financial_summary(
        db, org_id, start_date=period_start, end_date=period_end
    )

    projects = list(
        (
            await db.execute(
                select(Project)
                .where(Project.organization_id == org_id)
                .order_by(Project.start_date.desc())
            )
        ).scalars().all()
    )

    sources = list(
        (
            await db.execute(
                select(SourceRecord)
                .where(SourceRecord.organization_id == org_id)
                .order_by(SourceRecord.observed_at.desc())
            )
        ).scalars().all()
    )

    return {
        "organization_defaults": {
            "public_name": org.name,
            "public_state": org.state,
            "public_district": org.district,
            "public_sector": org.sector,
            "public_description": org.description,
            "registration_reference": org.registration_reference,
        },
        "financial_summary": summary,
        "projects": [
            {
                "id": str(p.id),
                "name": p.name,
                "sector": p.sector,
                "operational_area": p.operational_area,
                "status": p.status,
                "start_date": p.start_date.isoformat(),
                "end_date": p.end_date.isoformat() if p.end_date else None,
            }
            for p in projects
        ],
        "source_records": [
            {
                "id": str(s.id),
                "source_type": s.source_type,
                "source_name": s.source_name,
                "source_status": s.source_status,
                "observed_at": s.observed_at.isoformat(),
                "reporting_period_start": (
                    s.reporting_period_start.date().isoformat()
                    if s.reporting_period_start
                    else None
                ),
                "reporting_period_end": (
                    s.reporting_period_end.date().isoformat()
                    if s.reporting_period_end
                    else None
                ),
                "source_url": s.source_url,
            }
            for s in sources
        ],
    }
