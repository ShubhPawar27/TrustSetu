"""
ml/mlops/model_registry.py — Immutable Model Registry & 9-State Lifecycle Machine (Phase 15.6).

Lifecycle states:
- EXPERIMENTAL
- REGISTERED
- VALIDATED
- STAGING_APPROVED
- PRODUCTION_APPROVED
- ACTIVE
- DEPRECATED
- RETIRED
- REVOKED
"""
from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from ml.mlops.artifact_store import LocalPrivateArtifactStore, ArtifactIntegrityError
from ml.mlops.config import MlopsConfig
from ml.mlops.io_utils import append_chained_jsonl, atomic_write_text, lock_for, verify_chained_jsonl
from ml.mlops.security import (
    MlopsSecurityError,
    authorize_mlops_action,
    redact_sensitive_fields,
    sanitize_identifier,
    validate_safe_artifact_format,
)


class ModelLifecycleState(str, Enum):
    EXPERIMENTAL = "EXPERIMENTAL"
    REGISTERED = "REGISTERED"
    VALIDATED = "VALIDATED"
    STAGING_APPROVED = "STAGING_APPROVED"
    PRODUCTION_APPROVED = "PRODUCTION_APPROVED"
    ACTIVE = "ACTIVE"
    DEPRECATED = "DEPRECATED"
    RETIRED = "RETIRED"
    REVOKED = "REVOKED"


ALLOWED_TRANSITIONS: dict[ModelLifecycleState, set[ModelLifecycleState]] = {
    ModelLifecycleState.EXPERIMENTAL: {
        ModelLifecycleState.REGISTERED,
        ModelLifecycleState.RETIRED,
        ModelLifecycleState.REVOKED,
    },
    ModelLifecycleState.REGISTERED: {
        ModelLifecycleState.VALIDATED,
        ModelLifecycleState.RETIRED,
        ModelLifecycleState.REVOKED,
    },
    ModelLifecycleState.VALIDATED: {
        ModelLifecycleState.STAGING_APPROVED,
        ModelLifecycleState.RETIRED,
        ModelLifecycleState.REVOKED,
    },
    ModelLifecycleState.STAGING_APPROVED: {
        ModelLifecycleState.PRODUCTION_APPROVED,
        ModelLifecycleState.DEPRECATED,
        ModelLifecycleState.RETIRED,
        ModelLifecycleState.REVOKED,
    },
    ModelLifecycleState.PRODUCTION_APPROVED: {
        ModelLifecycleState.ACTIVE,
        ModelLifecycleState.DEPRECATED,
        ModelLifecycleState.RETIRED,
        ModelLifecycleState.REVOKED,
    },
    ModelLifecycleState.ACTIVE: {
        ModelLifecycleState.DEPRECATED,
        ModelLifecycleState.RETIRED,
        ModelLifecycleState.REVOKED,
    },
    ModelLifecycleState.DEPRECATED: {
        ModelLifecycleState.ACTIVE,
        ModelLifecycleState.RETIRED,
        ModelLifecycleState.REVOKED,
    },
    ModelLifecycleState.RETIRED: {
        ModelLifecycleState.REVOKED,
    },
    ModelLifecycleState.REVOKED: set(),
}

TRANSITION_ACTION_MAP: dict[ModelLifecycleState, str] = {
    ModelLifecycleState.REGISTERED: "register_model",
    ModelLifecycleState.VALIDATED: "validate_model",
    ModelLifecycleState.STAGING_APPROVED: "approve_staging",
    ModelLifecycleState.PRODUCTION_APPROVED: "approve_production",
    ModelLifecycleState.ACTIVE: "activate_model",
    ModelLifecycleState.DEPRECATED: "deprecate_model",
    ModelLifecycleState.RETIRED: "retire_model",
    ModelLifecycleState.REVOKED: "revoke_model",
}


class InvalidLifecycleTransitionError(ValueError):
    """Raised when a model lifecycle state transition is invalid or forbidden."""


class ModelRegistry:
    """Versioned, immutable model registry with append-only lifecycle audit events."""

    def __init__(
        self,
        registry_dir: Path,
        artifact_store: LocalPrivateArtifactStore | None = None,
        config: MlopsConfig | None = None,
    ) -> None:
        self.config = config or MlopsConfig()
        self.registry_dir = registry_dir
        self.models_dir = self.registry_dir / "models"
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.models_dir / "registry.json"
        self.events_path = self.models_dir / "lifecycle_events.jsonl"
        self.artifact_store = artifact_store or LocalPrivateArtifactStore(
            self.config.local_store_root, config=self.config
        )

    def _load(self) -> dict[str, Any]:
        if self.registry_path.exists():
            return dict(json.loads(self.registry_path.read_text(encoding="utf-8")))
        return {"models": [], "active_pointers": {}}

    def transaction(self) -> Any:
        """Acquire a cross-process file lock for atomic multi-step registry operations."""
        return lock_for(self.registry_path)

    def _save(self, data: dict[str, Any]) -> None:
        atomic_write_text(self.registry_path, json.dumps(data, indent=2))

    def _record_event(
        self,
        *,
        model_id: str,
        version: str,
        from_state: str | None,
        to_state: str,
        actor: str,
        actor_role: str,
        reason: str,
    ) -> None:
        evt = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "model_id": model_id,
            "version": version,
            "from_state": from_state,
            "to_state": to_state,
            "actor": actor,
            "actor_role": actor_role,
            "reason": reason,
        }
        append_chained_jsonl(self.events_path, evt)

    def verify_event_chain(self) -> dict[str, Any]:
        """Verify SHA-256 hash chaining on lifecycle_events.jsonl."""
        return verify_chained_jsonl(self.events_path)

    def register_model(
        self,
        *,
        model_id: str,
        version: str,
        capability: str,
        framework: str,
        artifact_files: list[Path],
        training_run_id: str,
        dataset_id: str,
        dataset_version: str,
        dataset_checksum: str,
        feature_schema_version: str,
        preprocessing_version: str,
        threshold_version: str,
        metrics: dict[str, Any],
        rollback_target: str = "deterministic_fallback",
        model_card_path: Path | None = None,
        governance_decisions_required: list[str] | None = None,
        is_synthetic_research_only: bool = True,
        created_by: str = "ml_pipeline",
        actor_role: str = "ML_ENGINEER",
        initial_state: ModelLifecycleState = ModelLifecycleState.EXPERIMENTAL,
    ) -> dict[str, Any]:
        authorize_mlops_action(actor_role, "register_model")
        mid = sanitize_identifier(model_id, "model_id")
        ver = sanitize_identifier(version, "version")
        cap = sanitize_identifier(capability, "capability")

        if initial_state not in (ModelLifecycleState.EXPERIMENTAL, ModelLifecycleState.REGISTERED):
            raise InvalidLifecycleTransitionError(
                f"New models must start in EXPERIMENTAL or REGISTERED, not '{initial_state.value}'."
            )
        if not artifact_files:
            raise ValueError("Model registration requires at least one artifact file.")

        with self.transaction():
            data = self._load()
            for m in data["models"]:
                if m["model_id"] == mid and m["version"] == ver:
                    raise MlopsSecurityError(
                        f"Model '{mid}' version '{ver}' is already registered and immutable."
                    )

            stored_refs: list[dict[str, Any]] = []
            for f in artifact_files:
                validate_safe_artifact_format(f, self.config)
                ref = self.artifact_store.put_file(model_id=mid, version=ver, source_path=f)
                stored_refs.append(
                    {
                        "filename": ref.filename,
                        "storage_backend": ref.storage_backend,
                        "storage_uri": ref.storage_uri,
                        "sha256": ref.sha256,
                        "bytes": ref.bytes,
                    }
                )

            now = datetime.now(timezone.utc).isoformat()
            entry = {
                "model_id": mid,
                "version": ver,
                "capability": cap,
                "framework": framework,
                "artifacts": stored_refs,
                "training_run_id": training_run_id,
                "dataset_id": dataset_id,
                "dataset_version": dataset_version,
                "dataset_checksum": dataset_checksum,
                "feature_schema_version": feature_schema_version,
                "preprocessing_version": preprocessing_version,
                "threshold_version": threshold_version,
                "metrics": redact_sensitive_fields(metrics),
                "rollback_target": rollback_target,
                "model_card_path": str(model_card_path) if model_card_path else None,
                "governance_decisions_required": governance_decisions_required or ["D-17", "D-21"],
                "is_synthetic_research_only": bool(is_synthetic_research_only),
                "production_deployment_allowed": False,
                "lifecycle_state": initial_state.value,
                "created_by": created_by,
                "approved_by": None,
                "created_at": now,
                "updated_at": now,
            }
            data["models"].append(entry)
            self._save(data)
            self._record_event(
                model_id=mid,
                version=ver,
                from_state=None,
                to_state=initial_state.value,
                actor=created_by,
                actor_role=actor_role,
                reason="Initial model registration",
            )
            return entry

    def get_model(self, model_id: str, version: str) -> dict[str, Any]:
        data = self._load()
        for m in data["models"]:
            if m["model_id"] == model_id and m["version"] == version:
                return dict(m)
        raise FileNotFoundError(f"Model '{model_id}' version '{version}' not found.")

    def list_models(
        self,
        *,
        capability: str | None = None,
        state: ModelLifecycleState | None = None,
        exclude_revoked: bool = False,
    ) -> list[dict[str, Any]]:
        data = self._load()
        res: list[dict[str, Any]] = []
        for m in data["models"]:
            if capability and m["capability"] != capability:
                continue
            if state and m["lifecycle_state"] != state.value:
                continue
            if exclude_revoked and m["lifecycle_state"] == ModelLifecycleState.REVOKED.value:
                continue
            res.append(dict(m))
        return res

    def transition_state(
        self,
        *,
        model_id: str,
        version: str,
        target_state: ModelLifecycleState,
        actor: str,
        actor_role: str,
        reason: str,
    ) -> dict[str, Any]:
        action = TRANSITION_ACTION_MAP.get(target_state)
        if not action:
            raise InvalidLifecycleTransitionError(f"Unsupported target state: {target_state}")
        authorize_mlops_action(actor_role, action)

        with self.transaction():
            data = self._load()
            target_entry: dict[str, Any] | None = None
            for m in data["models"]:
                if m["model_id"] == model_id and m["version"] == version:
                    target_entry = m
                    break
            if target_entry is None:
                raise FileNotFoundError(f"Model '{model_id}' version '{version}' not found.")

            current = ModelLifecycleState(target_entry["lifecycle_state"])
            if target_state not in ALLOWED_TRANSITIONS[current]:
                raise InvalidLifecycleTransitionError(
                    f"Invalid lifecycle transition for {model_id} v{version}: {current.value} -> {target_state.value}"
                )

            if target_state in (ModelLifecycleState.PRODUCTION_APPROVED, ModelLifecycleState.ACTIVE):
                if not self.config.production_rollout_enabled:
                    raise MlopsSecurityError(
                        f"Production transition to {target_state.value} blocked while governance decisions "
                        f"{list(self.config.pending_decisions)} remain pending."
                    )

            target_entry["lifecycle_state"] = target_state.value
            target_entry["updated_at"] = datetime.now(timezone.utc).isoformat()
            if target_state in (
                ModelLifecycleState.STAGING_APPROVED,
                ModelLifecycleState.PRODUCTION_APPROVED,
                ModelLifecycleState.ACTIVE,
            ):
                target_entry["approved_by"] = actor

            if target_state == ModelLifecycleState.ACTIVE:
                cap = target_entry["capability"]
                # Deprecate any prior active version for this capability/model_id
                for m in data["models"]:
                    if (
                        m["model_id"] == model_id
                        and m["version"] != version
                        and m["lifecycle_state"] == ModelLifecycleState.ACTIVE.value
                    ):
                        m["lifecycle_state"] = ModelLifecycleState.DEPRECATED.value
                        m["updated_at"] = target_entry["updated_at"]
                data.setdefault("active_pointers", {})[model_id] = {
                    "model_id": model_id,
                    "version": version,
                    "capability": cap,
                    "updated_at": target_entry["updated_at"],
                }
            elif target_state in (ModelLifecycleState.REVOKED, ModelLifecycleState.RETIRED, ModelLifecycleState.DEPRECATED):
                ptr = data.get("active_pointers", {}).get(model_id)
                if ptr and ptr.get("version") == version:
                    del data["active_pointers"][model_id]

            self._save(data)
            self._record_event(
                model_id=model_id,
                version=version,
                from_state=current.value,
                to_state=target_state.value,
                actor=actor,
                actor_role=actor_role,
                reason=reason,
            )
            return dict(target_entry)

    def verify_model_integrity(self, model_id: str, version: str) -> dict[str, Any]:
        entry = self.get_model(model_id, version)
        if entry["lifecycle_state"] == ModelLifecycleState.REVOKED.value:
            return {
                "model_id": model_id,
                "version": version,
                "valid": False,
                "reason": "Model version is REVOKED.",
                "verified_artifacts": 0,
                "total_artifacts": len(entry["artifacts"]),
            }

        verified = 0
        failures: list[str] = []
        for art in entry["artifacts"]:
            try:
                self.artifact_store.get_verified_path(
                    model_id=model_id,
                    version=version,
                    filename=art["filename"],
                    expected_sha256=art["sha256"],
                )
                verified += 1
            except ArtifactIntegrityError as exc:
                failures.append(str(exc))

        return {
            "model_id": model_id,
            "version": version,
            "valid": len(failures) == 0,
            "failures": failures,
            "verified_artifacts": verified,
            "total_artifacts": len(entry["artifacts"]),
        }

    def get_active_version(self, model_id: str) -> dict[str, Any] | None:
        data = self._load()
        ptr = data.get("active_pointers", {}).get(model_id)
        if not ptr:
            return None
        return self.get_model(model_id, ptr["version"])

    def list_events(self, model_id: str | None = None) -> list[dict[str, Any]]:
        if not self.events_path.exists():
            return []
        events: list[dict[str, Any]] = []
        for line in self.events_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            evt = json.loads(line)
            if model_id and evt.get("model_id") != model_id:
                continue
            events.append(evt)
        return events
