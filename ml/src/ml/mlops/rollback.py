"""
ml/mlops/rollback.py — Controlled Model Rollback & Revocation (Phase 15.6).
"""
from __future__ import annotations

from typing import Any

from ml.mlops.model_registry import ModelLifecycleState, ModelRegistry


class RollbackError(RuntimeError):
    """Raised when rollback cannot be safely executed."""


class RollbackManager:
    """Safely rolls back a model to a verified prior version or deterministic fallback."""

    def __init__(self, registry: ModelRegistry) -> None:
        self.registry = registry

    def rollback(
        self, **kwargs: Any,
    ) -> dict[str, Any]:
        with self.registry.transaction():
            return self._rollback(**kwargs)

    def _rollback(
        self,
        *,
        model_id: str,
        current_version: str,
        target_version: str,
        actor: str,
        actor_role: str,
        reason: str,
        revoke_current: bool = False,
        expected_feature_schema_version: str | None = None,
    ) -> dict[str, Any]:
        target_entry = self.registry.get_model(model_id, target_version)
        target_state = ModelLifecycleState(target_entry["lifecycle_state"])
        if target_state in (ModelLifecycleState.REVOKED, ModelLifecycleState.RETIRED):
            raise RollbackError(
                f"Cannot roll back to {model_id} v{target_version} because its state is {target_state.value}."
            )

        if (
            expected_feature_schema_version is not None
            and target_entry["feature_schema_version"] != expected_feature_schema_version
        ):
            raise RollbackError(
                f"Rollback target {model_id} v{target_version} feature schema "
                f"({target_entry['feature_schema_version']}) is incompatible with {expected_feature_schema_version}."
            )

        integrity = self.registry.verify_model_integrity(model_id, target_version)
        if not integrity["valid"]:
            raise RollbackError(f"Rollback target {model_id} v{target_version} failed integrity check: {integrity}")

        new_curr_state = ModelLifecycleState.REVOKED if revoke_current else ModelLifecycleState.DEPRECATED
        self.registry.transition_state(
            model_id=model_id,
            version=current_version,
            target_state=new_curr_state,
            actor=actor,
            actor_role=actor_role,
            reason=f"Rollback to v{target_version}: {reason}",
        )

        if target_state == ModelLifecycleState.DEPRECATED:
            self.registry.transition_state(
                model_id=model_id,
                version=target_version,
                target_state=ModelLifecycleState.ACTIVE,
                actor=actor,
                actor_role=actor_role,
                reason=f"Restored active via rollback from v{current_version}: {reason}",
            )

        return {
            "model_id": model_id,
            "rolled_back_from": current_version,
            "rolled_back_to": target_version,
            "current_version_state": new_curr_state.value,
            "target_version_state": self.registry.get_model(model_id, target_version)["lifecycle_state"],
            "reason": reason,
        }
