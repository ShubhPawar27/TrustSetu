"""
ml/mlops/serving.py — Controlled Model Serving, Circuit Breakers & Deterministic Fallbacks (Phase 15.6).

Enforces:
- Verified checksums before loading any model artifact.
- Revoked/retired model exclusion.
- Feature schema compatibility checks.
- Payload bounds, timeout guard, circuit breaker, and deterministic fallback.
- Research-only mode isolation vs. production fail-closed AI_PROVIDER=disabled.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Callable

from ml.mlops.config import MlopsConfig
from ml.mlops.model_registry import ModelLifecycleState, ModelRegistry


class ServingRejectedError(RuntimeError):
    """Raised when an inference request violates schema, size, or security constraints."""


@dataclass
class ServingResult:
    status: str  # "ok" | "fallback" | "blocked"
    model_id: str
    version: str
    output: Any
    latency_ms: float
    fallback_reason: str | None = None
    is_research_only: bool = True


class CircuitBreaker:
    """Bounded consecutive-failure circuit breaker with cooldown."""

    def __init__(self, failure_threshold: int = 5, cooldown_seconds: int = 60) -> None:
        self.failure_threshold = max(1, failure_threshold)
        self.cooldown_seconds = max(1, cooldown_seconds)
        self.failure_count = 0
        self.opened_at: float | None = None

    def is_open(self) -> bool:
        if self.opened_at is None:
            return False
        if (time.monotonic() - self.opened_at) >= self.cooldown_seconds:
            self.opened_at = None
            self.failure_count = 0
            return False
        return True

    def record_success(self) -> None:
        self.failure_count = 0
        self.opened_at = None

    def record_failure(self) -> None:
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self.opened_at = time.monotonic()


class ControlledModelServer:
    """Safe serving wrapper enforcing integrity, schema compatibility, circuit breaker, and fallback."""

    def __init__(
        self,
        registry: ModelRegistry,
        config: MlopsConfig | None = None,
    ) -> None:
        self.registry = registry
        self.config = config or MlopsConfig()
        self._breakers: dict[str, CircuitBreaker] = {}

    def _breaker(self, key: str) -> CircuitBreaker:
        if key not in self._breakers:
            self._breakers[key] = CircuitBreaker(
                failure_threshold=self.config.circuit_breaker_failure_threshold,
                cooldown_seconds=self.config.circuit_breaker_cooldown_seconds,
            )
        return self._breakers[key]

    def load_verified_model_metadata(
        self,
        *,
        model_id: str,
        version: str,
        expected_feature_schema_version: str,
        allow_research_states: bool = True,
    ) -> dict[str, Any]:
        entry = self.registry.get_model(model_id, version)
        state = ModelLifecycleState(entry["lifecycle_state"])
        if state in (ModelLifecycleState.REVOKED, ModelLifecycleState.RETIRED):
            raise ServingRejectedError(f"Model {model_id} v{version} is {state.value} and cannot be served.")
        if not allow_research_states and state not in (
            ModelLifecycleState.PRODUCTION_APPROVED,
            ModelLifecycleState.ACTIVE,
        ):
            raise ServingRejectedError(
                f"Model {model_id} v{version} is in state {state.value}; not approved for production serving."
            )
        if entry["feature_schema_version"] != expected_feature_schema_version:
            raise ServingRejectedError(
                f"Feature schema mismatch for {model_id} v{version}: "
                f"model expects {entry['feature_schema_version']}, got {expected_feature_schema_version}."
            )
        integrity = self.registry.verify_model_integrity(model_id, version)
        if not integrity["valid"]:
            raise ServingRejectedError(f"Model {model_id} v{version} failed integrity verification: {integrity}")
        return entry

    def serve(
        self,
        *,
        model_id: str,
        version: str,
        payload: dict[str, Any],
        expected_feature_schema_version: str,
        predict_fn: Callable[[dict[str, Any], dict[str, Any]], Any],
        fallback_fn: Callable[[dict[str, Any]], Any],
        research_only: bool = True,
    ) -> ServingResult:
        t0 = time.perf_counter()

        # Payload size guard
        encoded_size = len(json.dumps(payload, default=str).encode("utf-8"))
        if encoded_size > self.config.max_payload_bytes:
            raise ServingRejectedError(
                f"Payload size {encoded_size} bytes exceeds limit {self.config.max_payload_bytes}."
            )

        # Fail-closed production check when AI_PROVIDER is disabled
        if not research_only and self.config.ai_provider.lower() == "disabled":
            out = fallback_fn(payload)
            return ServingResult(
                status="fallback",
                model_id=model_id,
                version=version,
                output=out,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                fallback_reason="AI_PROVIDER=disabled",
                is_research_only=False,
            )

        breaker = self._breaker(f"{model_id}:{version}")
        if breaker.is_open():
            out = fallback_fn(payload)
            return ServingResult(
                status="fallback",
                model_id=model_id,
                version=version,
                output=out,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                fallback_reason="circuit_breaker_open",
                is_research_only=research_only,
            )

        try:
            entry = self.load_verified_model_metadata(
                model_id=model_id,
                version=version,
                expected_feature_schema_version=expected_feature_schema_version,
                allow_research_states=research_only,
            )
            out = predict_fn(payload, entry)
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            if elapsed_ms > float(self.config.inference_timeout_ms):
                breaker.record_failure()
                fb = fallback_fn(payload)
                return ServingResult(
                    status="fallback",
                    model_id=model_id,
                    version=version,
                    output=fb,
                    latency_ms=elapsed_ms,
                    fallback_reason="inference_timeout_exceeded",
                    is_research_only=research_only,
                )
            breaker.record_success()
            return ServingResult(
                status="ok",
                model_id=model_id,
                version=version,
                output=out,
                latency_ms=elapsed_ms,
                is_research_only=research_only,
            )
        except ServingRejectedError:
            raise
        except Exception as exc:
            breaker.record_failure()
            fb = fallback_fn(payload)
            return ServingResult(
                status="fallback",
                model_id=model_id,
                version=version,
                output=fb,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                fallback_reason=f"inference_error:{type(exc).__name__}",
                is_research_only=research_only,
            )
