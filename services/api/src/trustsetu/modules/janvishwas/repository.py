"""
Restricted Read-Only Public JANVISHWAS Repository (Phase 13).

Strictly queries `public_snapshots WHERE status = 'published'` and frozen `public_snapshot_items`
under `app.current_role_scope = 'public'`. Never joins private financial, document, or review tables.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.disclosures.repository import set_public_rls
from trustsetu.modules.janvishwas.search import PublicSearchParams, escape_ilike_term


async def search_published_snapshots(
    db: AsyncSession,
    params: PublicSearchParams,
) -> tuple[list[PublicSnapshot], int]:
    """
    Search and paginate currently `published` public snapshots deterministically.
    Uses parameterized ILIKE queries with escaped wildcards.
    """
    await set_public_rls(db)

    base_query = select(PublicSnapshot).where(
        PublicSnapshot.status == "published",
        PublicSnapshot.environment_scope == "real_world",
    )

    if params.search:
        escaped = escape_ilike_term(params.search)
        base_query = base_query.where(
            PublicSnapshot.public_name.ilike(f"%{escaped}%", escape="\\")
        )
    if params.state:
        base_query = base_query.where(
            func.lower(PublicSnapshot.public_state) == params.state.lower()
        )
    if params.district:
        base_query = base_query.where(
            func.lower(PublicSnapshot.public_district) == params.district.lower()
        )
    if params.sector:
        base_query = base_query.where(
            func.lower(PublicSnapshot.public_sector) == params.sector.lower()
        )
    if params.financial_year:
        base_query = base_query.where(
            func.lower(PublicSnapshot.financial_year) == params.financial_year.lower()
        )
    if params.funding_type:
        base_query = base_query.where(
            func.lower(PublicSnapshot.funding_category) == params.funding_type.lower()
        )

    count_query = select(func.count()).select_from(base_query.subquery())
    total = int((await db.execute(count_query)).scalar_one())

    if total == 0:
        return [], 0

    if params.sort == "name_asc":
        order_clauses: tuple[Any, ...] = (
            PublicSnapshot.public_name.asc(),
            PublicSnapshot.published_at.desc(),
            PublicSnapshot.organization_id.asc(),
        )
    else:
        order_clauses = (
            PublicSnapshot.published_at.desc(),
            PublicSnapshot.public_name.asc(),
            PublicSnapshot.organization_id.asc(),
        )

    offset = (params.page - 1) * params.page_size
    rows = list(
        (
            await db.execute(
                base_query.order_by(*order_clauses).offset(offset).limit(params.page_size)
            )
        ).scalars().all()
    )
    return rows, total


async def get_published_facets(
    db: AsyncSession,
) -> tuple[int, list[str], list[str], dict[str, list[str]], list[str], list[str]]:
    """
    Return exact count & distinct location/sector/FY/funding-type values strictly
    across `published` non-synthetic snapshots.
    """
    await set_public_rls(db)

    rows = (
        await db.execute(
            select(
                PublicSnapshot.public_state,
                PublicSnapshot.public_district,
                PublicSnapshot.public_sector,
                PublicSnapshot.financial_year,
                PublicSnapshot.funding_category,
            ).where(
                PublicSnapshot.status == "published",
                PublicSnapshot.environment_scope == "real_world",
            )
        )
    ).all()

    states_set: set[str] = set()
    sectors_set: set[str] = set()
    districts_map: dict[str, set[str]] = {}
    fys_set: set[str] = set()
    fund_set: set[str] = set()

    for st, dist, sec, fy, fcat in rows:
        if st:
            states_set.add(st)
            if dist:
                districts_map.setdefault(st, set()).add(dist)
        if sec:
            sectors_set.add(sec)
        if fy:
            fys_set.add(fy)
        if fcat:
            fund_set.add(fcat)

    return (
        len(rows),
        sorted(states_set),
        sorted(sectors_set),
        {k: sorted(v) for k, v in sorted(districts_map.items())},
        sorted(fys_set, reverse=True),
        sorted(fund_set),
    )


async def get_published_analytics(db: AsyncSession) -> dict[str, Any]:
    """
    Aggregate geographic, sector-wise, and disclosed financial distribution strictly
    across currently published real-world snapshots (never private or synthetic data).
    """
    from decimal import Decimal

    await set_public_rls(db)
    snaps = (
        await db.execute(
            select(PublicSnapshot).where(
                PublicSnapshot.status == "published",
                PublicSnapshot.environment_scope == "real_world",
            )
        )
    ).scalars().all()
    if not snaps:
        return {
            "published_ngos": 0,
            "by_state": [],
            "by_sector": [],
            "disclosed_totals_by_currency": {},
            "last_updated_at": None,
        }

    snap_ids = [s.id for s in snaps]
    items = (
        await db.execute(
            select(PublicSnapshotItem).where(PublicSnapshotItem.snapshot_id.in_(snap_ids))
        )
    ).scalars().all()

    by_state: dict[str, int] = {}
    by_sector: dict[str, int] = {}
    latest_pub = None
    for s in snaps:
        by_state[s.public_state] = by_state.get(s.public_state, 0) + 1
        by_sector[s.public_sector] = by_sector.get(s.public_sector, 0) + 1
        pub_dt = s.published_at or s.created_at
        if latest_pub is None or pub_dt > latest_pub:
            latest_pub = pub_dt

    totals_curr: dict[str, dict[str, Decimal]] = {}
    for it in items:
        if it.amount_value is None:
            continue
        curr = (it.currency or "INR").upper()
        bucket = totals_curr.setdefault(
            curr,
            {
                "funding_award": Decimal("0.00"),
                "funding_receipt": Decimal("0.00"),
                "expenditure_total": Decimal("0.00"),
            },
        )
        if it.item_type == "funding_award":
            bucket["funding_award"] = (bucket["funding_award"] + it.amount_value).quantize(Decimal("0.01"))
        elif it.item_type == "funding_receipt":
            bucket["funding_receipt"] = (bucket["funding_receipt"] + it.amount_value).quantize(Decimal("0.01"))
        elif it.item_type in ("expenditure_total", "expenditure_category"):
            bucket["expenditure_total"] = (bucket["expenditure_total"] + it.amount_value).quantize(Decimal("0.01"))

    return {
        "published_ngos": len(snaps),
        "by_state": [{"state": k, "count": v} for k, v in sorted(by_state.items(), key=lambda x: (-x[1], x[0]))],
        "by_sector": [{"sector": k, "count": v} for k, v in sorted(by_sector.items(), key=lambda x: (-x[1], x[0]))],
        "disclosed_totals_by_currency": {
            curr: {k: f"{v:.2f}" for k, v in vals.items()}
            for curr, vals in sorted(totals_curr.items())
        },
        "last_updated_at": latest_pub.isoformat() if latest_pub else None,
    }


async def get_published_snapshot_and_items(
    db: AsyncSession,
    organization_id: UUID,
) -> tuple[PublicSnapshot | None, list[PublicSnapshotItem]]:
    """
    Fetch the single active `published` snapshot and its frozen items for an organization.
    Returns `(None, [])` for unpublished, draft, returned, superseded, or retracted NGOs.
    """
    await set_public_rls(db)

    snapshot = (
        await db.execute(
            select(PublicSnapshot)
            .where(
                PublicSnapshot.organization_id == organization_id,
                PublicSnapshot.status == "published",
                PublicSnapshot.environment_scope == "real_world",
            )
            .order_by(PublicSnapshot.version_number.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if snapshot is None:
        return None, []

    items = list(
        (
            await db.execute(
                select(PublicSnapshotItem)
                .where(
                    PublicSnapshotItem.organization_id == snapshot.organization_id,
                    PublicSnapshotItem.snapshot_id == snapshot.id,
                )
                .order_by(
                    PublicSnapshotItem.created_at.asc(),
                    PublicSnapshotItem.item_type.asc(),
                    PublicSnapshotItem.id.asc(),
                )
            )
        ).scalars().all()
    )
    return snapshot, items
