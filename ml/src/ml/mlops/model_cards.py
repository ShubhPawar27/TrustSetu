"""
ml/mlops/model_cards.py — Structured Model Card Generation & Validation (Phase 15.6).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


REQUIRED_MODEL_CARD_FIELDS = (
    "model_id",
    "version",
    "capability",
    "intended_use",
    "prohibited_uses",
    "training_data",
    "evaluation_metrics",
    "limitations",
    "governance_gates",
    "rollback_target",
)


def generate_model_card(
    *,
    model_id: str,
    version: str,
    capability: str,
    intended_use: str,
    training_data: dict[str, Any],
    evaluation_metrics: dict[str, Any],
    limitations: list[str],
    governance_gates: list[str],
    rollback_target: str,
    out_dir: Path,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    card = {
        "model_id": model_id,
        "version": version,
        "capability": capability,
        "intended_use": intended_use,
        "prohibited_uses": [
            "Autonomous NGO fraud or trustworthiness scoring (prohibited by S-04).",
            "Autonomous mutation of posted financial ledgers or review cases.",
            "Training on unconsented real NGO submissions (blocked by D-17).",
            "Exposing private evidence or internal scores on JANVISHWAS public portal.",
        ],
        "training_data": training_data,
        "evaluation_metrics": evaluation_metrics,
        "limitations": limitations,
        "governance_gates": governance_gates,
        "rollback_target": rollback_target,
    }
    json_path = out_dir / f"{model_id}_v{version}_model_card.json"
    json_path.write_text(json.dumps(card, indent=2), encoding="utf-8")

    md_lines = [
        f"# Model Card: {model_id} (v{version})",
        "",
        f"- **Capability:** {capability}",
        f"- **Rollback Target:** {rollback_target}",
        f"- **Governance Gates:** {', '.join(governance_gates)}",
        "",
        "## Intended Use",
        intended_use,
        "",
        "## Prohibited Uses",
        *[f"- {p}" for p in card["prohibited_uses"]],
        "",
        "## Limitations",
        *[f"- {lim}" for lim in limitations],
    ]
    md_path = out_dir / f"{model_id}_v{version}_model_card.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return json_path


def validate_model_card(card_path: Path) -> bool:
    if not card_path.exists():
        return False
    data = json.loads(card_path.read_text(encoding="utf-8"))
    return all(field in data and data[field] for field in REQUIRED_MODEL_CARD_FIELDS)
