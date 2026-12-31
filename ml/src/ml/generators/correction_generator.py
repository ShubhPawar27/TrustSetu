"""
ml/generators/correction_generator.py — Financial correction & revision chains

Generates realistic financial correction chains (posted -> superseded -> superseding)
and budget allocation revisions, preserving full audit provenance without deleting originals.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Tuple

from ml.contracts.schemas import BudgetAllocationRecord, ExpenditureRecord
from ml.generators.base import SeededRNG


DATASET_VERSION = "15.1.0"


class CorrectionGenerator:
    """Create superseding correction records for synthetic expenditures and budget allocations."""

    def __init__(self, seed: int = 4242) -> None:
        self.rng = SeededRNG(seed)

    def apply_expenditure_corrections(
        self,
        expenditures: list[ExpenditureRecord],
        correction_rate: float = 0.05,
    ) -> Tuple[list[ExpenditureRecord], int]:
        """
        Select a subset of posted expenditures (not already superseded) and create
        superseding correction records. Returns (all_records, n_corrected).
        """
        updated: list[ExpenditureRecord] = []
        n_corrected = 0
        for exp in expenditures:
            if exp.status != "posted" or self.rng.random() >= correction_rate:
                updated.append(exp)
                continue

            new_id = self.rng.uuid()
            # Adjust amount slightly (+/- 15%) to simulate typical invoice adjustment
            factor = Decimal(str(round(self.rng.uniform(0.85, 1.15), 2)))
            new_amount = max(Decimal("10.00"), (exp.amount * factor).quantize(Decimal("0.01")))
            corr_date = exp.expenditure_date + timedelta(days=self.rng.randint(1, 21))

            superseded_orig = ExpenditureRecord(
                **{
                    **exp.model_dump(),
                    "status": "superseded",
                    "superseded_by": new_id,
                }
            )
            replacement = ExpenditureRecord(
                expenditure_id=new_id,
                grant_id=exp.grant_id,
                project_id=exp.project_id,
                org_id=exp.org_id,
                allocation_id=exp.allocation_id,
                category=exp.category,
                amount=new_amount,
                currency=exp.currency,
                expenditure_date=corr_date,
                description=f"Superseding correction for {exp.expenditure_id[:8]}",
                invoice_reference=exp.invoice_reference,
                status="posted",
                superseded_by=None,
                created_at=datetime.combine(corr_date, datetime.min.time()),
                is_synthetic=True,
                dataset_version=DATASET_VERSION,
                source_provenance=f"CorrectionGenerator(seed={self.rng.seed})",
            )
            updated.append(superseded_orig)
            updated.append(replacement)
            n_corrected += 1

        return updated, n_corrected

    def apply_allocation_revisions(
        self,
        allocations: list[BudgetAllocationRecord],
        revision_rate: float = 0.05,
    ) -> Tuple[list[BudgetAllocationRecord], int]:
        """Create version=2 revised budget allocation entries for a sample of allocations."""
        revised: list[BudgetAllocationRecord] = list(allocations)
        n_revised = 0
        for alloc in allocations:
            if alloc.version != 1 or self.rng.random() >= revision_rate:
                continue
            factor = Decimal(str(round(self.rng.uniform(0.90, 1.10), 2)))
            new_amt = max(Decimal("100.00"), (alloc.allocated_amount * factor).quantize(Decimal("0.01")))
            rev = BudgetAllocationRecord(
                allocation_id=self.rng.uuid(),
                grant_id=alloc.grant_id,
                org_id=alloc.org_id,
                category=alloc.category,
                allocated_amount=new_amt,
                currency=alloc.currency,
                period_start=alloc.period_start,
                period_end=alloc.period_end,
                version=alloc.version + 1,
                created_at=alloc.created_at + timedelta(days=self.rng.randint(15, 90)),
                is_synthetic=True,
                dataset_version=DATASET_VERSION,
                source_provenance=f"CorrectionGenerator(seed={self.rng.seed})",
            )
            revised.append(rev)
            n_revised += 1
        return revised, n_revised
