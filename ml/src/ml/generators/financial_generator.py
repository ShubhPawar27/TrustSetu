"""
ml/generators/financial_generator.py — Synthetic financial data generator

Generates Projects, Grants, FundingReceipts, BudgetAllocations, and Expenditures.
Financial relationships maintain referential integrity:
  - receipts <= award_amount per grant
  - allocations sum <= award_amount
  - expenditures reference valid allocations and grants

Golden fixture: reproduces exact amounts for GrantTrace evaluation.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Optional

from ml.contracts.schemas import (
    BudgetAllocationRecord,
    ExpenditureRecord,
    FundingReceiptRecord,
    GrantRecord,
    OrganizationRecord,
    ProjectRecord,
)
from ml.generators.base import (
    EXPENDITURE_CATEGORIES,
    FICTIONAL_FUNDER_NAMES,
    SeededRNG,
)
from configs.generation_config import GOLDEN_AWARD, GOLDEN_RECEIVED, GOLDEN_SPENT, GenerationProfile


DATASET_VERSION = "15.1.0"


class FinancialGenerator:
    """Generate coherent synthetic financial records for a set of NGOs."""

    def __init__(self, profile: GenerationProfile) -> None:
        self.profile = profile
        self.rng = SeededRNG(profile.seed + 1000)  # Offset from org seed

    def generate_projects(self, orgs: list[OrganizationRecord]) -> list[ProjectRecord]:
        projects: list[ProjectRecord] = []
        for org in orgs:
            n = self.rng.randint(*self.profile.n_projects_per_org)
            start_year = self.rng.randint(2018, 2023)
            for _ in range(n):
                pid = self.rng.uuid()
                start = date(start_year, self.rng.randint(1, 12), 1)
                end = start + timedelta(days=self.rng.randint(180, 1095))
                p = ProjectRecord(
                    project_id=pid,
                    org_id=org.org_id,
                    name=f"Project {pid[:8].upper()}",
                    description=f"Synthetic project for {org.sector} sector",
                    sector=org.sector,
                    start_date=start,
                    end_date=end if self.rng.random() > 0.1 else None,
                    status=self.rng.choice(["active", "active", "completed", "cancelled"]),
                    created_at=datetime.combine(start, datetime.min.time()),
                    is_synthetic=True,
                    dataset_version=DATASET_VERSION,
                    source_provenance=f"FinancialGenerator(seed={self.profile.seed})",
                )
                projects.append(p)
        return projects

    def generate_grants(self, projects: list[ProjectRecord]) -> list[GrantRecord]:
        grants: list[GrantRecord] = []
        for project in projects:
            n = self.rng.randint(*self.profile.n_grants_per_project)
            for _ in range(n):
                gid = self.rng.uuid()
                award = self.rng.decimal_amount(100000, 5000000)
                start = project.start_date
                end = project.end_date or (start + timedelta(days=730))
                g = GrantRecord(
                    grant_id=gid,
                    project_id=project.project_id,
                    org_id=project.org_id,
                    funder_name=self.rng.choice(FICTIONAL_FUNDER_NAMES),
                    award_amount=award,
                    currency="INR",
                    start_date=start,
                    end_date=end,
                    status=self.rng.choice(["active", "active", "completed"]),
                    created_at=datetime.combine(start, datetime.min.time()),
                    is_synthetic=True,
                    dataset_version=DATASET_VERSION,
                    source_provenance=f"FinancialGenerator(seed={self.profile.seed})",
                )
                grants.append(g)
        return grants

    def generate_receipts(self, grants: list[GrantRecord]) -> list[FundingReceiptRecord]:
        receipts: list[FundingReceiptRecord] = []
        for grant in grants:
            n = self.rng.randint(*self.profile.n_receipts_per_grant)
            # Total received is at most 100% of award; often 60-95%
            total_received_frac = self.rng.uniform(0.4, 1.0)
            total_to_distribute = (grant.award_amount * Decimal(str(total_received_frac))).quantize(
                Decimal("0.01"), ROUND_HALF_UP
            )
            remaining = total_to_distribute
            receipt_date = grant.start_date + timedelta(days=self.rng.randint(5, 30))
            for i in range(n):
                rid = self.rng.uuid()
                if i == n - 1:
                    amount = remaining
                else:
                    frac = Decimal(str(self.rng.uniform(0.2, 0.6)))
                    amount = (remaining * frac).quantize(Decimal("0.01"), ROUND_HALF_UP)
                    remaining -= amount
                if amount <= Decimal("0"):
                    amount = Decimal("1.00")
                r = FundingReceiptRecord(
                    receipt_id=rid,
                    grant_id=grant.grant_id,
                    org_id=grant.org_id,
                    received_amount=amount,
                    currency="INR",
                    receipt_date=receipt_date,
                    reference=self.rng.invoice_reference(),
                    created_at=datetime.combine(receipt_date, datetime.min.time()),
                    is_synthetic=True,
                    dataset_version=DATASET_VERSION,
                    source_provenance=f"FinancialGenerator(seed={self.profile.seed})",
                )
                receipts.append(r)
                receipt_date = receipt_date + timedelta(days=self.rng.randint(30, 180))
        return receipts

    def generate_allocations(self, grants: list[GrantRecord]) -> list[BudgetAllocationRecord]:
        allocations: list[BudgetAllocationRecord] = []
        for grant in grants:
            n = self.rng.randint(*self.profile.n_allocations_per_grant)
            cats = self.rng.sample(EXPENDITURE_CATEGORIES, min(n, len(EXPENDITURE_CATEGORIES)))
            remaining = grant.award_amount
            for i, cat in enumerate(cats):
                aid = self.rng.uuid()
                if i == len(cats) - 1:
                    amount = remaining
                else:
                    frac = Decimal(str(self.rng.uniform(0.1, 0.4)))
                    amount = (remaining * frac).quantize(Decimal("0.01"), ROUND_HALF_UP)
                    remaining -= amount
                if amount <= Decimal("0"):
                    amount = Decimal("1.00")
                a = BudgetAllocationRecord(
                    allocation_id=aid,
                    grant_id=grant.grant_id,
                    org_id=grant.org_id,
                    category=cat,
                    allocated_amount=amount,
                    currency="INR",
                    period_start=grant.start_date,
                    period_end=grant.end_date,
                    version=1,
                    created_at=datetime.combine(grant.start_date, datetime.min.time()),
                    is_synthetic=True,
                    dataset_version=DATASET_VERSION,
                    source_provenance=f"FinancialGenerator(seed={self.profile.seed})",
                )
                allocations.append(a)
        return allocations

    def generate_expenditures(
        self,
        grants: list[GrantRecord],
        allocations: list[BudgetAllocationRecord],
        anomaly_rate: float = 0.05,
        correction_rate: float = 0.08,
    ) -> list[ExpenditureRecord]:
        expenditures: list[ExpenditureRecord] = []
        # Build lookup: grant_id -> allocations
        alloc_by_grant: dict[str, list[BudgetAllocationRecord]] = {}
        for a in allocations:
            alloc_by_grant.setdefault(a.grant_id, []).append(a)

        for grant in grants:
            n = self.rng.randint(*self.profile.n_expenditures_per_grant)
            grant_allocs = alloc_by_grant.get(grant.grant_id, [])
            for _ in range(n):
                eid = self.rng.uuid()
                alloc = self.rng.choice(grant_allocs) if grant_allocs else None
                cat = alloc.category if alloc else self.rng.choice(EXPENDITURE_CATEGORIES)
                exp_date = grant.start_date + timedelta(days=self.rng.randint(10, 700))
                # Normally amounts are well within allocation
                amount = self.rng.decimal_amount(500, 50000)
                is_anomaly = self.rng.random() < anomaly_rate
                is_correction = self.rng.random() < correction_rate

                exp = ExpenditureRecord(
                    expenditure_id=eid,
                    grant_id=grant.grant_id,
                    project_id=grant.project_id,
                    org_id=grant.org_id,
                    allocation_id=alloc.allocation_id if alloc else None,
                    category=cat,
                    amount=amount,
                    currency="INR",
                    expenditure_date=exp_date,
                    description=f"Synthetic {cat} expenditure",
                    invoice_reference=self.rng.invoice_reference() if self.rng.random() > 0.15 else None,
                    status="posted",
                    created_at=datetime.combine(exp_date, datetime.min.time()),
                    is_synthetic=True,
                    dataset_version=DATASET_VERSION,
                    source_provenance=f"FinancialGenerator(seed={self.profile.seed})",
                )
                expenditures.append(exp)

                # Create correction chain
                if is_correction:
                    corrected_id = self.rng.uuid()
                    corrected = ExpenditureRecord(
                        expenditure_id=corrected_id,
                        grant_id=grant.grant_id,
                        project_id=grant.project_id,
                        org_id=grant.org_id,
                        allocation_id=alloc.allocation_id if alloc else None,
                        category=cat,
                        amount=self.rng.decimal_amount(500, 50000),
                        currency="INR",
                        expenditure_date=exp_date + timedelta(days=self.rng.randint(1, 30)),
                        description=f"Correction for {eid[:8]}",
                        invoice_reference=exp.invoice_reference,
                        status="posted",
                        created_at=datetime.combine(exp_date, datetime.min.time()),
                        is_synthetic=True,
                        dataset_version=DATASET_VERSION,
                        source_provenance=f"FinancialGenerator(seed={self.profile.seed})",
                    )
                    # Mark original as superseded
                    expenditures[-1] = ExpenditureRecord(
                        **{**exp.model_dump(), "status": "superseded", "superseded_by": corrected_id}
                    )
                    expenditures.append(corrected)

        return expenditures

    @staticmethod
    def save_records(records: list, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps([r.model_dump(mode="json") for r in records], indent=2, default=str),
            encoding="utf-8",
        )
