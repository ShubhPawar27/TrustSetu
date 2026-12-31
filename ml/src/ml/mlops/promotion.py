"""
ml/mlops/promotion.py — Controlled Model Promotion & Champion/Challenger Comparison (Phase 15.6).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ml.mlops.config import MlopsConfig
from ml.mlops.evaluation_gates import GateEvaluationResult, evaluate_release_gates
from ml.mlops.model_registry import ModelLifecycleState, ModelRegistry


class PromotionDeniedError(PermissionError):
    """Raised when a model promotion is blocked by technical or governance gates."""


class PromotionManager:
    """Enforces gated transitions and Champion vs. Challenger comparisons."""

    def __init__(
        self,
        registry: ModelRegistry,
        config: MlopsConfig | None = None,
        policies_dir: Path | None = None,
    ) -> None:
        self.registry = registry
        self.config = config or MlopsConfig()
        self.policies_dir = policies_dir

    def evaluate_candidate(self, model_id: str, version: str) -> GateEvaluationResult:
        entry = self.registry.get_model(model_id, version)
        integrity = self.registry.verify_model_integrity(model_id, version)
        return evaluate_release_gates(
            model_entry=entry,
            integrity_valid=bool(integrity["valid"]),
            config=self.config,
            policies_dir=self.policies_dir,
        )

    def promote_to_staging(
        self,
        *,
        model_id: str,
        version: str,
        actor: str,
        actor_role: str,
        reason: str,
    ) -> dict[str, Any]:
        gate = self.evaluate_candidate(model_id, version)
        if not gate.passed_technical_gates:
            raise PromotionDeniedError(
                f"Staging promotion denied for {model_id} v{version}: {gate.blockers}"
            )
        return self.registry.transition_state(
            model_id=model_id,
            version=version,
            target_state=ModelLifecycleState.STAGING_APPROVED,
            actor=actor,
            actor_role=actor_role,
            reason=reason,
        )

    def promote_to_production(
        self,
        *,
        model_id: str,
        version: str,
        actor: str,
        actor_role: str,
        reason: str,
        activate: bool = False,
    ) -> dict[str, Any]:
        gate = self.evaluate_candidate(model_id, version)
        if not gate.overall_production_allowed:
            raise PromotionDeniedError(
                f"Production promotion denied for {model_id} v{version}: {gate.blockers}"
            )
        updated = self.registry.transition_state(
            model_id=model_id,
            version=version,
            target_state=ModelLifecycleState.PRODUCTION_APPROVED,
            actor=actor,
            actor_role=actor_role,
            reason=reason,
        )
        if activate:
            updated = self.registry.transition_state(
                model_id=model_id,
                version=version,
                target_state=ModelLifecycleState.ACTIVE,
                actor=actor,
                actor_role=actor_role,
                reason=f"{reason} (activated)",
            )
        return updated

    def compare_champion_challenger(
        self,
        *,
        model_id: str,
        champion_version: str,
        challenger_version: str,
        primary_metric: str = "pr_auc",
    ) -> dict[str, Any]:
        champ = self.registry.get_model(model_id, champion_version)
        chal = self.registry.get_model(model_id, challenger_version)

        champ_val = float(champ.get("metrics", {}).get(primary_metric, 0.0))
        chal_val = float(chal.get("metrics", {}).get(primary_metric, 0.0))
        delta = round(chal_val - champ_val, 6)

        chal_gate = self.evaluate_candidate(model_id, challenger_version)
        return {
            "model_id": model_id,
            "champion_version": champion_version,
            "challenger_version": challenger_version,
            "primary_metric": primary_metric,
            "champion_score": champ_val,
            "challenger_score": chal_val,
            "delta": delta,
            "challenger_beats_champion": delta > 0.0,
            "challenger_technical_gates_passed": chal_gate.passed_technical_gates,
            "challenger_production_allowed": chal_gate.overall_production_allowed,
            "blockers": chal_gate.blockers,
        }
