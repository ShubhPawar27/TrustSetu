"""
ml/mlops/degradation.py — Model Performance Degradation Detection (Phase 15.6).
"""
from __future__ import annotations

from typing import Any

from ml.mlops.config import MlopsConfig, load_release_policy


def check_performance_degradation(
    *,
    capability: str,
    observed_metrics: dict[str, Any],
    fallback_rate: float = 0.0,
    latency_p95_ms: float = 0.0,
    config: MlopsConfig | None = None,
) -> dict[str, Any]:
    cfg = config or MlopsConfig()
    policy = load_release_policy(capability)
    tech = policy.get("technical_gates", {})
    degradations: list[str] = []

    if fallback_rate > cfg.fallback_rate_warning:
        degradations.append(f"fallback_rate {fallback_rate:.3f} > {cfg.fallback_rate_warning:.3f}")
    if latency_p95_ms > cfg.latency_p95_warning_ms:
        degradations.append(f"latency_p95_ms {latency_p95_ms:.1f} > {cfg.latency_p95_warning_ms:.1f}")

    cap = capability.lower()
    if cap == "anomalylab":
        if "pr_auc" in observed_metrics and float(observed_metrics["pr_auc"]) < float(tech.get("min_pr_auc", 0.70)):
            degradations.append(f"pr_auc {observed_metrics['pr_auc']} < {tech.get('min_pr_auc')}")
    elif cap == "proofextract":
        if "field_f1" in observed_metrics and float(observed_metrics["field_f1"]) < float(tech.get("min_field_f1", 0.90)):
            degradations.append(f"field_f1 {observed_metrics['field_f1']} < {tech.get('min_field_f1')}")
    elif cap == "explainmyalert":
        if float(observed_metrics.get("citation_accuracy", 1.0)) < 1.0:
            degradations.append("citation_accuracy dropped below 1.0")
        if float(observed_metrics.get("unsupported_claim_rate", 0.0)) > 0.0:
            degradations.append("unsupported_claim_rate > 0.0")
    elif cap == "askjanvishwas":
        if float(observed_metrics.get("private_leak_rate", 0.0)) > 0.0:
            degradations.append("CRITICAL: private_leak_rate > 0.0")
        if "citation_precision" in observed_metrics and float(observed_metrics["citation_precision"]) < float(
            tech.get("min_citation_precision", 0.95)
        ):
            degradations.append("citation_precision below policy minimum")

    return {
        "capability": cap,
        "degraded": len(degradations) > 0,
        "degradations": degradations,
        "auto_rollback_requires_human_confirmation": True,
    }
