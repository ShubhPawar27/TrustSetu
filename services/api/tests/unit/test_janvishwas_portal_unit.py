"""
Unit tests for Phase 13 JANVISHWAS Public Portal:
- Search parameter normalization, length bounds, null bytes & ILIKE wildcard escaping
- Recursive privacy allowlist check (`assert_no_private_fields`)
- Public profile projection (`reporting_period`, explicit zero vs missing, neutral FCRA status)
- Client IP proxy-header safety & public sliding-window rate limiter (`429` + `Retry-After`)
"""
from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import Request

from trustsetu.core.errors import AppError
from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.janvishwas.public_projection import (
    assert_no_private_fields,
    build_enhanced_public_profile,
)
from trustsetu.modules.janvishwas.search import (
    escape_ilike_term,
    validate_and_normalize_search_params,
)
from trustsetu.modules.janvishwas.service import (
    enforce_public_rate_limit,
    reset_public_rate_limiters,
    resolve_client_ip,
)


def _dummy_request(host: str = "198.51.100.10", headers: dict[str, str] | None = None) -> Request:
    raw_headers = [
        (k.lower().encode("latin-1"), v.encode("latin-1"))
        for k, v in (headers or {}).items()
    ]
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/v1/public/ngos",
        "headers": raw_headers,
        "client": (host, 54321),
    }
    return Request(scope)


def test_search_param_normalization_and_ilike_escaping():
    params = validate_and_normalize_search_params(
        search="  Community   Water_%\\  ",
        state="  Maharashtra ",
        district="   ",
        sector="Rural   Water",
        page=1,
        page_size=20,
        sort="name_asc",
    )
    assert params.search == "Community Water_%\\"
    assert params.state == "Maharashtra"
    assert params.district is None
    assert params.sector == "Rural Water"
    assert params.sort == "name_asc"
    assert escape_ilike_term("100%_real\\ngo") == "100\\%\\_real\\\\ngo"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"search": "x" * 121},
        {"state": "s" * 101},
        {"district": "d" * 101},
        {"sector": "sec" * 35},
        {"search": "bad\x00input"},
        {"page": 1001},
        {"sort": "fraud_score_desc"},
    ],
)
def test_search_param_validation_rejects_abuse_and_invalid_sort(kwargs):
    defaults = {
        "search": None,
        "state": None,
        "district": None,
        "sector": None,
        "page": 1,
        "page_size": 20,
        "sort": "recent",
    }
    defaults.update(kwargs)
    with pytest.raises(AppError) as exc:
        validate_and_normalize_search_params(**defaults)
    assert exc.value.status_code == 422


def test_assert_no_private_fields_catches_nested_leaks():
    assert_no_private_fields({"organization": {"public_name": "Safe NGO"}, "items": []})
    for bad in (
        {"organization": {"storage_key": "orgs/1/a.pdf"}},
        {"items": [{"fraud_score": "0.1"}]},
        {"publication": {"approved_by": "user-1"}},
        {"sources": [{"source_record_id": "sr-1"}]},
        {"extra": {"trust_score": 99}},
    ):
        with pytest.raises(RuntimeError, match="Privacy boundary violation"):
            assert_no_private_fields(bad)


def test_build_enhanced_public_profile_distinguishes_zero_missing_and_unassessed_fcra():
    org_id = uuid.uuid4()
    snap_id = uuid.uuid4()
    src_id = uuid.uuid4()
    now = datetime.now(tz=UTC)

    snap = PublicSnapshot(
        id=snap_id,
        organization_id=org_id,
        version_number=2,
        version=1,
        status="published",
        public_name="Explicit Zero Test Trust",
        public_state="Karnataka",
        public_district="Mysuru",
        public_sector="Education",
        public_description="Rural learning centres",
        reporting_period_start=date(2025, 4, 1),
        reporting_period_end=date(2026, 3, 31),
        submitted_at=now,
        approved_at=now,
        published_at=now,
        created_at=now,
        updated_at=now,
    )
    items = [
        PublicSnapshotItem(
            id=uuid.uuid4(),
            organization_id=org_id,
            snapshot_id=snap_id,
            item_type="expenditure_total",
            label="Total Recognized Expenditure",
            amount_value=Decimal("0.00"),
            currency="INR",
            source_record_id=src_id,
            public_source_name="FY26 Signed Zero-Spend Declaration",
            public_source_status="NGO_SUBMITTED",
            public_source_date=datetime(2026, 4, 5, tzinfo=UTC),
            created_at=now,
        )
    ]

    proj = build_enhanced_public_profile(snap, items)
    assert proj["publication"]["snapshot_id"] == str(snap_id)
    assert proj["reporting_period"]["label"] == "2025-04-01 to 2026-03-31"
    # Funding was omitted (missing), expenditure explicitly published as 0.00
    assert proj["funding"] == []
    assert proj["expenditure"][0]["amount_value"] == "0.00"
    labels = {ind["label"]: ind for ind in proj["transparency_indicators"]}
    assert "Not available" in labels["Funding Information Availability"]["text_value"]
    assert "Disclosed" in labels["Expenditure Information Availability"]["text_value"] or "disclosed" in labels["Expenditure Information Availability"]["text_value"]
    assert labels["FCRA Information Status"]["source_status"] == "NOT_ASSESSED"
    assert "non-compliance" in labels["FCRA Information Status"]["text_value"]


def test_client_ip_proxy_header_and_rate_limiting(monkeypatch):
    reset_public_rate_limiters()
    req = _dummy_request(
        host="10.0.0.2",
        headers={"X-Forwarded-For": "203.0.113.9, 10.0.0.2"},
    )
    # Default TRUST_PROXY_HEADERS=False ignores spoofed X-Forwarded-For
    assert resolve_client_ip(req) == "10.0.0.2"

    fake_settings = SimpleNamespace(
        TRUST_PROXY_HEADERS=True,
        PUBLIC_SEARCH_RATE_LIMIT_PER_MIN=3,
        PUBLIC_DETAIL_RATE_LIMIT_PER_MIN=5,
    )
    monkeypatch.setattr("trustsetu.modules.janvishwas.service.get_settings", lambda: fake_settings)
    assert resolve_client_ip(req) == "203.0.113.9"

    for _ in range(3):
        enforce_public_rate_limit(req, bucket="search")
    with pytest.raises(AppError) as exc:
        enforce_public_rate_limit(req, bucket="search")
    assert exc.value.status_code == 429
    assert exc.value.code == "RATE_LIMITED"
    assert int(exc.value.app_headers["Retry-After"]) >= 1
    reset_public_rate_limiters()
