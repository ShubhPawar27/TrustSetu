"""Unit tests for real-world data connectors, reporting CSV sanitization, state machines, and AI governance policy."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from trustsetu.core.errors import AppError
from trustsetu.modules.ai_governance.policy import (
    PENDING_DECISIONS,
    assert_capability_allowed,
    evaluate_capability,
    verify_local_manifest_checksums,
)
from trustsetu.modules.disclosures.state_machine import validate_disclosure_transition
from trustsetu.modules.ingestion import connectors
from trustsetu.modules.reporting.router import (
    REPORT_WATERMARK,
    _rows_to_csv_bytes,
    sanitize_csv_cell,
)
from trustsetu.modules.review_cases.state_machine import (
    get_available_actions_for_status,
    validate_transition,
)


def test_connectors_url_allowlist_and_normalization(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify public data source host allowlist and World Bank / UN SDG / OGD / IATI normalizers."""
    assert connectors._assert_allowed_url("https://search.worldbank.org/api/v2/projects") == (
        "https://search.worldbank.org/api/v2/projects"
    )
    with pytest.raises(ValueError, match="Blocked unapproved external URL host"):
        connectors._assert_allowed_url("http://search.worldbank.org/api/v2/projects")
    with pytest.raises(ValueError, match="Blocked unapproved external URL host"):
        connectors._assert_allowed_url("https://169.254.169.254/latest/meta-data/")

    async def fake_wb_bytes(url: str, *, timeout_s: float = 30.0) -> bytes:
        assert "search.worldbank.org" in url
        assert timeout_s > 0
        return json.dumps(
            {
                "projects": {
                    "P175001": {
                        "id": "P175001",
                        "project_name": "Rural Water Supply Pilot",
                        "status": "Active",
                        "totalamt": "50,000,000",
                    }
                }
            }
        ).encode("utf-8")

    monkeypatch.setattr(connectors, "_bounded_get_bytes", fake_wb_bytes)
    import asyncio

    wb_rows = asyncio.run(connectors.fetch_world_bank_india_projects(max_projects=10))
    assert len(wb_rows) == 1
    assert wb_rows[0]["external_record_id"] == "P175001"
    assert wb_rows[0]["source_url"].endswith("P175001")

    async def fake_sdg_bytes(url: str, *, timeout_s: float = 30.0) -> bytes:
        assert "unstats.un.org" in url and timeout_s > 0
        return json.dumps(
            {
                "data": [
                    {
                        "series": "SH_H2O_SAFE",
                        "seriesDescription": "Safe water access",
                        "indicator": "6.1.1",
                        "timePeriodStart": 2024,
                        "value": "74.2",
                        "geoAreaName": "India",
                    }
                ]
            }
        ).encode("utf-8")

    monkeypatch.setattr(connectors, "_bounded_get_bytes", fake_sdg_bytes)
    sdg_rows = asyncio.run(connectors.fetch_un_sdg_india_data(goals=(6,), page_size=5))
    assert len(sdg_rows) == 1
    assert sdg_rows[0]["external_record_id"] == "UNSDG-IN-G6-SH_H2O_SAFE-2024"
    assert sdg_rows[0]["indicator"] == "6.1.1"

    async def fake_ogd_bytes(url: str, *, timeout_s: float = 30.0) -> bytes:
        assert "data.gov.in" in url and timeout_s > 0
        return json.dumps(
            {
                "data": {
                    "rows": [
                        {
                            "catalog_uuid": ["uuid-ogd-1"],
                            "title": ["District Grants Directory"],
                            "catalog_title": ["NGO Schemes"],
                            "cdos_state_ministry": ["Ministry of Social Justice"],
                            "datafile": ["https://data.gov.in/files/ngos.csv"],
                            "node_alias": ["/resource/ngos"],
                        }
                    ]
                }
            }
        ).encode("utf-8")

    monkeypatch.setattr(connectors, "_bounded_get_bytes", fake_ogd_bytes)
    ogd_rows = asyncio.run(connectors.fetch_ogd_india_catalog(keyword="NGO", limit=5))
    assert len(ogd_rows) == 1
    assert ogd_rows[0]["catalog_uuid"] == "uuid-ogd-1"
    assert ogd_rows[0]["ministry"] == "Ministry of Social Justice"


def test_reporting_csv_formula_neutralization_and_watermark() -> None:
    """Verify CSV export neutralizes spreadsheet formulas and embeds disclaimer watermark."""
    assert sanitize_csv_cell(None) == ""
    assert sanitize_csv_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-500") == "'-500"
    assert sanitize_csv_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_csv_cell("Clean Text") == "Clean Text"

    payload = _rows_to_csv_bytes(["Grant", "Amount"], [["=EVIL()", "1000.00"]]).decode("utf-8")
    assert REPORT_WATERMARK in payload
    assert "GeneratedAtUTC" in payload
    assert "'=EVIL()" in payload


def test_ai_governance_policy_and_checksum_edge_cases(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify fail-closed governance decisions and manifest checksum error handling."""
    fake_settings = SimpleNamespace(
        APP_ENV="development",
        PROOFEXTRACT_ENABLED=False,
        EXPLAINMYALERT_ENABLED=True,
        ASKJANVISHWAS_ENABLED=True,
    )

    real_data_decision = evaluate_capability(
        "proofextract_ocr",
        data_classification="real_ngo_private",
        settings_override=fake_settings,
    )
    assert real_data_decision.allowed is False
    assert "D-17" in real_data_decision.pending_decisions

    for cap in ("anomalylab_offline", "model_retraining", "model_promotion"):
        dec = evaluate_capability(cap, settings_override=fake_settings)
        assert dec.allowed is False
        assert dec.error_code_on_deny == "GOVERNANCE_APPROVAL_REQUIRED"

    with pytest.raises(AppError) as exc_info:
        assert_capability_allowed("model_promotion", settings_override=fake_settings)
    assert exc_info.value.code == "GOVERNANCE_APPROVAL_REQUIRED"

    prod_settings = SimpleNamespace(
        APP_ENV="production",
        PROOFEXTRACT_ENABLED=True,
        EXPLAINMYALERT_ENABLED=True,
        ASKJANVISHWAS_ENABLED=True,
    )
    assert evaluate_capability("askjanvishwas_structured", settings_override=prod_settings).allowed is False
    assert len(PENDING_DECISIONS) >= 6

    monkeypatch.setattr("trustsetu.modules.ai_governance.policy._repo_root", lambda: tmp_path)
    missing_res = verify_local_manifest_checksums("missing.json")
    assert missing_res["present"] is False and missing_res["valid"] is False

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{invalid-json", encoding="utf-8")
    assert verify_local_manifest_checksums("bad.json")["reason"] == "manifest_malformed"

    artifact = tmp_path / "model.onnx"
    artifact.write_bytes(b"real-bytes")
    good_sha = hashlib.sha256(b"real-bytes").hexdigest()
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "models": [{"name": "meta-only"}],
                "onnx_files": [{"path": "model.onnx", "sha256": good_sha}],
            }
        ),
        encoding="utf-8",
    )
    ok_res = verify_local_manifest_checksums("manifest.json")
    assert ok_res["valid"] is True and ok_res["verified"] == 1

    artifact.write_bytes(b"tampered")
    tamper_res = verify_local_manifest_checksums("manifest.json")
    assert tamper_res["valid"] is False and tamper_res["reason"] == "checksum_mismatch"


def test_review_case_and_disclosure_state_machine_guards() -> None:
    """Verify server-side workflow transition matrices enforce roles, messages, and terminal immutability."""
    assert get_available_actions_for_status("resolved", "REVIEWER") == []
    assert "request_clarification" in get_available_actions_for_status("under_review", "REVIEWER")

    with pytest.raises(AppError) as err_role:
        validate_transition(current_status="under_review", action="resolve", actor_kind="NGO", message="done")
    assert err_role.value.code == "STATE_CONFLICT"

    with pytest.raises(AppError) as err_msg:
        validate_transition(
            current_status="under_review",
            action="request_clarification",
            actor_kind="REVIEWER",
            message="   ",
        )
    assert err_msg.value.code == "VALIDATION_ERROR"

    spec, next_st, msg = validate_transition(
        current_status="clarification_requested",
        action="submit_ngo_response",
        actor_kind="NGO",
        message="  Bank receipt uploaded.  ",
    )
    assert next_st == "response_received" and msg == "Bank receipt uploaded." and not spec.is_terminal

    with pytest.raises(AppError) as disc_err:
        validate_disclosure_transition(
            current_status="submitted",
            action="return_for_correction",
            actor_role="PUBLICATION_MODERATOR",
            reason="",
        )
    assert disc_err.value.code == "VALIDATION_ERROR"
