"""
ORM models for evidence and document management.
Tables: documents, document_versions, evidence_links, source_records

Security rules:
- storage_key is NEVER returned to clients — not in any API response.
- Downloads are authorized per-request via short-lived scoped URLs or server streaming.
- SHA-256 checksum is integrity metadata only; it does not imply authenticity.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from trustsetu.core.database import Base

# Supported document MIME types (PDF, JPG, JPEG, PNG)
ALLOWED_MIME_TYPES = frozenset({
    "application/pdf",
    "image/jpeg",
    "image/png",
})

# Allowed file extensions (for validation alongside MIME)
ALLOWED_EXTENSIONS = frozenset({".pdf", ".jpg", ".jpeg", ".png"})

DOCUMENT_TYPES = frozenset({
    "registration",
    "invoice",
    "voucher",
    "receipt",
    "grant_agreement",
    "sanction_letter",
    "utilization_certificate",
    "audited_financials",
    "progress_report",
    "annual_report",
    "bank_statement",
    "project_evidence",
    "report",
    "other",
})

DOCUMENT_PROCESSING_STATUSES = frozenset({
    "uploaded",
    "scanning",
    "ready",
    "quarantined",
    "failed",
})

DOCUMENT_SCAN_STATUSES = frozenset({
    "pending",
    "clean",
    "infected",
    "scan_failed",
    "not_scanned",
})

SOURCE_STATUSES = frozenset({
    "NGO_SUBMITTED",
    "REVIEWED_FOR_CONSISTENCY",
    "EXTERNAL_SOURCE_OBSERVED",
    "API_RETRIEVED",
    "NOT_ASSESSED",
    "NOT_APPLICABLE",
})


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    document_type: Mapped[str] = mapped_column(String(60), nullable=False)
    is_synthetic_demo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="documents_org_id_uq"),
        CheckConstraint(
            "document_type IN ('registration', 'invoice', 'voucher', 'receipt', 'grant_agreement', "
            "'sanction_letter', 'utilization_certificate', 'audited_financials', 'progress_report', "
            "'annual_report', 'bank_statement', 'project_evidence', 'report', 'other')",
            name="document_type_check",
        ),
        CheckConstraint("length(trim(title)) > 0", name="document_title_nonblank"),
        CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="document_env_scope_check"),
    )


class DocumentVersion(Base):
    __tablename__ = "document_versions"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("documents.id", ondelete="RESTRICT"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)  # PRIVATE — never expose
    sha256_checksum: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    processing_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="ready", server_default="ready"
    )
    scan_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="not_scanned", server_default="not_scanned"
    )
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="document_versions_org_id_uq"),
        UniqueConstraint("document_id", "version_number", name="document_version_uq"),
        CheckConstraint("version_number >= 1", name="document_version_min"),
        CheckConstraint("size_bytes > 0", name="document_version_size_positive"),
        CheckConstraint("length(sha256_checksum) = 64", name="document_checksum_length"),
        CheckConstraint("sha256_checksum ~ '^[0-9a-f]{64}$'", name="document_checksum_hex"),
        CheckConstraint(
            "mime_type IN ('application/pdf', 'image/jpeg', 'image/png')",
            name="document_mime_type_check",
        ),
        CheckConstraint("length(trim(original_filename)) > 0", name="document_filename_nonblank"),
        CheckConstraint(
            "processing_status IN ('uploaded', 'scanning', 'ready', 'quarantined', 'failed')",
            name="document_processing_status_check",
        ),
        CheckConstraint(
            "scan_status IN ('pending', 'clean', 'infected', 'scan_failed', 'not_scanned')",
            name="document_scan_status_check",
        ),
        ForeignKeyConstraint(
            ["organization_id", "document_id"],
            ["documents.organization_id", "documents.id"],
            name="document_versions_org_doc_fk",
            ondelete="RESTRICT",
        ),
    )


class EvidenceLink(Base):
    """
    Links a document version to exactly one business entity.
    Exactly one of the target FK columns must be non-null.
    """
    __tablename__ = "evidence_links"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    document_version_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("document_versions.id", ondelete="RESTRICT"), nullable=False
    )
    # Exactly one of these target FKs must be set
    grant_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    funding_receipt_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    project_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    expenditure_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    review_case_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    linked_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "(CASE WHEN grant_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN funding_receipt_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN project_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN expenditure_id IS NOT NULL THEN 1 ELSE 0 END + "
            "CASE WHEN review_case_id IS NOT NULL THEN 1 ELSE 0 END) = 1",
            name="evidence_link_exactly_one_target",
        ),
        ForeignKeyConstraint(
            ["organization_id", "document_version_id"],
            ["document_versions.organization_id", "document_versions.id"],
            name="evidence_links_org_doc_ver_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="evidence_links_org_grant_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "funding_receipt_id"],
            ["funding_receipts.organization_id", "funding_receipts.id"],
            name="evidence_links_org_receipt_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "project_id"],
            ["projects.organization_id", "projects.id"],
            name="evidence_links_org_project_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "expenditure_id"],
            ["expenditures.organization_id", "expenditures.id"],
            name="evidence_links_org_expenditure_fk",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "review_case_id"],
            ["review_cases.organization_id", "review_cases.id"],
            name="evidence_links_org_review_case_fk",
            ondelete="RESTRICT",
        ),
    )


class SourceRecord(Base):
    __tablename__ = "source_records"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(60), nullable=False)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_version_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("document_versions.id", ondelete="RESTRICT"), nullable=True
    )
    source_status: Mapped[str] = mapped_column(String(40), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reporting_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reporting_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    dataset_identifier: Mapped[str | None] = mapped_column(String(160), nullable=True)
    external_record_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    file_checksum: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    transformation_history: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    license_info: Mapped[str | None] = mapped_column(String(255), nullable=True)
    data_origin: Mapped[str] = mapped_column(
        String(40), nullable=False, default="NGO_SUBMITTED", server_default="NGO_SUBMITTED"
    )
    human_review_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="unreviewed", server_default="unreviewed"
    )
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    recorded_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
            "'EXTERNAL_SOURCE_OBSERVED', 'API_RETRIEVED', 'NOT_ASSESSED', 'NOT_APPLICABLE')",
            name="source_record_status_check",
        ),
        CheckConstraint("length(trim(source_type)) > 0", name="source_type_nonblank"),
        CheckConstraint("length(trim(source_name)) > 0", name="source_name_nonblank"),
        CheckConstraint(
            "reporting_period_end IS NULL OR reporting_period_start IS NULL "
            "OR reporting_period_end >= reporting_period_start",
            name="source_reporting_period_check",
        ),
        ForeignKeyConstraint(
            ["organization_id", "document_version_id"],
            ["document_versions.organization_id", "document_versions.id"],
            name="source_records_org_doc_ver_fk",
            ondelete="RESTRICT",
        ),
    )
