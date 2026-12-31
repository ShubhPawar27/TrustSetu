"""
Public JANVISHWAS Search Parameter Normalization & Validation (Phase 13).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from trustsetu.core.errors import validation_error

MAX_SEARCH_LEN = 120
MAX_FILTER_LEN = 100
MAX_PAGE = 1000
ALLOWED_SORT_MODES = frozenset({"recent", "name_asc"})


def escape_ilike_term(value: str) -> str:
    """Escape SQL LIKE/ILIKE metacharacters so user input cannot broaden wildcard scans."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _normalize_optional_text(raw: str | None, *, field: str, max_len: int) -> str | None:
    if raw is None:
        return None
    if "\x00" in raw:
        raise validation_error(
            [{"field": field, "code": "INVALID_INPUT", "message": "Null bytes are not permitted."}]
        )
    collapsed = " ".join(raw.strip().split())
    if not collapsed:
        return None
    if len(collapsed) > max_len:
        raise validation_error(
            [
                {
                    "field": field,
                    "code": "MAX_LENGTH_EXCEEDED",
                    "message": f"{field} must not exceed {max_len} characters.",
                }
            ]
        )
    return collapsed


@dataclass(frozen=True)
class PublicSearchParams:
    search: str | None
    state: str | None
    district: str | None
    sector: str | None
    page: int
    page_size: int
    sort: str
    financial_year: str | None = None
    funding_type: str | None = None

    def cache_key(self) -> tuple[Any, ...]:
        return (
            self.search.lower() if self.search else None,
            self.state.lower() if self.state else None,
            self.district.lower() if self.district else None,
            self.sector.lower() if self.sector else None,
            self.financial_year.lower() if self.financial_year else None,
            self.funding_type.lower() if self.funding_type else None,
            self.page,
            self.page_size,
            self.sort,
        )

    def filters_applied(self) -> dict[str, str | None]:
        return {
            "search": self.search,
            "state": self.state,
            "district": self.district,
            "sector": self.sector,
            "financial_year": self.financial_year,
            "funding_type": self.funding_type,
        }


def validate_and_normalize_search_params(
    *,
    search: str | None,
    state: str | None,
    district: str | None,
    sector: str | None,
    page: int,
    page_size: int,
    sort: str = "recent",
    financial_year: str | None = None,
    funding_type: str | None = None,
) -> PublicSearchParams:
    if page < 1 or page > MAX_PAGE:
        raise validation_error(
            [
                {
                    "field": "page",
                    "code": "INVALID_PAGE",
                    "message": f"page must be between 1 and {MAX_PAGE}.",
                }
            ]
        )
    if sort not in ALLOWED_SORT_MODES:
        raise validation_error(
            [
                {
                    "field": "sort",
                    "code": "INVALID_SORT",
                    "message": "sort must be 'recent' or 'name_asc'.",
                }
            ]
        )

    return PublicSearchParams(
        search=_normalize_optional_text(search, field="search", max_len=MAX_SEARCH_LEN),
        state=_normalize_optional_text(state, field="state", max_len=MAX_FILTER_LEN),
        district=_normalize_optional_text(district, field="district", max_len=MAX_FILTER_LEN),
        sector=_normalize_optional_text(sector, field="sector", max_len=MAX_FILTER_LEN),
        financial_year=_normalize_optional_text(financial_year, field="financial_year", max_len=20),
        funding_type=_normalize_optional_text(funding_type, field="funding_type", max_len=40),
        page=page,
        page_size=page_size,
        sort=sort,
    )
