"""
Optional, strictly gated LLM provider abstraction for ExplainMyAlert & AskJANVISHWAS
(Phase 15.3 / Step 06).

Defaults to disabled/deterministic mode. Never silently invokes external providers
(OpenAI, OpenAI-compatible gateways, Gemini/VertexAI) without explicit governance
authorization (D-19), privacy approval, and validated server configuration.
"""
from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from typing import Any, Literal, Optional
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, ConfigDict


class ProviderConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_name: str = "disabled"
    model_id: Optional[str] = None
    model_version: Optional[str] = None
    base_url: Optional[str] = None
    timeout_seconds: float = 10.0
    max_input_chars: int = 12000
    max_output_tokens: int = 600
    max_retries: int = 0
    structured_json_supported: bool = False
    privacy_classification: Literal[
        "local_no_egress", "approved_dpa_external", "unapproved_blocked"
    ] = "local_no_egress"
    enabled: bool = False


class ProviderResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    raw_payload: Optional[dict[str, Any]] = None
    error_code: Optional[str] = None  # e.g. provider_disabled, provider_timeout, malformed_output
    latency_ms: float = 0.0
    provider_name: str = "disabled"
    model_version: Optional[str] = None


class BaseExplanationProvider(ABC):
    """Abstract interface separating deterministic engine from optional LLM enhancement."""

    @property
    @abstractmethod
    def config(self) -> ProviderConfig:
        ...

    @abstractmethod
    def health_status(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_message: str,
    ) -> ProviderResult:
        ...


class DisabledProvider(BaseExplanationProvider):
    """Fail-closed default provider used whenever AI_PROVIDER='disabled' or D-19 unapproved."""

    def __init__(self, reason: str = "provider_disabled") -> None:
        self._reason = reason
        self._cfg = ProviderConfig(
            provider_name="disabled",
            privacy_classification="local_no_egress",
            enabled=False,
        )

    @property
    def config(self) -> ProviderConfig:
        return self._cfg

    def health_status(self) -> dict[str, Any]:
        return {"status": "disabled", "reason": self._reason}

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_message: str,
    ) -> ProviderResult:
        _ = (system_prompt, user_message)
        return ProviderResult(
            ok=False,
            error_code=self._reason,
            provider_name="disabled",
        )


def _is_placeholder_key(api_key: str) -> bool:
    s = api_key.strip()
    if not s or len(s) < 8:
        return True
    lower = s.lower()
    return any(tok in lower for tok in ("replace-with", "placeholder", "your-api-key", "changeme"))


def _is_safe_provider_url(base_url: str, *, local_only: bool = False) -> bool:
    try:
        parsed = urlparse(base_url.strip())
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    is_loopback = host in {"127.0.0.1", "localhost", "::1"}
    if local_only:
        return parsed.scheme in {"http", "https"} and is_loopback
    return parsed.scheme == "https" or (parsed.scheme == "http" and is_loopback)


def validate_ai_provider_config(
    *,
    ai_provider: str = "disabled",
    llm_enabled: bool = False,
    app_env: str = "development",
    allow_in_production: bool = False,
    privacy_approved: bool = False,
    api_key: str = "",
    base_url: str = "",
    model_id: str = "",
) -> dict[str, Any]:
    """Validate AI provider settings without fabricating credentials or enabling unsafe egress."""
    prov = (ai_provider or "disabled").strip().lower()
    missing_fields: list[str] = []

    if prov == "disabled" or not llm_enabled:
        return {
            "provider": prov,
            "status": "disabled",
            "ready": False,
            "privacy_classification": "local_no_egress",
            "missing_fields": [],
            "reason": "provider_disabled" if prov == "disabled" else "feature_llm_disabled",
        }

    if app_env.lower() == "production" and not allow_in_production:
        return {
            "provider": prov,
            "status": "blocked_governance",
            "ready": False,
            "privacy_classification": "unapproved_blocked",
            "missing_fields": ["D-19/D-20 governance approval"],
            "reason": "production_gate_blocked",
        }

    if prov == "ollama_local":
        eff_url = (base_url or "http://127.0.0.1:11434/v1").strip()
        if not _is_safe_provider_url(eff_url, local_only=True):
            missing_fields.append("AI_PROVIDER_BASE_URL (must be loopback http/https)")
        if not (model_id or "").strip():
            missing_fields.append("AI_MODEL_ID")
        return {
            "provider": prov,
            "status": "ready" if not missing_fields else "incomplete_config",
            "ready": len(missing_fields) == 0,
            "privacy_classification": "local_no_egress",
            "missing_fields": missing_fields,
            "reason": "ok" if not missing_fields else "missing_configuration",
        }

    if prov in {"openai", "openai_compatible"}:
        if not privacy_approved:
            return {
                "provider": prov,
                "status": "blocked_governance",
                "ready": False,
                "privacy_classification": "unapproved_blocked",
                "missing_fields": ["AI_PROVIDER_PRIVACY_APPROVED (Decision D-19)"],
                "reason": "privacy_policy_blocked",
            }
        eff_url = (
            base_url.strip()
            if base_url.strip()
            else ("https://api.openai.com/v1" if prov == "openai" else "")
        )
        if not eff_url or not _is_safe_provider_url(eff_url, local_only=False):
            missing_fields.append("AI_PROVIDER_BASE_URL (https required)")
        if _is_placeholder_key(api_key):
            missing_fields.append("AI_API_KEY")
        if not (model_id or "").strip() and prov == "openai_compatible":
            missing_fields.append("AI_MODEL_ID")
        return {
            "provider": prov,
            "status": "ready" if not missing_fields else "incomplete_config",
            "ready": len(missing_fields) == 0,
            "privacy_classification": "approved_dpa_external",
            "missing_fields": missing_fields,
            "reason": "ok" if not missing_fields else "missing_configuration",
        }

    if prov == "vertexai":
        return {
            "provider": prov,
            "status": "blocked_configuration",
            "ready": False,
            "privacy_classification": "unapproved_blocked" if not privacy_approved else "approved_dpa_external",
            "missing_fields": ["Google Cloud Vertex AI credentials & authorized adapter"],
            "reason": "no_authorized_runtime_configured",
        }

    return {
        "provider": prov,
        "status": "invalid_config",
        "ready": False,
        "privacy_classification": "unapproved_blocked",
        "missing_fields": ["Supported AI_PROVIDER value"],
        "reason": "unsupported_provider",
    }


class OpenAICompatibleProvider(BaseExplanationProvider):
    """Fail-closed bounded HTTP JSON adapter for authorized OpenAI or loopback Ollama endpoints."""

    def __init__(
        self,
        *,
        provider_name: str,
        api_key: str,
        base_url: str,
        model_id: str,
        privacy_classification: Literal[
            "local_no_egress", "approved_dpa_external", "unapproved_blocked"
        ],
        timeout_seconds: float = 10.0,
        max_output_tokens: int = 600,
    ) -> None:
        self._api_key = api_key.strip()
        self._endpoint = base_url.rstrip("/") + "/chat/completions"
        self._cfg = ProviderConfig(
            provider_name=provider_name,
            model_id=model_id,
            model_version=model_id,
            base_url=base_url.rstrip("/"),
            timeout_seconds=max(1.0, min(float(timeout_seconds), 30.0)),
            max_output_tokens=max(100, min(int(max_output_tokens), 1200)),
            structured_json_supported=True,
            privacy_classification=privacy_classification,
            enabled=True,
        )

    @property
    def config(self) -> ProviderConfig:
        return self._cfg

    def health_status(self) -> dict[str, Any]:
        return {
            "status": "configured",
            "provider_name": self._cfg.provider_name,
            "model_id": self._cfg.model_id,
            "base_url": self._cfg.base_url,
            "privacy_classification": self._cfg.privacy_classification,
        }

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_message: str,
    ) -> ProviderResult:
        t0 = time.perf_counter()
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload = {
            "model": self._cfg.model_id,
            "temperature": 0.0,
            "max_tokens": self._cfg.max_output_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt[: self._cfg.max_input_chars]},
                {"role": "user", "content": user_message[: self._cfg.max_input_chars]},
            ],
        }
        try:
            with httpx.Client(timeout=self._cfg.timeout_seconds) as client:
                resp = client.post(self._endpoint, headers=headers, json=payload)
        except httpx.TimeoutException:
            return ProviderResult(
                ok=False,
                error_code="provider_timeout",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                provider_name=self._cfg.provider_name,
                model_version=self._cfg.model_version,
            )
        except httpx.HTTPError:
            return ProviderResult(
                ok=False,
                error_code="provider_unreachable",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                provider_name=self._cfg.provider_name,
                model_version=self._cfg.model_version,
            )

        latency = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code in (401, 403):
            return ProviderResult(
                ok=False,
                error_code="provider_auth_error",
                latency_ms=latency,
                provider_name=self._cfg.provider_name,
                model_version=self._cfg.model_version,
            )
        if resp.status_code >= 400:
            return ProviderResult(
                ok=False,
                error_code=f"provider_http_{resp.status_code}",
                latency_ms=latency,
                provider_name=self._cfg.provider_name,
                model_version=self._cfg.model_version,
            )

        try:
            body = resp.json()
            content = body["choices"][0]["message"]["content"]
            parsed = json.loads(content) if isinstance(content, str) else content
            if not isinstance(parsed, dict):
                raise ValueError("Expected JSON object")
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
            return ProviderResult(
                ok=False,
                error_code="malformed_output",
                latency_ms=latency,
                provider_name=self._cfg.provider_name,
                model_version=self._cfg.model_version,
            )

        return ProviderResult(
            ok=True,
            raw_payload=parsed,
            latency_ms=latency,
            provider_name=self._cfg.provider_name,
            model_version=self._cfg.model_version,
        )


def check_ollama_availability(
    base_url: str = "http://127.0.0.1:11434",
    timeout_seconds: float = 2.0,
) -> dict[str, Any]:
    """
    Safely probe a loopback Ollama runtime (/api/tags) without sending any private data.
    Never raises and never allows non-loopback targets.
    """
    raw = (base_url or "http://127.0.0.1:11434").strip().rstrip("/")
    if raw.endswith("/v1"):
        raw = raw[:-3]
    if not _is_safe_provider_url(raw, local_only=True):
        return {
            "available": False,
            "status": "blocked_non_loopback",
            "installed_models": [],
            "reason": "Ollama probe only permits loopback http/https URLs.",
        }
    try:
        with httpx.Client(timeout=max(0.5, min(float(timeout_seconds), 5.0))) as client:
            resp = client.get(f"{raw}/api/tags")
        if resp.status_code != 200:
            return {
                "available": False,
                "status": f"http_{resp.status_code}",
                "installed_models": [],
                "reason": "Local Ollama endpoint returned a non-200 status.",
            }
        data = resp.json()
        models = [
            str(item.get("name"))
            for item in (data.get("models") or [])
            if isinstance(item, dict) and item.get("name")
        ]
        return {
            "available": True,
            "status": "reachable" if models else "reachable_no_models",
            "installed_models": models,
            "reason": "ok" if models else "Ollama is running but no local models are pulled.",
        }
    except Exception:
        return {
            "available": False,
            "status": "unavailable",
            "installed_models": [],
            "reason": "Local Ollama runtime is not installed or not running on loopback.",
        }


def resolve_provider(
    *,
    ai_provider: str = "disabled",
    llm_enabled: bool = False,
    app_env: str = "development",
    allow_in_production: bool = False,
    privacy_approved: bool = False,
    api_key: str = "",
    base_url: str = "",
    model_id: str = "",
    timeout_seconds: float = 10.0,
) -> BaseExplanationProvider:
    """
    Fail-closed provider resolver.
    External providers require explicit llm_enabled + allow_in_production (if prod)
    + D-19 privacy approval + valid non-placeholder configuration.
    """
    check = validate_ai_provider_config(
        ai_provider=ai_provider,
        llm_enabled=llm_enabled,
        app_env=app_env,
        allow_in_production=allow_in_production,
        privacy_approved=privacy_approved,
        api_key=api_key,
        base_url=base_url,
        model_id=model_id,
    )
    if not check["ready"]:
        return DisabledProvider(reason=str(check["reason"]))

    prov = str(check["provider"])
    if prov == "ollama_local":
        return OpenAICompatibleProvider(
            provider_name="ollama_local",
            api_key="",
            base_url=(base_url or "http://127.0.0.1:11434/v1").strip(),
            model_id=model_id.strip(),
            privacy_classification="local_no_egress",
            timeout_seconds=timeout_seconds,
        )

    return OpenAICompatibleProvider(
        provider_name=prov,
        api_key=api_key,
        base_url=base_url.strip() or "https://api.openai.com/v1",
        model_id=(model_id.strip() or "gpt-4o-mini"),
        privacy_classification="approved_dpa_external",
        timeout_seconds=timeout_seconds,
    )
