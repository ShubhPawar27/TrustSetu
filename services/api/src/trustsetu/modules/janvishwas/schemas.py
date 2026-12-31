"""
Strict Public JANVISHWAS Response Schemas — TrustSetu360 × JANVISHWAS (Phase 13, API.md §11).
Explicit allowlisted DTOs prevent accidental leakage of private ledger, document, or moderation fields.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PublicNgoSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: str
    public_name: str
    public_state: str
    public_district: str
    public_sector: str
    public_description: str | None = None
    published_at: str
    reporting_period_start: str | None = None
    reporting_period_end: str | None = None
    financial_year: str | None = None
    funding_category: str | None = None
    data_origin: str | None = None


class PublicSearchMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int
    page_size: int
    total: int
    total_pages: int
    filters_applied: dict[str, str | None] = Field(default_factory=dict)
    sort: str = "recent"


class PublicSearchResponse(BaseModel):
    data: list[PublicNgoSummary]
    meta: PublicSearchMeta
    request_id: str


class PublicFacetsData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    published_ngos_count: int
    states: list[str]
    sectors: list[str]
    districts_by_state: dict[str, list[str]]
    financial_years: list[str] = Field(default_factory=list)
    funding_types: list[str] = Field(default_factory=list)


class PublicFacetsResponse(BaseModel):
    data: PublicFacetsData
    request_id: str


class SnapshotItemDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_type: str
    label: str
    amount_value: str | None = None
    text_value: str | None = None
    currency: str | None = None
    source_status: str
    source_name: str
    source_date: str
    source_url: str | None = None


class PublicReportingPeriod(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_date: str | None = None
    end_date: str | None = None
    label: str


class PublicNgoDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization: dict[str, Any]
    publication: dict[str, Any]
    reporting_period: PublicReportingPeriod
    funding: list[SnapshotItemDto]
    expenditure: list[SnapshotItemDto]
    projects: list[SnapshotItemDto]
    transparency_indicators: list[SnapshotItemDto]
    registrations: list[SnapshotItemDto] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)


class PublicDetailResponse(BaseModel):
    data: PublicNgoDetail
    request_id: str
