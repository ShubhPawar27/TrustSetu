"""
ml/generators/anomaly_injector.py — Controlled anomaly injection for AnomalyLab

Injects labelled anomaly scenarios into an expenditure dataset.
Labels: ordinary | injected_anomaly | legitimate_unusual | unknown
NO fraud/not-fraud labels derived from review outcomes.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Optional

from ml.contracts.schemas import AnomalyFeatureRecord, ExpenditureRecord
from ml.generators.base import SeededRNG


@dataclass
class AnomalyScenario:
    code: str
    description: str
    multiplier: float  # Amount multiplier vs baseline
    category_shift: bool = False  # Whether to change the category


SCENARIOS: list[AnomalyScenario] = [
    AnomalyScenario("duplicate_amount", "Same amount on same day", multiplier=1.0),
    AnomalyScenario("off_category_spike", "Large amount in unexpected category", multiplier=8.0),
    AnomalyScenario("end_of_period_cluster", "Cluster of spend near grant end", multiplier=1.5),
    AnomalyScenario("round_number_unusual", "Unusually round large amount", multiplier=1.0),
    AnomalyScenario("missing_invoice_large", "Large spend without invoice ref", multiplier=3.0),
    AnomalyScenario("admin_overspend", "Admin > 25% of total spend", multiplier=4.0, category_shift=True),
]


class AnomalyInjector:
    """Inject labelled anomaly records into an expenditure list."""

    def __init__(self, seed: int = 999) -> None:
        self.rng = SeededRNG(seed)

    def inject(
        self,
        expenditures: list[ExpenditureRecord],
        n_inject: int = 50,
    ) -> tuple[list[ExpenditureRecord], list[str]]:
        """
        Returns (modified_expenditures, list_of_injected_expenditure_ids).
        Does NOT modify is_synthetic or dataset_version.
        """
        if n_inject > len(expenditures):
            n_inject = len(expenditures) // 10

        injected_ids: list[str] = []
        targets = self.rng.sample(expenditures, n_inject)
        modified = {e.expenditure_id: e for e in expenditures}

        for exp in targets:
            scenario = self.rng.choice(SCENARIOS)
            new_amount = (exp.amount * Decimal(str(scenario.multiplier))).quantize(Decimal("0.01"))
            new_cat = "admin" if scenario.category_shift else exp.category
            new_exp = ExpenditureRecord(
                **{
                    **exp.model_dump(),
                    "amount": new_amount,
                    "category": new_cat,
                    "invoice_reference": None if "missing_invoice" in scenario.code else exp.invoice_reference,
                    "description": f"[INJECTED:{scenario.code}] {exp.description}",
                }
            )
            modified[exp.expenditure_id] = new_exp
            injected_ids.append(exp.expenditure_id)

        return list(modified.values()), injected_ids

    def build_feature_records(
        self,
        expenditures: list[ExpenditureRecord],
        injected_ids: set[str],
        dataset_version: str = "15.1.0",
    ) -> list[AnomalyFeatureRecord]:
        """Build AnomalyFeatureRecord feature vectors with labels."""
        import math

        # Category statistics
        cat_amounts: dict[str, list[Decimal]] = {}
        for e in expenditures:
            if e.status == "posted":
                cat_amounts.setdefault(e.category, []).append(e.amount)

        cat_medians: dict[str, Decimal] = {}
        cat_mads: dict[str, Decimal] = {}
        for cat, amounts in cat_amounts.items():
            sorted_a = sorted(amounts)
            n = len(sorted_a)
            med = sorted_a[n // 2] if n % 2 == 1 else (sorted_a[n // 2 - 1] + sorted_a[n // 2]) / 2
            cat_medians[cat] = med
            mad_vals = sorted([abs(a - med) for a in sorted_a])
            cat_mads[cat] = mad_vals[n // 2] if n % 2 == 1 else (mad_vals[n // 2 - 1] + mad_vals[n // 2]) / 2

        records: list[AnomalyFeatureRecord] = []
        for exp in expenditures:
            if exp.status == "superseded":
                continue
            amount = exp.amount
            log_amount = float(math.log1p(float(amount))) if amount > 0 else None
            med = cat_medians.get(exp.category)
            mad = cat_mads.get(exp.category)
            dev = None
            if med is not None and mad is not None and mad > Decimal("0"):
                dev = float((amount - med) / mad)

            is_injected = exp.expenditure_id in injected_ids
            if is_injected:
                label = "injected_anomaly"
                scenario = "injected"
            elif dev is not None and abs(dev) > 5:
                label = "legitimate_unusual"
                scenario = None
            else:
                label = "ordinary"
                scenario = None

            rec = AnomalyFeatureRecord(
                record_id=self.rng.uuid(),
                expenditure_id=exp.expenditure_id,
                org_id=exp.org_id,
                grant_id=exp.grant_id,
                amount=amount,
                log_amount=log_amount,
                category=exp.category,
                category_median=med,
                category_mad=mad,
                deviation_from_median=dev,
                allocation_utilization=None,  # Computed in feature pipeline
                days_since_grant_start=None,
                transaction_frequency_30d=None,
                has_invoice_reference=exp.invoice_reference is not None,
                is_superseded=exp.status == "superseded",
                label=label,
                anomaly_scenario=scenario,
                is_injected=is_injected,
                is_synthetic=True,
                dataset_version=dataset_version,
                source_provenance=f"AnomalyInjector(seed={self.rng.seed})",
            )
            records.append(rec)
        return records
