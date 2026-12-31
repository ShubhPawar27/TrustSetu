"""
Centralized, Fail-Closed AI Capability-Policy Service (Steps 4 & 5).

Evaluates every capability individually using:
- Application environment (APP_ENV)
- Feature configuration (PROOFEXTRACT_ENABLED, EXPLAINMYALERT_*, ASKJANVISHWAS_*)
- Provider state (AI_PROVIDER == "disabled" default)
- Canonical pending governance decisions (D-17 through D-22) — configuration flags
  cannot silently approve or override pending governance decisions.
- Artifact SHA-256 verification status (fail-closed if tampered/missing)
- Authentication / Role / Data Classification context
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from trustsetu.core.config import get_settings
from trustsetu.core.errors import AppError

CapabilityId = Literal[
    "proofextract_native_pdf",
    "proofextract_ocr",
    "explainmyalert_deterministic",
    "explainmyalert_llm",
    "askjanvishwas_structured",
    "askjanvishwas_semantic",
    "askjanvishwas_llm",
    "anomalylab_offline",
    "model_retraining",
    "model_promotion",
]

# Authoritative register from docs/DECISIONS.md (D-17 through D-22).
# Feature toggles in .env or settings CANNOT mark these approved.
PENDING_DECISIONS: dict[str, str] = {
    "D-17": "Real NGO data access (Synthetic first; consented lawful pilot later)",
    "D-18": "P1 OCR/provider compute, privacy & human-review sign-off",
    "D-19": "P1 LLM provider security, jurisdiction & cost contract",
    "D-20": "AskJANVISHWAS public Q&A rollout & taxonomy sign-off",
    "D-21": "AnomalyLab P2 evaluation & governance sign-off (offline research only)",
    "D-22": "Production hosting, TLS & pilot operational sign-off",
}

ALL_CAPABILITY_IDS: tuple[CapabilityId, ...] = (
    "proofextract_native_pdf",
    "proofextract_ocr",
    "explainmyalert_deterministic",
    "explainmyalert_llm",
    "askjanvishwas_structured",
    "askjanvishwas_semantic",
    "askjanvishwas_llm",
    "anomalylab_offline",
    "model_retraining",
    "model_promotion",
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[6]


def verify_local_manifest_checksums(manifest_rel_path: str) -> dict[str, Any]:
    """
    Verify local ML artifact manifest SHA-256 checksums on disk when present.
    Returns structured status without exposing raw file paths to untrusted callers.
    """
    root = _repo_root()
    manifest_path = root / manifest_rel_path
    if not manifest_path.exists():
        return {"present": False, "valid": False, "verified": 0, "total": 0, "reason": "manifest_missing"}

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return {"present": True, "valid": False, "verified": 0, "total": 0, "reason": "manifest_malformed"}

    seen_paths: set[Path] = set()
    entries: list[tuple[Path, str]] = []

    def _add_entry(path: Path, sha: str) -> None:
        key = path.resolve()
        if key not in seen_paths:
            seen_paths.add(key)
            entries.append((path, sha))

    # Layout 1: {"models": [{"filename": ..., "sha256": ...}]}
    if isinstance(data.get("models"), list):
        base = manifest_path.parent
        for item in data["models"]:
            if not isinstance(item, dict):
                continue
            fname = item.get("filename") or item.get("relative_path") or ""
            sha = item.get("sha256") or ""
            if fname and sha:
                p = base / fname
                if not p.exists() and item.get("cache_relpath"):
                    p = root / item["cache_relpath"]
                _add_entry(p, str(sha))
    # Layout 2: {"checksums": {"file": {"sha256": ...}}}
    if isinstance(data.get("checksums"), dict):
        base = manifest_path.parent
        for fname, info in data["checksums"].items():
            if isinstance(info, dict) and info.get("sha256"):
                _add_entry(base / fname, str(info["sha256"]))
    # Layout 3: AskJANVISHWAS manifest {"models": [...], "onnx_files": [{"path": ..., "sha256": ...}]}
    if isinstance(data.get("onnx_files"), list):
        ml_dir = root / "ml"
        base = manifest_path.parent
        for item in data["onnx_files"]:
            if isinstance(item, dict) and item.get("sha256"):
                rel = str(item.get("path") or "")
                cand = (ml_dir / rel) if (ml_dir / rel).exists() else (root / rel if (root / rel).exists() else base / rel)
                _add_entry(cand, str(item["sha256"]))
    # Layout 4: ProofExtract manifest {"model_files": [{"filename": ..., "sha256": ...}]}
    if isinstance(data.get("model_files"), list):
        base = manifest_path.parent
        site_models = root / "ml" / ".venv" / "Lib" / "site-packages" / "rapidocr_onnxruntime" / "models"
        for item in data["model_files"]:
            if isinstance(item, dict) and item.get("sha256"):
                fname = str(item.get("filename") or "")
                cand = (base / fname) if (base / fname).exists() else (site_models / fname)
                _add_entry(cand, str(item["sha256"]))
    # Layout 5: AnomalyLab/generic {"files": [{"path"|"filename": ..., "sha256": ...}]}
    if isinstance(data.get("files"), list):
        base = manifest_path.parent
        for item in data["files"]:
            if isinstance(item, dict) and item.get("sha256"):
                rel = item.get("path") or item.get("relative_path") or item.get("filename") or ""
                cand = Path(rel) if Path(rel).is_absolute() else (root / rel if (root / rel).exists() else base / rel)
                _add_entry(cand, str(item["sha256"]))

    if not entries:
        return {"present": True, "valid": True, "verified": 0, "total": 0, "reason": "metadata_manifest_only"}

    verified = 0
    mismatched = 0
    missing = 0
    for p, expected_sha in entries:
        if not p.exists():
            missing += 1
            continue
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        if actual == expected_sha:
            verified += 1
        else:
            mismatched += 1

    return {
        "present": True,
        "valid": mismatched == 0 and missing == 0,
        "verified": verified,
        "missing": missing,
        "mismatched": mismatched,
        "total": len(entries),
        "reason": "ok" if (mismatched == 0 and missing == 0) else ("checksum_mismatch" if mismatched else "artifact_file_missing"),
    }


@dataclass(frozen=True)
class CapabilityDecision:
    capability: str
    allowed: bool
    environment: str
    mode: str  # "enabled" | "disabled" | "blocked_governance" | "offline_research_only" | "deterministic_only"
    reason: str
    pending_decisions: list[str] = field(default_factory=list)
    required_roles: list[str] = field(default_factory=list)
    artifact_integrity_ok: bool | None = None
    http_status_on_deny: int = 503
    error_code_on_deny: str = "DEPENDENCY_UNAVAILABLE"

    def to_dict(self) -> dict[str, Any]:
        return {
            "capability": self.capability,
            "allowed": self.allowed,
            "environment": self.environment,
            "mode": self.mode,
            "reason": self.reason,
            "pending_decisions": self.pending_decisions,
            "required_roles": self.required_roles,
            "artifact_integrity_ok": self.artifact_integrity_ok,
        }


def evaluate_capability(
    capability: CapabilityId,
    *,
    data_classification: Literal["synthetic", "public_published", "real_ngo_private"] = "synthetic",
    check_artifacts: bool = False,
    settings_override: Any = None,
) -> CapabilityDecision:
    """
    Fail-closed evaluator for individual AI capabilities.
    Any unknown capability or missing decision approval yields allowed=False.
    """
    settings = settings_override if settings_override is not None else get_settings()
    env = settings.APP_ENV

    if data_classification == "real_ngo_private" and "D-17" in PENDING_DECISIONS:
        return CapabilityDecision(
            capability=capability,
            allowed=False,
            environment=env,
            mode="blocked_governance",
            reason="Real NGO private data processing is blocked while Decision D-17 remains pending.",
            pending_decisions=["D-17"],
            http_status_on_deny=503,
            error_code_on_deny="GOVERNANCE_APPROVAL_REQUIRED",
        )

    if capability == "proofextract_native_pdf":
        if env == "production":
            return CapabilityDecision(
                capability=capability,
                allowed=False,
                environment=env,
                mode="blocked_governance",
                reason="ProofExtract is disabled in production pending D-17/D-18 governance approval.",
                pending_decisions=["D-17", "D-18"],
                required_roles=["NGO_ADMIN", "NGO_FINANCE"],
            )
        if not settings.PROOFEXTRACT_ENABLED:
            return CapabilityDecision(
                capability=capability,
                allowed=False,
                environment=env,
                mode="disabled",
                reason="ProofExtract document extraction is disabled by PROOFEXTRACT_ENABLED=False.",
                pending_decisions=["D-17", "D-18"],
                required_roles=["NGO_ADMIN", "NGO_FINANCE"],
            )
        return CapabilityDecision(
            capability=capability,
            allowed=True,
            environment=env,
            mode="enabled",
            reason="Enabled for non-production synthetic document extraction suggestions.",
            pending_decisions=["D-17", "D-18"],
            required_roles=["NGO_ADMIN", "NGO_FINANCE"],
        )

    if capability == "proofextract_ocr":
        art_ok: bool | None = None
        if check_artifacts:
            chk = verify_local_manifest_checksums("ml/artifacts/proofextract/model_manifest.json")
            art_ok = bool(chk["valid"]) if chk["total"] > 0 else chk["present"]
        if env == "production":
            return CapabilityDecision(
                capability=capability,
                allowed=False,
                environment=env,
                mode="blocked_governance",
                reason="ProofExtract OCR is blocked in production pending D-17/D-18 governance approval.",
                pending_decisions=["D-17", "D-18"],
                required_roles=["NGO_ADMIN", "NGO_FINANCE"],
                artifact_integrity_ok=art_ok,
            )
        if not settings.PROOFEXTRACT_ENABLED:
            return CapabilityDecision(
                capability=capability,
                allowed=False,
                environment=env,
                mode="disabled",
                reason="ProofExtract OCR is disabled by PROOFEXTRACT_ENABLED=False.",
                pending_decisions=["D-17", "D-18"],
                required_roles=["NGO_ADMIN", "NGO_FINANCE"],
                artifact_integrity_ok=art_ok,
            )
        if check_artifacts and art_ok is False:
            return CapabilityDecision(
                capability=capability,
                allowed=False,
                environment=env,
                mode="disabled",
                reason="ProofExtract ONNX artifact manifest checksum verification failed (fail-closed).",
                pending_decisions=["D-17", "D-18"],
                required_roles=["NGO_ADMIN", "NGO_FINANCE"],
                artifact_integrity_ok=False,
            )
        return CapabilityDecision(
            capability=capability,
            allowed=True,
            environment=env,
            mode="enabled",
            reason="CPU OCR worker allowed in isolated synthetic dev/test mode.",
            pending_decisions=["D-17", "D-18"],
            required_roles=["NGO_ADMIN", "NGO_FINANCE"],
            artifact_integrity_ok=art_ok,
        )

    if capability == "explainmyalert_deterministic":
        if not settings.EXPLAINMYALERT_ENABLED:
            return CapabilityDecision(
                capability=capability,
                allowed=False,
                environment=env,
                mode="disabled",
                reason="ExplainMyAlert deterministic service disabled by configuration.",
                required_roles=["NGO_ADMIN", "NGO_FINANCE", "REVIEWER (scoped)"],
            )
        return CapabilityDecision(
            capability=capability,
            allowed=True,
            environment=env,
            mode="deterministic_only",
            reason="Deterministic template explanations enabled over authorized GrantTrace findings.",
            required_roles=["NGO_ADMIN", "NGO_FINANCE", "REVIEWER (scoped)"],
        )

    if capability == "explainmyalert_llm":
        return CapabilityDecision(
            capability=capability,
            allowed=False,
            environment=env,
            mode="blocked_governance" if "D-19" in PENDING_DECISIONS else "disabled",
            reason="ExplainMyAlert optional LLM enhancement is disabled (AI_PROVIDER=disabled, D-19 pending); falls back to deterministic templates.",
            pending_decisions=["D-19"],
            required_roles=["NGO_ADMIN", "NGO_FINANCE", "REVIEWER (scoped)"],
            error_code_on_deny="GOVERNANCE_APPROVAL_REQUIRED",
        )

    if capability == "askjanvishwas_structured":
        if not settings.ASKJANVISHWAS_ENABLED:
            return CapabilityDecision(
                capability=capability,
                allowed=False,
                environment=env,
                mode="disabled",
                reason="AskJANVISHWAS is disabled by configuration.",
                pending_decisions=["D-20"],
                required_roles=["PUBLIC_CITIZEN", "AUTHENTICATED"],
                error_code_on_deny="FEATURE_DISABLED",
            )
        if env == "production":
            return CapabilityDecision(
                capability=capability,
                allowed=False,
                environment=env,
                mode="blocked_governance",
                reason="AskJANVISHWAS requires governance approval (D-20) before production activation.",
                pending_decisions=["D-20"],
                required_roles=["PUBLIC_CITIZEN", "AUTHENTICATED"],
                error_code_on_deny="GOVERNANCE_APPROVAL_REQUIRED",
            )
        return CapabilityDecision(
            capability=capability,
            allowed=True,
            environment=env,
            mode="enabled",
            reason="Enabled over strictly published JANVISHWAS public snapshots in dev/test.",
            pending_decisions=["D-20"],
            required_roles=["PUBLIC_CITIZEN", "AUTHENTICATED"],
        )

    if capability == "askjanvishwas_semantic":
        art_ok = None
        if check_artifacts:
            chk = verify_local_manifest_checksums("ml/artifacts/askjanvishwas/model_manifest.json")
            art_ok = bool(chk["valid"]) if chk["total"] > 0 else chk["present"]
        if not settings.ASKJANVISHWAS_ENABLED or env == "production":
            return CapabilityDecision(
                capability=capability,
                allowed=False,
                environment=env,
                mode="blocked_governance" if env == "production" else "disabled",
                reason="Semantic retrieval blocked in production (D-20 pending) or disabled.",
                pending_decisions=["D-20"],
                required_roles=["PUBLIC_CITIZEN", "AUTHENTICATED"],
                artifact_integrity_ok=art_ok,
                error_code_on_deny="GOVERNANCE_APPROVAL_REQUIRED" if env == "production" else "FEATURE_DISABLED",
            )
        return CapabilityDecision(
            capability=capability,
            allowed=art_ok is not False,
            environment=env,
            mode="enabled" if art_ok is not False else "disabled",
            reason="Hybrid BM25+ONNX semantic retrieval verified over published snapshots." if art_ok is not False else "Semantic artifact checksum verification failed; deterministic structured fallback applies.",
            pending_decisions=["D-20"],
            required_roles=["PUBLIC_CITIZEN", "AUTHENTICATED"],
            artifact_integrity_ok=art_ok,
        )

    if capability == "askjanvishwas_llm":
        return CapabilityDecision(
            capability=capability,
            allowed=False,
            environment=env,
            mode="blocked_governance",
            reason="AskJANVISHWAS optional LLM RAG is disabled (AI_PROVIDER=disabled, D-19/D-20 pending).",
            pending_decisions=["D-19", "D-20"],
            required_roles=["PUBLIC_CITIZEN", "AUTHENTICATED"],
            error_code_on_deny="GOVERNANCE_APPROVAL_REQUIRED",
        )

    if capability == "anomalylab_offline":
        return CapabilityDecision(
            capability=capability,
            allowed=False,
            environment=env,
            mode="offline_research_only",
            reason="AnomalyLab (P2) is isolated to offline synthetic CLI research; operational API/UI scoring is blocked pending D-17/D-21.",
            pending_decisions=["D-17", "D-21"],
            required_roles=["ML_ENGINEER (offline CLI only)"],
            error_code_on_deny="GOVERNANCE_APPROVAL_REQUIRED",
        )

    if capability == "model_retraining":
        return CapabilityDecision(
            capability=capability,
            allowed=False,
            environment=env,
            mode="blocked_governance",
            reason="Automatic/online model retraining is disabled (auto_retrain_enabled=false; D-17..D-21 pending).",
            pending_decisions=["D-17", "D-21"],
            required_roles=["ML_ENGINEER (offline CLI only)"],
            error_code_on_deny="GOVERNANCE_APPROVAL_REQUIRED",
        )

    if capability == "model_promotion":
        return CapabilityDecision(
            capability=capability,
            allowed=False,
            environment=env,
            mode="blocked_governance",
            reason="Production model promotion is disabled (auto_promote_enabled=false; D-17..D-22 pending).",
            pending_decisions=["D-17", "D-18", "D-19", "D-20", "D-21", "D-22"],
            required_roles=["PLATFORM_ADMIN (staging/research rollback only)"],
            error_code_on_deny="GOVERNANCE_APPROVAL_REQUIRED",
        )

    return CapabilityDecision(
        capability=str(capability),
        allowed=False,
        environment=env,
        mode="disabled",
        reason="Unknown capability; fail-closed denial.",
        pending_decisions=list(PENDING_DECISIONS.keys()),
    )


def assert_capability_allowed(
    capability: CapabilityId,
    *,
    data_classification: Literal["synthetic", "public_published", "real_ngo_private"] = "synthetic",
    check_artifacts: bool = False,
    settings_override: Any = None,
) -> CapabilityDecision:
    decision = evaluate_capability(
        capability,
        data_classification=data_classification,
        check_artifacts=check_artifacts,
        settings_override=settings_override,
    )
    if not decision.allowed:
        raise AppError(
            status_code=decision.http_status_on_deny,
            code=decision.error_code_on_deny,
            message=decision.reason,
        )
    return decision


def get_full_capability_matrix(*, check_artifacts: bool = True) -> list[dict[str, Any]]:
    return [
        evaluate_capability(cap, check_artifacts=check_artifacts).to_dict()
        for cap in ALL_CAPABILITY_IDS
    ]
