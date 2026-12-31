"""
Controlled Disclosure & Moderation Repository — TrustSetu360 × JANVISHWAS (Phase 12).

Provides:
- RLS context setters for NGO org scope, Moderator queue scope, and Anonymous public reads
- Zero-N+1 batched disclosure list & detail assembly
- Current-published vs proposed snapshot version diffing for moderators and NGOs
"""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.models.identity import Organization
from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.disclosures.publication_service import build_public_profile_projection
from trustsetu.modules.disclosures.schemas import (
    DisclosureDetailDto,
    DisclosureItemDto,
    DisclosureListItemDto,
)
from trustsetu.modules.disclosures.validation import evaluate_snapshot_privacy_checks


def _fmt_dt(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


async def set_org_disclosure_rls(db: AsyncSession, user_id: str, org_id: str) -> None:
    await db.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id})
    await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": org_id})
    await db.execute(text("SELECT set_config('app.current_role_scope', 'ngo', true)"))


async def set_moderation_rls(db: AsyncSession, user_id: str) -> None:
    await db.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id})
    await db.execute(text("SELECT set_config('app.current_org_id', '', true)"))
    await db.execute(text("SELECT set_config('app.current_role_scope', 'moderation', true)"))


async def set_public_rls(db: AsyncSession) -> None:
    await db.execute(text("SELECT set_config('app.current_user_id', '', true)"))
    await db.execute(text("SELECT set_config('app.current_org_id', '', true)"))
    await db.execute(text("SELECT set_config('app.current_role_scope', 'public', true)"))


def serialize_snapshot_item(item: PublicSnapshotItem) -> DisclosureItemDto:
    return DisclosureItemDto(
        id=str(item.id),
        organization_id=str(item.organization_id),
        snapshot_id=str(item.snapshot_id),
        item_type=item.item_type,
        label=item.label,
        amount_value=f"{item.amount_value:.2f}" if item.amount_value is not None else None,
        text_value=item.text_value,
        currency=item.currency,
        source_record_id=str(item.source_record_id),
        public_source_name=item.public_source_name,
        public_source_status=item.public_source_status,
        public_source_date=item.public_source_date.isoformat(),
        public_source_url=item.public_source_url,
        created_at=item.created_at.isoformat(),
    )


async def _batch_build_list_items(
    db: AsyncSession,
    snapshots: list[PublicSnapshot],
) -> list[DisclosureListItemDto]:
    if not snapshots:
        return []

    org_ids = {s.organization_id for s in snapshots}
    snap_ids = [s.id for s in snapshots]

    org_names = dict(
        (
            await db.execute(select(Organization.id, Organization.name).where(Organization.id.in_(org_ids)))
        ).all()
    )

    item_rows = (
        await db.execute(
            select(
                PublicSnapshotItem.snapshot_id,
                PublicSnapshotItem.public_source_status,
                func.count(PublicSnapshotItem.id),
            )
            .where(PublicSnapshotItem.snapshot_id.in_(snap_ids))
            .group_by(PublicSnapshotItem.snapshot_id, PublicSnapshotItem.public_source_status)
        )
    ).all()

    total_counts: dict[UUID, int] = {}
    status_counts: dict[UUID, dict[str, int]] = {}
    for sid, src_status, cnt in item_rows:
        c = int(cnt)
        total_counts[sid] = total_counts.get(sid, 0) + c
        status_counts.setdefault(sid, {})[src_status] = c

    result: list[DisclosureListItemDto] = []
    for s in snapshots:
        result.append(
            DisclosureListItemDto(
                id=str(s.id),
                organization_id=str(s.organization_id),
                organization_name=org_names.get(s.organization_id, s.public_name),
                version_number=s.version_number,
                version=s.version,
                status=s.status,
                public_name=s.public_name,
                public_state=s.public_state,
                public_district=s.public_district,
                public_sector=s.public_sector,
                reporting_period_start=(
                    s.reporting_period_start.isoformat() if s.reporting_period_start else None
                ),
                reporting_period_end=(
                    s.reporting_period_end.isoformat() if s.reporting_period_end else None
                ),
                item_count=total_counts.get(s.id, 0),
                source_completeness_summary=status_counts.get(s.id, {}),
                moderation_reason=s.moderation_reason,
                submitted_at=_fmt_dt(s.submitted_at),
                approved_at=_fmt_dt(s.approved_at),
                published_at=_fmt_dt(s.published_at),
                retracted_at=_fmt_dt(s.retracted_at),
                created_at=s.created_at.isoformat(),
                updated_at=s.updated_at.isoformat(),
            )
        )
    return result


def _build_version_comparison(
    proposed: PublicSnapshot,
    proposed_items: list[PublicSnapshotItem],
    current_pub: PublicSnapshot,
    current_items: list[PublicSnapshotItem],
) -> dict[str, Any]:
    def _key(it: PublicSnapshotItem) -> tuple[str, str]:
        return (it.item_type, it.label.strip().lower())

    cur_map = {_key(it): it for it in current_items}
    prop_map = {_key(it): it for it in proposed_items}

    added: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    changed: list[dict[str, Any]] = []
    unchanged = 0

    for k, p_it in prop_map.items():
        if k not in cur_map:
            added.append(
                {
                    "item_type": p_it.item_type,
                    "label": p_it.label,
                    "amount_value": f"{p_it.amount_value:.2f}" if p_it.amount_value is not None else None,
                    "text_value": p_it.text_value,
                    "source_status": p_it.public_source_status,
                }
            )
        else:
            c_it = cur_map[k]
            c_amt = f"{c_it.amount_value:.2f}" if c_it.amount_value is not None else None
            p_amt = f"{p_it.amount_value:.2f}" if p_it.amount_value is not None else None
            if (
                c_amt != p_amt
                or c_it.text_value != p_it.text_value
                or c_it.public_source_status != p_it.public_source_status
                or c_it.public_source_name != p_it.public_source_name
            ):
                changed.append(
                    {
                        "item_type": p_it.item_type,
                        "label": p_it.label,
                        "previous_amount": c_amt,
                        "proposed_amount": p_amt,
                        "previous_text": c_it.text_value,
                        "proposed_text": p_it.text_value,
                        "previous_source_status": c_it.public_source_status,
                        "proposed_source_status": p_it.public_source_status,
                    }
                )
            else:
                unchanged += 1

    for k, c_it in cur_map.items():
        if k not in prop_map:
            removed.append(
                {
                    "item_type": c_it.item_type,
                    "label": c_it.label,
                    "amount_value": f"{c_it.amount_value:.2f}" if c_it.amount_value is not None else None,
                    "text_value": c_it.text_value,
                }
            )

    period_changed = (
        proposed.reporting_period_start != current_pub.reporting_period_start
        or proposed.reporting_period_end != current_pub.reporting_period_end
    )
    identity_changed = (
        proposed.public_name != current_pub.public_name
        or proposed.public_state != current_pub.public_state
        or proposed.public_district != current_pub.public_district
        or proposed.public_sector != current_pub.public_sector
        or proposed.public_description != current_pub.public_description
    )

    return {
        "current_published_snapshot_id": str(current_pub.id),
        "current_published_version_number": current_pub.version_number,
        "current_published_at": _fmt_dt(current_pub.published_at),
        "period_changed": period_changed,
        "identity_changed": identity_changed,
        "added_items": added,
        "changed_items": changed,
        "removed_items": removed,
        "unchanged_count": unchanged,
    }


def _available_actions_for_snapshot(status: str, actor_kind: str) -> list[str]:
    if actor_kind == "NGO_ADMIN":
        if status in ("draft", "returned"):
            return ["edit_draft", "manage_items", "submit"]
        return []
    if actor_kind == "PUBLICATION_MODERATOR":
        if status == "submitted":
            return ["approve", "return_for_correction"]
        if status == "published":
            return ["retract"]
        return []
    return []


async def get_disclosure_detail_dto(
    db: AsyncSession,
    snapshot: PublicSnapshot,
    *,
    actor_kind: str,
) -> DisclosureDetailDto:
    base_list = await _batch_build_list_items(db, [snapshot])
    base = base_list[0]

    items = list(
        (
            await db.execute(
                select(PublicSnapshotItem)
                .where(
                    PublicSnapshotItem.organization_id == snapshot.organization_id,
                    PublicSnapshotItem.snapshot_id == snapshot.id,
                )
                .order_by(PublicSnapshotItem.created_at.asc(), PublicSnapshotItem.id.asc())
            )
        ).scalars().all()
    )

    preview = build_public_profile_projection(snapshot, items, is_preview=True)
    checks = evaluate_snapshot_privacy_checks(snapshot, items)

    comparison: dict[str, Any] | None = None
    if snapshot.status in ("draft", "submitted", "returned"):
        current_pub = (
            await db.execute(
                select(PublicSnapshot)
                .where(
                    PublicSnapshot.organization_id == snapshot.organization_id,
                    PublicSnapshot.status == "published",
                    PublicSnapshot.id != snapshot.id,
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if current_pub is not None:
            cur_items = list(
                (
                    await db.execute(
                        select(PublicSnapshotItem)
                        .where(
                            PublicSnapshotItem.organization_id == current_pub.organization_id,
                            PublicSnapshotItem.snapshot_id == current_pub.id,
                        )
                        .order_by(PublicSnapshotItem.created_at.asc(), PublicSnapshotItem.id.asc())
                    )
                ).scalars().all()
            )
            comparison = _build_version_comparison(snapshot, items, current_pub, cur_items)

    return DisclosureDetailDto(
        **base.model_dump(),
        public_description=snapshot.public_description,
        submitted_by=str(snapshot.submitted_by) if snapshot.submitted_by else None,
        approved_by=str(snapshot.approved_by) if snapshot.approved_by else None,
        retracted_by=str(snapshot.retracted_by) if snapshot.retracted_by else None,
        items=[serialize_snapshot_item(it) for it in items],
        public_preview=preview,
        privacy_checks=checks,
        current_published_comparison=comparison,
        available_actions=_available_actions_for_snapshot(snapshot.status, actor_kind),
    )


async def get_org_disclosures_list(
    db: AsyncSession,
    *,
    org_id: UUID,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[DisclosureListItemDto], int]:
    stmt = select(PublicSnapshot).where(PublicSnapshot.organization_id == org_id)
    if status_filter:
        stmt = stmt.where(PublicSnapshot.status == status_filter)

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one())
    offset = (page - 1) * page_size
    rows = list(
        (
            await db.execute(
                stmt.order_by(PublicSnapshot.version_number.desc(), PublicSnapshot.created_at.desc())
                .offset(offset)
                .limit(page_size)
            )
        ).scalars().all()
    )
    return await _batch_build_list_items(db, rows), total


async def get_moderator_queue(
    db: AsyncSession,
    *,
    status_filter: str | None = None,
    organization_id: UUID | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[DisclosureListItemDto], int, dict[str, int]]:
    """
    Moderator queue: excludes unsubmitted 'draft' snapshots; includes DB status counts.
    Never queries private ledger tables or private evidence blobs.
    """
    counts_rows = (
        await db.execute(
            select(PublicSnapshot.status, func.count(PublicSnapshot.id))
            .where(PublicSnapshot.status != "draft")
            .group_by(PublicSnapshot.status)
        )
    ).all()
    queue_counts = {
        "submitted": 0,
        "returned": 0,
        "published": 0,
        "superseded": 0,
        "retracted": 0,
    }
    for st, cnt in counts_rows:
        queue_counts[st] = int(cnt)

    stmt = select(PublicSnapshot).where(PublicSnapshot.status != "draft")
    if status_filter:
        stmt = stmt.where(PublicSnapshot.status == status_filter)
    if organization_id is not None:
        stmt = stmt.where(PublicSnapshot.organization_id == organization_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                PublicSnapshot.public_name.ilike(term),
                PublicSnapshot.public_state.ilike(term),
                PublicSnapshot.public_district.ilike(term),
                PublicSnapshot.public_sector.ilike(term),
            )
        )

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one())
    offset = (page - 1) * page_size
    rows = list(
        (
            await db.execute(
                stmt.order_by(
                    PublicSnapshot.submitted_at.desc().nulls_last(),
                    PublicSnapshot.updated_at.desc(),
                )
                .offset(offset)
                .limit(page_size)
            )
        ).scalars().all()
    )
    return await _batch_build_list_items(db, rows), total, queue_counts
