"""
ml/configs/generation_config.py — Dataset generation profiles

Three profiles: small (CI/fast), medium (testing), large (benchmark).
All profiles use deterministic seeds for reproducibility.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class GenerationProfile:
    """Configuration profile for synthetic dataset generation."""
    name: str
    seed: int
    n_orgs: int
    n_projects_per_org: tuple[int, int]   # (min, max)
    n_grants_per_project: tuple[int, int]
    n_receipts_per_grant: tuple[int, int]
    n_allocations_per_grant: tuple[int, int]
    n_expenditures_per_grant: tuple[int, int]
    n_documents_per_org: int
    anomaly_rate: float = 0.05  # fraction of expenditures with injected anomalies
    correction_rate: float = 0.08  # fraction of expenditures that have corrections
    dataset_version: str = "15.1.0"
    sectors: tuple[str, ...] = (
        "education", "health", "livelihood", "environment",
        "women_empowerment", "child_welfare", "disaster_relief",
        "rural_development", "urban_development", "arts_culture",
    )
    states: tuple[str, ...] = (
        "Maharashtra", "Karnataka", "Tamil Nadu", "Uttar Pradesh",
        "Rajasthan", "Gujarat", "West Bengal", "Odisha",
        "Madhya Pradesh", "Bihar",
    )


# Golden fixture targets — exact financial reconciliation
GOLDEN_AWARD = Decimal("1200000.00")
GOLDEN_RECEIVED = Decimal("1000000.00")
GOLDEN_SPENT = Decimal("760000.00")
GOLDEN_REMAINING_AWARD = Decimal("440000.00")     # 1200000 - 760000
GOLDEN_REMAINING_RECEIVED = Decimal("240000.00")  # 1000000 - 760000
GOLDEN_UNDISBURSED = Decimal("200000.00")          # 1200000 - 1000000


PROFILES: dict[str, GenerationProfile] = {
    "small": GenerationProfile(
        name="small",
        seed=42,
        n_orgs=100,
        n_projects_per_org=(1, 3),
        n_grants_per_project=(1, 2),
        n_receipts_per_grant=(1, 3),
        n_allocations_per_grant=(2, 5),
        n_expenditures_per_grant=(5, 20),
        n_documents_per_org=5,
    ),
    "medium": GenerationProfile(
        name="medium",
        seed=100,
        n_orgs=500,
        n_projects_per_org=(2, 5),
        n_grants_per_project=(1, 3),
        n_receipts_per_grant=(1, 4),
        n_allocations_per_grant=(3, 7),
        n_expenditures_per_grant=(10, 40),
        n_documents_per_org=15,
    ),
    "large": GenerationProfile(
        name="large",
        seed=200,
        n_orgs=1000,
        n_projects_per_org=(5, 5),
        n_grants_per_project=(2, 2),
        n_receipts_per_grant=(2, 2),
        n_allocations_per_grant=(3, 3),
        n_expenditures_per_grant=(10, 10),
        n_documents_per_org=2,
    ),
}


def get_profile(name: str) -> GenerationProfile:
    if name not in PROFILES:
        raise ValueError(f"Unknown profile '{name}'. Available: {list(PROFILES)}")
    return PROFILES[name]
