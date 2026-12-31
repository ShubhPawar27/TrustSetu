"""
ml/mlops/security.py — Security, RBAC, safe serialization, real-data guard, and redaction.

Enforces:
- Synthetic-only data guard while Decision D-17 is pending.
- Safe artifact extensions (rejects raw .pkl/.pickle/.pt/.ckpt).
- Path traversal protection and opaque identifier validation.
- Least-privilege RBAC for MLOps registry, validation, promotion, and rollback.
- Sensitive field redaction for logs, manifests, and alerts.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ml.mlops.config import MlopsConfig

_IDENTIFIER_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$")
_SENSITIVE_KEYS = {
    "password",
    "secret",
    "token",
    "api_key",
    "access_key",
    "secret_key",
    "database_url",
    "db_url",
    "private_evidence",
    "raw_document_bytes",
    "storage_key",
    "authorization",
}

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "ML_ENGINEER": {"log_experiment", "register_dataset", "register_model", "run_eval", "check_drift", "create_backup"},
    "DATA_SCIENTIST": {"log_experiment", "register_dataset", "register_model", "run_eval", "check_drift"},
    "MODEL_VALIDATOR": {"validate_model", "run_eval", "check_drift"},
    "REVIEWER_LEAD": {"validate_model", "run_eval"},
    "RELEASE_APPROVER": {
        "validate_model",
        "approve_staging",
        "approve_production",
        "activate_model",
        "deprecate_model",
        "retire_model",
        "revoke_model",
        "rollback_model",
        "restore_backup",
    },
    "PLATFORM_GOVERNANCE": {
        "approve_staging",
        "approve_production",
        "activate_model",
        "deprecate_model",
        "retire_model",
        "revoke_model",
        "rollback_model",
        "create_backup",
        "restore_backup",
    },
    "NGO_ADMIN": set(),
    "NGO_FINANCE": set(),
    "PUBLIC_USER": set(),
}


class MlopsSecurityError(PermissionError):
    """Raised when an MLOps security or governance rule is violated."""


def sanitize_identifier(value: str, field_name: str = "identifier") -> str:
    if not value or not _IDENTIFIER_RE.match(value) or ".." in value:
        raise MlopsSecurityError(f"Invalid {field_name}: must match ^[a-zA-Z0-9][a-zA-Z0-9._-]{{0,127}}$ without '..'")
    return value


def safe_join(root: Path, *parts: str) -> Path:
    resolved_root = root.resolve()
    candidate = resolved_root.joinpath(*parts).resolve()
    if candidate != resolved_root and resolved_root not in candidate.parents:
        raise MlopsSecurityError("Path traversal attempt blocked.")
    return candidate


def authorize_mlops_action(actor_role: str, action: str) -> None:
    allowed = ROLE_PERMISSIONS.get(actor_role.upper(), set())
    if action not in allowed:
        raise MlopsSecurityError(
            f"Unauthorized MLOps action '{action}' for role '{actor_role}'."
        )


def validate_safe_artifact_format(file_path: Path, config: MlopsConfig | None = None) -> None:
    cfg = config or MlopsConfig()
    ext = file_path.suffix.lower()
    if ext in cfg.forbidden_extensions:
        raise MlopsSecurityError(
            f"Forbidden unsafe serialization format '{ext}' for artifact '{file_path.name}'. "
            "Use ONNX, JSON, Parquet, or manifest-verified Joblib."
        )
    if ext not in cfg.allowed_extensions:
        raise MlopsSecurityError(
            f"Unsupported artifact extension '{ext}' for '{file_path.name}'."
        )


def validate_synthetic_only_dataset(
    *,
    is_synthetic: bool,
    contains_real_ngo_data: bool = False,
    contains_pii: bool = False,
    config: MlopsConfig | None = None,
) -> None:
    cfg = config or MlopsConfig()
    if contains_pii:
        raise MlopsSecurityError("Datasets containing PII are strictly prohibited in TrustSetu360 MLOps.")
    if (not is_synthetic or contains_real_ngo_data) and not cfg.allow_real_ngo_data:
        raise MlopsSecurityError(
            "Real NGO data is blocked while Decision D-17 is pending. Only synthetic datasets are permitted."
        )


def redact_sensitive_fields(payload: Any) -> Any:
    if isinstance(payload, dict):
        cleaned: dict[str, Any] = {}
        for k, v in payload.items():
            lk = str(k).lower()
            if any(sk in lk for sk in _SENSITIVE_KEYS):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = redact_sensitive_fields(v)
        return cleaned
    if isinstance(payload, list):
        return [redact_sensitive_fields(item) for item in payload]
    if isinstance(payload, str):
        if "postgresql://" in payload or "postgres://" in payload or "minioadmin" in payload:
            return "[REDACTED_CONNECTION_OR_SECRET]"
        return payload
    return payload
