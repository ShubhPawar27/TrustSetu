"""
FastAPI Router for Data Sources Catalog & Multi-Format Ingestion Engine.
"""
from __future__ import annotations

import hashlib
import uuid
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.database import get_db, set_integration_admin_rls_context, set_rls_context
from trustsetu.core.errors import not_found, validation_error
from trustsetu.core.file_validation import run_malware_scan
from trustsetu.core.permissions import (
    PLATFORM_ADMIN,
    authorize_org_financial_read,
    authorize_org_financial_write,
    require_platform_role,
)
from trustsetu.models.identity import Organization, User
from trustsetu.models.ingestion import IngestionBatch
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.ingestion.connectors import fetch_ogd_india_catalog
from trustsetu.modules.ingestion.parsers import MAX_INGEST_BYTES, sanitize_ingest_filename
from trustsetu.modules.ingestion.service import (
    _batch_to_dict,
    build_failed_records_csv,
    commit_ingestion_batch,
    parse_raw_payload,
    rollback_ingestion_batch,
    stage_ingestion_batch,
    sync_real_public_source,
)
from trustsetu.modules.ingestion.sources_registry import ensure_default_data_sources

router = APIRouter(tags=["Data sources and multi-format ingestion"])


class SyncPublicSourceRequest(BaseModel):
    source_key: str = Field(..., min_length=2, max_length=64)
    limit: int = Field(default=100, ge=1, le=500)


class ManualIngestionRequest(BaseModel):
    source_key: str = Field(default="ngo_darpan", max_length=64)
    target_entity: str = Field(default="expenditure", max_length=50)
    data_origin: str = Field(default="NGO_SUBMITTED", max_length=40)
    records: list[dict[str, Any]]
    idempotency_key: str | None = None
    preview_only: bool = True
    auto_commit: bool = False


class RollbackBatchRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


@router.get("/data-sources", status_code=200)
async def list_data_sources(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    sources = await ensure_default_data_sources(db)
    await db.commit()
    return {
        "data": [
            {
                "id": str(s.id),
                "source_key": s.source_key,
                "display_name": s.display_name,
                "category": s.category,
                "official_url": s.official_url,
                "status": s.status,
                "license_name": s.license_name,
                "auth_requirement": s.auth_requirement,
                "data_origin": s.data_origin,
                "supported_formats": s.supported_formats,
                "rate_limit_notes": s.rate_limit_notes,
                "notes": s.notes,
                "last_checked_at": s.last_checked_at.isoformat() if s.last_checked_at else None,
            }
            for s in sources
        ],
        "request_id": request_id,
    }


@router.get("/data-sources/ogd-catalog", status_code=200)
async def search_ogd_catalog(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    keyword: str = Query(default="NGO", min_length=2, max_length=60),
    limit: int = Query(default=10, ge=1, le=25),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    items = await fetch_ogd_india_catalog(keyword=keyword, limit=limit)
    return {"data": items, "request_id": request_id}


@router.post("/admin/ingestion/sync-public-source", status_code=200)
async def admin_sync_public_source(
    body: SyncPublicSourceRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)
    res = await sync_real_public_source(
        db,
        source_key=body.source_key,
        actor_user_id=current_user.id,
        limit=body.limit,
    )
    await db.commit()
    return {"data": res, "request_id": request_id}


@router.get("/admin/ingestion/batches", status_code=200)
async def admin_list_ingestion_batches(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(default=25, ge=1, le=100),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    await require_platform_role(db, current_user.id, PLATFORM_ADMIN)
    await set_integration_admin_rls_context(db, str(current_user.id))
    rows = (
        await db.execute(
            select(IngestionBatch).order_by(IngestionBatch.created_at.desc()).limit(limit)
        )
    ).scalars().all()
    return {"data": [_batch_to_dict(b) for b in rows], "request_id": request_id}


@router.get("/organizations/{org_id}/ingestion/batches", status_code=200)
async def list_org_ingestion_batches(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if org is None:
        raise not_found("Organization")
    await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))
    rows = (
        await db.execute(
            select(IngestionBatch)
            .where(IngestionBatch.organization_id == org_id)
            .order_by(IngestionBatch.created_at.desc())
            .limit(50)
        )
    ).scalars().all()
    return {"data": [_batch_to_dict(b) for b in rows], "request_id": request_id}


@router.post("/organizations/{org_id}/ingestion/upload", status_code=201)
async def upload_org_ingestion(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: UploadFile = File(...),
    ingest_format: str = Form(...),
    target_entity: str = Form(default="expenditure"),
    source_key: str = Form(default="ngo_darpan"),
    data_origin: str = Form(default="NGO_SUBMITTED"),
    idempotency_key: str = Form(default=""),
    preview_only: bool = Form(default=False),
    auto_commit: bool = Form(default=False),
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if org is None:
        raise not_found("Organization")
    await authorize_org_financial_write(db, current_user.id, org_id)

    try:
        safe_filename = sanitize_ingest_filename(file.filename or f"upload.{ingest_format}", ingest_format)
    except ValueError as exc:
        raise validation_error([{"field": "file", "message": str(exc)}]) from exc

    raw_bytes = await file.read(MAX_INGEST_BYTES + 1)
    if len(raw_bytes) > MAX_INGEST_BYTES:
        raise validation_error([{"field": "file", "message": "Uploaded ingestion file exceeds maximum allowed size."}])
    # Step 11: fail-closed malware screening across CSV, XLSX, XML, and JSON uploads
    _proc_status, scan_status, _scanned_at = run_malware_scan(raw_bytes)
    file_sha = hashlib.sha256(raw_bytes).hexdigest()
    try:
        parsed = parse_raw_payload(ingest_format=ingest_format, raw_bytes=raw_bytes)
    except ValueError as exc:
        raise validation_error([{"field": "file", "message": str(exc)}]) from exc

    idem = idempotency_key.strip() or f"org-{org_id}-{ingest_format}-{file_sha[:16]}"
    staged = await stage_ingestion_batch(
        db,
        source_key=source_key,
        ingest_format=ingest_format,
        target_entity=target_entity,
        data_origin=data_origin,
        environment_scope=org.environment_scope,
        raw_records=parsed,
        idempotency_key=idem,
        organization_id=org_id,
        original_filename=safe_filename,
        file_sha256=file_sha,
        created_by=current_user.id,
        preview_only=preview_only,
    )
    if not preview_only and auto_commit and staged.get("id") and staged.get("status") == "staged":
        staged = await commit_ingestion_batch(
            db,
            batch_id=UUID(str(staged["id"])),
            actor_user_id=current_user.id,
            expected_organization_id=org_id,
            dataset_identifier=safe_filename or source_key,
        )
    if not preview_only:
        await db.commit()
    if isinstance(staged, dict):
        staged["scan_status"] = scan_status
    return {"data": staged, "request_id": request_id}


@router.post("/organizations/{org_id}/ingestion/manual", status_code=201)
async def manual_org_ingestion(
    org_id: UUID,
    body: ManualIngestionRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if org is None:
        raise not_found("Organization")
    await authorize_org_financial_write(db, current_user.id, org_id)

    try:
        parsed = parse_raw_payload(ingest_format="manual", manual_records=body.records)
    except ValueError as exc:
        raise validation_error([{"field": "records", "message": str(exc)}]) from exc
    idem = body.idempotency_key or f"manual-{org_id}-{uuid.uuid4()}"
    staged = await stage_ingestion_batch(
        db,
        source_key=body.source_key,
        ingest_format="manual",
        target_entity=body.target_entity,
        data_origin=body.data_origin,
        environment_scope=org.environment_scope,
        raw_records=parsed,
        idempotency_key=idem,
        organization_id=org_id,
        created_by=current_user.id,
        preview_only=body.preview_only,
    )
    if not body.preview_only and body.auto_commit and staged.get("id") and staged.get("status") == "staged":
        staged = await commit_ingestion_batch(
            db,
            batch_id=UUID(str(staged["id"])),
            actor_user_id=current_user.id,
            expected_organization_id=org_id,
            dataset_identifier=body.source_key,
        )
    if not body.preview_only:
        await db.commit()
    return {"data": staged, "request_id": request_id}


@router.post("/organizations/{org_id}/ingestion/batches/{batch_id}/commit", status_code=200)
async def commit_org_ingestion_batch(
    org_id: UUID,
    batch_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    res = await commit_ingestion_batch(
        db,
        batch_id=batch_id,
        actor_user_id=current_user.id,
        expected_organization_id=org_id,
    )
    await db.commit()
    return {"data": res, "request_id": request_id}


@router.post("/organizations/{org_id}/ingestion/batches/{batch_id}/rollback", status_code=200)
async def rollback_org_ingestion_batch(
    org_id: UUID,
    batch_id: UUID,
    body: RollbackBatchRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    res = await rollback_ingestion_batch(
        db,
        batch_id=batch_id,
        actor_user_id=current_user.id,
        reason=body.reason,
        expected_organization_id=org_id,
    )
    await db.commit()
    return {"data": res, "request_id": request_id}


@router.get("/organizations/{org_id}/ingestion/batches/{batch_id}/errors", status_code=200)
async def download_org_ingestion_errors(
    org_id: UUID,
    batch_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))
    batch = (
        await db.execute(
            select(IngestionBatch).where(
                IngestionBatch.id == batch_id,
                IngestionBatch.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if batch is None:
        raise not_found("Ingestion batch")
    csv_bytes = build_failed_records_csv(batch)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="ingestion-errors-{batch.id}.csv"'},
    )
