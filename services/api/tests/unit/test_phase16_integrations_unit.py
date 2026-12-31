"""
Unit tests for Phase 16 External Integrations: SSRF, Policy Engine, Secrets, Matching,
External Validation, PII Scrubbing, Format Advisory, and HMAC Webhook Security.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from trustsetu.core.audit import _sanitize_payload
from trustsetu.core.config import get_settings
from trustsetu.core.errors import AppError
from trustsetu.modules.integrations.authentication.secrets import (
    mask_url_credentials,
    resolve_secret_reference,
)
from trustsetu.modules.integrations.matching.reconciler import (
    compare_external_grant_or_disbursement,
    match_external_organization,
)
from trustsetu.modules.integrations.policies.engine import (
    evaluate_provider_execution,
    reset_integration_rate_limiter,
)
from trustsetu.modules.integrations.provenance.service import check_external_identifier_format
from trustsetu.modules.integrations.security.ssrf import SsrfBlockedError, validate_outbound_url
from trustsetu.modules.integrations.security.webhooks import (
    compute_webhook_signature,
    verify_webhook_signature,
)
from trustsetu.modules.integrations.validation.external_validator import (
    parse_and_validate_adapter_json,
    sanitize_external_summary_dict,
    validate_external_document_bytes,
)


def test_ssrf_blocks_metadata_private_hex_creds_and_non_allowlist():
    allow = ["apisetu.gov.in", "127.0.0.1"]

    with pytest.raises(SsrfBlockedError):
        validate_outbound_url("http://169.254.169.254/latest/meta-data", allowed_hosts=["169.254.169.254"])

    with pytest.raises(SsrfBlockedError):
        validate_outbound_url("https://user:pass@apisetu.gov.in/v1", allowed_hosts=allow, resolve_dns=False)

    with pytest.raises(SsrfBlockedError):
        validate_outbound_url("https://2130706433/v1", allowed_hosts=allow, resolve_dns=False)

    with pytest.raises(SsrfBlockedError):
        validate_outbound_url("https://evil.example.com/v1", allowed_hosts=allow, resolve_dns=False)

    # Non-synthetic strictly prohibits HTTP and loopback
    with pytest.raises(SsrfBlockedError):
        validate_outbound_url("http://apisetu.gov.in/v1", allowed_hosts=allow, allow_synthetic_loopback=False, resolve_dns=False)
    with pytest.raises(SsrfBlockedError):
        validate_outbound_url("https://127.0.0.1/v1", allowed_hosts=allow, allow_synthetic_loopback=False, resolve_dns=False)

    # Synthetic loopback allowed ONLY outside production
    assert (
        validate_outbound_url(
            "http://127.0.0.1:9999/synthetic/health",
            allowed_hosts=allow,
            allow_synthetic_loopback=True,
            app_env="testing",
            resolve_dns=False,
        )
        == "http://127.0.0.1:9999/synthetic/health"
    )
    with pytest.raises(SsrfBlockedError):
        validate_outbound_url(
            "http://127.0.0.1:9999/synthetic/health",
            allowed_hosts=allow,
            allow_synthetic_loopback=True,
            app_env="production",
            resolve_dns=False,
        )


def test_secret_masking_and_redaction():
    masked = mask_url_credentials("https://api.data.gov.in/resource/123?format=json&api-key=SUPERSECRET123")
    assert "SUPERSECRET123" not in (masked or "")
    assert "REDACTED" in (masked or "")

    clean_audit = _sanitize_payload({
        "provider": "api_setu",
        "nested": {"client_secret": "top-secret-val", "ok": "visible"},
        "webhook_secret": "whsec-abc",
    })
    assert clean_audit is not None
    assert clean_audit["webhook_secret"] == "[REDACTED]"
    assert clean_audit["nested"]["client_secret"] == "[REDACTED]"
    assert clean_audit["nested"]["ok"] == "visible"

    with pytest.raises(AppError) as exc_info:
        resolve_secret_reference("ENV:UNKNOWN_ARBITRARY_VAR")
    assert exc_info.value.code == "INVALID_SECRET_REFERENCE"


def test_policy_engine_blocks_unapproved_govt_and_prod_synthetic():
    reset_integration_rate_limiter()
    settings = get_settings().model_copy(update={"APP_ENV": "testing", "EXTERNAL_INTEGRATIONS_ENABLED": False})

    govt_provider = SimpleNamespace(
        provider_key="api_setu",
        display_name="API Setu",
        is_synthetic=False,
        discovery_classification="ACCESS_PENDING",
        is_enabled=False,
        terms_approved=False,
        privacy_approved=False,
        allow_in_production=False,
        integration_mode="read_only_api",
        circuit_state="closed",
        circuit_opened_at=None,
        rate_limit_per_min=30,
        allowed_hosts=["apisetu.gov.in"],
    )
    res_govt = evaluate_provider_execution(provider=govt_provider, settings=settings)  # type: ignore[arg-type]
    assert not res_govt.allowed
    assert res_govt.block_code == "EXTERNAL_INTEGRATIONS_DISABLED"

    syn_provider = SimpleNamespace(
        provider_key="synthetic_gov_sandbox",
        display_name="Synthetic Sandbox",
        is_synthetic=True,
        discovery_classification="SYNTHETIC_CONTRACT_ONLY",
        is_enabled=True,
        terms_approved=False,
        privacy_approved=False,
        allow_in_production=False,
        integration_mode="synthetic_mock",
        circuit_state="closed",
        circuit_opened_at=None,
        rate_limit_per_min=30,
        allowed_hosts=["127.0.0.1"],
    )
    prod_settings = settings.model_copy(update={"APP_ENV": "production"})
    res_prod = evaluate_provider_execution(provider=syn_provider, settings=prod_settings)  # type: ignore[arg-type]
    assert not res_prod.allowed
    assert res_prod.block_code == "SYNTHETIC_BLOCKED_IN_PRODUCTION"

    res_dev = evaluate_provider_execution(provider=syn_provider, settings=settings)  # type: ignore[arg-type]
    assert res_dev.allowed


def test_matching_and_decimal_financial_comparison():
    org = SimpleNamespace(
        name="Community Water Access Initiative",
        state="Maharashtra",
        registration_reference="MH/2020/010001",
    )
    exact = match_external_organization(
        internal_org=org,  # type: ignore[arg-type]
        known_external_identifiers={"MH/2020/010001"},
        external_identifier="MH/2020/010001",
        external_legal_name="Community Water Access Initiative",
        external_state="Maharashtra",
    )
    assert exact.confidence_status == "exact_id_match"

    conflict = match_external_organization(
        internal_org=org,  # type: ignore[arg-type]
        known_external_identifiers={"MH/2020/010001"},
        external_identifier="MH/2020/010001",
        external_legal_name="Completely Different Society",
        external_state="Maharashtra",
    )
    assert conflict.confidence_status == "ambiguous_conflict"

    grant_id = uuid.uuid4()
    grant = SimpleNamespace(
        id=grant_id,
        sanction_reference="GRANT-WATER-2026-01",
        grant_name="Rural Clean Water",
        award_amount=Decimal("1200000.00"),
    )
    matched = compare_external_grant_or_disbursement(
        record_kind="disbursement_observation",
        grant_reference="GRANT-WATER-2026-01",
        observed_amount_inr=Decimal("1000000.00"),
        internal_grants=[grant],  # type: ignore[list-item]
        posted_receipt_totals_by_grant={str(grant_id): Decimal("1000000.00")},
    )
    assert matched.reconciliation_status == "matched"
    assert matched.variance_amount_inr == Decimal("0.00")

    mismatch = compare_external_grant_or_disbursement(
        record_kind="disbursement_observation",
        grant_reference="GRANT-WATER-2026-01",
        observed_amount_inr=Decimal("1150000.50"),
        internal_grants=[grant],  # type: ignore[list-item]
        posted_receipt_totals_by_grant={str(grant_id): Decimal("1000000.00")},
    )
    assert mismatch.reconciliation_status == "amount_mismatch"
    assert mismatch.variance_amount_inr == Decimal("150000.50")


def test_pii_scrubbing_and_document_validation():
    scrubbed = sanitize_external_summary_dict({
        "notes": "Contact PAN ABCDE1234F or IFSC SBIN0001234 or Aadhaar 1234 5678 9012",
        "bank_account": "9988776655",
        "grant_title": "Safe Title",
    })
    assert "ABCDE1234F" not in str(scrubbed)
    assert "SBIN0001234" not in str(scrubbed)
    assert "1234 5678 9012" not in str(scrubbed)
    assert "bank_account" not in scrubbed
    assert scrubbed["grant_title"] == "Safe Title"

    with pytest.raises(AppError) as bad_json:
        parse_and_validate_adapter_json(b"{not-json")
    assert bad_json.value.code == "INVALID_EXTERNAL_JSON"

    with pytest.raises(AppError) as bad_magic:
        validate_external_document_bytes(
            content=b"MZ-fake-exe-payload",
            declared_mime_type="application/pdf",
        )
    assert bad_magic.value.code == "INVALID_EXTERNAL_DOCUMENT_SIGNATURE"


def test_webhook_hmac_signature_and_replay_window():
    secret = "test-webhook-secret-value-at-least-32-chars"
    now = datetime.now(UTC)
    ts_iso = now.isoformat()
    body = b'{"event":"grant_updated","amount":"100000.00"}'
    sig = compute_webhook_signature(secret, ts_iso, body)

    ok, err, _ = verify_webhook_signature(
        secret=secret,
        signature_header=sig,
        timestamp_iso=ts_iso,
        raw_body=body,
        now=now,
    )
    assert ok and err is None

    bad_ok, bad_err, _ = verify_webhook_signature(
        secret=secret,
        signature_header="v1=0000deadbeef",
        timestamp_iso=ts_iso,
        raw_body=body,
        now=now,
    )
    assert not bad_ok and bad_err == "INVALID_WEBHOOK_SIGNATURE"

    old_ts = (now - timedelta(minutes=10)).isoformat()
    old_sig = compute_webhook_signature(secret, old_ts, body)
    stale_ok, stale_err, _ = verify_webhook_signature(
        secret=secret,
        signature_header=old_sig,
        timestamp_iso=old_ts,
        raw_body=body,
        now=now,
    )
    assert not stale_ok and stale_err == "WEBHOOK_TIMESTAMP_OUT_OF_WINDOW"


def test_advisory_reference_format_checks():
    ok_darpan, warn_darpan = check_external_identifier_format("ngo_darpan", "MH/2023/0123456")
    assert ok_darpan and warn_darpan is None

    bad_darpan, warn_msg = check_external_identifier_format("ngo_darpan", "INVALID-REF")
    assert not bad_darpan and warn_msg is not None

    sha_self = hashlib.sha256(b"check").hexdigest()
    assert len(sha_self) == 64
