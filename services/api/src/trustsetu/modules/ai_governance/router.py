"""
Restricted AI Operations & Governance API Router (`/api/v1/admin/ai-ops/*`).

Security contract:
- Strictly restricted to authenticated `PLATFORM_ADMIN` users.
- Platform/AI administrators NEVER receive private NGO financial ledger or document access here.
- Does NOT expose any production activation endpoint while D-17 through D-22 are pending.
- Supports live capability policy matrix inspection, SHA-256 artifact integrity verification,
  bounded-cardinality operational telemetry / Prometheus metrics, and transactional staging/research rollback.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import get_settings
from trustsetu.core.database import get_db
from trustsetu.core.object_storage import get_object_storage
from trustsetu.core.permissions import PLATFORM_ADMIN, require_authenticated, require_platform_role
from trustsetu.models.identity import User
from trustsetu.modules.ai_governance.policy import PENDING_DECISIONS, get_full_capability_matrix
from trustsetu.modules.ai_governance.registry_repo import (
    list_model_events_db,
    list_registered_models,
    rollback_model_version_db,
    verify_model_integrity_db,
)
from trustsetu.modules.ai_governance.telemetry import get_ai_telemetry
from trustsetu.modules.askjanvishwas.index_manager import get_askjanvishwas_index_manager
from trustsetu.modules.askjanvishwas.ml_bridge import get_explanation_providers_module
from trustsetu.modules.auth.router import get_current_user

router = APIRouter(prefix="/admin/ai-ops", tags=["AI Governance & MLOps"])


def _load_anomalylab_evaluation_summary() -> dict[str, Any] | None:
    repo_root = Path(__file__).resolve().parents[6]
    root = repo_root / "ml" / "artifacts" / "anomalylab" / "exp_15_5_001"
    metrics_path = root / "evaluation_metrics.json"
    schema_path = root / "feature_schema.json"
    if not metrics_path.exists():
        return None
    try:
        metrics_data = json.loads(metrics_path.read_text(encoding="utf-8"))
        schema_data = json.loads(schema_path.read_text(encoding="utf-8")) if schema_path.exists() else {}
        comparison_path = repo_root / "ml" / "reports" / "anomalylab_step07" / "exp_15_7_002_comparison.json"
        step07_models: list[dict[str, Any]] = []
        if comparison_path.exists():
            try:
                comp = json.loads(comparison_path.read_text(encoding="utf-8"))
                raw_results = comp.get("models") or comp.get("results") or []
                if isinstance(raw_results, list):
                    for row in raw_results:
                        if isinstance(row, dict):
                            raw_tm = row.get("test_at_fpr5")
                            tm: dict[str, Any] = raw_tm if isinstance(raw_tm, dict) else row
                            raw_legit = tm.get("legitimate_unusual")
                            legit: dict[str, Any] = raw_legit if isinstance(raw_legit, dict) else {}
                            step07_models.append(
                                {
                                    "name": row.get("name") or row.get("model"),
                                    "precision": tm.get("precision"),
                                    "recall": tm.get("recall"),
                                    "f1": tm.get("f1"),
                                    "pr_auc": tm.get("pr_auc"),
                                    "roc_auc": tm.get("roc_auc"),
                                    "legit_fpr": legit.get("fpr") if "fpr" in legit else tm.get("legit_fpr"),
                                }
                            )
            except (OSError, json.JSONDecodeError):
                step07_models = []
        return {
            "experiment_id": "exp_15_5_001",
            "mode": "offline_research_only",
            "feature_count": len(schema_data.get("features", [])) if isinstance(schema_data, dict) else None,
            "feature_schema_version": schema_data.get("version") if isinstance(schema_data, dict) else None,
            "test_metrics": metrics_data.get("test"),
            "time_forward_metrics": metrics_data.get("time_forward"),
            "step07_comparison": step07_models,
        }
    except (OSError, json.JSONDecodeError):
        return None


class VerifyModelRequest(BaseModel):
    version: str = Field(min_length=1, max_length=128)


class RollbackModelRequest(BaseModel):
    from_version: str = Field(min_length=1, max_length=128)
    to_version: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=5, max_length=500)
    revoke_from_version: bool = False


@router.get("/overview", status_code=200)
async def get_ai_ops_overview(
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return real capability policy matrix, registered models, pending decisions, and operational telemetry."""
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)

    settings = get_settings()
    models, db_persisted = await list_registered_models(db)
    await db.commit()
    events = await list_model_events_db(db, limit=30)
    capabilities = get_full_capability_matrix(check_artifacts=True)
    telemetry = get_ai_telemetry().snapshot()
    storage_ok = get_object_storage().health_check()
    prov_mod = get_explanation_providers_module()
    ollama_probe = (
        prov_mod.check_ollama_availability(
            base_url=settings.AI_PROVIDER_BASE_URL or "http://127.0.0.1:11434",
            timeout_seconds=1.5,
        )
        if hasattr(prov_mod, "check_ollama_availability")
        else {"available": False, "status": "unavailable", "installed_models": [], "reason": "probe_not_available"}
    )
    raw_models = ollama_probe.get("installed_models")
    installed_models: list[Any] = list(raw_models) if isinstance(raw_models, list) else []
    provider_readiness = {
        "explainmyalert": prov_mod.validate_ai_provider_config(
            ai_provider=settings.AI_PROVIDER,
            llm_enabled=settings.EXPLAINMYALERT_LLM_ENABLED,
            app_env=settings.APP_ENV,
            allow_in_production=settings.EXPLAINMYALERT_ALLOW_LLM_IN_PRODUCTION,
            privacy_approved=settings.AI_PROVIDER_PRIVACY_APPROVED,
            api_key=settings.AI_API_KEY,
            base_url=settings.AI_PROVIDER_BASE_URL,
            model_id=settings.AI_MODEL_ID,
        ),
        "askjanvishwas": prov_mod.validate_ai_provider_config(
            ai_provider=settings.AI_PROVIDER,
            llm_enabled=settings.ASKJANVISHWAS_LLM_ENABLED,
            app_env=settings.APP_ENV,
            allow_in_production=settings.ASKJANVISHWAS_ALLOW_LLM_IN_PRODUCTION,
            privacy_approved=settings.AI_PROVIDER_PRIVACY_APPROVED,
            api_key=settings.AI_API_KEY,
            base_url=settings.AI_PROVIDER_BASE_URL,
            model_id=settings.AI_MODEL_ID,
        ),
        "ollama_local": {
            "provider": "ollama_local",
            "status": str(ollama_probe.get("status", "unavailable")),
            "ready": bool(ollama_probe.get("available")) and bool(installed_models),
            "privacy_classification": "local_no_egress",
            "missing_fields": (
                []
                if installed_models
                else ["Local Ollama runtime + pulled model (optional)"]
            ),
            "reason": str(ollama_probe.get("reason", "unavailable")),
            "installed_models": installed_models,
        },
    }

    return {
        "data": {
            "environment": settings.APP_ENV,
            "production_ai_verdict": "NO-GO",
            "safety_posture": {
                "ai_provider": settings.AI_PROVIDER,
                "ai_model_id": settings.AI_MODEL_ID or None,
                "ai_provider_privacy_approved": settings.AI_PROVIDER_PRIVACY_APPROVED,
                "auto_retrain_enabled": False,
                "auto_promote_enabled": False,
                "proofextract_enabled": settings.PROOFEXTRACT_ENABLED,
                "explainmyalert_enabled": settings.EXPLAINMYALERT_ENABLED,
                "explainmyalert_llm_enabled": settings.EXPLAINMYALERT_LLM_ENABLED,
                "askjanvishwas_enabled": settings.ASKJANVISHWAS_ENABLED,
                "askjanvishwas_llm_enabled": settings.ASKJANVISHWAS_LLM_ENABLED,
            },
            "provider_readiness": provider_readiness,
            "anomalylab_evaluation": _load_anomalylab_evaluation_summary(),
            "pending_governance_decisions": [
                {"id": k, "description": v, "status": "Pending"}
                for k, v in PENDING_DECISIONS.items()
            ],
            "registry_persistence": "postgresql" if db_persisted else "manifest_read_only",
            "storage_healthy": storage_ok,
            "capabilities": capabilities,
            "models": models,
            "recent_lifecycle_events": events,
            "telemetry": telemetry,
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.post("/models/{model_id}/verify", status_code=200)
async def verify_registered_model(
    model_id: str,
    body: VerifyModelRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Run live SHA-256 checksum verification for a registered model version."""
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    req_id = getattr(request.state, "request_id", "unknown")

    result = await verify_model_integrity_db(db, model_id=model_id, version=body.version)
    if not result.get("valid"):
        get_ai_telemetry().record_checksum_failure(capability=model_id.split("_")[0])
    await record_audit_event(
        db,
        event_type="mlops.model_integrity_verified",
        entity_type="ml_model_version",
        entity_id=uuid.uuid5(uuid.NAMESPACE_URL, f"trustsetu:ml_model:{model_id}:{body.version}"),
        actor_user_id=user.id,
        change_summary={
            "model_id": model_id,
            "version": body.version,
            "valid": bool(result.get("valid")),
            "reason": result.get("reason"),
        },
        request_id=req_id,
    )
    await db.commit()
    return {"data": result, "request_id": req_id}


@router.post("/models/{model_id}/rollback", status_code=200)
async def rollback_registered_model(
    model_id: str,
    body: RollbackModelRequest,
    request: Request,
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Execute transactional staging/research rollback between two verified compatible versions."""
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    req_id = getattr(request.state, "request_id", "unknown")

    result = await rollback_model_version_db(
        db,
        model_id=model_id,
        from_version=body.from_version,
        to_version=body.to_version,
        reason=body.reason,
        actor_user_id=user.id,
        revoke_from_version=body.revoke_from_version,
    )
    # Invalidate runtime in-memory AskJANVISHWAS engine cache cleanly on rollback
    if model_id.startswith("askjanvishwas"):
        get_askjanvishwas_index_manager().invalidate_all()

    await record_audit_event(
        db,
        event_type="mlops.model_rollback",
        entity_type="ml_model_version",
        entity_id=uuid.uuid5(uuid.NAMESPACE_URL, f"trustsetu:ml_model:{model_id}:{body.to_version}"),
        actor_user_id=user.id,
        change_summary=result,
        request_id=req_id,
    )
    await db.commit()
    return {"data": result, "request_id": req_id}


@router.get("/metrics", response_class=PlainTextResponse, status_code=200)
async def export_ai_prometheus_metrics(
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> PlainTextResponse:
    """Export bounded-cardinality Prometheus AI metrics for authorized platform operations."""
    user = await require_authenticated(current_user)
    await require_platform_role(db, user.id, PLATFORM_ADMIN)
    return PlainTextResponse(get_ai_telemetry().export_prometheus_text(), media_type="text/plain")
