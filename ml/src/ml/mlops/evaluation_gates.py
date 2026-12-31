"""
ml/mlops/evaluation_gates.py — Policy-Driven Technical & Governance Release Gates (Phase 15.6).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ml.mlops.config import MlopsConfig, load_release_policy
from ml.mlops.model_cards import validate_model_card


@dataclass(frozen=True)
class GateEvaluationResult:
    capability: str
    model_id: str
    version: str
    passed_technical_gates: bool
    passed_governance_gates: bool
    overall_production_allowed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    blockers: list[str] = field(default_factory=list)


def evaluate_release_gates(
    *,
    model_entry: dict[str, Any],
    integrity_valid: bool,
    config: MlopsConfig | None = None,
    policies_dir: Path | None = None,
) -> GateEvaluationResult:
    cfg = config or MlopsConfig()
    cap = str(model_entry["capability"]).lower()
    policy = load_release_policy(cap, policies_dir=policies_dir)
    tech = policy.get("technical_gates", {})
    gov = policy.get("governance_gates", {})
    metrics = model_entry.get("metrics", {})

    checks: dict[str, bool] = {}
    blockers: list[str] = []

    if tech.get("require_checksum_verification", True):
        checks["checksum_integrity"] = bool(integrity_valid)
        if not integrity_valid:
            blockers.append("Artifact checksum verification failed or model is revoked.")

    if cap == "proofextract":
        f1 = float(metrics.get("field_f1", 0.0))
        num_em = float(metrics.get("numeric_exact_match", 0.0))
        lat = float(metrics.get("latency_p95_ms", 1e9))
        checks["min_field_f1"] = f1 >= float(tech.get("min_field_f1", 0.90))
        checks["min_numeric_exact_match"] = num_em >= float(tech.get("min_numeric_exact_match", 1.0))
        checks["max_latency_p95_ms"] = lat <= float(tech.get("max_latency_p95_ms", 2000.0))
    elif cap == "explainmyalert":
        cit = float(metrics.get("citation_accuracy", 0.0))
        num_c = float(metrics.get("numeric_consistency", 0.0))
        unsup = float(metrics.get("unsupported_claim_rate", 1.0))
        lat = float(metrics.get("latency_p95_ms", 1e9))
        checks["min_citation_accuracy"] = cit >= float(tech.get("min_citation_accuracy", 1.0))
        checks["min_numeric_consistency"] = num_c >= float(tech.get("min_numeric_consistency", 1.0))
        checks["max_unsupported_claim_rate"] = unsup <= float(tech.get("max_unsupported_claim_rate", 0.0))
        checks["max_latency_p95_ms"] = lat <= float(tech.get("max_latency_p95_ms", 500.0))
    elif cap == "askjanvishwas":
        cit_p = float(metrics.get("citation_precision", 0.0))
        leak = float(metrics.get("private_leak_rate", 1.0))
        abst = float(metrics.get("abstain_accuracy", 0.0))
        lat = float(metrics.get("latency_p95_ms", 1e9))
        checks["min_citation_precision"] = cit_p >= float(tech.get("min_citation_precision", 0.95))
        checks["max_private_leak_rate"] = leak <= float(tech.get("max_private_leak_rate", 0.0))
        checks["min_abstain_accuracy"] = abst >= float(tech.get("min_abstain_accuracy", 0.90))
        checks["max_latency_p95_ms"] = lat <= float(tech.get("max_latency_p95_ms", 750.0))
    elif cap == "anomalylab":
        pr_auc = float(metrics.get("pr_auc", 0.0))
        rec_k = float(metrics.get("recall_at_k", 0.0))
        fpr = float(metrics.get("false_positive_rate", 1.0))
        repro = bool(metrics.get("is_reproducible", False))
        lat = float(metrics.get("latency_p95_ms", 1e9))
        checks["min_pr_auc"] = pr_auc >= float(tech.get("min_pr_auc", 0.70))
        checks["min_recall_at_k"] = rec_k >= float(tech.get("min_recall_at_k", 0.65))
        checks["max_false_positive_rate"] = fpr <= float(tech.get("max_false_positive_rate", 0.05))
        checks["require_reproducibility"] = repro if tech.get("require_reproducibility", True) else True
        checks["max_latency_p95_ms"] = lat <= float(tech.get("max_latency_p95_ms", 250.0))

    for k, ok in checks.items():
        if not ok:
            blockers.append(f"Technical gate '{k}' failed.")

    passed_technical = all(checks.values())

    # Governance checks
    req_decisions = set(policy.get("required_decisions", []))
    pending = set(cfg.pending_decisions) & req_decisions
    has_card = True
    if gov.get("require_model_card", True):
        card_path = model_entry.get("model_card_path")
        has_card = isinstance(card_path, (str, Path)) and bool(card_path) and validate_model_card(Path(card_path))
        checks["model_card_valid"] = has_card
        if not has_card:
            blockers.append("Valid model card is required.")

    has_rollback = bool(model_entry.get("rollback_target"))
    checks["has_rollback_target"] = has_rollback
    if not has_rollback:
        blockers.append("Rollback target must be defined.")

    decisions_ok = len(pending) == 0
    checks["governance_decisions_approved"] = decisions_ok
    if not decisions_ok:
        blockers.append(f"Governance decisions pending: {sorted(pending)}")

    passed_governance = has_card and has_rollback and decisions_ok and not gov.get("offline_research_only", False)
    if gov.get("offline_research_only", False):
        blockers.append(f"Capability '{cap}' is restricted to offline research only.")

    return GateEvaluationResult(
        capability=cap,
        model_id=model_entry["model_id"],
        version=model_entry["version"],
        passed_technical_gates=passed_technical,
        passed_governance_gates=passed_governance,
        overall_production_allowed=passed_technical and passed_governance,
        checks=checks,
        blockers=blockers,
    )
