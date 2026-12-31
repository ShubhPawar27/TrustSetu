"""
ORM model for Phase 15.3 ExplainMyAlert versioned, evidence-grounded explanations.
Table: finding_explanations

Security & Immutability Contract:
- Subject to same-organization composite FK (`findings.organization_id, findings.id`)
  and PostgreSQL RLS (`organization_id = app.current_org_id`).
- Historical explanation versions are immutable once created (`REVOKE UPDATE, DELETE`
  for `trustsetu_app`). Regeneration always creates a new sequential version_number.
- Never stores private storage_key, signed URLs, internal reviewer notes, or raw LLM secrets.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from trustsetu.core.database import Base


class FindingExplanation(Base):
    __tablename__ = "finding_explanations"

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    finding_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    context_fingerprint: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    rule_code: Mapped[str] = mapped_column(String(40), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(40), nullable=False)
    ruleset_version: Mapped[str] = mapped_column(String(80), nullable=False)
    template_version: Mapped[str] = mapped_column(String(40), nullable=False)
    prompt_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    language: Mapped[str] = mapped_column(String(10), nullable=False, default="en")

    generation_method: Mapped[str] = mapped_column(String(40), nullable=False)
    provider_name: Mapped[str] = mapped_column(String(60), nullable=False, default="deterministic")
    model_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    validation_status: Mapped[str] = mapped_column(String(40), nullable=False, default="passed")
    fallback_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_stale_at_generation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    explanation_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    citation_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)

    requested_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("finding_id", "version_number", name="finding_explanations_finding_ver_uq"),
        CheckConstraint("version_number >= 1", name="finding_explanations_ver_positive"),
        CheckConstraint("length(context_fingerprint) = 64", name="finding_explanations_ctx_fp_len"),
        CheckConstraint(
            "generation_method IN ('deterministic_template', 'llm_enhanced_grounded', 'deterministic_fallback')",
            name="finding_explanations_method_check",
        ),
        CheckConstraint(
            "validation_status IN ('passed', 'failed_fallback_applied', 'failed_rejected')",
            name="finding_explanations_validation_check",
        ),
        CheckConstraint(
            "language IN ('en', 'hi', 'mr')",
            name="finding_explanations_lang_check",
        ),
        ForeignKeyConstraint(
            ["organization_id", "finding_id"],
            ["findings.organization_id", "findings.id"],
            name="finding_explanations_org_finding_fk",
            ondelete="RESTRICT",
        ),
        Index(
            "finding_explanations_org_finding_idx",
            "organization_id",
            "finding_id",
            "version_number",
        ),
    )
