"""
ORM models for financial domain tables.
Tables: projects, grants, funding_receipts, budget_allocations, import_batches,
        expenditures, reported_balances

Design rules:
- All monetary values: NUMERIC(18,2) in DB; Decimal in Python; string in API.
- Currency is INR only for MVP (enforced by CHECK constraint in migration).
- Posted records are immutable; corrections/revisions use superseding entries.
- Composite scoped FKs enforce same-organization consistency at the DB layer.
- Import commits are atomic and idempotent via idempotency_key.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from trustsetu.core.database import Base


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    sector: Mapped[str] = mapped_column(String(100), nullable=False)
    operational_area: Mapped[str | None] = mapped_column(String(255), nullable=True)
    objectives: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="planned", server_default="planned"
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="projects_org_id_uq"),
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="project_end_after_start_check",
        ),
        CheckConstraint("length(trim(name)) > 0", name="project_name_nonblank"),
        CheckConstraint("length(trim(sector)) > 0", name="project_sector_nonblank"),
        CheckConstraint(
            "status IN ('planned', 'active', 'completed', 'suspended', 'closed')",
            name="project_status_check",
        ),
    )


class Grant(Base):
    __tablename__ = "grants"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    grant_name: Mapped[str] = mapped_column(String(255), nullable=False)
    funding_source: Mapped[str] = mapped_column(String(255), nullable=False)
    sanction_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reporting_period: Mapped[str | None] = mapped_column(String(60), nullable=True)
    financial_year: Mapped[str | None] = mapped_column(String(20), nullable=True)
    funding_category: Mapped[str] = mapped_column(
        String(40), nullable=False, default="indian_gov_grant", server_default="indian_gov_grant"
    )
    funding_agency_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("funding_agencies.id", ondelete="SET NULL"), nullable=True
    )
    scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("government_schemes.id", ondelete="SET NULL"), nullable=True
    )
    donor_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("donors.id", ondelete="SET NULL"), nullable=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    award_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    sanctioned_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    released_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    opening_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    refunds_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    other_inflows: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    other_outflows: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    inr_conversion_rate: Mapped[Decimal | None] = mapped_column(Numeric(18, 6), nullable=True)
    fx_rate_source: Mapped[str | None] = mapped_column(String(160), nullable=True)
    fx_rate_effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    fx_conversion_direction: Mapped[str | None] = mapped_column(String(30), nullable=True)
    fx_rounding_policy: Mapped[str | None] = mapped_column(String(30), nullable=True)
    converted_inr_award_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    grant_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="INR", server_default="INR")
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="active", server_default="active"
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="grants_org_id_uq"),
        CheckConstraint("award_amount >= 0", name="grant_award_amount_nonneg"),
        CheckConstraint("length(currency) = 3 AND currency ~ '^[A-Z]{3}$'", name="grant_currency_iso_check"),
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="grant_end_after_start"),
        CheckConstraint("length(trim(grant_name)) > 0", name="grant_name_nonblank"),
        CheckConstraint("length(trim(funding_source)) > 0", name="grant_funding_source_nonblank"),
        CheckConstraint(
            "funding_category IN ('indian_gov_grant', 'csr', 'international_development', 'international_grant', 'multilateral_loan_credit', 'domestic_philanthropy', 'other')",
            name="grant_funding_category_check",
        ),
        CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="grant_env_scope_check"),
        CheckConstraint(
            "status IN ('draft', 'active', 'completed', 'closed')",
            name="grant_status_check",
        ),
    )


class FundingReceipt(Base):
    __tablename__ = "funding_receipts"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    grant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("grants.id", ondelete="RESTRICT"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="INR", server_default="INR")
    financial_year: Mapped[str | None] = mapped_column(String(20), nullable=True)
    data_origin: Mapped[str] = mapped_column(
        String(40), nullable=False, default="NGO_SUBMITTED", server_default="NGO_SUBMITTED"
    )
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    received_date: Mapped[date] = mapped_column(Date, nullable=False)
    reference_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    funding_source_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="funding_receipts_org_id_uq"),
        CheckConstraint("amount > 0", name="receipt_amount_positive"),
        ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="funding_receipts_org_grant_fk",
            ondelete="RESTRICT",
        ),
    )


class BudgetAllocation(Base):
    __tablename__ = "budget_allocations"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    grant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("grants.id", ondelete="RESTRICT"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    supersedes_allocation_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="budget_allocations_org_id_uq"),
        UniqueConstraint(
            "organization_id",
            "grant_id",
            "project_id",
            "category",
            "revision_number",
            name="budget_allocations_revision_uq",
        ),
        CheckConstraint("allocated_amount >= 0", name="allocation_amount_nonneg"),
        CheckConstraint("revision_number >= 1", name="allocation_revision_min"),
        CheckConstraint("length(trim(category)) > 0", name="allocation_category_nonblank"),
        CheckConstraint(
            "supersedes_allocation_id IS NULL OR supersedes_allocation_id != id",
            name="allocation_no_self_supersede",
        ),
        ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="budget_allocations_org_grant_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "project_id"],
            ["projects.organization_id", "projects.id"],
            name="budget_allocations_org_project_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "supersedes_allocation_id"],
            ["budget_allocations.organization_id", "budget_allocations.id"],
            name="budget_allocations_org_supersedes_fk",
            ondelete="RESTRICT",
        ),
    )


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)  # private — never returned to client
    file_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="uploaded")
    total_rows: Mapped[int | None] = mapped_column(Integer, nullable=True)
    valid_rows: Mapped[int | None] = mapped_column(Integer, nullable=True)
    invalid_rows: Mapped[int | None] = mapped_column(Integer, nullable=True)
    validation_errors: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="import_batches_org_id_uq"),
        UniqueConstraint("organization_id", "idempotency_key", name="import_batch_idempotency_uq"),
        UniqueConstraint("storage_key", name="import_batches_storage_key_uq"),
        CheckConstraint(
            "status IN ('uploaded', 'validating', 'validated', 'committed', 'failed')",
            name="import_batch_status_check",
        ),
        CheckConstraint(
            "total_rows IS NULL OR total_rows >= 0",
            name="import_batch_total_rows_nonneg",
        ),
        CheckConstraint(
            "valid_rows IS NULL OR valid_rows >= 0",
            name="import_batch_valid_rows_nonneg",
        ),
        CheckConstraint(
            "invalid_rows IS NULL OR invalid_rows >= 0",
            name="import_batch_invalid_rows_nonneg",
        ),
        CheckConstraint(
            "(total_rows IS NULL AND valid_rows IS NULL AND invalid_rows IS NULL) "
            "OR (total_rows IS NOT NULL AND valid_rows IS NOT NULL AND invalid_rows IS NOT NULL "
            "AND total_rows = valid_rows + invalid_rows)",
            name="import_batch_row_counts_consistent",
        ),
        CheckConstraint(
            "length(file_sha256) = 64 AND file_sha256 ~ '^[0-9a-f]{64}$'",
            name="import_batch_sha256_check",
        ),
        CheckConstraint(
            "length(trim(original_filename)) > 0",
            name="import_batch_filename_nonblank",
        ),
        CheckConstraint(
            "length(trim(idempotency_key)) > 0",
            name="import_batch_idem_nonblank",
        ),
        CheckConstraint(
            "(status = 'committed' AND committed_at IS NOT NULL AND invalid_rows = 0 "
            "AND valid_rows IS NOT NULL AND total_rows IS NOT NULL) "
            "OR (status != 'committed' AND committed_at IS NULL)",
            name="import_batch_committed_check",
        ),
    )


class Expenditure(Base):
    __tablename__ = "expenditures"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    grant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("grants.id", ondelete="RESTRICT"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False
    )
    transaction_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    invoice_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="INR", server_default="INR")
    financial_year: Mapped[str | None] = mapped_column(String(20), nullable=True)
    payment_method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    budget_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    data_origin: Mapped[str] = mapped_column(
        String(40), nullable=False, default="NGO_SUBMITTED", server_default="NGO_SUBMITTED"
    )
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    source_row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    supersedes_expenditure_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    correction_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="expenditures_org_id_uq"),
        CheckConstraint("amount > 0", name="expenditure_amount_positive"),
        CheckConstraint("length(currency) = 3 AND currency ~ '^[A-Z]{3}$'", name="expenditure_currency_iso_check"),
        CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="expenditure_env_scope_check"),
        CheckConstraint(
            "status IN ('draft', 'posted', 'superseded', 'void')",
            name="expenditure_status_check",
        ),
        CheckConstraint(
            "length(trim(transaction_reference)) > 0",
            name="expenditure_txn_ref_nonblank",
        ),
        CheckConstraint(
            "length(trim(description)) > 0",
            name="expenditure_description_nonblank",
        ),
        CheckConstraint(
            "length(trim(category)) > 0",
            name="expenditure_category_nonblank",
        ),
        CheckConstraint(
            "(import_batch_id IS NOT NULL AND source_row_number IS NOT NULL AND source_row_number > 0) "
            "OR (import_batch_id IS NULL AND source_row_number IS NULL)",
            name="expenditure_import_consistency_check",
        ),
        CheckConstraint(
            "supersedes_expenditure_id IS NULL OR supersedes_expenditure_id != id",
            name="expenditure_no_self_supersede",
        ),
        CheckConstraint(
            "supersedes_expenditure_id IS NULL OR (correction_reason IS NOT NULL AND length(trim(correction_reason)) > 0)",
            name="expenditure_correction_reason_required",
        ),
        UniqueConstraint(
            "organization_id", "import_batch_id", "source_row_number",
            name="expenditure_import_row_uq",
        ),
        ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="expenditures_org_grant_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "project_id"],
            ["projects.organization_id", "projects.id"],
            name="expenditures_org_project_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "supersedes_expenditure_id"],
            ["expenditures.organization_id", "expenditures.id"],
            name="expenditures_org_supersedes_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "import_batch_id"],
            ["import_batches.organization_id", "import_batches.id"],
            name="expenditures_org_import_batch_fk",
            ondelete="RESTRICT",
        ),
    )


class ReportedBalance(Base):
    """
    NGO-submitted reported balance for a grant period.
    Used by RULE-05 (Balance Mismatch) to compare reported vs. calculated amounts.
    Records are immutable once created; corrections require a new entry.
    """
    __tablename__ = "reported_balances"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    grant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("grants.id", ondelete="RESTRICT"), nullable=False
    )
    # What balance is being reported (e.g. 'remaining_award', 'recognized_expenditure', etc.)
    balance_type: Mapped[str] = mapped_column(String(60), nullable=False)
    reported_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    reporting_period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    reporting_period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="reported_balances_org_id_uq"),
        CheckConstraint(
            "balance_type IN ('remaining_award', 'remaining_received_funds', 'recognized_expenditure', 'funds_received', 'undisbursed_award')",
            name="reported_balance_type_check",
        ),
        CheckConstraint("reported_amount >= 0", name="reported_balance_non_negative"),
        CheckConstraint(
            "reporting_period_end IS NULL OR reporting_period_start IS NULL OR reporting_period_end >= reporting_period_start",
            name="reported_balance_period_check",
        ),
    )


class ProjectMilestone(Base):
    """P1 Project milestone & progress tracking (PRD US-17 / FR-05.6)."""
    __tablename__ = "project_milestones"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    planned_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="planned")
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_source_status: Mapped[str] = mapped_column(String(40), nullable=False, default="NGO_SUBMITTED")
    evidence_document_version_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    responsible_actor_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    updated_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="milestone_title_nonblank"),
        CheckConstraint("progress_percent >= 0 AND progress_percent <= 100", name="milestone_progress_range"),
        CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed', 'delayed', 'cancelled')",
            name="milestone_status_check",
        ),
        CheckConstraint(
            "progress_source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', 'NOT_ASSESSED')",
            name="milestone_source_status_check",
        ),
        ForeignKeyConstraint(
            ["organization_id", "project_id"],
            ["projects.organization_id", "projects.id"],
            name="project_milestones_org_project_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "evidence_document_version_id"],
            ["document_versions.organization_id", "document_versions.id"],
            name="project_milestones_org_doc_ver_fk",
            ondelete="RESTRICT",
        ),
    )
