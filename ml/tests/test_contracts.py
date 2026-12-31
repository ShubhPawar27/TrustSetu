"""
ml/tests/test_contracts.py — Tests for data contract schemas (Phase 15.1)
"""
from __future__ import annotations

import pytest
from decimal import Decimal
from datetime import date, datetime

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from ml.contracts.schemas import (
    OrganizationRecord, GrantRecord, ExpenditureRecord,
    DocumentRecord, DocumentAnnotation, AnomalyFeatureRecord,
    PublicSnapshotRecord, PublicQuestionAnswerRecord,
    ReconciliationFindingRecord, EvaluationRecord,
    FundingReceiptRecord, BudgetAllocationRecord, ProjectRecord,
)


def _make_base() -> dict:
    return {"is_synthetic": True, "dataset_version": "15.1.0", "source_provenance": "test"}


class TestOrganizationRecord:
    def test_valid(self) -> None:
        org = OrganizationRecord(
            org_id="12345678-1234-4123-8123-123456789abc",
            name="Test Foundation",
            registration_number="SYNTH/MH/2020/00001",
            sector="education",
            state="Maharashtra",
            district="Pune",
            founded_year=2020,
            is_active=True,
            created_at=datetime(2020, 1, 1),
            **_make_base(),
        )
        assert org.is_synthetic is True
        assert org.sector == "education"

    def test_invalid_uuid_raises(self) -> None:
        with pytest.raises(ValueError):
            OrganizationRecord(
                org_id="not-a-uuid",
                name="Test", registration_number="X", sector="education",
                state="X", district="X", founded_year=2020, is_active=True,
                created_at=datetime(2020, 1, 1), **_make_base(),
            )

    def test_not_synthetic_raises(self) -> None:
        with pytest.raises(ValueError, match="MUST be synthetic"):
            OrganizationRecord(
                org_id="12345678-1234-4123-8123-123456789abc",
                name="Test", registration_number="X", sector="education",
                state="X", district="X", founded_year=2020, is_active=True,
                created_at=datetime(2020, 1, 1),
                is_synthetic=False, dataset_version="15.1.0", source_provenance="test",
            )


class TestGrantRecord:
    def test_valid(self) -> None:
        g = GrantRecord(
            grant_id="12345678-1234-4123-8123-000000000001",
            project_id="12345678-1234-4123-8123-000000000002",
            org_id="12345678-1234-4123-8123-000000000003",
            funder_name="Synthetic Fund",
            award_amount=Decimal("1000000.00"),
            currency="INR",
            start_date=date(2023, 1, 1),
            end_date=date(2024, 12, 31),
            status="active",
            created_at=datetime(2023, 1, 1),
            **_make_base(),
        )
        assert g.award_amount == Decimal("1000000.00")
        assert g.currency == "INR"

    def test_zero_amount_raises(self) -> None:
        with pytest.raises(ValueError):
            GrantRecord(
                grant_id="12345678-1234-4123-8123-000000000001",
                project_id="12345678-1234-4123-8123-000000000002",
                org_id="12345678-1234-4123-8123-000000000003",
                funder_name="X", award_amount=Decimal("0"),
                currency="INR", start_date=date(2023, 1, 1),
                end_date=date(2024, 1, 1), status="active",
                created_at=datetime(2023, 1, 1), **_make_base(),
            )

    def test_non_inr_raises(self) -> None:
        with pytest.raises(ValueError, match="INR"):
            GrantRecord(
                grant_id="12345678-1234-4123-8123-000000000001",
                project_id="12345678-1234-4123-8123-000000000002",
                org_id="12345678-1234-4123-8123-000000000003",
                funder_name="X", award_amount=Decimal("1000"),
                currency="USD", start_date=date(2023, 1, 1),
                end_date=date(2024, 1, 1), status="active",
                created_at=datetime(2023, 1, 1), **_make_base(),
            )


class TestExpenditureRecord:
    def test_valid_posted(self) -> None:
        e = ExpenditureRecord(
            expenditure_id="12345678-1234-4123-8123-000000000001",
            grant_id="12345678-1234-4123-8123-000000000002",
            project_id="12345678-1234-4123-8123-000000000003",
            org_id="12345678-1234-4123-8123-000000000004",
            category="salaries",
            amount=Decimal("50000.00"),
            currency="INR",
            expenditure_date=date(2023, 3, 15),
            description="Salary payment",
            status="posted",
            created_at=datetime(2023, 3, 15),
            **_make_base(),
        )
        assert e.status == "posted"
        assert e.amount == Decimal("50000.00")

    def test_invalid_status_raises(self) -> None:
        with pytest.raises(ValueError):
            ExpenditureRecord(
                expenditure_id="12345678-1234-4123-8123-000000000001",
                grant_id="12345678-1234-4123-8123-000000000002",
                project_id="12345678-1234-4123-8123-000000000003",
                org_id="12345678-1234-4123-8123-000000000004",
                category="salaries", amount=Decimal("100"),
                currency="INR", expenditure_date=date(2023, 1, 1),
                description="X", status="invalid_status",
                created_at=datetime(2023, 1, 1), **_make_base(),
            )


class TestDocumentRecord:
    def test_valid_sha256(self) -> None:
        sha = "a" * 64
        d = DocumentRecord(
            doc_id="12345678-1234-4123-8123-000000000001",
            org_id="12345678-1234-4123-8123-000000000002",
            file_name="invoice.pdf", doc_type="invoice",
            mime_type="application/pdf", size_bytes=1024,
            sha256=sha, page_count=1,
            upload_date=date(2023, 1, 1),
            storage_key="synthetic/abc/docs/xyz.pdf",
            created_at=datetime(2023, 1, 1),
            **_make_base(),
        )
        assert d.sha256 == sha

    def test_invalid_sha256_raises(self) -> None:
        with pytest.raises(ValueError):
            DocumentRecord(
                doc_id="12345678-1234-4123-8123-000000000001",
                org_id="12345678-1234-4123-8123-000000000002",
                file_name="f.pdf", doc_type="invoice",
                mime_type="application/pdf", size_bytes=100,
                sha256="tooshort", page_count=1,
                upload_date=date(2023, 1, 1),
                storage_key="x", created_at=datetime(2023, 1, 1),
                **_make_base(),
            )


class TestAnomalyFeatureRecord:
    def test_valid_labels(self) -> None:
        for label in ["ordinary", "injected_anomaly", "legitimate_unusual", "unknown"]:
            rec = AnomalyFeatureRecord(
                record_id="12345678-1234-4123-8123-000000000001",
                expenditure_id="12345678-1234-4123-8123-000000000002",
                org_id="12345678-1234-4123-8123-000000000003",
                grant_id="12345678-1234-4123-8123-000000000004",
                amount=Decimal("10000.00"),
                category="salaries",
                has_invoice_reference=True,
                is_superseded=False,
                label=label,
                is_injected=(label == "injected_anomaly"),
                **_make_base(),
            )
            assert rec.label == label
