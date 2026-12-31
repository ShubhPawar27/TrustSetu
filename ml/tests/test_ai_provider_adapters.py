"""Unit tests for fail-closed AI_PROVIDER configuration validation & OpenAI-compatible adapter."""
from __future__ import annotations

from typing import Any

import httpx
import pytest

from ml.explanation.providers import (
    DisabledProvider,
    OpenAICompatibleProvider,
    resolve_provider,
    validate_ai_provider_config,
)


def test_default_disabled_and_governance_blocks() -> None:
    cfg = validate_ai_provider_config()
    assert cfg["status"] == "disabled"
    assert cfg["ready"] is False
    assert isinstance(resolve_provider(), DisabledProvider)

    prod_cfg = validate_ai_provider_config(
        ai_provider="openai",
        llm_enabled=True,
        app_env="production",
        allow_in_production=False,
        privacy_approved=True,
        api_key="test-unit-only-token-123456",
    )
    assert prod_cfg["status"] == "blocked_governance"
    assert prod_cfg["ready"] is False

    no_dpa = validate_ai_provider_config(
        ai_provider="openai",
        llm_enabled=True,
        app_env="development",
        privacy_approved=False,
        api_key="test-unit-only-token-123456",
    )
    assert no_dpa["status"] == "blocked_governance"
    assert no_dpa["reason"] == "privacy_policy_blocked"


def test_ollama_local_loopback_validation_and_provider_resolution() -> None:
    bad_host = validate_ai_provider_config(
        ai_provider="ollama_local",
        llm_enabled=True,
        base_url="http://169.254.169.254/v1",
        model_id="llama3.1",
    )
    assert bad_host["ready"] is False
    assert bad_host["status"] == "incomplete_config"

    ok = validate_ai_provider_config(
        ai_provider="ollama_local",
        llm_enabled=True,
        base_url="http://127.0.0.1:11434/v1",
        model_id="llama3.1:8b",
    )
    assert ok["ready"] is True
    assert ok["privacy_classification"] == "local_no_egress"

    prov = resolve_provider(
        ai_provider="ollama_local",
        llm_enabled=True,
        base_url="http://127.0.0.1:11434/v1",
        model_id="llama3.1:8b",
    )
    assert isinstance(prov, OpenAICompatibleProvider)
    assert prov.config.enabled is True
    assert prov.config.provider_name == "ollama_local"


def test_openai_compatible_http_success_and_fail_closed_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    secret_val = "test-unit-only-token-123456"
    prov = resolve_provider(
        ai_provider="openai",
        llm_enabled=True,
        app_env="testing",
        privacy_approved=True,
        api_key=secret_val,
        model_id="gpt-4o-mini",
    )
    assert isinstance(prov, OpenAICompatibleProvider)

    class _FakeResponse:
        def __init__(self, status_code: int, body: dict[str, Any]) -> None:
            self.status_code = status_code
            self._body = body

        def json(self) -> dict[str, Any]:
            return self._body

    class _MockOkClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            _ = (args, kwargs)

        def __enter__(self) -> _MockOkClient:
            return self

        def __exit__(self, *args: Any) -> None:
            _ = args

        def post(self, url: str, headers: dict[str, str], json: dict[str, Any]) -> _FakeResponse:
            assert url.endswith("/chat/completions")
            assert headers.get("Authorization") == f"Bearer {secret_val}"
            assert json["response_format"] == {"type": "json_object"}
            return _FakeResponse(200, {"choices": [{"message": {"content": '{"summary": "Grounded ok"}'}}]})

    monkeypatch.setattr(httpx, "Client", _MockOkClient)
    res_ok = prov.generate_structured_json(system_prompt="Rules", user_message="Explain")
    assert res_ok.ok is True
    assert res_ok.raw_payload == {"summary": "Grounded ok"}

    class _MockErrClient(_MockOkClient):
        def post(self, url: str, headers: dict[str, str], json: dict[str, Any]) -> _FakeResponse:
            _ = (url, headers, json)
            return _FakeResponse(401, {"error": f"bad key {secret_val}"})

    monkeypatch.setattr(httpx, "Client", _MockErrClient)
    res_err = prov.generate_structured_json(system_prompt="Rules", user_message="Explain")
    assert res_err.ok is False
    assert res_err.error_code == "provider_auth_error"
    assert secret_val not in str(res_err.model_dump())

    class _MockTimeoutClient(_MockOkClient):
        def post(self, url: str, headers: dict[str, str], json: dict[str, Any]) -> _FakeResponse:
            _ = (url, headers, json)
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx, "Client", _MockTimeoutClient)
    res_to = prov.generate_structured_json(system_prompt="Rules", user_message="Explain")
    assert res_to.ok is False
    assert res_to.error_code == "provider_timeout"
