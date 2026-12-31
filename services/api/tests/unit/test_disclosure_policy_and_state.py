"""
Unit tests for Phase 12 Controlled Disclosure State Machine, Deny-by-Default
Public Field Allowlist (D-07), SSRF/Privacy Guards, and Calculation Validation.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from trustsetu.core.errors import AppError
from trustsetu.modules.disclosures.public_field_policy import (
    ALLOWED_ITEM_TYPES,
    ALLOWED_PUBLIC_ORG_FIELDS,
    ALLOWED_PUBLIC_SOURCE_STATUSES,
    FINANCIAL_ITEM_TYPES,
    TEXT_ITEM_TYPES,
    assert_safe_public_texts,
    validate_public_source_url,
)
from trustsetu.modules.disclosures.state_machine import (
    ALL_DISCLOSURE_STATUSES,
    EDITABLE_STATUSES,
    IMMUTABLE_CONTENT_STATUSES,
    validate_disclosure_transition,
)
from trustsetu.modules.disclosures.validation import (
    parse_and_validate_item_values,
    validate_reporting_period_bounds,
)


def test_disclosure_state_machine_valid_transitions():
    spec, reason = validate_disclosure_transition(
        current_status="draft", action="submit", actor_role="NGO_ADMIN"
    )
    assert spec.target_status == "submitted"
    assert reason is None

    spec, reason = validate_disclosure_transition(
        current_status="submitted",
        action="return_for_correction",
        actor_role="PUBLICATION_MODERATOR",
        reason="Missing grant source attribution",
    )
    assert spec.target_status == "returned"
    assert reason == "Missing grant source attribution"

    spec, _ = validate_disclosure_transition(
        current_status="returned", action="submit", actor_role="NGO_ADMIN"
    )
    assert spec.target_status == "submitted"

    spec, _ = validate_disclosure_transition(
        current_status="submitted", action="approve", actor_role="PUBLICATION_MODERATOR"
    )
    assert spec.target_status == "published"

    spec, reason = validate_disclosure_transition(
        current_status="published",
        action="retract",
        actor_role="PUBLICATION_MODERATOR",
        reason="Correction required after audit review",
    )
    assert spec.target_status == "retracted"
    assert reason == "Correction required after audit review"


@pytest.mark.parametrize(
    "current_status,action,actor_role,reason,expected_status",
    [
        ("draft", "approve", "PUBLICATION_MODERATOR", None, 409),
        ("draft", "approve", "NGO_ADMIN", None, 409),
        ("returned", "approve", "PUBLICATION_MODERATOR", None, 409),
        ("published", "submit", "NGO_ADMIN", None, 409),
        ("superseded", "retract", "PUBLICATION_MODERATOR", "late", 409),
        ("retracted", "approve", "PUBLICATION_MODERATOR", None, 409),
        ("submitted", "submit", "NGO_ADMIN", None, 409),
        ("submitted", "approve", "NGO_ADMIN", None, 409),
        ("submitted", "return_for_correction", "NGO_ADMIN", "bad", 409),
        ("submitted", "return_for_correction", "PUBLICATION_MODERATOR", "   ", 422),
        ("published", "retract", "PUBLICATION_MODERATOR", "", 422),
        ("submitted", "nonexistent", "PUBLICATION_MODERATOR", None, 422),
    ],
)
def test_disclosure_state_machine_rejects_invalid_transitions_and_roles(
    current_status: str,
    action: str,
    actor_role: str,
    reason: str | None,
    expected_status: int,
):
    with pytest.raises(AppError) as exc:
        validate_disclosure_transition(
            current_status=current_status,
            action=action,
            actor_role=actor_role,
            reason=reason,
        )
    assert exc.value.status_code == expected_status


def test_allowlist_and_status_sets_are_strict():
    assert "contact_email" not in ALLOWED_PUBLIC_ORG_FIELDS
    assert "storage_key" not in ALLOWED_PUBLIC_ORG_FIELDS
    assert FINANCIAL_ITEM_TYPES | {"project_summary"} | TEXT_ITEM_TYPES == ALLOWED_ITEM_TYPES
    assert {
        "draft",
        "submitted",
        "returned",
        "published",
        "superseded",
        "retracted",
    } == ALL_DISCLOSURE_STATUSES
    assert {"draft", "returned"} == EDITABLE_STATUSES
    assert {"published", "superseded", "retracted"} == IMMUTABLE_CONTENT_STATUSES
    assert "GOVERNMENT_CERTIFIED" not in ALLOWED_PUBLIC_SOURCE_STATUSES


@pytest.mark.parametrize(
    "bad_text",
    [
        "PAN ABCDE1234F submitted",
        "Beneficiary Aadhaar 1234 5678 9012",
        "IFSC SBIN0001234 transfer",
        "Bank account 9988776655",
        "Check storage_key=orgs/1111/doc.pdf",
        "https://minio.local/presigned?X-Amz-Signature=deadbeef",
        "Reviewer internal note: check cash book",
        "NGO fraud score is 0.12",
        "JANVISHWAS trust score 98%",
    ],
)
def test_privacy_scanner_blocks_sensitive_public_content(bad_text: str):
    with pytest.raises(AppError) as exc:
        assert_safe_public_texts({"label": bad_text})
    assert exc.value.status_code == 422


def test_privacy_scanner_allows_clean_transparency_text():
    assert_safe_public_texts(
        {
            "public_name": "Community Water Access Initiative",
            "public_description": "Rural clean drinking water and sanitation infrastructure in Maharashtra.",
            "label": "Total Sanctioned Grant Awards (FY 2025-26)",
        }
    )


@pytest.mark.parametrize(
    "bad_url",
    [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "https://user:pass@example.org/report.pdf",
        "http://localhost:9000/trustsetu-private/a.pdf",
        "http://127.0.0.1:8000/internal",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/minio",
        "https://cdn.example.org/file.pdf?X-Amz-Signature=abc",
    ],
)
def test_public_source_url_ssrf_and_storage_guard(bad_url: str):
    with pytest.raises(AppError) as exc:
        validate_public_source_url(bad_url)
    assert exc.value.status_code == 422


def test_public_source_url_allows_clean_https():
    assert (
        validate_public_source_url("  https://portal.communitywater.org/disclosures/fy26  ")
        == "https://portal.communitywater.org/disclosures/fy26"
    )
    assert validate_public_source_url("   ") is None


def test_item_value_validation_enforces_exact_inr_decimal_and_missing_distinction():
    amt, txt, cur = parse_and_validate_item_values(
        item_type="funding_award",
        raw_amount="1200000.00",
        raw_text=None,
        raw_currency="inr",
    )
    assert amt == Decimal("1200000.00")
    assert txt is None
    assert cur == "INR"

    # Negative monetary amount blocked
    with pytest.raises(AppError) as exc:
        parse_and_validate_item_values(
            item_type="expenditure_total",
            raw_amount="-500.00",
            raw_text=None,
            raw_currency="INR",
        )
    assert exc.value.status_code == 422

    # Non-INR rejected in MVP
    with pytest.raises(AppError) as exc:
        parse_and_validate_item_values(
            item_type="funding_receipt",
            raw_amount="100.00",
            raw_text=None,
            raw_currency="USD",
        )
    assert exc.value.status_code == 422

    # Financial item cannot substitute text_value directly (use disclosure_availability instead)
    with pytest.raises(AppError) as exc:
        parse_and_validate_item_values(
            item_type="expenditure_total",
            raw_amount=None,
            raw_text="Not available",
            raw_currency=None,
        )
    assert exc.value.status_code == 422


def test_reporting_period_bounds():
    validate_reporting_period_bounds(date(2025, 4, 1), date(2026, 3, 31))
    with pytest.raises(AppError) as exc:
        validate_reporting_period_bounds(date(2026, 4, 1), date(2026, 3, 31))
    assert exc.value.status_code == 422
