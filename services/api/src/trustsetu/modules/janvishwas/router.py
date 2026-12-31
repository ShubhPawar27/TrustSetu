"""
JANVISHWAS Public Portal Router — Anonymous Read-Only Citizen Endpoints (API.md §11).

Guarantees:
- Never exposes draft, submitted, returned, superseded, or retracted snapshots.
- Never queries private financial, document, or review tables.
- Enforces configurable rate limits, bounded pagination, and post-commit cache invalidation.
"""
from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.database import get_db
from trustsetu.modules.janvishwas.repository import get_published_analytics
from trustsetu.modules.janvishwas.schemas import (
    PublicDetailResponse,
    PublicFacetsResponse,
    PublicSearchResponse,
)
from trustsetu.modules.janvishwas.search import validate_and_normalize_search_params
from trustsetu.modules.janvishwas.service import (
    enforce_public_rate_limit,
    get_public_facets_response,
    get_public_profile_response,
    get_public_search_response,
)

router = APIRouter(tags=["Public JANVISHWAS"])


@router.get("/public/ngos", response_model=PublicSearchResponse)
async def search_public_ngos(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    search: str | None = Query(None, description="Search by approved NGO name"),
    state: str | None = Query(None, description="Filter by state"),
    district: str | None = Query(None, description="Filter by district"),
    sector: str | None = Query(None, description="Filter by sector"),
    financial_year: str | None = Query(None, description="Filter by Indian financial year (e.g. 2024-25)"),
    funding_type: str | None = Query(None, description="Filter by funding category"),
    sort: str = Query("recent", description="Sort order: 'recent' or 'name_asc'"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Page size (max 100)"),
) -> PublicSearchResponse:
    """
    Search and filter approved published NGO transparency profiles.
    Draft, submitted, returned, superseded, retracted, and synthetic demo records never appear.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    params = validate_and_normalize_search_params(
        search=search,
        state=state,
        district=district,
        sector=sector,
        page=page,
        page_size=page_size,
        sort=sort,
        financial_year=financial_year,
        funding_type=funding_type,
    )
    return await get_public_search_response(
        db, request=request, response=response, params=params, request_id=request_id
    )


@router.get("/public/analytics")
async def get_public_portal_analytics(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, object]:
    """Return aggregate geographic, sector, and currency-separated totals strictly from approved disclosures."""
    enforce_public_rate_limit(request, bucket="search")
    request_id = getattr(request.state, "request_id", "unknown")
    data = await get_published_analytics(db)
    return {"data": data, "request_id": request_id}


@router.get("/public/ngos/facets", response_model=PublicFacetsResponse)
async def get_public_ngo_facets(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicFacetsResponse:
    """
    Return distinct states, districts, sectors, and total count derived strictly
    from currently `published` JANVISHWAS snapshots.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    return await get_public_facets_response(
        db, request=request, response=response, request_id=request_id
    )


@router.get("/public/ngos/{organization_id}", response_model=PublicDetailResponse)
async def get_public_ngo_profile(
    organization_id: UUID,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicDetailResponse:
    """
    Get full current published transparency profile for an NGO.
    Returns HTTP 404 for unpublished, retracted, or unknown organizations.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    return await get_public_profile_response(
        db,
        organization_id=organization_id,
        request=request,
        response=response,
        request_id=request_id,
    )
