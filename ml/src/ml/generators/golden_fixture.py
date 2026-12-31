"""
ml/generators/golden_fixture.py — Golden financial fixture for GrantTrace evaluation

Reproduces exact financial amounts:
  Award:              1,200,000.00 INR
  Received:           1,000,000.00 INR
  Spent:                760,000.00 INR
  Remaining Award:      440,000.00 INR  (award - spent)
  Remaining Received:   240,000.00 INR  (received - spent)
  Undisbursed:          200,000.00 INR  (award - received)

These are the same values verified by restore_platform.py in Phase 14.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from ml.contracts.schemas import (
    BudgetAllocationRecord, ExpenditureRecord, FundingReceiptRecord,
    GrantRecord, OrganizationRecord, ProjectRecord,
)


DATASET_VERSION = "15.1.0"
PROVENANCE = "GoldenFixtureGenerator(deterministic)"

GOLDEN_ORG_ID = "00000000-0000-0000-0000-000000000001"
GOLDEN_PROJECT_ID = "00000000-0000-0000-0000-000000000002"
GOLDEN_GRANT_ID = "00000000-0000-0000-0000-000000000003"
GOLDEN_RECEIPT_1_ID = "00000000-0000-0000-0000-000000000004"
GOLDEN_RECEIPT_2_ID = "00000000-0000-0000-0000-000000000005"
GOLDEN_ALLOC_1_ID = "00000000-0000-0000-0000-000000000006"
GOLDEN_ALLOC_2_ID = "00000000-0000-0000-0000-000000000007"


def build_golden_fixture() -> dict:
    """Build the golden financial fixture with exact amounts."""
    org = OrganizationRecord(
        org_id=GOLDEN_ORG_ID,
        name="Golden Synthetic Foundation",
        registration_number="SYNTH/GOLDEN/2020/00001",
        sector="education",
        state="Maharashtra",
        district="Pune",
        founded_year=2020,
        is_active=True,
        created_at=datetime(2020, 1, 1),
        is_synthetic=True,
        dataset_version=DATASET_VERSION,
        source_provenance=PROVENANCE,
    )

    project = ProjectRecord(
        project_id=GOLDEN_PROJECT_ID,
        org_id=GOLDEN_ORG_ID,
        name="Golden Education Programme",
        description="Golden fixture synthetic project",
        sector="education",
        start_date=date(2023, 1, 1),
        end_date=date(2024, 12, 31),
        status="active",
        created_at=datetime(2023, 1, 1),
        is_synthetic=True,
        dataset_version=DATASET_VERSION,
        source_provenance=PROVENANCE,
    )

    grant = GrantRecord(
        grant_id=GOLDEN_GRANT_ID,
        project_id=GOLDEN_PROJECT_ID,
        org_id=GOLDEN_ORG_ID,
        funder_name="Synthetic State Education Fund",
        award_amount=Decimal("1200000.00"),
        currency="INR",
        start_date=date(2023, 1, 1),
        end_date=date(2024, 12, 31),
        status="active",
        created_at=datetime(2023, 1, 1),
        is_synthetic=True,
        dataset_version=DATASET_VERSION,
        source_provenance=PROVENANCE,
    )

    # Two receipts totalling 1,000,000
    receipt1 = FundingReceiptRecord(
        receipt_id=GOLDEN_RECEIPT_1_ID,
        grant_id=GOLDEN_GRANT_ID,
        org_id=GOLDEN_ORG_ID,
        received_amount=Decimal("600000.00"),
        currency="INR",
        receipt_date=date(2023, 2, 1),
        reference="GOLDEN-R1-2023",
        created_at=datetime(2023, 2, 1),
        is_synthetic=True,
        dataset_version=DATASET_VERSION,
        source_provenance=PROVENANCE,
    )
    receipt2 = FundingReceiptRecord(
        receipt_id=GOLDEN_RECEIPT_2_ID,
        grant_id=GOLDEN_GRANT_ID,
        org_id=GOLDEN_ORG_ID,
        received_amount=Decimal("400000.00"),
        currency="INR",
        receipt_date=date(2023, 6, 1),
        reference="GOLDEN-R2-2023",
        created_at=datetime(2023, 6, 1),
        is_synthetic=True,
        dataset_version=DATASET_VERSION,
        source_provenance=PROVENANCE,
    )

    # Allocations
    alloc1 = BudgetAllocationRecord(
        allocation_id=GOLDEN_ALLOC_1_ID,
        grant_id=GOLDEN_GRANT_ID,
        org_id=GOLDEN_ORG_ID,
        category="salaries",
        allocated_amount=Decimal("800000.00"),
        currency="INR",
        period_start=date(2023, 1, 1),
        period_end=date(2024, 12, 31),
        version=1,
        created_at=datetime(2023, 1, 1),
        is_synthetic=True,
        dataset_version=DATASET_VERSION,
        source_provenance=PROVENANCE,
    )
    alloc2 = BudgetAllocationRecord(
        allocation_id=GOLDEN_ALLOC_2_ID,
        grant_id=GOLDEN_GRANT_ID,
        org_id=GOLDEN_ORG_ID,
        category="programme",
        allocated_amount=Decimal("400000.00"),
        currency="INR",
        period_start=date(2023, 1, 1),
        period_end=date(2024, 12, 31),
        version=1,
        created_at=datetime(2023, 1, 1),
        is_synthetic=True,
        dataset_version=DATASET_VERSION,
        source_provenance=PROVENANCE,
    )

    # Expenditures totalling exactly 760,000.00
    # 10 salary payments + 2 programme payments
    expenditures = []
    salary_amounts = [
        Decimal("50000.00"), Decimal("50000.00"), Decimal("50000.00"), Decimal("50000.00"),
        Decimal("50000.00"), Decimal("50000.00"), Decimal("50000.00"), Decimal("50000.00"),
        Decimal("50000.00"), Decimal("50000.00"),  # 500000 total
    ]
    for i, amt in enumerate(salary_amounts):
        eid = f"00000000-0000-0000-0001-{(i + 1):012d}"
        expenditures.append(ExpenditureRecord(
            expenditure_id=eid,
            grant_id=GOLDEN_GRANT_ID,
            project_id=GOLDEN_PROJECT_ID,
            org_id=GOLDEN_ORG_ID,
            allocation_id=GOLDEN_ALLOC_1_ID,
            category="salaries",
            amount=amt,
            currency="INR",
            expenditure_date=date(2023, i + 1 if i < 10 else 10, 15),
            description=f"Salary payment month {i + 1} [GOLDEN]",
            invoice_reference=f"SAL-2023-{i + 1:02d}",
            status="posted",
            created_at=datetime(2023, max(1, min(i + 1, 12)), 15),
            is_synthetic=True,
            dataset_version=DATASET_VERSION,
            source_provenance=PROVENANCE,
        ))

    prog_amounts = [Decimal("160000.00"), Decimal("100000.00")]  # 260000 total
    for i, amt in enumerate(prog_amounts):
        eid = f"00000000-0000-0000-0002-{(i + 1):012d}"
        expenditures.append(ExpenditureRecord(
            expenditure_id=eid,
            grant_id=GOLDEN_GRANT_ID,
            project_id=GOLDEN_PROJECT_ID,
            org_id=GOLDEN_ORG_ID,
            allocation_id=GOLDEN_ALLOC_2_ID,
            category="programme",
            amount=amt,
            currency="INR",
            expenditure_date=date(2023, 7 + i, 20),
            description=f"Programme activity {i + 1} [GOLDEN]",
            invoice_reference=f"PROG-2023-{i + 1:02d}",
            status="posted",
            created_at=datetime(2023, 7 + i, 20),
            is_synthetic=True,
            dataset_version=DATASET_VERSION,
            source_provenance=PROVENANCE,
        ))

    # Verify totals
    total_received = receipt1.received_amount + receipt2.received_amount
    total_spent = sum(e.amount for e in expenditures if e.status == "posted")
    remaining_award = grant.award_amount - total_spent
    remaining_received = total_received - total_spent
    undisbursed = grant.award_amount - total_received

    assert total_received == Decimal("1000000.00"), f"Receipt total mismatch: {total_received}"
    assert total_spent == Decimal("760000.00"), f"Spent total mismatch: {total_spent}"
    assert remaining_award == Decimal("440000.00"), f"Remaining award mismatch: {remaining_award}"
    assert remaining_received == Decimal("240000.00"), f"Remaining received mismatch: {remaining_received}"
    assert undisbursed == Decimal("200000.00"), f"Undisbursed mismatch: {undisbursed}"

    return {
        "fixture_name": "golden_grant_trace",
        "dataset_version": DATASET_VERSION,
        "provenance": PROVENANCE,
        "assertions": {
            "award": str(grant.award_amount),
            "received": str(total_received),
            "spent": str(total_spent),
            "remaining_award": str(remaining_award),
            "remaining_received": str(remaining_received),
            "undisbursed": str(undisbursed),
        },
        "org": org.model_dump(mode="json"),
        "project": project.model_dump(mode="json"),
        "grant": grant.model_dump(mode="json"),
        "receipts": [receipt1.model_dump(mode="json"), receipt2.model_dump(mode="json")],
        "allocations": [alloc1.model_dump(mode="json"), alloc2.model_dump(mode="json")],
        "expenditures": [e.model_dump(mode="json") for e in expenditures],
    }


def save_golden_fixture(output_path: Path) -> dict:
    """Build and save golden fixture JSON."""
    fixture = build_golden_fixture()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(fixture, indent=2, default=str), encoding="utf-8")
    return fixture
