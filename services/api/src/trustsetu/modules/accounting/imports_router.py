"""
CSV Bulk Expenditure Import Router — TrustSetu360 × JANVISHWAS (Phase 9).

Routes (mounted under /api/v1):
  GET  /organizations/{org_id}/imports/contract
  GET  /organizations/{org_id}/imports/template
  POST /organizations/{org_id}/imports
  GET  /organizations/{org_id}/imports
  GET  /organizations/{org_id}/imports/{import_id}
  GET  /organizations/{org_id}/imports/{import_id}/errors/export
  POST /organizations/{org_id}/imports/{import_id}/validate
  POST /organizations/{org_id}/imports/{import_id}/commit

Security, Privacy & Integrity Contract (API.md §6 & §13, DATABASE.md §2.10–2.11, SECURITY.md §5):
- Server-side membership + NGO write authorization for uploads/validations/commits.
- Cross-org / Platform Admin / Moderator attempts concealed with 404; read-only reviewers receive 403.
- storage_key is NEVER returned in responses or logged in audit events.
- Rate limits: 10 uploads / 10 min and 10 validations / 10 min per organization.
- Idempotent upload retries (same idempotency_key + file_sha256) return existing batch.
- Level 2 duplicate guard prevents re-committing an identical file_sha256 within the same org.
- Commit acquires row-level lock (SELECT ... FOR UPDATE NOWAIT), verifies checksum + live grants/projects,
  inserts all expenditures atomically with status='posted' (Decision D-P9-01), import_batch_id, and
  source_row_number, and audits in the same transaction; failures roll back completely.
"""

from __future__ import annotations

import hashlib
import logging
import math
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, Response, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal, get_db, set_rls_context
from trustsetu.core.errors import (
    AppError,
    access_denied,
    duplicate_resource,
    import_already_committed,
    not_found,
    state_conflict,
)
from trustsetu.core.file_validation import read_and_validate_csv_upload
from trustsetu.core.object_storage import (
    StorageUnavailableError,
    build_import_object_key,
    get_object_storage,
)
from trustsetu.core.permissions import (
    authorize_org_financial_read,
    authorize_org_financial_write,
)
from trustsetu.models.finance import Expenditure, Grant, ImportBatch, Project
from trustsetu.models.identity import User
from trustsetu.modules.accounting.calculations import format_money_str
from trustsetu.modules.accounting.csv_import import (
    COLUMN_ALIASES,
    OPTIONAL_COLUMNS,
    REQUIRED_COLUMNS,
    TEMPLATE_COLUMNS,
    export_validation_errors_csv,
    generate_template_csv_bytes,
    parse_csv_import_text,
    validate_parsed_csv_dataset,
)
from trustsetu.modules.auth.router import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(tags=["CSV expenditure imports"])

# Provisional pilot rate limits (API.md §13): 10 uploads / 10 min and 10 validates / 10 min per org
_RATE_WINDOW_SECONDS = 600.0
_MAX_UPLOADS_PER_WINDOW = 10
_MAX_VALIDATES_PER_WINDOW = 10
_UPLOAD_ORG_TIMESTAMPS: dict[UUID, list[float]] = defaultdict(list)
_VALIDATE_ORG_TIMESTAMPS: dict[UUID, list[float]] = defaultdict(list)


def _check_org_rate_limit(
    bucket: dict[UUID, list[float]],
    org_id: UUID,
    max_calls: int,
    label: str,
) -> None:
    now = time.monotonic()
    cutoff = now - _RATE_WINDOW_SECONDS
    recent = [ts for ts in bucket[org_id] if ts > cutoff]
    if len(recent) >= max_calls:
        raise AppError(
            status_code=429,
            code="RATE_LIMITED",
            message=f"{label} rate limit exceeded for this organization. Please wait before retrying.",
        )
    recent.append(now)
    bucket[org_id] = recent


class CommitImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: bool = True


def _serialize_import_batch(
    batch: ImportBatch,
    *,
    uploaded_by_name: str | None = None,
    committed_expenditure_count: int | None = None,
) -> dict[str, Any]:
    val_errors = batch.validation_errors or {}
    errors_list = val_errors.get("errors", []) if isinstance(val_errors, dict) else []
    total_err_cnt = (
        int(val_errors.get("total_error_count", len(errors_list)))
        if isinstance(val_errors, dict)
        else 0
    )
    truncated = bool(val_errors.get("truncated", False)) if isinstance(val_errors, dict) else False
    mapped_columns = (
        val_errors.get("mapped_columns", []) if isinstance(val_errors, dict) else []
    )
    # Intentionally omit batch.storage_key from all API outputs
    res: dict[str, Any] = {
        "id": str(batch.id),
        "organization_id": str(batch.organization_id),
        "uploaded_by": str(batch.uploaded_by),
        "uploaded_by_name": uploaded_by_name,
        "original_filename": batch.original_filename,
        "file_sha256": batch.file_sha256,
        "idempotency_key": batch.idempotency_key,
        "status": batch.status,
        "total_rows": batch.total_rows,
        "valid_rows": batch.valid_rows,
        "invalid_rows": batch.invalid_rows,
        "mapped_columns": mapped_columns,
        "total_error_count": total_err_cnt,
        "errors_truncated": truncated,
        "validation_errors": errors_list,
        "committed_expenditure_count": (
            committed_expenditure_count
            if committed_expenditure_count is not None
            else (batch.valid_rows if batch.status == "committed" and batch.valid_rows is not None else 0)
        ),
        "created_at": batch.created_at.isoformat(),
        "committed_at": batch.committed_at.isoformat() if batch.committed_at else None,
    }
    return res


def _load_and_verify_batch_csv(batch: ImportBatch) -> str:
    """
    Retrieve private CSV bytes from object storage, verify SHA-256 matches
    the persisted batch record, and decode UTF-8/BOM text.
    """
    storage = get_object_storage()
    raw_bytes = storage.get_bytes(batch.storage_key)
    actual_sha = hashlib.sha256(raw_bytes).hexdigest().lower()
    if actual_sha != batch.file_sha256:
        logger.error(
            "Stored CSV checksum mismatch",
            extra={"batch_id": str(batch.id), "organization_id": str(batch.organization_id)},
        )
        raise StorageUnavailableError(
            "Stored CSV source file failed integrity checksum verification."
        )
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise StorageUnavailableError("Stored CSV source file could not be decoded as UTF-8.") from exc


async def _persist_failed_batch_state(
    *,
    org_id: UUID,
    batch_id: UUID,
    actor_user_id: UUID,
    request_id: str,
    error_code: str,
    error_message: str,
) -> None:
    """
    Persist failed status & audit event in a clean transaction after a commit rollback.
    """
    try:
        async with AsyncSessionLocal() as err_db:
            await set_rls_context(err_db, str(actor_user_id), str(org_id))
            batch = (
                await err_db.execute(
                    select(ImportBatch).where(
                        ImportBatch.organization_id == org_id,
                        ImportBatch.id == batch_id,
                    )
                )
            ).scalar_one_or_none()
            if batch is not None and batch.status != "committed":
                existing_meta = dict(batch.validation_errors or {})
                existing_meta["commit_failure"] = {
                    "code": error_code,
                    "message": error_message,
                    "failed_at": datetime.now(tz=UTC).isoformat(),
                }
                batch.status = "failed"
                batch.validation_errors = existing_meta
                await record_audit_event(
                    err_db,
                    event_type="import.commit_failed",
                    entity_type="import_batch",
                    entity_id=batch.id,
                    actor_user_id=actor_user_id,
                    organization_id=org_id,
                    change_summary={"error_code": error_code},
                    request_id=request_id,
                )
                await err_db.commit()
    except Exception:
        logger.warning(
            "Unable to record post-rollback failure state",
            extra={"batch_id": str(batch_id)},
        )


@router.get("/organizations/{org_id}/imports/contract", status_code=200)
async def get_csv_import_contract(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Return documented CSV template columns, accepted aliases, limits, and org reference hints."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied("Organization-wide scope is required to inspect CSV imports.")
    await set_rls_context(db, str(current_user.id), str(org_id))

    settings = get_settings()
    grants = (
        await db.execute(
            select(Grant.id, Grant.grant_name, Grant.sanction_reference)
            .where(Grant.organization_id == org_id)
            .order_by(Grant.created_at.desc())
            .limit(50)
        )
    ).all()
    projects = (
        await db.execute(
            select(Project.id, Project.name)
            .where(Project.organization_id == org_id)
            .order_by(Project.created_at.desc())
            .limit(50)
        )
    ).all()

    return {
        "data": {
            "template_columns": list(TEMPLATE_COLUMNS),
            "required_columns": sorted(REQUIRED_COLUMNS),
            "optional_columns": sorted(OPTIONAL_COLUMNS),
            "column_aliases": COLUMN_ALIASES,
            "date_format": "YYYY-MM-DD (ISO-8601)",
            "currency": "INR",
            "amount_format": "Positive decimal INR with at most 2 decimal places (e.g. 10000.00)",
            "limits": {
                "max_file_size_bytes": settings.MAX_CSV_IMPORT_SIZE_BYTES,
                "max_rows": settings.MAX_CSV_IMPORT_ROWS,
                "max_field_length": settings.MAX_CSV_FIELD_LENGTH,
                "max_validation_errors_stored": settings.MAX_CSV_VALIDATION_ERRORS_STORED,
            },
            "imported_status_policy": "posted",
            "row_numbering_rule": (
                "Header row is row 1; sequential non-blank data rows begin at source_row_number 2."
            ),
            "available_grants": [
                {"id": str(g.id), "grant_name": g.grant_name, "sanction_reference": g.sanction_reference}
                for g in grants
            ],
            "available_projects": [
                {"id": str(p.id), "name": p.name}
                for p in projects
            ],
        },
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/imports/template", status_code=200)
async def download_csv_import_template(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Download the documented CSV expenditure import template."""
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied("Organization-wide scope is required to download the CSV template.")

    csv_bytes = generate_template_csv_bytes()
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="trustsetu_expenditure_import_template.csv"',
            "Cache-Control": "private, no-store, max-age=0",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/organizations/{org_id}/imports", status_code=201)
async def upload_csv_import(
    org_id: UUID,
    request: Request,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: UploadFile = File(...),
    idempotency_key: Annotated[str | None, Form()] = None,
    idempotency_key_header: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> dict[str, Any]:
    """
    Upload a CSV expenditure file privately to object storage and create an import_batches record.
    Does not create expenditure rows or mutate financial totals.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    try:
        await authorize_org_financial_write(db, current_user.id, org_id)
    except AppError as exc:
        if exc.code == "ACCESS_DENIED":
            await record_audit_event(
                db,
                event_type="import.unauthorized_attempt",
                entity_type="import_batch",
                entity_id=org_id,
                actor_user_id=current_user.id,
                organization_id=org_id,
                change_summary={"reason": exc.message},
                request_id=request_id,
            )
            await db.commit()
        raise

    await set_rls_context(db, str(current_user.id), str(org_id))
    _check_org_rate_limit(_UPLOAD_ORG_TIMESTAMPS, org_id, _MAX_UPLOADS_PER_WINDOW, "CSV upload")

    validated = await read_and_validate_csv_upload(file)
    idem_key = (idempotency_key or idempotency_key_header or "").strip()
    if not idem_key:
        idem_key = f"imp-{uuid.uuid4()}"
    if len(idem_key) > 128:
        idem_key = idem_key[:128]

    # Level 1: Upload idempotency check
    existing_idem = (
        await db.execute(
            select(ImportBatch).where(
                ImportBatch.organization_id == org_id,
                ImportBatch.idempotency_key == idem_key,
            )
        )
    ).scalar_one_or_none()
    if existing_idem is not None:
        if existing_idem.file_sha256 != validated.sha256_checksum:
            await record_audit_event(
                db,
                event_type="import.duplicate_rejected",
                entity_type="import_batch",
                entity_id=existing_idem.id,
                actor_user_id=current_user.id,
                organization_id=org_id,
                change_summary={"reason": "Idempotency key reused with different file content"},
                request_id=request_id,
            )
            await db.commit()
            raise duplicate_resource(
                "Idempotency key has already been used for a different CSV file."
            )
        response.status_code = 200
        return {
            "data": _serialize_import_batch(existing_idem, uploaded_by_name=current_user.display_name),
            "idempotent_replay": True,
            "request_id": request_id,
        }

    # Level 2: Detect previously committed identical source file (SHA-256) in this org
    committed_match = (
        await db.execute(
            select(ImportBatch).where(
                ImportBatch.organization_id == org_id,
                ImportBatch.file_sha256 == validated.sha256_checksum,
                ImportBatch.status == "committed",
            )
        )
    ).scalar_one_or_none()
    if committed_match is not None:
        await record_audit_event(
            db,
            event_type="import.duplicate_rejected",
            entity_type="import_batch",
            entity_id=committed_match.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={
                "reason": "Identical CSV checksum already committed",
                "file_sha256": validated.sha256_checksum,
                "existing_batch_id": str(committed_match.id),
            },
            request_id=request_id,
        )
        await db.commit()
        raise duplicate_resource(
            f"This exact CSV file (SHA-256 {validated.sha256_checksum[:12]}…) was already committed in batch {committed_match.id}."
        )

    batch_id = uuid.uuid4()
    storage_key = build_import_object_key(org_id, batch_id)
    storage = get_object_storage()
    storage.put_bytes(
        storage_key=storage_key,
        data=validated.raw_bytes,
        content_type="text/csv",
        sha256_checksum=validated.sha256_checksum,
    )

    now = datetime.now(tz=UTC)
    batch = ImportBatch(
        id=batch_id,
        organization_id=org_id,
        uploaded_by=current_user.id,
        original_filename=validated.sanitized_filename,
        storage_key=storage_key,
        file_sha256=validated.sha256_checksum,
        idempotency_key=idem_key,
        status="uploaded",
        total_rows=None,
        valid_rows=None,
        invalid_rows=None,
        validation_errors=None,
        created_at=now,
        committed_at=None,
    )
    db.add(batch)
    try:
        await db.flush()
        await record_audit_event(
            db,
            event_type="import.uploaded",
            entity_type="import_batch",
            entity_id=batch.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={
                "original_filename": batch.original_filename,
                "file_sha256": batch.file_sha256,
                "size_bytes": validated.size_bytes,
                "scan_status": validated.scan_status,
            },
            request_id=request_id,
        )
        await db.commit()
    except IntegrityError as exc:
        from trustsetu.core.observability import get_operational_metrics

        get_operational_metrics().increment_failure("import_failures")
        await db.rollback()
        storage.delete_object_safe(storage_key)
        raise duplicate_resource(
            "Duplicate CSV import upload detected for this idempotency key."
        ) from exc
    except Exception:
        await db.rollback()
        storage.delete_object_safe(storage_key)
        raise

    return {
        "data": _serialize_import_batch(batch, uploaded_by_name=current_user.display_name),
        "idempotent_replay": False,
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/imports", status_code=200)
async def list_csv_imports(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status: str | None = Query(default=None, max_length=20),
    search: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List CSV import batches for an organization (never returning private storage keys)."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied("Organization-wide scope is required to view CSV import history.")
    await set_rls_context(db, str(current_user.id), str(org_id))

    conditions = [ImportBatch.organization_id == org_id]
    if status:
        conditions.append(ImportBatch.status == status.strip().lower())
    if search and search.strip():
        conditions.append(ImportBatch.original_filename.ilike(f"%{search.strip()}%"))

    total = int(
        (await db.execute(select(func.count(ImportBatch.id)).where(*conditions))).scalar_one()
    )
    rows = (
        await db.execute(
            select(ImportBatch)
            .where(*conditions)
            .order_by(ImportBatch.created_at.desc(), ImportBatch.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    uploader_ids = {b.uploaded_by for b in rows}
    uploader_names: dict[UUID, str] = {}
    if uploader_ids:
        u_rows = (
            await db.execute(select(User.id, User.display_name).where(User.id.in_(uploader_ids)))
        ).all()
        uploader_names = {uid: name for uid, name in u_rows}

    batch_ids = [b.id for b in rows]
    committed_counts: dict[UUID, int] = {}
    if batch_ids:
        cnt_rows = (
            await db.execute(
                select(Expenditure.import_batch_id, func.count(Expenditure.id))
                .where(
                    Expenditure.organization_id == org_id,
                    Expenditure.import_batch_id.in_(batch_ids),
                )
                .group_by(Expenditure.import_batch_id)
            )
        ).all()
        committed_counts = {bid: int(cnt) for bid, cnt in cnt_rows if bid is not None}

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "data": [
            _serialize_import_batch(
                b,
                uploaded_by_name=uploader_names.get(b.uploaded_by),
                committed_expenditure_count=committed_counts.get(b.id, 0),
            )
            for b in rows
        ],
        "meta": {"page": page, "page_size": page_size, "total": total, "total_pages": total_pages},
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/imports/{import_id}", status_code=200)
async def get_csv_import_detail(
    org_id: UUID,
    import_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    include_preview: bool = Query(default=True),
    preview_page: int = Query(default=1, ge=1),
    preview_page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """
    Get CSV import batch metadata, bounded validation errors, and paginated unvalidated
    source-row preview parsed directly from private storage.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied("Organization-wide scope is required to inspect CSV import batches.")
    await set_rls_context(db, str(current_user.id), str(org_id))

    batch = (
        await db.execute(
            select(ImportBatch).where(
                ImportBatch.organization_id == org_id,
                ImportBatch.id == import_id,
            )
        )
    ).scalar_one_or_none()
    if batch is None:
        raise not_found("Import batch")

    uploader = (
        await db.execute(select(User.display_name).where(User.id == batch.uploaded_by))
    ).scalar_one_or_none()
    committed_cnt = int(
        (
            await db.execute(
                select(func.count(Expenditure.id)).where(
                    Expenditure.organization_id == org_id,
                    Expenditure.import_batch_id == batch.id,
                )
            )
        ).scalar_one()
    )

    preview_payload: dict[str, Any] | None = None
    if include_preview:
        decoded_text = _load_and_verify_batch_csv(batch)
        parsed = parse_csv_import_text(decoded_text)
        total_detected = len(parsed.rows)
        start_idx = (preview_page - 1) * preview_page_size
        end_idx = start_idx + preview_page_size
        slice_rows = parsed.rows[start_idx:end_idx]

        preview_payload = {
            "is_validated": batch.status in ("validated", "committed"),
            "raw_headers": parsed.raw_headers,
            "column_mapping": parsed.column_mapping,
            "mapped_columns": parsed.mapped_columns,
            "structural_errors": [e.to_dict() for e in parsed.structural_errors[:100]],
            "total_detected_rows": total_detected,
            "rows": [
                {
                    "source_row_number": r.source_row_number,
                    "grant_id": r.values.get("grant_id", ""),
                    "project_id": r.values.get("project_id", ""),
                    "transaction_reference": r.values.get("transaction_reference", ""),
                    "invoice_reference": r.values.get("invoice_reference", ""),
                    "expense_date": r.values.get("expense_date", ""),
                    "description": r.values.get("description", ""),
                    "category": r.values.get("category", ""),
                    "amount": r.values.get("amount", ""),
                    "currency": r.values.get("currency", ""),
                }
                for r in slice_rows
            ],
            "meta": {
                "page": preview_page,
                "page_size": preview_page_size,
                "total": total_detected,
                "total_pages": math.ceil(total_detected / preview_page_size) if total_detected > 0 else 0,
            },
        }

    return {
        "data": _serialize_import_batch(
            batch,
            uploaded_by_name=uploader,
            committed_expenditure_count=committed_cnt,
        ),
        "preview": preview_payload,
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/imports/{import_id}/errors/export", status_code=200)
async def export_import_validation_errors(
    org_id: UUID,
    import_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Download formula-injection-protected CSV error report for a validated/failed batch."""
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        raise access_denied("Organization-wide scope is required to export CSV validation errors.")
    await set_rls_context(db, str(current_user.id), str(org_id))

    batch = (
        await db.execute(
            select(ImportBatch).where(
                ImportBatch.organization_id == org_id,
                ImportBatch.id == import_id,
            )
        )
    ).scalar_one_or_none()
    if batch is None:
        raise not_found("Import batch")

    val_errors = batch.validation_errors or {}
    errors_list = val_errors.get("errors", []) if isinstance(val_errors, dict) else []
    csv_bytes = export_validation_errors_csv(batch.id, errors_list)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="import_{batch.id}_errors.csv"',
            "Cache-Control": "private, no-store, max-age=0",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/organizations/{org_id}/imports/{import_id}/validate", status_code=200)
async def validate_csv_import(
    org_id: UUID,
    import_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """
    Parse and strictly validate every row in a CSV import batch without committing expenditures.
    Transitions batch to 'validated' (0 invalid rows and >0 valid rows) or 'failed'.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))
    _check_org_rate_limit(
        _VALIDATE_ORG_TIMESTAMPS, org_id, _MAX_VALIDATES_PER_WINDOW, "CSV validation"
    )

    try:
        batch = (
            await db.execute(
                select(ImportBatch)
                .where(ImportBatch.organization_id == org_id, ImportBatch.id == import_id)
                .with_for_update(nowait=True)
            )
        ).scalar_one_or_none()
    except OperationalError as exc:
        raise state_conflict(
            "This import batch is currently being processed by another request."
        ) from exc

    if batch is None:
        raise not_found("Import batch")
    if batch.status == "committed":
        raise import_already_committed()

    # Check whether an identical file was already committed in another batch
    committed_match = (
        await db.execute(
            select(ImportBatch).where(
                ImportBatch.organization_id == org_id,
                ImportBatch.file_sha256 == batch.file_sha256,
                ImportBatch.status == "committed",
                ImportBatch.id != batch.id,
            )
        )
    ).scalar_one_or_none()
    if committed_match is not None:
        raise duplicate_resource(
            f"An identical CSV file was already committed in batch {committed_match.id}."
        )

    batch.status = "validating"
    await record_audit_event(
        db,
        event_type="import.validation_started",
        entity_type="import_batch",
        entity_id=batch.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={"original_filename": batch.original_filename},
        request_id=request_id,
    )

    decoded_text = _load_and_verify_batch_csv(batch)
    parsed = parse_csv_import_text(decoded_text)
    report = await validate_parsed_csv_dataset(db, org_id, parsed)

    batch.total_rows = report.total_rows
    batch.valid_rows = report.valid_rows
    batch.invalid_rows = report.invalid_rows
    batch.validation_errors = report.to_validation_errors_jsonb()

    if report.invalid_rows == 0 and report.valid_rows > 0:
        batch.status = "validated"
        outcome_event = "import.validated"
    else:
        batch.status = "failed"
        outcome_event = "import.validation_failed"

    await record_audit_event(
        db,
        event_type=outcome_event,
        entity_type="import_batch",
        entity_id=batch.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "status": batch.status,
            "total_rows": report.total_rows,
            "valid_rows": report.valid_rows,
            "invalid_rows": report.invalid_rows,
            "total_error_count": report.total_error_count,
            "total_valid_amount": format_money_str(report.total_valid_amount),
        },
        request_id=request_id,
    )
    await db.commit()

    return {
        "data": _serialize_import_batch(batch),
        "validation_summary": {
            "currency": "INR",
            "total_rows": report.total_rows,
            "valid_rows": report.valid_rows,
            "invalid_rows": report.invalid_rows,
            "total_valid_amount": format_money_str(report.total_valid_amount),
            "total_error_count": report.total_error_count,
            "errors_truncated": report.errors_truncated,
            "can_commit": batch.status == "validated",
            "imported_status_policy": "posted",
        },
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/imports/{import_id}/commit", status_code=200)
async def commit_csv_import(
    org_id: UUID,
    import_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    body: CommitImportRequest | None = None,
) -> dict[str, Any]:
    """
    Atomically commit a validated CSV import batch into expenditures.
    - Enforces FOR UPDATE NOWAIT row locking.
    - Idempotent retry on an already-committed batch returns the existing outcome
      without creating duplicate expenditure rows.
    - Any invalid/failed/unvalidated/stale batch is rejected without partial inserts.
    """
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    if body is not None and not body.confirm:
        raise state_conflict("Explicit import confirmation is required before committing expenditures.")

    try:
        batch = (
            await db.execute(
                select(ImportBatch)
                .where(ImportBatch.organization_id == org_id, ImportBatch.id == import_id)
                .with_for_update(nowait=True)
            )
        ).scalar_one_or_none()
    except OperationalError as exc:
        raise state_conflict(
            "Import batch commit is already in progress; duplicate concurrent commit prevented."
        ) from exc

    if batch is None:
        raise not_found("Import batch")

    # Level 4: Idempotent commit retry returns existing committed outcome cleanly
    if batch.status == "committed":
        committed_rows = (
            await db.execute(
                select(func.count(Expenditure.id), func.coalesce(func.sum(Expenditure.amount), Decimal("0.00")))
                .where(
                    Expenditure.organization_id == org_id,
                    Expenditure.import_batch_id == batch.id,
                )
            )
        ).one()
        return {
            "data": _serialize_import_batch(batch, committed_expenditure_count=int(committed_rows[0])),
            "committed_count": int(committed_rows[0]),
            "committed_total_amount": format_money_str(Decimal(str(committed_rows[1]))),
            "idempotent_replay": True,
            "request_id": request_id,
        }

    if batch.status != "validated" or batch.invalid_rows != 0 or not batch.valid_rows or batch.valid_rows <= 0:
        raise state_conflict(
            "Only a validated import batch with zero errors and at least one valid row can be committed."
        )

    # Level 2: Ensure no other batch with same SHA-256 committed concurrently first
    committed_match = (
        await db.execute(
            select(ImportBatch).where(
                ImportBatch.organization_id == org_id,
                ImportBatch.file_sha256 == batch.file_sha256,
                ImportBatch.status == "committed",
                ImportBatch.id != batch.id,
            )
        )
    ).scalar_one_or_none()
    if committed_match is not None:
        await record_audit_event(
            db,
            event_type="import.duplicate_rejected",
            entity_type="import_batch",
            entity_id=batch.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={"existing_committed_batch_id": str(committed_match.id)},
            request_id=request_id,
        )
        await db.commit()
        raise duplicate_resource(
            f"An identical CSV file was already committed in batch {committed_match.id}."
        )

    # Verify private object integrity & live commit-time revalidation
    decoded_text = _load_and_verify_batch_csv(batch)
    parsed = parse_csv_import_text(decoded_text)
    report = await validate_parsed_csv_dataset(db, org_id, parsed)

    if (
        report.invalid_rows > 0
        or report.valid_rows <= 0
        or report.valid_rows != batch.valid_rows
        or report.total_rows != batch.total_rows
    ):
        batch.status = "failed"
        batch.total_rows = report.total_rows
        batch.valid_rows = report.valid_rows
        batch.invalid_rows = report.invalid_rows
        batch.validation_errors = report.to_validation_errors_jsonb()
        await record_audit_event(
            db,
            event_type="import.commit_failed",
            entity_type="import_batch",
            entity_id=batch.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={"reason": "Stale validation detected at commit time"},
            request_id=request_id,
        )
        await db.commit()
        raise state_conflict(
            "Validation is stale against current grant/project data. Re-validate the batch before committing."
        )

    actor_user_id = current_user.id
    now = datetime.now(tz=UTC)
    expenditures: list[Expenditure] = [
        Expenditure(
            id=uuid.uuid4(),
            organization_id=org_id,
            grant_id=c.grant_id,
            project_id=c.project_id,
            transaction_reference=c.transaction_reference,
            invoice_reference=c.invoice_reference,
            expense_date=c.expense_date,
            description=c.description,
            category=c.category,
            amount=c.amount,
            currency="INR",
            status="posted",  # Decision D-P9-01
            import_batch_id=batch.id,
            source_row_number=c.source_row_number,
            created_by=current_user.id,
            created_at=now,
            updated_at=now,
        )
        for c in report.candidates
    ]

    try:
        await record_audit_event(
            db,
            event_type="import.commit_confirmed",
            entity_type="import_batch",
            entity_id=batch.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={"row_count": len(expenditures)},
            request_id=request_id,
        )
        db.add_all(expenditures)
        batch.status = "committed"
        batch.committed_at = now
        await db.flush()

        await record_audit_event(
            db,
            event_type="import.committed",
            entity_type="import_batch",
            entity_id=batch.id,
            actor_user_id=current_user.id,
            organization_id=org_id,
            change_summary={
                "committed_count": len(expenditures),
                "total_amount": format_money_str(report.total_valid_amount),
                "file_sha256": batch.file_sha256,
                "source_row_numbers": [
                    expenditures[0].source_row_number,
                    expenditures[-1].source_row_number,
                ],
            },
            request_id=request_id,
        )
        await db.commit()
    except IntegrityError as exc:
        from trustsetu.core.observability import get_operational_metrics

        get_operational_metrics().increment_failure("import_failures")
        await db.rollback()
        await _persist_failed_batch_state(
            org_id=org_id,
            batch_id=import_id,
            actor_user_id=actor_user_id,
            request_id=request_id,
            error_code="INTEGRITY_CONFLICT",
            error_message="Database integrity conflict aborted the CSV import commit.",
        )
        raise state_conflict(
            "Import commit failed due to a database integrity conflict; zero rows were committed."
        ) from exc
    except Exception as exc:
        from trustsetu.core.observability import get_operational_metrics

        get_operational_metrics().increment_failure("import_failures")
        await db.rollback()
        await _persist_failed_batch_state(
            org_id=org_id,
            batch_id=import_id,
            actor_user_id=actor_user_id,
            request_id=request_id,
            error_code="COMMIT_FAILED",
            error_message="Unexpected database error aborted the CSV import commit.",
        )
        raise AppError(
            status_code=500,
            code="IMPORT_COMMIT_FAILED",
            message="CSV import commit failed and was rolled back; zero expenditures were inserted.",
        ) from exc

    return {
        "data": _serialize_import_batch(batch, committed_expenditure_count=len(expenditures)),
        "committed_count": len(expenditures),
        "committed_total_amount": format_money_str(report.total_valid_amount),
        "idempotent_replay": False,
        "request_id": request_id,
    }
