"""
ORM models for Phase 15.2 ProofExtract document extraction and human review.
Tables: document_extractions, document_extraction_corrections

Security rules:
- Subject to same-organization composite FKs and PostgreSQL RLS isolation.
- Original model output in extracted_fields is IMMUTABLE once written.
- Human edits/confirmations are recorded separately in reviewed_fields and
  append-only document_extraction_corrections.
- AI extractions NEVER directly create 'posted' expenditures; draft prefill
  is optional, explicit, and creates only status='draft' pending financial workflow.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from trustsetu.core.database import Base

EXTRACTION_STATUSES = frozenset({
    "queued",
    "running",
    "suggested",
    "needs_manual_review",
    "unsupported_document",
    "failed",
    "confirmed",
    "rejected",
})

CORRECTION_ACTIONS = frozenset({
    "accept",
    "correct",
    "reject",
    "mark_unavailable",
    "confirm",
    "reject_extraction",
})


class DocumentExtraction(Base):
    __tablename__ = "document_extractions"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    document_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    document_version_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    input_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)

    status: Mapped[str] = mapped_column(String(40), nullable=False, default="queued")
    engine_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    engine_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    pipeline_version: Mapped[str] = mapped_column(String(40), nullable=False)
    preprocessing_profile: Mapped[str] = mapped_column(String(40), nullable=False, default="contrast_deskew")

    # Original immutable model output (JSONB list of field objects)
    extracted_fields: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    # Human-reviewed overlay (JSONB dict field_name -> reviewed entry)
    reviewed_fields: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    arithmetic_consistency: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    abstention_reasons: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    warnings: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    page_classifications: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    raw_text_preview: Mapped[str | None] = mapped_column(Text, nullable=True)

    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    requested_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    prefilled_expenditure_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="document_extractions_org_id_uq"),
        CheckConstraint(
            "status IN ('queued', 'running', 'suggested', 'needs_manual_review', "
            "'unsupported_document', 'failed', 'confirmed', 'rejected')",
            name="document_extraction_status_check",
        ),
        CheckConstraint(
            "length(input_sha256) = 64 AND input_sha256 ~ '^[0-9a-f]{64}$'",
            name="document_extraction_sha256_check",
        ),
        CheckConstraint(
            "length(trim(pipeline_version)) > 0",
            name="document_extraction_pipeline_ver_nonblank",
        ),
        ForeignKeyConstraint(
            ["organization_id", "document_id"],
            ["documents.organization_id", "documents.id"],
            name="document_extractions_org_doc_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "document_version_id"],
            ["document_versions.organization_id", "document_versions.id"],
            name="document_extractions_org_doc_ver_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "prefilled_expenditure_id"],
            ["expenditures.organization_id", "expenditures.id"],
            name="document_extractions_org_exp_fk",
            ondelete="RESTRICT",
        ),
        Index("document_extractions_org_ver_idx", "organization_id", "document_version_id", "created_at"),
    )


class DocumentExtractionCorrection(Base):
    """Append-only human review/correction audit history for an extraction."""
    __tablename__ = "document_extraction_corrections"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    extraction_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    field_name: Mapped[str] = mapped_column(String(60), nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    original_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "action IN ('accept', 'correct', 'reject', 'mark_unavailable', 'confirm', 'reject_extraction')",
            name="doc_extraction_correction_action_check",
        ),
        CheckConstraint("length(trim(field_name)) > 0", name="doc_extraction_correction_field_nonblank"),
        ForeignKeyConstraint(
            ["organization_id", "extraction_id"],
            ["document_extractions.organization_id", "document_extractions.id"],
            name="doc_extraction_corrections_org_ext_fk",
            ondelete="RESTRICT",
        ),
        Index("doc_extraction_corrections_ext_idx", "organization_id", "extraction_id", "created_at"),
    )
