"""
ml/generators/ngo_generator.py — Synthetic NGO organization generator

Generates OrganizationRecord instances using seeded RNG and fictional pools.
No real government registration numbers, real org names, or personal data.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from ml.contracts.schemas import OrganizationRecord
from ml.generators.base import (
    DISTRICTS, INDIAN_STATES, SECTORS, SeededRNG,
)


class NGOGenerator:
    """Generate a reproducible corpus of synthetic NGO organizations."""

    DATASET_VERSION = "15.1.0"

    def __init__(self, seed: int = 42) -> None:
        self.rng = SeededRNG(seed)

    def generate(self, n: int) -> list[OrganizationRecord]:
        """Generate n synthetic NGO records."""
        orgs: list[OrganizationRecord] = []
        for i in range(n):
            org_id = self.rng.uuid()
            founded = self.rng.randint(1990, 2022)
            org = OrganizationRecord(
                org_id=org_id,
                name=self.rng.org_name(),
                registration_number=self.rng.registration_number(),
                sector=self.rng.choice(SECTORS),
                state=self.rng.choice(INDIAN_STATES),
                district=self.rng.choice(DISTRICTS),
                founded_year=founded,
                is_active=self.rng.random() > 0.05,  # 95% active
                created_at=self.rng.datetime_in_year(founded),
                is_synthetic=True,
                dataset_version=self.DATASET_VERSION,
                source_provenance=f"NGOGenerator(seed={self.rng.seed})",
            )
            orgs.append(org)
        return orgs

    def to_json(self, orgs: list[OrganizationRecord], output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        records = [o.model_dump(mode="json") for o in orgs]
        output_path.write_text(
            json.dumps(records, indent=2, default=str), encoding="utf-8"
        )

    def to_dicts(self, orgs: list[OrganizationRecord]) -> list[dict]:
        return [o.model_dump(mode="json") for o in orgs]
