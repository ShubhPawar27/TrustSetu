"""
ORM models for reconciliation, review and publication tables.
Tables: rule_runs, findings, finding_records, review_cases, review_events,
        public_snapshots, public_snapshot_items, audit_events

Design rules:
- Rule runs use input_fingerprint for deterministic reproducibility.
- Finding summaries use neutral language (never fraud accusations).
- Review events are append-only; state transition + event insert are atomic.
- Public snapshots are immutable once published.
- Audit events are append-only under a restricted DB role.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CHAR,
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


class RuleRun(Base):
    __tablename__ = "rule_runs"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    grant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("grants.id", ondelete="RESTRICT"), nullable=False
    )
    ruleset_version: Mapped[str] = mapped_column(String(80), nullable=False)
    input_fingerprint: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="running")
    initiated_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'completed', 'failed')",
            name="rule_run_status_check",
        ),
        CheckConstraint("length(input_fingerprint) = 64", name="rule_run_fingerprint_length"),
    )


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    rule_run_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("rule_runs.id", ondelete="RESTRICT"), nullable=False
    )
    finding_fingerprint: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    rule_code: Mapped[str] = mapped_column(String(40), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)  # Neutral language required
    observed_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    expected_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    difference_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    calculation_details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium", server_default="medium")
    data_completeness: Mapped[str] = mapped_column(
        String(30), nullable=False, default="complete", server_default="complete"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("rule_run_id", "finding_fingerprint", name="finding_run_fingerprint_uq"),
        CheckConstraint(
            "rule_code IN ('RULE-01', 'RULE-02', 'RULE-03', 'RULE-04', 'RULE-05', "
            "'RULE-06', 'RULE-07', 'RULE-08', 'RULE-09', 'RULE-10')",
            name="finding_rule_code_check",
        ),
        CheckConstraint("severity IN ('low', 'medium', 'high', 'critical')", name="finding_severity_check"),
        CheckConstraint(
            "data_completeness IN ('complete', 'partial', 'insufficient_data')",
            name="finding_completeness_check",
        ),
    )


class FindingRecord(Base):
    """Links a finding to the specific record(s) that triggered it."""
    __tablename__ = "finding_records"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    finding_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("findings.id", ondelete="RESTRICT"), nullable=False
    )
    record_role: Mapped[str] = mapped_column(String(20), nullable=False)
    # Exactly one of these target references must be set
    expenditure_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    funding_receipt_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    budget_allocation_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    document_version_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "record_role IN ('subject', 'comparison', 'supporting')",
            name="finding_record_role_check",
        ),
        CheckConstraint(
            "(CASE WHEN expenditure_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN funding_receipt_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN budget_allocation_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN document_version_id IS NOT NULL THEN 1 ELSE 0 END) = 1",
            name="finding_record_exactly_one_target",
        ),
    )


class ReviewCase(Base):
    __tablename__ = "review_cases"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    finding_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("findings.id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    assigned_reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="new")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    review_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    reviewer_decision: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="review_cases_org_id_uq"),
        CheckConstraint("version >= 1", name="review_case_version_min"),
        CheckConstraint(
            "status IN ('new', 'under_review', 'clarification_requested', "
            "'response_received', 'resolved', 'unsubstantiated', 'escalated')",
            name="review_case_status_check",
        ),
    )


class ReviewEvent(Base):
    """Append-only timeline of review case actions."""
    __tablename__ = "review_events"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    review_case_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("review_cases.id", ondelete="RESTRICT"), nullable=False
    )
    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_version_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    parent_event_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("review_events.id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="review_events_org_id_uq"),
        CheckConstraint(
            "event_type IN ('assigned', 'review_started', 'clarification_requested', "
            "'ngo_response', 'resolved', 'unsubstantiated', 'escalated', 'note')",
            name="review_event_type_check",
        ),
    )


class PublicSnapshot(Base):
    __tablename__ = "public_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    public_name: Mapped[str] = mapped_column(String(255), nullable=False)
    public_state: Mapped[str] = mapped_column(String(100), nullable=False)
    public_district: Mapped[str] = mapped_column(String(100), nullable=False)
    public_sector: Mapped[str] = mapped_column(String(100), nullable=False)
    public_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    reporting_period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    reporting_period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retracted_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    retracted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    moderation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    financial_year: Mapped[str | None] = mapped_column(String(20), nullable=True)
    funding_category: Mapped[str | None] = mapped_column(String(40), nullable=True)
    data_origin: Mapped[str] = mapped_column(
        String(40), nullable=False, default="NGO_SUBMITTED", server_default="NGO_SUBMITTED"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="public_snapshots_org_id_uq"),
        UniqueConstraint("organization_id", "version_number", name="snapshot_version_uq"),
        CheckConstraint("version_number >= 1", name="snapshot_version_min"),
        CheckConstraint("version >= 1", name="snapshot_lock_version_min"),
        CheckConstraint(
            "status IN ('draft', 'submitted', 'returned', 'published', 'superseded', 'retracted')",
            name="snapshot_status_check",
        ),
    )


class PublicSnapshotItem(Base):
    """
    Immutable public fact within a published snapshot.
    NEVER copy storage_key here. Source URL must be publicly safe.
    """
    __tablename__ = "public_snapshot_items"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    snapshot_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("public_snapshots.id", ondelete="RESTRICT"), nullable=False
    )
    item_type: Mapped[str] = mapped_column(String(50), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    amount_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    text_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    currency: Mapped[str | None] = mapped_column(CHAR(3), nullable=True)
    source_record_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("source_records.id", ondelete="RESTRICT"), nullable=False
    )
    public_source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    public_source_status: Mapped[str] = mapped_column(String(40), nullable=False)
    public_source_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    public_source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "snapshot_id"],
            ["public_snapshots.organization_id", "public_snapshots.id"],
            name="public_snapshot_items_org_snapshot_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "source_record_id"],
            ["source_records.organization_id", "source_records.id"],
            name="public_snapshot_items_org_source_fk",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(amount_value IS NOT NULL AND text_value IS NULL) OR "
            "(amount_value IS NULL AND text_value IS NOT NULL)",
            name="snapshot_item_exactly_one_value",
        ),
        CheckConstraint(
            "amount_value IS NULL OR currency = 'INR'",
            name="snapshot_item_currency_inr",
        ),
        CheckConstraint(
            "public_source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
            "'EXTERNAL_SOURCE_OBSERVED', 'API_RETRIEVED', 'NOT_ASSESSED', 'NOT_APPLICABLE')",
            name="snapshot_item_source_status_check",
        ),
    )


class AuditEvent(Base):
    """
    Append-only audit trail. Normal application code NEVER deletes rows from this table.
    DB role for application must NOT have DELETE privilege on audit_events.
    """
    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    change_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
