"""
ORM models for Real-World Data Sources, Multi-Format Ingestion Staging,
Organization Registrations/Addresses, Funding Agencies, Schemes, Donors, and Installments.

Design rules:
- All internal PKs are UUIDs; external identifiers are preserved alongside source metadata.
- Raw ingested payloads remain immutable in `raw_ingestion_records`; normalized operational
  records live separately and never bypass audit/RLS isolation.
- Financial figures use NUMERIC(18,2) and never mix currencies silently.
- Environment isolation (`real_world` vs `synthetic_demo`) is enforced at DB & query layers.
"""
from __future__ import annotations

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

DATA_ORIGINS = frozenset({
    "OFFICIAL_PUBLIC",
    "AUTHORIZED_GOVERNMENT",
    "INTERNATIONAL_PUBLIC",
    "NGO_SUBMITTED",
    "THIRD_PARTY_PUBLIC",
    "SYNTHETIC_DEMO",
})

ENVIRONMENT_SCOPES = frozenset({"real_world", "synthetic_demo"})


class FundingAgency(Base):
    __tablename__ = "funding_agencies"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    agency_type: Mapped[str] = mapped_column(String(40), nullable=False)
    country_code: Mapped[str] = mapped_column(CHAR(2), nullable=False, default="IN", server_default="IN")
    external_identifier: Mapped[str | None] = mapped_column(String(128), nullable=True)
    website_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    license_info: Mapped[str | None] = mapped_column(String(255), nullable=True)
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="funding_agency_name_nonblank"),
        CheckConstraint(
            "agency_type IN ('indian_government', 'csr_corporate', 'international_multilateral', "
            "'international_ngo', 'domestic_foundation', 'other')",
            name="funding_agency_type_check",
        ),
        CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="funding_agency_env_check"),
    )


class GovernmentScheme(Base):
    __tablename__ = "government_schemes"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scheme_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    scheme_name: Mapped[str] = mapped_column(String(255), nullable=False)
    ministry_or_department: Mapped[str | None] = mapped_column(String(255), nullable=True)
    agency_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("funding_agencies.id", ondelete="SET NULL"), nullable=True
    )
    sector: Mapped[str | None] = mapped_column(String(120), nullable=True)
    financial_year: Mapped[str | None] = mapped_column(String(20), nullable=True)
    official_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(scheme_name)) > 0", name="gov_scheme_name_nonblank"),
        CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="gov_scheme_env_check"),
    )


class Donor(Base):
    __tablename__ = "donors"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    donor_type: Mapped[str] = mapped_column(String(40), nullable=False)
    country_code: Mapped[str] = mapped_column(CHAR(2), nullable=False, default="IN", server_default="IN")
    registration_or_cin: Mapped[str | None] = mapped_column(String(128), nullable=True)
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="donor_name_nonblank"),
        CheckConstraint(
            "donor_type IN ('government', 'corporate_csr', 'international_donor', 'foundation', 'individual', 'other')",
            name="donor_type_check",
        ),
        CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="donor_env_check"),
    )


class OrganizationRegistration(Base):
    __tablename__ = "organization_registrations"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    registration_authority: Mapped[str] = mapped_column(String(120), nullable=False)
    registration_type: Mapped[str] = mapped_column(String(80), nullable=False)
    registration_number: Mapped[str] = mapped_column(String(128), nullable=False)
    registration_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="verification_pending", server_default="verification_pending"
    )
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("source_records.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "registration_type", "registration_number", name="org_reg_unique"),
        CheckConstraint(
            "status IN ('active', 'expired', 'pending', 'verification_pending', 'cancelled')",
            name="org_reg_status_check",
        ),
    )


class OrganizationAddress(Base):
    __tablename__ = "organization_addresses"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    address_type: Mapped[str] = mapped_column(String(40), nullable=False, default="registered", server_default="registered")
    address_line: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    pincode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    country_code: Mapped[str] = mapped_column(CHAR(2), nullable=False, default="IN", server_default="IN")
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "address_type IN ('registered', 'operational', 'correspondence')",
            name="org_addr_type_check",
        ),
    )


class GrantInstallment(Base):
    __tablename__ = "grant_installments"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    grant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    installment_number: Mapped[int] = mapped_column(Integer, nullable=False)
    tranche_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    financial_year: Mapped[str | None] = mapped_column(String(20), nullable=True)
    sanctioned_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    released_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    release_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, default="INR", server_default="INR")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="planned", server_default="planned")
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("source_records.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("organization_id", "grant_id", "installment_number", name="grant_installment_num_uq"),
        CheckConstraint("installment_number >= 1", name="grant_installment_num_min"),
        CheckConstraint("sanctioned_amount >= 0", name="grant_installment_sanctioned_nonneg"),
        CheckConstraint("released_amount IS NULL OR released_amount >= 0", name="grant_installment_released_nonneg"),
        CheckConstraint("status IN ('planned', 'released', 'received', 'cancelled')", name="grant_installment_status_check"),
        ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="grant_installments_org_grant_fk",
            ondelete="RESTRICT",
        ),
    )


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    official_url: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    license_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    auth_requirement: Mapped[str | None] = mapped_column(String(160), nullable=True)
    data_origin: Mapped[str] = mapped_column(String(40), nullable=False)
    supported_formats: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    rate_limit_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "category IN ('indian_government', 'international_open_data', 'manual_import', 'synthetic')",
            name="data_source_category_check",
        ),
        CheckConstraint(
            "status IN ('PUBLIC_DATA_AVAILABLE', 'API_KEY_REQUIRED', 'GOVERNMENT_APPROVAL_REQUIRED', "
            "'ACCESS_PENDING', 'NO_PUBLIC_API', 'MANUAL_IMPORT_AVAILABLE', 'SYNTHETIC_CONTRACT_ONLY')",
            name="data_source_status_check",
        ),
        CheckConstraint(
            "data_origin IN ('OFFICIAL_PUBLIC', 'AUTHORIZED_GOVERNMENT', 'INTERNATIONAL_PUBLIC', "
            "'NGO_SUBMITTED', 'THIRD_PARTY_PUBLIC', 'SYNTHETIC_DEMO')",
            name="data_source_origin_check",
        ),
    )


class IngestionBatch(Base):
    __tablename__ = "ingestion_batches"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    source_key: Mapped[str] = mapped_column(String(64), nullable=False)
    ingest_format: Mapped[str] = mapped_column(String(30), nullable=False)
    target_entity: Mapped[str] = mapped_column(String(50), nullable=False)
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    data_origin: Mapped[str] = mapped_column(String(40), nullable=False)
    mapping_version: Mapped[str] = mapped_column(String(20), nullable=False, default="2.0.0", server_default="1.0.0")
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_sha256: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="staged", server_default="staged")
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    valid_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    duplicate_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    failed_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    committed_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    failed_report: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    preview_summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rolled_back_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "ingest_format IN ('rest_api', 'csv', 'xlsx', 'json', 'xml', 'pdf', 'manual')",
            name="ingestion_batch_format_check",
        ),
        CheckConstraint(
            "status IN ('previewed', 'staged', 'committed', 'rolled_back', 'failed')",
            name="ingestion_batch_status_check",
        ),
        CheckConstraint(
            "environment_scope IN ('real_world', 'synthetic_demo')",
            name="ingestion_batch_env_check",
        ),
        CheckConstraint(
            "data_origin IN ('OFFICIAL_PUBLIC', 'AUTHORIZED_GOVERNMENT', 'INTERNATIONAL_PUBLIC', "
            "'NGO_SUBMITTED', 'THIRD_PARTY_PUBLIC', 'SYNTHETIC_DEMO')",
            name="ingestion_batch_origin_check",
        ),
    )


class RawIngestionRecord(Base):
    __tablename__ = "raw_ingestion_records"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("ingestion_batches.id", ondelete="CASCADE"), nullable=False
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    record_index: Mapped[int] = mapped_column(Integer, nullable=False)
    external_record_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    payload_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    normalized_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    validation_status: Mapped[str] = mapped_column(String(20), nullable=False, default="valid", server_default="valid")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    target_entity_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("batch_id", "record_index", name="raw_ingestion_batch_idx_uq"),
        CheckConstraint(
            "validation_status IN ('valid', 'duplicate', 'invalid', 'committed', 'rolled_back')",
            name="raw_ingestion_val_status_check",
        ),
    )


class ExternalFinancialAdjustment(Base):
    """
    Preserves signed external financial transactions and adjustments (especially IATI v2.03
    negative transactions) without conflating commitment reductions, returned disbursements,
    or expenditure adjustments into cash refunds.
    """

    __tablename__ = "external_financial_adjustments"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    grant_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    source_record_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("source_records.id", ondelete="SET NULL"), nullable=True
    )
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("ingestion_batches.id", ondelete="SET NULL"), nullable=True
    )
    iati_transaction_type: Mapped[str] = mapped_column(String(10), nullable=False)
    semantic_category: Mapped[str] = mapped_column(String(50), nullable=False)
    signed_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    transaction_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    mapping_version: Mapped[str] = mapped_column(String(20), nullable=False, default="2.0.0", server_default="2.0.0")
    is_superseded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    supersedes_adjustment_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    audit_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    environment_scope: Mapped[str] = mapped_column(
        String(20), nullable=False, default="real_world", server_default="real_world"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "semantic_category IN ('commitment_reduction', 'returned_disbursement', "
            "'expenditure_adjustment', 'cash_refund', 'decommitment', 'other_financial_correction')",
            name="ext_fin_adj_semantic_check",
        ),
        CheckConstraint("length(currency) = 3 AND currency ~ '^[A-Z]{3}$'", name="ext_fin_adj_currency_check"),
        CheckConstraint("environment_scope IN ('real_world', 'synthetic_demo')", name="ext_fin_adj_env_check"),
        ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["grants.organization_id", "grants.id"],
            name="ext_fin_adj_org_grant_fk",
            ondelete="RESTRICT",
        ),
    )
