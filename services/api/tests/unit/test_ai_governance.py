"""Production feature flags cannot authorize pending AI capabilities."""
from types import SimpleNamespace

import pytest

from trustsetu.core.errors import AppError
from trustsetu.modules.askjanvishwas import service as ask_service
from trustsetu.modules.proofextract import service as extraction_service


@pytest.mark.parametrize("allow_flag", [False, True])
def test_extraction_production_gate(allow_flag: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = SimpleNamespace(
        APP_ENV="production", PROOFEXTRACT_ENABLED=True,
        PROOFEXTRACT_ALLOW_IN_PRODUCTION=allow_flag,
    )
    monkeypatch.setattr(extraction_service, "get_settings", lambda: settings)
    with pytest.raises(AppError) as error:
        extraction_service.assert_proofextract_enabled()
    assert error.value.status_code == 503
    assert error.value.code == "DEPENDENCY_UNAVAILABLE"


@pytest.mark.parametrize("allow_flag", [False, True])
def test_assistant_production_gate(allow_flag: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = SimpleNamespace(
        APP_ENV="production", ASKJANVISHWAS_ENABLED=True,
        ASKJANVISHWAS_ALLOW_IN_PRODUCTION=allow_flag,
    )
    monkeypatch.setattr(ask_service, "get_settings", lambda: settings)
    with pytest.raises(AppError) as error:
        ask_service._assert_feature_enabled()
    assert error.value.status_code == 503
    assert error.value.code == "GOVERNANCE_APPROVAL_REQUIRED"


@pytest.mark.parametrize("environment", ["development", "testing"])
def test_synthetic_capabilities_remain_available(environment: str, monkeypatch: pytest.MonkeyPatch) -> None:
    settings = SimpleNamespace(
        APP_ENV=environment, PROOFEXTRACT_ENABLED=True, ASKJANVISHWAS_ENABLED=True,
    )
    monkeypatch.setattr(extraction_service, "get_settings", lambda: settings)
    monkeypatch.setattr(ask_service, "get_settings", lambda: settings)
    extraction_service.assert_proofextract_enabled()
    ask_service._assert_feature_enabled()


def test_capability_policy_matrix_fail_closed_and_csv_sanitization() -> None:
    from trustsetu.modules.ai_governance.policy import (
        ALL_CAPABILITY_IDS,
        evaluate_capability,
        get_full_capability_matrix,
    )
    from trustsetu.modules.reporting.router import sanitize_csv_cell

    matrix = get_full_capability_matrix(check_artifacts=False)
    assert len(matrix) == len(ALL_CAPABILITY_IDS) == 10

    # Pending D-19 / D-21 / promotion / retraining remain denied
    for cap in (
        "explainmyalert_llm",
        "askjanvishwas_llm",
        "anomalylab_offline",
        "model_retraining",
        "model_promotion",
    ):
        assert evaluate_capability(cap).allowed is False

    # Real NGO private data blocked under D-17 even in dev
    assert (
        evaluate_capability(
            "proofextract_native_pdf",
            data_classification="real_ngo_private",
        ).allowed
        is False
    )

    # CSV formula injection protection
    assert sanitize_csv_cell("=CMD|'/C calc'!A0") == "'=CMD|'/C calc'!A0"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-100") == "'-100"
    assert sanitize_csv_cell("@SUM(A1:A2)") == "'@SUM(A1:A2)"
    assert sanitize_csv_cell("1200000.00") == "1200000.00"
