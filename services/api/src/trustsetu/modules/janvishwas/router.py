"""
JANVISHWAS Public Portal Router — TrustSetu360 × JANVISHWAS.

Security contract (API.md §11, PRD.md FR-09, FR-10):
- Anonymous read-only access. No authentication required.
- Reads ONLY current published snapshots (status = 'published').
- Never queries private ledger, invoices, documents, review cases or drafts.
- Missing amounts are null, never converted to false zeros.
- Sources, verification statuses and reporting periods are preserved.
- No NGO trustworthiness or fraud score.
"""

from __future__ import annotations

import math
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.database import get_db
from trustsetu.core.errors import not_found
from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem

router = APIRouter(tags=["JANVISHWAS Public Portal"])


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class PublicNgoSummary(BaseModel):
    organization_id: str
    public_name: str
    public_state: str
    public_district: str
    public_sector: str
    public_description: str | None
    published_at: str


class PublicSearchMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class PublicSearchResponse(BaseModel):
    data: list[PublicNgoSummary]
    meta: PublicSearchMeta
    request_id: str


class SnapshotItemDto(BaseModel):
    item_type: str
    label: str
    amount_value: str | None
    text_value: str | None
    currency: str | None
    source_status: str
    source_name: str
    source_date: str


class PublicNgoDetail(BaseModel):
    organization: dict
    publication: dict
    funding: list[SnapshotItemDto]
    expenditure: list[SnapshotItemDto]
    projects: list[SnapshotItemDto]
    transparency_indicators: list[SnapshotItemDto]


class PublicDetailResponse(BaseModel):
    data: PublicNgoDetail
    request_id: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/public/ngos", response_model=PublicSearchResponse)
async def search_public_ngos(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    search: str | None = Query(None, description="Search by NGO name"),
    state: str | None = Query(None, description="Filter by state"),
    district: str | None = Query(None, description="Filter by district"),
    sector: str | None = Query(None, description="Filter by sector"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Page size"),
) -> PublicSearchResponse:
    """
    Search and filter approved published NGO transparency profiles.
    Unpublished NGOs or drafts never appear in these results.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    # Base query: published snapshots only
    base_query = select(PublicSnapshot).where(PublicSnapshot.status == "published")

    if search and search.strip():
        base_query = base_query.where(
            PublicSnapshot.public_name.ilike(f"%{search.strip()}%")
        )
    if state and state.strip():
        base_query = base_query.where(
            PublicSnapshot.public_state.ilike(f"%{state.strip()}%")
        )
    if district and district.strip():
        base_query = base_query.where(
            PublicSnapshot.public_district.ilike(f"%{district.strip()}%")
        )
    if sector and sector.strip():
        base_query = base_query.where(
            PublicSnapshot.public_sector.ilike(f"%{sector.strip()}%")
        )

    # Count total matching published records
    count_query = select(func.count()).select_from(base_query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    # Pagination
    offset = (page - 1) * page_size
    query = (
        base_query.order_by(PublicSnapshot.published_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(query)
    snapshots = result.scalars().all()

    data = [
        PublicNgoSummary(
            organization_id=str(s.organization_id),
            public_name=s.public_name,
            public_state=s.public_state,
            public_district=s.public_district,
            public_sector=s.public_sector,
            public_description=s.public_description,
            published_at=s.published_at.isoformat() if s.published_at else s.created_at.isoformat(),
        )
        for s in snapshots
    ]

    total_pages = math.ceil(total / page_size) if total > 0 else 1

    return PublicSearchResponse(
        data=data,
        meta=PublicSearchMeta(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
        ),
        request_id=request_id,
    )


@router.get("/public/ngos/{organization_id}", response_model=PublicDetailResponse)
async def get_public_ngo_profile(
    organization_id: UUID,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicDetailResponse:
    """
    Get full current published transparency profile for an NGO.
    Derived exclusively from the latest approved publication snapshot.
    """
    request_id = getattr(request.state, "request_id", "unknown")

    # Find current published snapshot for this organization
    stmt = (
        select(PublicSnapshot)
        .where(
            PublicSnapshot.organization_id == organization_id,
            PublicSnapshot.status == "published",
        )
        .order_by(PublicSnapshot.version_number.desc())
        .limit(1)
    )
    result = await db.execute(stmt)
    snapshot = result.scalar_one_or_none()

    if snapshot is None:
        raise not_found("Public NGO Profile")

    # Fetch snapshot items
    items_stmt = (
        select(PublicSnapshotItem)
        .where(PublicSnapshotItem.snapshot_id == snapshot.id)
        .order_by(PublicSnapshotItem.created_at.asc())
    )
    items_result = await db.execute(items_stmt)
    items = items_result.scalars().all()

    # Categorize items into profile sections
    funding = []
    expenditure = []
    projects = []
    transparency_indicators = []

    for item in items:
        dto = SnapshotItemDto(
            item_type=item.item_type,
            label=item.label,
            amount_value=str(item.amount_value) if item.amount_value is not None else None,
            text_value=item.text_value,
            currency=item.currency,
            source_status=item.public_source_status,
            source_name=item.public_source_name,
            source_date=item.public_source_date.isoformat(),
        )
        if item.item_type in ("funding_award", "funding_receipt"):
            funding.append(dto)
        elif item.item_type == "expenditure_total":
            expenditure.append(dto)
        elif item.item_type == "project_summary":
            projects.append(dto)
        elif item.item_type == "transparency_indicator":
            transparency_indicators.append(dto)

    detail = PublicNgoDetail(
        organization={
            "id": str(snapshot.organization_id),
            "public_name": snapshot.public_name,
            "public_state": snapshot.public_state,
            "public_district": snapshot.public_district,
            "public_sector": snapshot.public_sector,
            "public_description": snapshot.public_description,
        },
        publication={
            "version_number": snapshot.version_number,
            "published_at": snapshot.published_at.isoformat() if snapshot.published_at else "",
            "reporting_period_start": snapshot.reporting_period_start.isoformat() if snapshot.reporting_period_start else None,
            "reporting_period_end": snapshot.reporting_period_end.isoformat() if snapshot.reporting_period_end else None,
        },
        funding=funding,
        expenditure=expenditure,
        projects=projects,
        transparency_indicators=transparency_indicators,
    )

    return PublicDetailResponse(data=detail, request_id=request_id)
