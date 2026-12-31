"""
Public JANVISHWAS Service — Rate Limiting, Caching, Search & Profile Assembly (Phase 13).
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
from uuid import UUID

from fastapi import Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.config import get_settings
from trustsetu.core.errors import AppError, not_found
from trustsetu.modules.disclosures.cache_invalidation import (
    get_public_snapshot_cache,
    set_private_no_store_headers,
    set_public_cache_headers,
)
from trustsetu.modules.janvishwas.public_projection import (
    assert_no_private_fields,
    build_enhanced_public_profile,
)
from trustsetu.modules.janvishwas.repository import (
    get_published_facets,
    get_published_snapshot_and_items,
    search_published_snapshots,
)
from trustsetu.modules.janvishwas.schemas import (
    PublicDetailResponse,
    PublicFacetsData,
    PublicFacetsResponse,
    PublicNgoDetail,
    PublicNgoSummary,
    PublicSearchMeta,
    PublicSearchResponse,
)
from trustsetu.modules.janvishwas.search import PublicSearchParams

_PUBLIC_WINDOW_SECONDS = 60.0
_PUBLIC_SEARCH_TIMESTAMPS: dict[str, list[float]] = defaultdict(list)
_PUBLIC_DETAIL_TIMESTAMPS: dict[str, list[float]] = defaultdict(list)


def reset_public_rate_limiters() -> None:
    """Clear in-memory sliding-window buckets (used by automated tests)."""
    _PUBLIC_SEARCH_TIMESTAMPS.clear()
    _PUBLIC_DETAIL_TIMESTAMPS.clear()


def resolve_client_ip(request: Request) -> str:
    """
    Identify client IP conservatively. Never trust arbitrary X-Forwarded-For headers
    unless TRUST_PROXY_HEADERS=true is explicitly approved in environment config.
    """
    settings = get_settings()
    if settings.TRUST_PROXY_HEADERS:
        xff = request.headers.get("X-Forwarded-For")
        if xff:
            first_hop = xff.split(",")[0].strip()
            if first_hop:
                return first_hop
    if request.client and request.client.host:
        return request.client.host
    return "unknown-client"


def enforce_public_rate_limit(request: Request, *, bucket: str) -> None:
    """
    Enforce provisional configurable per-IP sliding-window limits (D-15 / API.md §13).
    Raises 429 RATE_LIMITED with Retry-After header when exceeded.
    """
    settings = get_settings()
    limit = (
        settings.PUBLIC_SEARCH_RATE_LIMIT_PER_MIN
        if bucket == "search"
        else settings.PUBLIC_DETAIL_RATE_LIMIT_PER_MIN
    )
    store = _PUBLIC_SEARCH_TIMESTAMPS if bucket == "search" else _PUBLIC_DETAIL_TIMESTAMPS
    client_ip = resolve_client_ip(request)
    now = time.monotonic()
    cutoff = now - _PUBLIC_WINDOW_SECONDS
    recent = [ts for ts in store[client_ip] if ts > cutoff]

    if len(recent) >= limit:
        store[client_ip] = recent
        oldest = min(recent) if recent else now
        retry_after = max(1, math.ceil(_PUBLIC_WINDOW_SECONDS - (now - oldest)))
        raise AppError(
            status_code=429,
            code="RATE_LIMITED",
            message="Public portal request limit reached. Please retry after a short pause.",
            headers={"Retry-After": str(retry_after)},
        )

    recent.append(now)
    store[client_ip] = recent


async def get_public_search_response(
    db: AsyncSession,
    *,
    request: Request,
    response: Response,
    params: PublicSearchParams,
    request_id: str,
) -> PublicSearchResponse:
    enforce_public_rate_limit(request, bucket="search")
    cache = get_public_snapshot_cache()
    cache_key = params.cache_key()

    cached = cache.get_search(cache_key)
    if cached is not None:
        set_public_cache_headers(response)
        return PublicSearchResponse(
            data=[PublicNgoSummary(**row) for row in cached["data"]],
            meta=PublicSearchMeta(**cached["meta"]),
            request_id=request_id,
        )

    snapshots, total = await search_published_snapshots(db, params)
    data = [
        PublicNgoSummary(
            organization_id=str(s.organization_id),
            public_name=s.public_name,
            public_state=s.public_state,
            public_district=s.public_district,
            public_sector=s.public_sector,
            public_description=s.public_description,
            published_at=(s.published_at or s.created_at).isoformat(),
            reporting_period_start=(
                s.reporting_period_start.isoformat() if s.reporting_period_start else None
            ),
            reporting_period_end=(
                s.reporting_period_end.isoformat() if s.reporting_period_end else None
            ),
            financial_year=getattr(s, "financial_year", None),
            funding_category=getattr(s, "funding_category", None),
            data_origin=getattr(s, "data_origin", "NGO_SUBMITTED"),
        )
        for s in snapshots
    ]
    total_pages = math.ceil(total / params.page_size) if total > 0 else 1
    meta = PublicSearchMeta(
        page=params.page,
        page_size=params.page_size,
        total=total,
        total_pages=total_pages,
        filters_applied=params.filters_applied(),
        sort=params.sort,
    )
    payload_dict = {
        "data": [item.model_dump() for item in data],
        "meta": meta.model_dump(),
    }
    assert_no_private_fields(payload_dict)
    cache.set_search(cache_key, payload_dict)
    set_public_cache_headers(response)
    return PublicSearchResponse(data=data, meta=meta, request_id=request_id)


async def get_public_facets_response(
    db: AsyncSession,
    *,
    request: Request,
    response: Response,
    request_id: str,
) -> PublicFacetsResponse:
    enforce_public_rate_limit(request, bucket="search")
    cache = get_public_snapshot_cache()
    facets_key = ("__facets__",)
    cached = cache.get_search(facets_key)
    if cached is not None:
        set_public_cache_headers(response)
        return PublicFacetsResponse(data=PublicFacetsData(**cached), request_id=request_id)

    count, states, sectors, districts_by_state, financial_years, funding_types = await get_published_facets(db)
    facets = PublicFacetsData(
        published_ngos_count=count,
        states=states,
        sectors=sectors,
        districts_by_state=districts_by_state,
        financial_years=financial_years,
        funding_types=funding_types,
    )
    cache.set_search(facets_key, facets.model_dump())
    set_public_cache_headers(response)
    return PublicFacetsResponse(data=facets, request_id=request_id)


async def get_public_profile_response(
    db: AsyncSession,
    *,
    organization_id: UUID,
    request: Request,
    response: Response,
    request_id: str,
) -> PublicDetailResponse:
    enforce_public_rate_limit(request, bucket="detail")
    cache = get_public_snapshot_cache()
    cached = cache.get_profile(str(organization_id))
    if cached is not None:
        cached_detail, etag = cached
        set_public_cache_headers(response, etag=etag)
        return PublicDetailResponse(
            data=PublicNgoDetail(**cached_detail), request_id=request_id
        )

    snapshot, items = await get_published_snapshot_and_items(db, organization_id)
    if snapshot is None:
        set_private_no_store_headers(response)
        raise not_found("Public NGO Profile")

    projection = build_enhanced_public_profile(snapshot, items)
    etag = f'"pub-{snapshot.organization_id}-v{snapshot.version_number}-g{cache.generation}"'
    cache.set_profile(str(organization_id), projection, etag)
    set_public_cache_headers(response, etag=etag)
    return PublicDetailResponse(data=PublicNgoDetail(**projection), request_id=request_id)
