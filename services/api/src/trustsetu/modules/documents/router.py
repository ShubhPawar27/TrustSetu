"""
Documents, Immutable Versions, Evidence Links, and Source Provenance router
TrustSetu360 × JANVISHWAS (Phase 7).

Routes (mounted under /api/v1):
  GET/POST /organizations/{org_id}/documents
  GET      /organizations/{org_id}/documents/{document_id}
  GET/POST /organizations/{org_id}/documents/{document_id}/versions
  GET      /organizations/{org_id}/documents/{document_id}/versions/{version_id}/download
  GET/POST /organizations/{org_id}/evidence-links
  GET/POST /organizations/{org_id}/sources
  GET      /organizations/{org_id}/sources/{source_id}

Security contract:
- Server-side tenancy and reviewer scope checks on EVERY endpoint, including downloads.
- storage_key is NEVER returned in any response or audit event.
- Replacement uploads always create immutable version_number + 1 under row lock.
- Orphan storage objects are deleted if database persistence fails.
- Cross-org/unauthorized private access returns 404 concealment; out-of-scope reviewer
  or read-only write attempts return 403 ACCESS_DENIED.
- Source URLs undergo strict SSRF validation; NGO roles cannot assert reviewer/external statuses.
"""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import math
import re
import time
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import get_settings
from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.errors import (
    AppError,
    access_denied,
    duplicate_resource,
    not_found,
    validation_error,
)
from trustsetu.core.file_validation import read_and_validate_upload
from trustsetu.core.object_storage import build_object_key, get_object_storage
from trustsetu.core.permissions import (
    NGO_ADMIN,
    NGO_FINANCE,
    authorize_org_financial_read,
    authorize_org_financial_write,
)
from trustsetu.models.evidence import (
    DOCUMENT_TYPES,
    SOURCE_STATUSES,
    Document,
    DocumentVersion,
    EvidenceLink,
    SourceRecord,
)
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
    Project,
)
from trustsetu.models.identity import ReviewerAssignment, User
from trustsetu.models.review_publication import ReviewCase, ReviewEvent
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.review_cases.permissions import (
    assignment_covers_scope,
    get_finding_scope_requirements,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Documents and evidence"])

# Sliding-window upload rate limiter per (user_id, organization_id)
_UPLOAD_WINDOW_SECONDS = 60.0
_MAX_UPLOADS_PER_WINDOW = 30
_UPLOAD_TIMESTAMPS: dict[tuple[UUID, UUID], list[float]] = defaultdict(list)

_NGO_ALLOWED_SOURCE_STATUSES = frozenset({"NGO_SUBMITTED", "NOT_ASSESSED"})
_REVIEWER_ALLOWED_SOURCE_STATUSES = frozenset({
    "REVIEWED_FOR_CONSISTENCY",
    "EXTERNAL_SOURCE_OBSERVED",
    "NOT_ASSESSED",
})


def reset_upload_rate_limiter() -> None:
    """Reset in-memory upload rate limiter (used in tests)."""
    _UPLOAD_TIMESTAMPS.clear()


def _enforce_upload_rate_limit(user_id: UUID, organization_id: UUID) -> None:
    now = time.monotonic()
    key = (user_id, organization_id)
    window_start = now - _UPLOAD_WINDOW_SECONDS
    recent = [ts for ts in _UPLOAD_TIMESTAMPS[key] if ts > window_start]
    if len(recent) >= _MAX_UPLOADS_PER_WINDOW:
        _UPLOAD_TIMESTAMPS[key] = recent
        raise AppError(
            status_code=429,
            code="RATE_LIMITED",
            message="Too many document upload attempts. Please wait a minute before uploading again.",
        )
    recent.append(now)
    _UPLOAD_TIMESTAMPS[key] = recent


def _validate_safe_source_url(raw_url: str | None) -> str | None:
    """Reject non-HTTP(S), embedded credentials, localhost, and private/link-local IPs."""
    if raw_url is None:
        return None
    trimmed = raw_url.strip()
    if not trimmed:
        return None
    if len(trimmed) > 2000:
        raise ValueError("Source URL must not exceed 2000 characters.")

    parsed = urlparse(trimmed)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Source URL must use http:// or https://.")
    if not parsed.netloc or parsed.username is not None or parsed.password is not None:
        raise ValueError("Source URL must contain a valid public host without embedded credentials.")

    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("Source URL must specify a hostname.")
    if host in {"localhost", "0.0.0.0"} or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Source URL cannot reference localhost or internal hostnames.")
    if re.fullmatch(r"\d+", host) or host.startswith("0x"):
        raise ValueError("Source URL cannot use raw numeric or hex IP host notation.")

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None

    if ip is not None and (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    ):
        raise ValueError("Source URL cannot reference private, loopback, or link-local IP addresses.")

    return trimmed


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------

class CreateEvidenceLinkRequest(BaseModel):
    document_version_id: UUID
    grant_id: UUID | None = None
    funding_receipt_id: UUID | None = None
    project_id: UUID | None = None
    expenditure_id: UUID | None = None
    review_case_id: UUID | None = None

    def selected_target(self) -> tuple[str, UUID]:
        targets = [
            ("grant_id", self.grant_id),
            ("funding_receipt_id", self.funding_receipt_id),
            ("project_id", self.project_id),
            ("expenditure_id", self.expenditure_id),
            ("review_case_id", self.review_case_id),
        ]
        chosen = [(name, val) for name, val in targets if val is not None]
        if len(chosen) != 1:
            raise validation_error(
                [
                    {
                        "field": "target",
                        "code": "EXACTLY_ONE_TARGET_REQUIRED",
                        "message": (
                            "Evidence link must specify exactly one target: "
                            "grant_id, funding_receipt_id, project_id, expenditure_id, or review_case_id."
                        ),
                    }
                ]
            )
        return chosen[0]


class CreateSourceRecordRequest(BaseModel):
    source_type: str
    source_name: str
    source_url: str | None = None
    document_version_id: UUID | None = None
    source_status: str
    observed_at: datetime
    reporting_period_start: datetime | None = None
    reporting_period_end: datetime | None = None
    notes: str | None = None

    @field_validator("source_type", "source_name")
    @classmethod
    def _nonblank(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("source_url")
    @classmethod
    def _safe_url(cls, v: str | None) -> str | None:
        return _validate_safe_source_url(v)

    @field_validator("source_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        cleaned = v.strip()
        if cleaned not in SOURCE_STATUSES:
            raise ValueError(f"source_status must be one of: {', '.join(sorted(SOURCE_STATUSES))}.")
        return cleaned

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


# ---------------------------------------------------------------------------
# Serializers (storage_key MUST NEVER appear here)
# ---------------------------------------------------------------------------

def _serialize_version(v: DocumentVersion) -> dict[str, Any]:
    return {
        "id": str(v.id),
        "organization_id": str(v.organization_id),
        "document_id": str(v.document_id),
        "version_number": v.version_number,
        "original_filename": v.original_filename,
        "mime_type": v.mime_type,
        "size_bytes": v.size_bytes,
        "sha256_checksum": v.sha256_checksum,
        "processing_status": v.processing_status,
        "scan_status": v.scan_status,
        "scanned_at": v.scanned_at.isoformat() if v.scanned_at else None,
        "uploaded_by": str(v.uploaded_by),
        "uploaded_at": v.uploaded_at.isoformat(),
    }


def _serialize_document(
    doc: Document,
    *,
    latest_version: DocumentVersion | None = None,
    version_count: int = 0,
    evidence_link_count: int = 0,
) -> dict[str, Any]:
    res: dict[str, Any] = {
        "id": str(doc.id),
        "organization_id": str(doc.organization_id),
        "title": doc.title,
        "document_type": doc.document_type,
        "is_synthetic_demo": bool(getattr(doc, "is_synthetic_demo", False)),
        "created_by": str(doc.created_by),
        "created_at": doc.created_at.isoformat(),
        "version_count": version_count,
        "evidence_link_count": evidence_link_count,
    }
    if latest_version is not None:
        res["latest_version"] = _serialize_version(latest_version)
    return res


def _serialize_source(src: SourceRecord) -> dict[str, Any]:
    pub_date = getattr(src, "publication_date", None)
    return {
        "id": str(src.id),
        "organization_id": str(src.organization_id),
        "source_type": src.source_type,
        "source_name": src.source_name,
        "source_url": src.source_url,
        "document_version_id": str(src.document_version_id) if src.document_version_id else None,
        "source_status": src.source_status,
        "observed_at": src.observed_at.isoformat(),
        "reporting_period_start": (
            src.reporting_period_start.isoformat() if src.reporting_period_start else None
        ),
        "reporting_period_end": (
            src.reporting_period_end.isoformat() if src.reporting_period_end else None
        ),
        "notes": src.notes,
        "dataset_identifier": getattr(src, "dataset_identifier", None),
        "external_record_id": getattr(src, "external_record_id", None),
        "publication_date": pub_date.isoformat() if pub_date is not None else None,
        "import_batch_id": str(src.import_batch_id) if getattr(src, "import_batch_id", None) else None,
        "file_checksum": getattr(src, "file_checksum", None),
        "license_info": getattr(src, "license_info", None),
        "data_origin": getattr(src, "data_origin", "NGO_SUBMITTED"),
        "human_review_status": getattr(src, "human_review_status", "pending_review"),
        "recorded_by": str(src.recorded_by),
        "created_at": src.created_at.isoformat(),
    }


def _evidence_target_type_and_id(link: EvidenceLink) -> tuple[str, UUID]:
    if link.grant_id is not None:
        return "grant", link.grant_id
    if link.funding_receipt_id is not None:
        return "funding_receipt", link.funding_receipt_id
    if link.project_id is not None:
        return "project", link.project_id
    if link.expenditure_id is not None:
        return "expenditure", link.expenditure_id
    assert link.review_case_id is not None
    return "review_case", link.review_case_id


# ---------------------------------------------------------------------------
# Reviewer Scoping Helpers
# ---------------------------------------------------------------------------

async def _resolve_reviewer_scopes(
    db: AsyncSession,
    org_id: UUID,
    assignments: list[ReviewerAssignment],
) -> tuple[bool, set[UUID], set[UUID], set[UUID], set[UUID]]:
    """
    Return (is_org_scoped, grant_ids, project_ids, receipt_ids, expenditure_ids) for a reviewer.
    """
    if any(a.scope_type == "organization" for a in assignments):
        return True, set(), set(), set(), set()

    grant_ids = {a.grant_id for a in assignments if a.scope_type == "grant" and a.grant_id}
    project_ids = {a.project_id for a in assignments if a.scope_type == "project" and a.project_id}

    if project_ids:
        alloc_grants = (
            await db.execute(
                select(BudgetAllocation.grant_id).where(
                    BudgetAllocation.organization_id == org_id,
                    BudgetAllocation.project_id.in_(project_ids),
                )
            )
        ).scalars().all()
        grant_ids.update(alloc_grants)

    receipt_ids: set[UUID] = set()
    if grant_ids:
        receipt_rows = (
            await db.execute(
                select(FundingReceipt.id).where(
                    FundingReceipt.organization_id == org_id,
                    FundingReceipt.grant_id.in_(grant_ids),
                )
            )
        ).scalars().all()
        receipt_ids.update(receipt_rows)

    expenditure_ids: set[UUID] = set()
    exp_conds = []
    if grant_ids:
        exp_conds.append(Expenditure.grant_id.in_(grant_ids))
    if project_ids:
        exp_conds.append(Expenditure.project_id.in_(project_ids))
    if exp_conds:
        exp_rows = (
            await db.execute(
                select(Expenditure.id).where(
                    Expenditure.organization_id == org_id,
                    or_(*exp_conds),
                )
            )
        ).scalars().all()
        expenditure_ids.update(exp_rows)

    return False, grant_ids, project_ids, receipt_ids, expenditure_ids


def _scope_filter_clause(
    grant_ids: set[UUID],
    project_ids: set[UUID],
    receipt_ids: set[UUID],
    expenditure_ids: set[UUID] | None = None,
    review_case_ids: set[UUID] | None = None,
    event_doc_version_ids: set[UUID] | None = None,
) -> Any | None:
    conditions = []
    if grant_ids:
        conditions.append(EvidenceLink.grant_id.in_(grant_ids))
    if project_ids:
        conditions.append(EvidenceLink.project_id.in_(project_ids))
    if receipt_ids:
        conditions.append(EvidenceLink.funding_receipt_id.in_(receipt_ids))
    if expenditure_ids:
        conditions.append(EvidenceLink.expenditure_id.in_(expenditure_ids))
    if review_case_ids:
        conditions.append(EvidenceLink.review_case_id.in_(review_case_ids))
    if event_doc_version_ids:
        conditions.append(EvidenceLink.document_version_id.in_(event_doc_version_ids))
    if not conditions:
        return None
    return or_(*conditions)


async def _resolve_reviewer_case_evidence(
    db: AsyncSession,
    org_id: UUID,
    reviewer_user_id: UUID | None,
    assignments: list[ReviewerAssignment],
) -> tuple[set[UUID], set[UUID]]:
    """
    Return (scoped_review_case_ids, attached_event_doc_version_ids) for a reviewer's
    currently assigned, scope-verified ReviewCases in org_id.
    """
    if reviewer_user_id is None:
        return set(), set()

    cases = (
        await db.execute(
            select(ReviewCase).where(
                ReviewCase.organization_id == org_id,
                ReviewCase.assigned_reviewer_user_id == reviewer_user_id,
            )
        )
    ).scalars().all()
    if not cases:
        return set(), set()

    scoped_case_ids: set[UUID] = set()
    for rc in cases:
        _, _, scope_info = await get_finding_scope_requirements(
            db, rc.finding_id, expected_org_id=org_id
        )
        if assignment_covers_scope(assignments, scope_info):
            scoped_case_ids.add(rc.id)

    if not scoped_case_ids:
        return set(), set()

    event_doc_ver_ids = {
        dv_id
        for dv_id in (
            await db.execute(
                select(ReviewEvent.document_version_id).where(
                    ReviewEvent.organization_id == org_id,
                    ReviewEvent.review_case_id.in_(scoped_case_ids),
                    ReviewEvent.document_version_id.is_not(None),
                )
            )
        ).scalars().all()
        if dv_id is not None
    }
    return scoped_case_ids, event_doc_ver_ids


async def _version_is_in_reviewer_scope(
    db: AsyncSession,
    org_id: UUID,
    version_id: UUID,
    assignments: list[ReviewerAssignment],
    *,
    reviewer_user_id: UUID | None = None,
) -> bool:
    is_org_scoped, grant_ids, project_ids, receipt_ids, expenditure_ids = await _resolve_reviewer_scopes(
        db, org_id, assignments
    )
    if is_org_scoped:
        return True

    scoped_case_ids, event_doc_ver_ids = await _resolve_reviewer_case_evidence(
        db, org_id, reviewer_user_id, assignments
    )
    if version_id in event_doc_ver_ids:
        return True

    clause = _scope_filter_clause(
        grant_ids, project_ids, receipt_ids, expenditure_ids, scoped_case_ids, event_doc_ver_ids
    )
    if clause is None:
        return False
    hit = (
        await db.execute(
            select(EvidenceLink.id)
            .where(
                EvidenceLink.organization_id == org_id,
                EvidenceLink.document_version_id == version_id,
                clause,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    return hit is not None


async def _document_is_in_reviewer_scope(
    db: AsyncSession,
    org_id: UUID,
    document_id: UUID,
    assignments: list[ReviewerAssignment],
    *,
    reviewer_user_id: UUID | None = None,
) -> bool:
    is_org_scoped, grant_ids, project_ids, receipt_ids, expenditure_ids = await _resolve_reviewer_scopes(
        db, org_id, assignments
    )
    if is_org_scoped:
        return True

    scoped_case_ids, event_doc_ver_ids = await _resolve_reviewer_case_evidence(
        db, org_id, reviewer_user_id, assignments
    )
    if event_doc_ver_ids:
        ev_doc_hit = (
            await db.execute(
                select(DocumentVersion.id)
                .where(
                    DocumentVersion.organization_id == org_id,
                    DocumentVersion.document_id == document_id,
                    DocumentVersion.id.in_(event_doc_ver_ids),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if ev_doc_hit is not None:
            return True

    clause = _scope_filter_clause(
        grant_ids, project_ids, receipt_ids, expenditure_ids, scoped_case_ids, event_doc_ver_ids
    )
    if clause is None:
        return False
    hit = (
        await db.execute(
            select(EvidenceLink.id)
            .join(DocumentVersion, DocumentVersion.id == EvidenceLink.document_version_id)
            .where(
                DocumentVersion.organization_id == org_id,
                DocumentVersion.document_id == document_id,
                clause,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    return hit is not None


async def _enrich_evidence_links(
    db: AsyncSession,
    org_id: UUID,
    links: list[EvidenceLink],
) -> list[dict[str, Any]]:
    if not links:
        return []

    ver_ids = {link.document_version_id for link in links}
    ver_rows = (
        await db.execute(
            select(DocumentVersion, Document)
            .join(Document, Document.id == DocumentVersion.document_id)
            .where(DocumentVersion.organization_id == org_id, DocumentVersion.id.in_(ver_ids))
        )
    ).all()
    ver_map: dict[UUID, tuple[DocumentVersion, Document]] = {
        v.id: (v, d) for v, d in ver_rows
    }

    grant_ids = {link.grant_id for link in links if link.grant_id}
    project_ids = {link.project_id for link in links if link.project_id}
    receipt_ids = {link.funding_receipt_id for link in links if link.funding_receipt_id}
    expenditure_ids = {link.expenditure_id for link in links if link.expenditure_id}

    grant_names: dict[UUID, str] = {}
    if grant_ids:
        rows = (
            await db.execute(
                select(Grant.id, Grant.grant_name).where(Grant.organization_id == org_id, Grant.id.in_(grant_ids))
            )
        ).all()
        grant_names = dict(rows)

    project_names: dict[UUID, str] = {}
    if project_ids:
        rows = (
            await db.execute(
                select(Project.id, Project.name).where(Project.organization_id == org_id, Project.id.in_(project_ids))
            )
        ).all()
        project_names = dict(rows)

    receipt_labels: dict[UUID, str] = {}
    if receipt_ids:
        receipt_rows = (
            await db.execute(
                select(FundingReceipt.id, FundingReceipt.reference_number, FundingReceipt.amount, FundingReceipt.received_date)
                .where(FundingReceipt.organization_id == org_id, FundingReceipt.id.in_(receipt_ids))
            )
        ).all()
        for rid, ref, amt, rdate in receipt_rows:
            ref_part = ref or "Receipt"
            receipt_labels[rid] = f"{ref_part} (INR {amt} on {rdate.isoformat()})"

    expenditure_labels: dict[UUID, str] = {}
    if expenditure_ids:
        exp_rows = (
            await db.execute(
                select(Expenditure.id, Expenditure.transaction_reference, Expenditure.amount, Expenditure.expense_date)
                .where(Expenditure.organization_id == org_id, Expenditure.id.in_(expenditure_ids))
            )
        ).all()
        for eid, tref, amt, edate in exp_rows:
            expenditure_labels[eid] = f"{tref} (INR {amt} on {edate.isoformat()})"

    enriched: list[dict[str, Any]] = []
    for link in links:
        target_type, target_id = _evidence_target_type_and_id(link)
        target_label: str | None = None
        if target_type == "grant":
            target_label = grant_names.get(target_id)
        elif target_type == "project":
            target_label = project_names.get(target_id)
        elif target_type == "funding_receipt":
            target_label = receipt_labels.get(target_id)
        elif target_type == "expenditure":
            target_label = expenditure_labels.get(target_id)

        ver_pair = ver_map.get(link.document_version_id)
        item: dict[str, Any] = {
            "id": str(link.id),
            "organization_id": str(link.organization_id),
            "document_version_id": str(link.document_version_id),
            "grant_id": str(link.grant_id) if link.grant_id else None,
            "funding_receipt_id": str(link.funding_receipt_id) if link.funding_receipt_id else None,
            "project_id": str(link.project_id) if link.project_id else None,
            "expenditure_id": str(link.expenditure_id) if link.expenditure_id else None,
            "review_case_id": str(link.review_case_id) if link.review_case_id else None,
            "target_type": target_type,
            "target_id": str(target_id),
            "target_label": target_label,
            "linked_by": str(link.linked_by),
            "created_at": link.created_at.isoformat(),
        }
        if ver_pair is not None:
            ver, doc = ver_pair
            item.update(
                {
                    "document_id": str(doc.id),
                    "document_title": doc.title,
                    "document_type": doc.document_type,
                    "version_number": ver.version_number,
                    "original_filename": ver.original_filename,
                    "mime_type": ver.mime_type,
                    "size_bytes": ver.size_bytes,
                    "sha256_checksum": ver.sha256_checksum,
                    "processing_status": ver.processing_status,
                    "scan_status": ver.scan_status,
                }
            )
        enriched.append(item)
    return enriched


# ---------------------------------------------------------------------------
# Documents & Versions Routes
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/documents", status_code=200)
async def list_documents(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    document_type: str | None = Query(default=None, max_length=60),
    search: str | None = Query(default=None, max_length=200),
    grant_id: UUID | None = Query(default=None),
    project_id: UUID | None = Query(default=None),
    funding_receipt_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List private documents for an organization with latest version metadata (never storage_key)."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(
        db, current_user.id, org_id, grant_id=grant_id, project_id=project_id
    )
    await set_rls_context(db, str(current_user.id), str(org_id))

    query = select(Document).where(Document.organization_id == org_id)

    # Scoped reviewer filtering: only documents with a version linked inside reviewer scope
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        _, rev_grants, rev_projects, rev_receipts, rev_exps = await _resolve_reviewer_scopes(db, org_id, assignments)
        rev_cases, rev_event_dvs = await _resolve_reviewer_case_evidence(
            db, org_id, current_user.id, assignments
        )
        clause = _scope_filter_clause(
            rev_grants, rev_projects, rev_receipts, rev_exps, rev_cases, rev_event_dvs
        )
        if clause is None:
            return {
                "data": [],
                "meta": {"page": page, "page_size": page_size, "total": 0, "total_pages": 0},
                "request_id": request_id,
            }
        accessible_doc_ids = (
            select(DocumentVersion.document_id)
            .join(EvidenceLink, EvidenceLink.document_version_id == DocumentVersion.id)
            .where(DocumentVersion.organization_id == org_id, clause)
        )
        query = query.where(Document.id.in_(accessible_doc_ids))

    if document_type and document_type.strip():
        dt = document_type.strip()
        if dt not in DOCUMENT_TYPES:
            raise validation_error(
                [{"field": "document_type", "code": "INVALID_DOCUMENT_TYPE", "message": "Invalid document_type filter."}]
            )
        query = query.where(Document.document_type == dt)

    if search and search.strip():
        term = f"%{search.strip()}%"
        matching_ver_docs = select(DocumentVersion.document_id).where(
            DocumentVersion.organization_id == org_id,
            DocumentVersion.original_filename.ilike(term),
        )
        query = query.where(or_(Document.title.ilike(term), Document.id.in_(matching_ver_docs)))

    if grant_id is not None:
        linked_docs = (
            select(DocumentVersion.document_id)
            .join(EvidenceLink, EvidenceLink.document_version_id == DocumentVersion.id)
            .where(EvidenceLink.organization_id == org_id, EvidenceLink.grant_id == grant_id)
        )
        query = query.where(Document.id.in_(linked_docs))

    if project_id is not None:
        linked_docs = (
            select(DocumentVersion.document_id)
            .join(EvidenceLink, EvidenceLink.document_version_id == DocumentVersion.id)
            .where(EvidenceLink.organization_id == org_id, EvidenceLink.project_id == project_id)
        )
        query = query.where(Document.id.in_(linked_docs))

    if funding_receipt_id is not None:
        linked_docs = (
            select(DocumentVersion.document_id)
            .join(EvidenceLink, EvidenceLink.document_version_id == DocumentVersion.id)
            .where(
                EvidenceLink.organization_id == org_id,
                EvidenceLink.funding_receipt_id == funding_receipt_id,
            )
        )
        query = query.where(Document.id.in_(linked_docs))

    total = (
        await db.execute(select(func.count()).select_from(query.subquery()))
    ).scalar_one()

    docs = (
        await db.execute(
            query.order_by(Document.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    doc_ids = [d.id for d in docs]
    latest_versions: dict[UUID, DocumentVersion] = {}
    version_counts: dict[UUID, int] = {}
    link_counts: dict[UUID, int] = {}

    if doc_ids:
        all_versions = (
            await db.execute(
                select(DocumentVersion)
                .where(DocumentVersion.organization_id == org_id, DocumentVersion.document_id.in_(doc_ids))
                .order_by(DocumentVersion.document_id, DocumentVersion.version_number.desc())
            )
        ).scalars().all()
        for v in all_versions:
            version_counts[v.document_id] = version_counts.get(v.document_id, 0) + 1
            if v.document_id not in latest_versions:
                latest_versions[v.document_id] = v

        link_rows = (
            await db.execute(
                select(DocumentVersion.document_id, func.count(EvidenceLink.id))
                .join(EvidenceLink, EvidenceLink.document_version_id == DocumentVersion.id)
                .where(DocumentVersion.organization_id == org_id, DocumentVersion.document_id.in_(doc_ids))
                .group_by(DocumentVersion.document_id)
            )
        ).all()
        link_counts = {did: int(cnt) for did, cnt in link_rows}

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": [
            _serialize_document(
                d,
                latest_version=latest_versions.get(d.id),
                version_count=version_counts.get(d.id, 0),
                evidence_link_count=link_counts.get(d.id, 0),
            )
            for d in docs
        ],
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/documents", status_code=201)
async def upload_document(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    title: Annotated[str, Form(...)],
    document_type: Annotated[str, Form(...)],
    file: Annotated[UploadFile, File(...)],
) -> dict[str, Any]:
    """Upload a new private evidence document (creates document + immutable version 1)."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    _enforce_upload_rate_limit(current_user.id, org_id)

    clean_title = title.strip()
    if not clean_title or len(clean_title) > 255:
        raise validation_error(
            [{"field": "title", "code": "INVALID_TITLE", "message": "Title must be between 1 and 255 characters."}]
        )
    clean_type = document_type.strip()
    if clean_type not in DOCUMENT_TYPES:
        raise validation_error(
            [
                {
                    "field": "document_type",
                    "code": "INVALID_DOCUMENT_TYPE",
                    "message": f"document_type must be one of: {', '.join(sorted(DOCUMENT_TYPES))}.",
                }
            ]
        )

    validated = await read_and_validate_upload(file)
    storage = get_object_storage()

    doc_id = uuid.uuid4()
    ver_id = uuid.uuid4()
    now = datetime.now(tz=UTC)
    storage_key = build_object_key(org_id, doc_id, 1)

    await asyncio.to_thread(
        storage.put_bytes,
        storage_key=storage_key,
        data=validated.raw_bytes,
        content_type=validated.mime_type,
        sha256_checksum=validated.sha256_checksum,
    )

    doc = Document(
        id=doc_id,
        organization_id=org_id,
        title=clean_title,
        document_type=clean_type,
        created_by=current_user.id,
        created_at=now,
    )
    ver = DocumentVersion(
        id=ver_id,
        organization_id=org_id,
        document_id=doc_id,
        version_number=1,
        original_filename=validated.sanitized_filename,
        mime_type=validated.mime_type,
        size_bytes=validated.size_bytes,
        storage_key=storage_key,
        sha256_checksum=validated.sha256_checksum,
        processing_status=validated.processing_status,
        scan_status=validated.scan_status,
        scanned_at=validated.scanned_at,
        uploaded_by=current_user.id,
        uploaded_at=now,
    )

    try:
        db.add(doc)
        await db.flush()
        db.add(ver)
        await db.flush()
        await record_audit_event(
            db,
            event_type="document.uploaded",
            entity_type="document",
            entity_id=doc.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={
                "document_type": clean_type,
                "version_id": str(ver.id),
                "version_number": 1,
                "mime_type": validated.mime_type,
                "size_bytes": validated.size_bytes,
                "sha256_checksum": validated.sha256_checksum,
                "scan_status": validated.scan_status,
            },
            request_id=request_id,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        await asyncio.to_thread(storage.delete_object_safe, storage_key)
        raise

    return {
        "data": {
            "document": _serialize_document(doc, latest_version=ver, version_count=1, evidence_link_count=0),
            "version": _serialize_version(ver),
        },
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/documents/{document_id}", status_code=200)
async def get_document_detail(
    org_id: UUID,
    document_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return document metadata, immutable version history, linked records, and source provenance."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    doc = (
        await db.execute(
            select(Document).where(Document.organization_id == org_id, Document.id == document_id)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise not_found("Document")

    if role == "REVIEWER" and not await _document_is_in_reviewer_scope(
        db, org_id, document_id, assignments, reviewer_user_id=current_user.id
    ):
        raise access_denied("Your reviewer assignment does not cover this document.")

    versions = (
        await db.execute(
            select(DocumentVersion)
            .where(DocumentVersion.organization_id == org_id, DocumentVersion.document_id == document_id)
            .order_by(DocumentVersion.version_number.desc())
        )
    ).scalars().all()

    # For scoped reviewers, filter versions & links to only versions covered by their scope
    visible_versions = list(versions)
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        scoped_versions = []
        for v in versions:
            if await _version_is_in_reviewer_scope(
                db, org_id, v.id, assignments, reviewer_user_id=current_user.id
            ):
                scoped_versions.append(v)
        visible_versions = scoped_versions

    visible_ver_ids = [v.id for v in visible_versions]
    links: list[EvidenceLink] = []
    sources: list[SourceRecord] = []
    if visible_ver_ids:
        link_query = select(EvidenceLink).where(
            EvidenceLink.organization_id == org_id,
            EvidenceLink.document_version_id.in_(visible_ver_ids),
        )
        if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
            _, rev_grants, rev_projects, rev_receipts, rev_exps = await _resolve_reviewer_scopes(db, org_id, assignments)
            rev_cases, rev_event_dvs = await _resolve_reviewer_case_evidence(
                db, org_id, current_user.id, assignments
            )
            clause = _scope_filter_clause(
                rev_grants, rev_projects, rev_receipts, rev_exps, rev_cases, rev_event_dvs
            )
            if clause is not None:
                link_query = link_query.where(clause)
        links = list((await db.execute(link_query.order_by(EvidenceLink.created_at.desc()))).scalars().all())

        sources = list(
            (
                await db.execute(
                    select(SourceRecord)
                    .where(
                        SourceRecord.organization_id == org_id,
                        SourceRecord.document_version_id.in_(visible_ver_ids),
                    )
                    .order_by(SourceRecord.observed_at.desc())
                )
            ).scalars().all()
        )

    latest = visible_versions[0] if visible_versions else None
    return {
        "data": {
            "document": _serialize_document(
                doc,
                latest_version=latest,
                version_count=len(visible_versions),
                evidence_link_count=len(links),
            ),
            "versions": [_serialize_version(v) for v in visible_versions],
            "evidence_links": await _enrich_evidence_links(db, org_id, list(links)),
            "sources": [_serialize_source(s) for s in sources],
        },
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/documents/{document_id}/versions", status_code=200)
async def list_document_versions(
    org_id: UUID,
    document_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List immutable version history for a document."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    doc = (
        await db.execute(
            select(Document).where(Document.organization_id == org_id, Document.id == document_id)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise not_found("Document")

    if role == "REVIEWER" and not await _document_is_in_reviewer_scope(db, org_id, document_id, assignments):
        raise access_denied("Your reviewer assignment does not cover this document.")

    query = select(DocumentVersion).where(
        DocumentVersion.organization_id == org_id,
        DocumentVersion.document_id == document_id,
    )
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        _, rev_grants, rev_projects, rev_receipts, rev_exps = await _resolve_reviewer_scopes(db, org_id, assignments)
        clause = _scope_filter_clause(rev_grants, rev_projects, rev_receipts, rev_exps)
        if clause is None:
            return {
                "data": [],
                "meta": {"page": page, "page_size": page_size, "total": 0, "total_pages": 0},
                "request_id": request_id,
            }
        scoped_ver_ids = select(EvidenceLink.document_version_id).where(
            EvidenceLink.organization_id == org_id, clause
        )
        query = query.where(DocumentVersion.id.in_(scoped_ver_ids))

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    versions = (
        await db.execute(
            query.order_by(DocumentVersion.version_number.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": [_serialize_version(v) for v in versions],
        "meta": {"page": page, "page_size": page_size, "total": total, "total_pages": total_pages},
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/documents/{document_id}/versions", status_code=201)
async def upload_replacement_version(
    org_id: UUID,
    document_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
) -> dict[str, Any]:
    """
    Upload a replacement version for an existing document.
    Preserves all historical versions intact and serializes concurrent uploads with row locking.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    _enforce_upload_rate_limit(current_user.id, org_id)

    # Validate file BEFORE locking the Document row
    validated = await read_and_validate_upload(file)
    storage = get_object_storage()

    doc = (
        await db.execute(
            select(Document)
            .where(Document.organization_id == org_id, Document.id == document_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if doc is None:
        raise not_found("Document")

    current_max = (
        await db.execute(
            select(func.coalesce(func.max(DocumentVersion.version_number), 0)).where(
                DocumentVersion.organization_id == org_id,
                DocumentVersion.document_id == document_id,
            )
        )
    ).scalar_one()
    next_version = int(current_max) + 1
    storage_key = build_object_key(org_id, document_id, next_version)

    await asyncio.to_thread(
        storage.put_bytes,
        storage_key=storage_key,
        data=validated.raw_bytes,
        content_type=validated.mime_type,
        sha256_checksum=validated.sha256_checksum,
    )

    now = datetime.now(tz=UTC)
    ver = DocumentVersion(
        id=uuid.uuid4(),
        organization_id=org_id,
        document_id=document_id,
        version_number=next_version,
        original_filename=validated.sanitized_filename,
        mime_type=validated.mime_type,
        size_bytes=validated.size_bytes,
        storage_key=storage_key,
        sha256_checksum=validated.sha256_checksum,
        processing_status=validated.processing_status,
        scan_status=validated.scan_status,
        scanned_at=validated.scanned_at,
        uploaded_by=current_user.id,
        uploaded_at=now,
    )

    try:
        db.add(ver)
        await db.flush()
        await record_audit_event(
            db,
            event_type="document_version.uploaded",
            entity_type="document_version",
            entity_id=ver.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={
                "document_id": str(document_id),
                "version_number": next_version,
                "mime_type": validated.mime_type,
                "size_bytes": validated.size_bytes,
                "sha256_checksum": validated.sha256_checksum,
                "scan_status": validated.scan_status,
            },
            request_id=request_id,
        )
        await db.commit()
    except Exception:
        await db.rollback()
        await asyncio.to_thread(storage.delete_object_safe, storage_key)
        raise

    return {
        "data": _serialize_version(ver),
        "request_id": request_id,
    }


@router.get(
    "/organizations/{org_id}/documents/{document_id}/versions/{version_id}/download",
    status_code=200,
)
async def download_document_version(
    org_id: UUID,
    document_id: UUID,
    version_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    disposition: Literal["attachment", "inline"] = Query(default="attachment"),
) -> StreamingResponse:
    """
    Authorized private document download/preview streaming.
    Never exposes storage_key or permanent URLs. Enforces reviewer target scoping
    and fail-closed malware policy.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    ver = (
        await db.execute(
            select(DocumentVersion).where(
                DocumentVersion.organization_id == org_id,
                DocumentVersion.document_id == document_id,
                DocumentVersion.id == version_id,
            )
        )
    ).scalar_one_or_none()
    if ver is None:
        raise not_found("Document version")

    if role == "REVIEWER" and not await _version_is_in_reviewer_scope(
        db, org_id, ver.id, assignments, reviewer_user_id=current_user.id
    ):
        raise access_denied("Your reviewer assignment does not cover this document version.")

    if ver.processing_status == "quarantined" or ver.scan_status == "infected":
        raise access_denied("This document version has been quarantined and cannot be downloaded.")

    settings = get_settings()
    if settings.MALWARE_SCAN_POLICY == "clamav_required" and ver.scan_status != "clean":
        raise AppError(
            status_code=503,
            code="DEPENDENCY_UNAVAILABLE",
            message="Download blocked: deployment policy requires a completed clean malware scan.",
        )

    storage = get_object_storage()
    sync_iter = await asyncio.to_thread(storage.stream_object, ver.storage_key)

    await record_audit_event(
        db,
        event_type="document_version.downloaded",
        entity_type="document_version",
        entity_id=ver.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "document_id": str(document_id),
            "version_number": ver.version_number,
            "disposition": disposition,
        },
        request_id=request_id,
    )
    await db.commit()

    async def _async_stream() -> AsyncIterator[bytes]:
        try:
            while True:
                chunk = await asyncio.to_thread(next, sync_iter, None)
                if chunk is None:
                    break
                yield chunk
        finally:
            close_fn = getattr(sync_iter, "close", None)
            if callable(close_fn):
                await asyncio.to_thread(close_fn)

    safe_disp_name = ver.original_filename.replace('"', "_")
    headers = {
        "Content-Disposition": f'{disposition}; filename="{safe_disp_name}"',
        "Content-Length": str(ver.size_bytes),
        "Cache-Control": "private, no-store, max-age=0",
        "Pragma": "no-cache",
        "X-Content-Type-Options": "nosniff",
        "X-Document-Sha256": ver.sha256_checksum,
    }
    return StreamingResponse(
        _async_stream(),
        media_type=ver.mime_type,
        headers=headers,
    )


# ---------------------------------------------------------------------------
# Evidence Links Routes
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/evidence-links", status_code=200)
async def list_evidence_links(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    document_id: UUID | None = Query(default=None),
    document_version_id: UUID | None = Query(default=None),
    grant_id: UUID | None = Query(default=None),
    funding_receipt_id: UUID | None = Query(default=None),
    project_id: UUID | None = Query(default=None),
    expenditure_id: UUID | None = Query(default=None),
    review_case_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List evidence links for an organization or target record."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(
        db, current_user.id, org_id, grant_id=grant_id, project_id=project_id
    )
    await set_rls_context(db, str(current_user.id), str(org_id))

    query = select(EvidenceLink).where(EvidenceLink.organization_id == org_id)

    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        _, rev_grants, rev_projects, rev_receipts, rev_exps = await _resolve_reviewer_scopes(db, org_id, assignments)
        rev_cases, rev_event_dvs = await _resolve_reviewer_case_evidence(
            db, org_id, current_user.id, assignments
        )
        clause = _scope_filter_clause(
            rev_grants, rev_projects, rev_receipts, rev_exps, rev_cases, rev_event_dvs
        )
        if clause is None:
            return {
                "data": [],
                "meta": {"page": page, "page_size": page_size, "total": 0, "total_pages": 0},
                "request_id": request_id,
            }
        query = query.where(clause)

    if document_id is not None:
        doc_ver_ids = select(DocumentVersion.id).where(
            DocumentVersion.organization_id == org_id,
            DocumentVersion.document_id == document_id,
        )
        query = query.where(EvidenceLink.document_version_id.in_(doc_ver_ids))
    if document_version_id is not None:
        query = query.where(EvidenceLink.document_version_id == document_version_id)
    if grant_id is not None:
        query = query.where(EvidenceLink.grant_id == grant_id)
    if funding_receipt_id is not None:
        query = query.where(EvidenceLink.funding_receipt_id == funding_receipt_id)
    if project_id is not None:
        query = query.where(EvidenceLink.project_id == project_id)
    if expenditure_id is not None:
        query = query.where(EvidenceLink.expenditure_id == expenditure_id)
    if review_case_id is not None:
        query = query.where(EvidenceLink.review_case_id == review_case_id)

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    links = (
        await db.execute(
            query.order_by(EvidenceLink.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return {
        "data": await _enrich_evidence_links(db, org_id, list(links)),
        "meta": {"page": page, "page_size": page_size, "total": total, "total_pages": total_pages},
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/evidence-links", status_code=201)
async def create_evidence_link(
    org_id: UUID,
    body: CreateEvidenceLinkRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Link an existing document version to exactly one same-organization entity."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    target_field, target_id = body.selected_target()

    ver = (
        await db.execute(
            select(DocumentVersion).where(
                DocumentVersion.organization_id == org_id,
                DocumentVersion.id == body.document_version_id,
            )
        )
    ).scalar_one_or_none()
    if ver is None:
        raise not_found("Document version")

    target_model_map: dict[str, tuple[Any, str]] = {
        "grant_id": (Grant, "Grant"),
        "funding_receipt_id": (FundingReceipt, "Funding receipt"),
        "project_id": (Project, "Project"),
        "expenditure_id": (Expenditure, "Expenditure"),
        "review_case_id": (ReviewCase, "Review case"),
    }
    target_cls, target_name = target_model_map[target_field]
    target_exists = (
        await db.execute(
            select(target_cls.id).where(target_cls.organization_id == org_id, target_cls.id == target_id)
        )
    ).scalar_one_or_none()
    if target_exists is None:
        raise not_found(target_name)

    now = datetime.now(tz=UTC)
    link = EvidenceLink(
        id=uuid.uuid4(),
        organization_id=org_id,
        document_version_id=ver.id,
        grant_id=body.grant_id,
        funding_receipt_id=body.funding_receipt_id,
        project_id=body.project_id,
        expenditure_id=body.expenditure_id,
        review_case_id=body.review_case_id,
        linked_by=current_user.id,
        created_at=now,
    )
    db.add(link)
    try:
        await db.flush()
        await record_audit_event(
            db,
            event_type="evidence_link.created",
            entity_type="evidence_link",
            entity_id=link.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={
                "document_version_id": str(ver.id),
                "target_field": target_field,
                "target_id": str(target_id),
            },
            request_id=request_id,
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise duplicate_resource("This document version is already linked to the selected record.") from exc

    enriched = await _enrich_evidence_links(db, org_id, [link])
    return {
        "data": enriched[0],
        "request_id": request_id,
    }


# ---------------------------------------------------------------------------
# Source Registry & Provenance Routes
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/sources", status_code=200)
async def list_sources(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    source_status: str | None = Query(default=None, max_length=40),
    source_type: str | None = Query(default=None, max_length=60),
    document_version_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List provenance source records for an organization."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    query = select(SourceRecord).where(SourceRecord.organization_id == org_id)

    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        _, rev_grants, rev_projects, rev_receipts, rev_exps = await _resolve_reviewer_scopes(db, org_id, assignments)
        clause = _scope_filter_clause(rev_grants, rev_projects, rev_receipts, rev_exps)
        if clause is None:
            return {
                "data": [],
                "meta": {"page": page, "page_size": page_size, "total": 0, "total_pages": 0},
                "request_id": request_id,
            }
        scoped_ver_ids = select(EvidenceLink.document_version_id).where(
            EvidenceLink.organization_id == org_id, clause
        )
        query = query.where(SourceRecord.document_version_id.in_(scoped_ver_ids))

    if source_status and source_status.strip():
        st = source_status.strip()
        if st not in SOURCE_STATUSES:
            raise validation_error(
                [{"field": "source_status", "code": "INVALID_SOURCE_STATUS", "message": "Invalid source_status filter."}]
            )
        query = query.where(SourceRecord.source_status == st)

    if source_type and source_type.strip():
        query = query.where(SourceRecord.source_type == source_type.strip())

    if document_version_id is not None:
        query = query.where(SourceRecord.document_version_id == document_version_id)

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    sources = (
        await db.execute(
            query.order_by(SourceRecord.observed_at.desc(), SourceRecord.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return {
        "data": [_serialize_source(s) for s in sources],
        "meta": {"page": page, "page_size": page_size, "total": total, "total_pages": total_pages},
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/sources", status_code=201)
async def create_source_record(
    org_id: UUID,
    body: CreateSourceRecordRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Create a provenance source observation.
    - NGO_ADMIN / NGO_FINANCE may only record NGO_SUBMITTED or NOT_ASSESSED.
    - Assigned REVIEWER may record REVIEWED_FOR_CONSISTENCY, EXTERNAL_SOURCE_OBSERVED, or NOT_ASSESSED.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    if role in (NGO_ADMIN, NGO_FINANCE):
        if body.source_status not in _NGO_ALLOWED_SOURCE_STATUSES:
            raise access_denied(
                "NGO members may only record 'NGO_SUBMITTED' or 'NOT_ASSESSED' source statuses."
            )
    elif role == "REVIEWER":
        if body.source_status not in _REVIEWER_ALLOWED_SOURCE_STATUSES:
            raise access_denied(
                "Reviewers cannot submit records with 'NGO_SUBMITTED' status."
            )
    else:
        raise access_denied()

    if body.reporting_period_start and body.reporting_period_end:
        if body.reporting_period_end < body.reporting_period_start:
            raise validation_error(
                [
                    {
                        "field": "reporting_period_end",
                        "code": "INVALID_REPORTING_PERIOD",
                        "message": "reporting_period_end must not precede reporting_period_start.",
                    }
                ]
            )

    if body.document_version_id is not None:
        ver = (
            await db.execute(
                select(DocumentVersion).where(
                    DocumentVersion.organization_id == org_id,
                    DocumentVersion.id == body.document_version_id,
                )
            )
        ).scalar_one_or_none()
        if ver is None:
            raise not_found("Document version")
        if role == "REVIEWER" and not await _version_is_in_reviewer_scope(db, org_id, ver.id, assignments):
            raise access_denied("Your reviewer assignment does not cover the referenced document version.")
    elif role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied("Scoped reviewers must associate observations with an in-scope document version.")

    now = datetime.now(tz=UTC)
    src = SourceRecord(
        id=uuid.uuid4(),
        organization_id=org_id,
        source_type=body.source_type,
        source_name=body.source_name,
        source_url=body.source_url,
        document_version_id=body.document_version_id,
        source_status=body.source_status,
        observed_at=body.observed_at,
        reporting_period_start=body.reporting_period_start,
        reporting_period_end=body.reporting_period_end,
        notes=body.notes,
        recorded_by=current_user.id,
        created_at=now,
    )
    db.add(src)
    await db.flush()
    await record_audit_event(
        db,
        event_type="source_record.created",
        entity_type="source_record",
        entity_id=src.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "source_type": body.source_type,
            "source_name": body.source_name,
            "source_status": body.source_status,
            "document_version_id": str(body.document_version_id) if body.document_version_id else None,
        },
        request_id=request_id,
    )
    await db.commit()

    return {
        "data": _serialize_source(src),
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/sources/{source_id}", status_code=200)
async def get_source_detail(
    org_id: UUID,
    source_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Retrieve a single source provenance record."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    src = (
        await db.execute(
            select(SourceRecord).where(
                SourceRecord.organization_id == org_id,
                SourceRecord.id == source_id,
            )
        )
    ).scalar_one_or_none()
    if src is None:
        raise not_found("Source record")

    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        if src.document_version_id is None or not await _version_is_in_reviewer_scope(
            db, org_id, src.document_version_id, assignments
        ):
            raise access_denied("Your reviewer assignment does not cover this source record.")

    return {
        "data": _serialize_source(src),
        "request_id": request_id,
    }


class ReviewSourceRecordRequest(BaseModel):
    human_review_status: Literal[
        "pending_review",
        "verified_match",
        "discrepancy_noted",
        "not_verified",
    ]
    notes: str | None = None


@router.patch("/organizations/{org_id}/sources/{source_id}/review", status_code=200)
async def review_source_record(
    org_id: UUID,
    source_id: UUID,
    body: ReviewSourceRecordRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Record human reviewer verification disposition on a source provenance record."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    if role != "REVIEWER":
        raise access_denied("Only assigned reviewers may record human source review dispositions.")
    await set_rls_context(db, str(current_user.id), str(org_id))

    src = (
        await db.execute(
            select(SourceRecord).where(
                SourceRecord.organization_id == org_id,
                SourceRecord.id == source_id,
            )
        )
    ).scalar_one_or_none()
    if src is None:
        raise not_found("Source record")

    if not any(a.scope_type == "organization" for a in assignments):
        _, rev_grants, rev_projects, rev_receipts, rev_exps = await _resolve_reviewer_scopes(db, org_id, assignments)
        clause = _scope_filter_clause(rev_grants, rev_projects, rev_receipts, rev_exps)
        allowed_doc = False
        if clause is not None and src.document_version_id is not None:
            match_link = (
                await db.execute(
                    select(EvidenceLink.id).where(
                        EvidenceLink.organization_id == org_id,
                        EvidenceLink.document_version_id == src.document_version_id,
                        clause,
                    )
                )
            ).scalar_one_or_none()
            allowed_doc = match_link is not None
        if not allowed_doc:
            raise access_denied("Your reviewer assignment scope does not cover this source provenance record.")

    prev_status = src.human_review_status
    src.human_review_status = body.human_review_status
    if body.notes is not None and body.notes.strip():
        src.notes = body.notes.strip()
    db.add(src)
    await record_audit_event(
        db,
        event_type="source_record.reviewed",
        entity_type="source_record",
        entity_id=src.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "previous_human_review_status": prev_status,
            "human_review_status": body.human_review_status,
        },
        request_id=request_id,
    )
    await db.commit()
    return {
        "data": _serialize_source(src),
        "request_id": request_id,
    }
