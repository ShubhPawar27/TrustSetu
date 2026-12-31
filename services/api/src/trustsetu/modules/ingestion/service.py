"""
Core Multi-Format Data Ingestion Engine & Pipeline Service.

Pipeline:
  Source -> Raw Staging (IngestionBatch + RawIngestionRecord) -> Schema Validation
  -> Normalization (Decimal & ISO dates) -> Deduplication -> Operational DB Commit
  -> SourceRecord Attribution (separate data_origin, source_status, human_review_status)
  -> AuditEvent logging
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import set_integration_admin_rls_context, set_rls_context
from trustsetu.core.errors import AppError, not_found, state_conflict, validation_error
from trustsetu.models.evidence import SourceRecord
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
    Project,
)
from trustsetu.models.identity import Organization
from trustsetu.models.ingestion import (
    DATA_ORIGINS,
    DataSource,
    ExternalFinancialAdjustment,
    FundingAgency,
    GrantInstallment,
    IngestionBatch,
    OrganizationRegistration,
    RawIngestionRecord,
)
from trustsetu.modules.ingestion.connectors import (
    fetch_iati_india_xml_feed,
    fetch_un_sdg_india_data,
    fetch_world_bank_india_projects,
)
from trustsetu.modules.ingestion.parsers import (
    parse_csv_bytes,
    parse_json_bytes,
    parse_manual_records,
    parse_pdf_bytes,
    parse_xlsx_bytes,
    parse_xml_bytes,
    sanitize_csv_cell,
)
from trustsetu.modules.ingestion.sources_registry import ensure_default_data_sources

MAPPING_VERSION = "2.0.0"
MAX_DECIMAL = Decimal("999999999999999.99")
ALLOWED_CURRENCIES = re.compile(r"^[A-Z]{3}$")


def _sha256_json(obj: Any) -> str:
    canonical = json.dumps(obj, sort_keys=True, ensure_ascii=True, default=str).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _parse_decimal(val: Any, *, allow_negative: bool = False) -> Decimal | None:
    if val is None or str(val).strip() == "":
        return None
    cleaned = str(val).replace(",", "").replace("₹", "").replace("$", "").strip()
    try:
        dec = Decimal(cleaned).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid decimal monetary value: {val}") from exc
    if (not allow_negative and dec < Decimal("0.00")) or dec < -MAX_DECIMAL or dec > MAX_DECIMAL:
        raise ValueError(f"Monetary amount out of allowed NUMERIC(18,2) range: {dec}")
    return dec


def _parse_date(val: Any, fallback: date | None = None) -> date | None:
    if val is None or str(val).strip() == "":
        return fallback
    s = str(val).strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return fallback


def derive_indian_fy(dt: date | None) -> str | None:
    if dt is None:
        return None
    start_year = dt.year if dt.month >= 4 else dt.year - 1
    end_short = str((start_year + 1) % 100).zfill(2)
    return f"{start_year}-{end_short}"


def _normalize_record(
    raw: dict[str, Any],
    *,
    target_entity: str,
    default_currency: str = "INR",
) -> tuple[dict[str, Any] | None, str | None]:
    """Validate & normalize a raw parsed record according to target entity schema."""
    try:
        if target_entity == "source_observation":
            if not raw.get("external_record_id"):
                return None, "Source observation requires an external record identifier."
            return dict(raw), None

        if target_entity == "organization":
            name = str(raw.get("name") or raw.get("organization_name") or raw.get("ngo_name") or "").strip()
            if not name:
                return None, "Missing required organization name."
            state = str(raw.get("state") or "National / Multi-State").strip() or "National / Multi-State"
            district = str(raw.get("district") or raw.get("city") or "All Districts").strip() or "All Districts"
            sector = str(raw.get("sector") or "Social Development").strip() or "Social Development"
            return {
                "name": name[:255],
                "organization_type": str(raw.get("organization_type") or "NGO / Implementing Partner")[:100],
                "darpan_id": (str(raw.get("darpan_id")).strip()[:64] if raw.get("darpan_id") else None),
                "registration_number": (str(raw.get("registration_number") or raw.get("registration_reference") or "").strip()[:128] or None),
                "registration_type": (str(raw.get("registration_type") or "").strip()[:80] or None),
                "state": state[:100],
                "district": district[:100],
                "sector": sector[:100],
                "description": (str(raw.get("description") or "").strip() or None),
                "external_record_id": (str(raw.get("external_record_id") or raw.get("darpan_id") or name)[:160]),
            }, None

        if target_entity == "expenditure":
            txn_ref = str(raw.get("transaction_reference") or raw.get("txn_ref") or raw.get("voucher_no") or "").strip()
            desc = str(raw.get("description") or raw.get("particulars") or "").strip()
            cat = str(raw.get("category") or raw.get("budget_category") or "Operations").strip()
            amt = _parse_decimal(raw.get("amount") or raw.get("expenditure_amount"))
            exp_date = _parse_date(raw.get("expense_date") or raw.get("date"))
            curr = str(raw.get("currency") or default_currency).strip().upper()[:3]
            if not txn_ref or not desc or amt is None or amt <= 0 or exp_date is None:
                return None, "Expenditure requires transaction_reference, description, positive amount, and ISO expense_date."
            if not ALLOWED_CURRENCIES.match(curr):
                return None, f"Invalid ISO currency code: {curr}"
            return {
                "grant_reference": str(raw.get("grant_reference") or raw.get("sanction_reference") or raw.get("grant_id") or "").strip(),
                "project_reference": str(raw.get("project_reference") or raw.get("project_name") or raw.get("project_id") or "").strip(),
                "transaction_reference": txn_ref[:120],
                "invoice_reference": (str(raw.get("invoice_reference") or "").strip()[:120] or None),
                "expense_date": exp_date.isoformat(),
                "description": desc,
                "category": cat[:100],
                "budget_category": (str(raw.get("budget_category") or cat)[:100]),
                "payment_method": (str(raw.get("payment_method") or "Bank Transfer")[:50]),
                "financial_year": str(raw.get("financial_year") or derive_indian_fy(exp_date)),
                "amount": f"{amt:.2f}",
                "currency": curr,
                "external_record_id": str(raw.get("external_record_id") or txn_ref)[:160],
            }, None

        if target_entity in ("grant", "mixed_activity"):
            title = str(
                raw.get("title")
                or raw.get("project_name")
                or raw.get("grant_name")
                or raw.get("series_description")
                or ""
            ).strip()
            if not title:
                return None, "Missing grant/activity title."
            ext_id = str(raw.get("external_record_id") or raw.get("sanction_reference") or title)[:160]
            curr = str(raw.get("currency") or default_currency).strip().upper()[:3]
            if not ALLOWED_CURRENCIES.match(curr):
                curr = default_currency
            amt = _parse_decimal(
                raw.get("total_commitment_usd")
                or raw.get("award_amount")
                or raw.get("sanctioned_amount")
                or raw.get("total_budget")
                or raw.get("grant_amount_usd")
                or "0.00"
            ) or Decimal("0.00")
            released_amt = _parse_decimal(raw.get("released_amount") or raw.get("disbursed_amount"))
            start_d = _parse_date(raw.get("start_date"), fallback=None)
            source_start_date_missing = bool(raw.get("source_start_date_missing") or start_d is None)
            effective_start_d = start_d or date(2022, 4, 1)
            end_d = _parse_date(raw.get("end_date"), fallback=None)
            if end_d and end_d < effective_start_d:
                end_d = effective_start_d
            agency_name = str(
                raw.get("funding_agency")
                or raw.get("funding_source")
                or raw.get("reporting_org")
                or "External Public Source"
            ).strip()[:255]
            impl_org = str(
                raw.get("implementing_organization")
                or raw.get("implementing_agency")
                or raw.get("organization_name")
                or agency_name
            ).strip()[:255]
            sector = str(raw.get("sector") or "Social Development").strip()[:100]
            return {
                "external_record_id": ext_id,
                "title": title[:255],
                "description": (str(raw.get("description") or "").strip() or None),
                "funding_agency": agency_name,
                "implementing_organization": impl_org,
                "organization_type": str(raw.get("organization_type") or "Public / Development Partner")[:100],
                "sector": sector,
                "currency": curr,
                "award_amount": f"{amt:.2f}",
                "sanctioned_amount": f"{amt:.2f}",
                "released_amount": f"{released_amt:.2f}" if released_amt is not None else None,
                "start_date": effective_start_d.isoformat(),
                "source_start_date_missing": source_start_date_missing,
                "end_date": end_d.isoformat() if end_d else None,
                "financial_year": (
                    str(raw.get("financial_year"))
                    if raw.get("financial_year")
                    else (derive_indian_fy(start_d) if start_d else None)
                ),
                "source_url": (str(raw.get("source_url") or "").strip() or None),
                "transactions": raw.get("transactions") if isinstance(raw.get("transactions"), list) else [],
                "funding_category": str(raw.get("funding_category") or ("international_development" if curr != "INR" else "indian_gov_grant")),
                "state": str(raw.get("state") or "All India / Multi-State")[:100],
                "district": str(raw.get("district") or "Multi-District")[:100],
            }, None

        # Default passthrough normalization for indicator / receipt / project imports
        title = str(raw.get("name") or raw.get("title") or raw.get("series_description") or raw.get("reference_number") or "Record").strip()
        return {**raw, "title": title[:255], "external_record_id": str(raw.get("external_record_id") or title)[:160]}, None
    except ValueError as exc:
        return None, str(exc)


def parse_raw_payload(
    *,
    ingest_format: str,
    raw_bytes: bytes | None = None,
    manual_records: list[dict[str, Any]] | dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if ingest_format == "csv":
        if raw_bytes is None:
            raise ValueError("CSV file bytes required.")
        return parse_csv_bytes(raw_bytes)
    if ingest_format == "xlsx":
        if raw_bytes is None:
            raise ValueError("Excel (.xlsx) bytes required.")
        return parse_xlsx_bytes(raw_bytes)
    if ingest_format == "json":
        if raw_bytes is None:
            raise ValueError("JSON bytes required.")
        return parse_json_bytes(raw_bytes)
    if ingest_format == "xml":
        if raw_bytes is None:
            raise ValueError("XML bytes required.")
        return parse_xml_bytes(raw_bytes, country_filter="IN")
    if ingest_format == "pdf":
        if raw_bytes is None:
            raise ValueError("PDF bytes required.")
        return parse_pdf_bytes(raw_bytes)
    if ingest_format == "manual":
        if manual_records is None:
            raise ValueError("manual_records payload required.")
        return parse_manual_records(manual_records)
    raise ValueError(f"Unsupported ingest_format: {ingest_format}")


async def stage_ingestion_batch(
    db: AsyncSession,
    *,
    source_key: str,
    ingest_format: str,
    target_entity: str,
    data_origin: str,
    environment_scope: str,
    raw_records: list[dict[str, Any]],
    idempotency_key: str,
    organization_id: UUID | None = None,
    original_filename: str | None = None,
    source_url: str | None = None,
    file_sha256: str | None = None,
    created_by: UUID | None = None,
    preview_only: bool = False,
) -> dict[str, Any]:
    """Validate, normalize, deduplicate, and optionally persist immutable raw staging rows."""
    if data_origin not in DATA_ORIGINS:
        raise validation_error([{"field": "data_origin", "message": f"Invalid data_origin: {data_origin}"}])
    if environment_scope not in ("real_world", "synthetic_demo"):
        raise validation_error([{"field": "environment_scope", "message": f"Invalid environment_scope: {environment_scope}"}])

    if organization_id is not None and created_by is not None:
        await set_rls_context(db, str(created_by), str(organization_id))
    elif created_by is not None:
        await set_integration_admin_rls_context(db, str(created_by))
    else:
        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))

    # Idempotency check
    existing_batch = (
        await db.execute(
            select(IngestionBatch).where(IngestionBatch.idempotency_key == idempotency_key)
        )
    ).scalar_one_or_none()
    if existing_batch is not None and not preview_only:
        return _batch_to_dict(existing_batch, reused=True)

    # Deduplication lookup against existing staged hashes in same org/scope
    existing_hashes: set[str] = set()
    hash_stmt = (
        select(RawIngestionRecord.payload_sha256)
        .join(IngestionBatch, IngestionBatch.id == RawIngestionRecord.batch_id)
        .where(
            IngestionBatch.environment_scope == environment_scope,
            IngestionBatch.status == "committed",
        )
    )
    if organization_id is not None:
        hash_stmt = hash_stmt.where(RawIngestionRecord.organization_id == organization_id)
    hash_rows = (await db.execute(hash_stmt.limit(10000))).all()
    existing_hashes = {r[0] for r in hash_rows}

    seen_in_batch: set[str] = set()
    staged_rows: list[dict[str, Any]] = []
    failed_report: list[dict[str, Any]] = []
    valid_cnt = 0
    dup_cnt = 0
    fail_cnt = 0

    for idx, raw in enumerate(raw_records, start=1):
        norm, err = _normalize_record(raw, target_entity=target_entity)
        payload_hash = _sha256_json({"target": target_entity, "norm": norm or raw})
        ext_id = (norm or raw).get("external_record_id")
        if err:
            status = "invalid"
            fail_cnt += 1
            if len(failed_report) < 100:
                failed_report.append({"record_index": idx, "external_record_id": ext_id, "error": err})
        elif payload_hash in existing_hashes or payload_hash in seen_in_batch:
            status = "duplicate"
            dup_cnt += 1
        else:
            status = "valid"
            valid_cnt += 1
            seen_in_batch.add(payload_hash)

        staged_rows.append({
            "record_index": idx,
            "external_record_id": str(ext_id)[:160] if ext_id else None,
            "payload_sha256": payload_hash,
            "raw_payload": raw,
            "normalized_payload": norm,
            "validation_status": status,
            "error_message": err,
        })

    if preview_only:
        return {
            "id": None,
            "preview_only": True,
            "source_key": source_key,
            "ingest_format": ingest_format,
            "target_entity": target_entity,
            "environment_scope": environment_scope,
            "data_origin": data_origin,
            "status": "previewed",
            "total_records": len(raw_records),
            "valid_records": valid_cnt,
            "duplicate_records": dup_cnt,
            "failed_records": fail_cnt,
            "failed_report": failed_report,
            "committed_records": 0,
            "preview_rows": [r["normalized_payload"] for r in staged_rows if r["validation_status"] == "valid"][:5],
            "sample_normalized": [r["normalized_payload"] for r in staged_rows if r["validation_status"] == "valid"][:5],
        }

    now = datetime.now(UTC)
    batch = IngestionBatch(
        id=uuid.uuid4(),
        organization_id=organization_id,
        source_key=source_key,
        ingest_format=ingest_format,
        target_entity=target_entity,
        environment_scope=environment_scope,
        data_origin=data_origin,
        mapping_version=MAPPING_VERSION,
        idempotency_key=idempotency_key,
        original_filename=original_filename,
        source_url=source_url,
        file_sha256=file_sha256,
        status="staged",
        total_records=len(raw_records),
        valid_records=valid_cnt,
        duplicate_records=dup_cnt,
        failed_records=fail_cnt,
        committed_records=0,
        failed_report=failed_report,
        preview_summary={
            "sample": [r["normalized_payload"] for r in staged_rows if r["validation_status"] == "valid"][:5]
        },
        created_by=created_by,
        created_at=now,
    )
    db.add(batch)
    await db.flush()

    for item in staged_rows:
        db.add(
            RawIngestionRecord(
                id=uuid.uuid4(),
                batch_id=batch.id,
                organization_id=organization_id,
                record_index=item["record_index"],
                external_record_id=item["external_record_id"],
                payload_sha256=item["payload_sha256"],
                raw_payload=item["raw_payload"],
                normalized_payload=item["normalized_payload"],
                validation_status=item["validation_status"],
                error_message=item["error_message"],
                created_at=now,
            )
        )
    await db.flush()
    return _batch_to_dict(batch, reused=False)


def classify_iati_negative_transaction(type_code: str) -> str:
    """Classify negative IATI v2.03 transactions individually without conflating into cash refunds."""
    tc = str(type_code or "").strip()
    if tc == "1":
        return "cash_refund"
    if tc in ("2", "11"):
        return "commitment_reduction"
    if tc == "3":
        return "returned_disbursement"
    if tc == "4":
        return "expenditure_adjustment"
    if tc in ("12", "13"):
        return "decommitment"
    return "other_financial_correction"


async def commit_ingestion_batch(
    db: AsyncSession,
    *,
    batch_id: UUID,
    actor_user_id: UUID,
    expected_organization_id: UUID | None = None,
    license_info: str | None = None,
    dataset_identifier: str | None = None,
) -> dict[str, Any]:
    """Commit all valid staged records in a batch idempotently into normalized DB tables."""
    if expected_organization_id is not None:
        await set_rls_context(db, str(actor_user_id), str(expected_organization_id))
    else:
        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))

    batch = (
        await db.execute(select(IngestionBatch).where(IngestionBatch.id == batch_id))
    ).scalar_one_or_none()
    if batch is None:
        raise not_found("Ingestion batch")
    if expected_organization_id is not None and batch.organization_id != expected_organization_id:
        raise not_found("Ingestion batch")
    if batch.target_entity == "source_observation" or (
        batch.environment_scope == "real_world"
        and (batch.source_key in {"world_bank_india", "iati_public_xml", "un_sdg_india"}
             or batch.target_entity in {"mixed_activity", "indicator"})
    ):
        raise AppError(status_code=409, code="SOURCE_REVIEW_REQUIRED",
                       message="Public observations require source review before operational use.")
    if batch.status == "committed":
        return _batch_to_dict(batch, reused=True)
    if batch.status == "rolled_back":
        raise state_conflict("Rolled-back ingestion batches cannot be re-committed.")

    raw_rows = (
        await db.execute(
            select(RawIngestionRecord)
            .where(
                RawIngestionRecord.batch_id == batch.id,
                RawIngestionRecord.validation_status == "valid",
            )
            .order_by(RawIngestionRecord.record_index.asc())
        )
    ).scalars().all()

    now = datetime.now(UTC)
    committed = 0

    for rec in raw_rows:
        norm = rec.normalized_payload or {}
        if batch.target_entity in ("grant", "mixed_activity", "organization"):
            target_org_id = batch.organization_id
            if target_org_id is None:
                org_name = str(norm.get("implementing_organization") or norm.get("name") or "External Implementing Agency").strip()[:255]
                existing_org = (
                    await db.execute(
                        select(Organization).where(
                            func.lower(Organization.name) == org_name.lower(),
                            Organization.environment_scope == batch.environment_scope,
                        )
                    )
                ).scalar_one_or_none()
                if existing_org is None:
                    existing_org = Organization(
                        id=uuid.uuid4(),
                        name=org_name,
                        organization_type=str(norm.get("organization_type") or "Public / Development Partner")[:100],
                        darpan_id=norm.get("darpan_id"),
                        registration_number=norm.get("registration_number"),
                        registration_type=norm.get("registration_type"),
                        state=str(norm.get("state") or "All India / Multi-State")[:100],
                        district=str(norm.get("district") or "Multi-District")[:100],
                        sector=str(norm.get("sector") or "Social Development")[:100],
                        description=norm.get("description"),
                        profile_status="submitted",
                        environment_scope=batch.environment_scope,
                        created_by=actor_user_id,
                        created_at=now,
                        updated_at=now,
                    )
                    db.add(existing_org)
                    await db.flush()
                target_org_id = existing_org.id

            await set_rls_context(db, str(actor_user_id), str(target_org_id))
            src = SourceRecord(
                id=uuid.uuid4(),
                organization_id=target_org_id,
                source_type=batch.source_key.upper(),
                source_name=f"{batch.source_key} ({batch.ingest_format})",
                source_url=norm.get("source_url") or batch.source_url,
                source_status="API_RETRIEVED" if batch.ingest_format == "rest_api" else "EXTERNAL_SOURCE_OBSERVED",
                observed_at=now,
                dataset_identifier=dataset_identifier or batch.source_key,
                external_record_id=rec.external_record_id,
                import_batch_id=batch.id,
                file_checksum=batch.file_sha256,
                transformation_history=[{"step": "normalized_and_committed", "format": batch.ingest_format, "at": now.isoformat()}],
                license_info=license_info or "See source registry terms",
                data_origin=batch.data_origin,
                human_review_status="unreviewed",
                environment_scope=batch.environment_scope,
                notes=f"Ingested via batch {batch.id} (provenance distinct from independent verification).",
                recorded_by=actor_user_id,
                created_at=now,
            )
            db.add(src)
            await db.flush()
            rec.source_record_id = src.id

            if batch.target_entity == "organization":
                if norm.get("darpan_id"):
                    db.add(
                        OrganizationRegistration(
                            id=uuid.uuid4(),
                            organization_id=target_org_id,
                            registration_authority="NITI Aayog NGO DARPAN",
                            registration_type="DARPAN_ID",
                            registration_number=str(norm["darpan_id"])[:128],
                            status="verification_pending",
                            source_record_id=src.id,
                            created_at=now,
                            updated_at=now,
                        )
                    )
                rec.target_entity_type = "organization"
                rec.target_entity_id = target_org_id
            else:
                agency_name = str(norm.get("funding_agency") or "External Public Donor")[:255]
                agency = (
                    await db.execute(
                        select(FundingAgency).where(
                            func.lower(FundingAgency.name) == agency_name.lower(),
                            FundingAgency.environment_scope == batch.environment_scope,
                        )
                    )
                ).scalar_one_or_none()
                if agency is None:
                    agency = FundingAgency(
                        id=uuid.uuid4(),
                        name=agency_name,
                        agency_type="international_multilateral" if batch.data_origin == "INTERNATIONAL_PUBLIC" else "indian_government",
                        country_code="XO" if batch.data_origin == "INTERNATIONAL_PUBLIC" else "IN",
                        license_info=license_info,
                        environment_scope=batch.environment_scope,
                        created_at=now,
                        updated_at=now,
                    )
                    db.add(agency)
                    await db.flush()

                start_dt = _parse_date(norm.get("start_date"), fallback=date(2022, 4, 1)) or date(2022, 4, 1)
                end_dt = _parse_date(norm.get("end_date"))
                if end_dt and end_dt < start_dt:
                    end_dt = start_dt

                proj = Project(
                    id=uuid.uuid4(),
                    organization_id=target_org_id,
                    name=str(norm.get("title") or "Imported Project")[:255],
                    sector=str(norm.get("sector") or "Social Development")[:100],
                    operational_area=str(norm.get("state") or "India")[:255],
                    description=norm.get("description"),
                    start_date=start_dt,
                    end_date=end_dt,
                    status="active",
                    created_by=actor_user_id,
                    created_at=now,
                    updated_at=now,
                )
                db.add(proj)
                await db.flush()

                amt_dec = max(Decimal("0.00"), Decimal(str(norm.get("award_amount") or "0.00")))
                rel_raw = Decimal(str(norm["released_amount"])) if norm.get("released_amount") is not None else None
                rel_dec = max(Decimal("0.00"), rel_raw) if rel_raw is not None else None
                grant = Grant(
                    id=uuid.uuid4(),
                    organization_id=target_org_id,
                    grant_name=str(norm.get("title") or "Imported Grant")[:255],
                    funding_source=agency_name,
                    sanction_reference=rec.external_record_id,
                    reporting_period=norm.get("financial_year"),
                    financial_year=norm.get("financial_year"),
                    funding_category=str(norm.get("funding_category") or "international_development"),
                    funding_agency_id=agency.id,
                    project_id=proj.id,
                    description=norm.get("description"),
                    award_amount=amt_dec,
                    sanctioned_amount=amt_dec,
                    released_amount=rel_dec,
                    currency=str(norm.get("currency") or "USD")[:3],
                    start_date=start_dt,
                    end_date=end_dt,
                    status="active",
                    environment_scope=batch.environment_scope,
                    source_record_id=src.id,
                    created_by=actor_user_id,
                    created_at=now,
                    updated_at=now,
                )
                db.add(grant)
                await db.flush()

                # Persist genuine IATI v2.03 transactions using version 2.0.0 semantic mappings:
                # 1=Incoming Funds (->FundingReceipt), 2=Outgoing Commitment / 11=Incoming Commitment (->GrantInstallment planned),
                # 3=Disbursement (->GrantInstallment released), 4=Expenditure (->Expenditure),
                # Negative values or other codes -> lossless ExternalFinancialAdjustment with signed amount & type_code.
                for tx_idx, tx in enumerate(norm.get("transactions") or [], start=1):
                    tx_amt = _parse_decimal(tx.get("amount"), allow_negative=True)
                    if tx_amt is None or tx_amt == 0:
                        continue
                    tx_curr = str(tx.get("currency") or grant.currency).upper()[:3]
                    tx_date = _parse_date(tx.get("date"), fallback=start_dt)
                    tcode = str(tx.get("type_code") or "").strip()
                    if tx_amt < 0:
                        sem_cat = classify_iati_negative_transaction(tcode)
                        db.add(
                            ExternalFinancialAdjustment(
                                id=uuid.uuid4(),
                                organization_id=target_org_id,
                                grant_id=grant.id,
                                source_record_id=src.id,
                                import_batch_id=batch.id,
                                iati_transaction_type=tcode or "0",
                                semantic_category=sem_cat,
                                signed_amount=tx_amt,
                                currency=tx_curr,
                                transaction_date=tx_date,
                                description=str(tx.get("description") or f"IATI type {tcode} negative adjustment")[:400],
                                mapping_version=MAPPING_VERSION,
                                environment_scope=batch.environment_scope,
                                created_at=now,
                            )
                        )
                        if sem_cat == "cash_refund":
                            grant.refunds_amount = (grant.refunds_amount or Decimal("0.00")) + abs(tx_amt)
                        continue
                    eff_tx_date = tx_date or start_dt
                    if tcode == "1":
                        db.add(
                            FundingReceipt(
                                id=uuid.uuid4(),
                                organization_id=target_org_id,
                                grant_id=grant.id,
                                amount=tx_amt,
                                currency=tx_curr,
                                financial_year=derive_indian_fy(eff_tx_date),
                                data_origin=batch.data_origin,
                                source_record_id=src.id,
                                environment_scope=batch.environment_scope,
                                received_date=eff_tx_date,
                                reference_number=f"{rec.external_record_id}-R{tx_idx}"[:120],
                                description=str(tx.get("description") or "Imported IATI incoming funds")[:300],
                                created_by=actor_user_id,
                                created_at=now,
                            )
                        )
                    elif tcode in ("2", "11"):
                        db.add(
                            GrantInstallment(
                                id=uuid.uuid4(),
                                organization_id=target_org_id,
                                grant_id=grant.id,
                                installment_number=tx_idx,
                                tranche_reference=f"{rec.external_record_id}-C{tcode}-{tx_idx}"[:120],
                                financial_year=derive_indian_fy(eff_tx_date),
                                sanctioned_amount=tx_amt,
                                released_amount=None,
                                release_date=eff_tx_date,
                                currency=tx_curr,
                                status="planned",
                                source_record_id=src.id,
                                created_at=now,
                            )
                        )
                    elif tcode == "3":
                        db.add(
                            GrantInstallment(
                                id=uuid.uuid4(),
                                organization_id=target_org_id,
                                grant_id=grant.id,
                                installment_number=tx_idx,
                                tranche_reference=f"{rec.external_record_id}-D{tx_idx}"[:120],
                                financial_year=derive_indian_fy(eff_tx_date),
                                sanctioned_amount=tx_amt,
                                released_amount=tx_amt,
                                release_date=eff_tx_date,
                                currency=tx_curr,
                                status="released",
                                source_record_id=src.id,
                                created_at=now,
                            )
                        )
                    elif tcode == "4":
                        db.add(
                            Expenditure(
                                id=uuid.uuid4(),
                                organization_id=target_org_id,
                                grant_id=grant.id,
                                project_id=proj.id,
                                transaction_reference=f"{rec.external_record_id}-TX{tx_idx}"[:120],
                                expense_date=eff_tx_date,
                                description=str(tx.get("description") or f"Activity transaction {tcode}")[:500],
                                category=str(norm.get("sector") or "Programme Operations")[:100],
                                budget_category=str(norm.get("sector") or "Programme Operations")[:100],
                                financial_year=derive_indian_fy(eff_tx_date),
                                amount=tx_amt,
                                currency=tx_curr,
                                data_origin=batch.data_origin,
                                source_record_id=src.id,
                                environment_scope=batch.environment_scope,
                                status="posted",
                                created_by=actor_user_id,
                                created_at=now,
                                updated_at=now,
                            )
                        )
                    else:
                        db.add(
                            ExternalFinancialAdjustment(
                                id=uuid.uuid4(),
                                organization_id=target_org_id,
                                grant_id=grant.id,
                                source_record_id=src.id,
                                import_batch_id=batch.id,
                                iati_transaction_type=tcode or "0",
                                semantic_category="other_financial_correction",
                                signed_amount=tx_amt,
                                currency=tx_curr,
                                transaction_date=tx_date,
                                description=str(tx.get("description") or f"IATI type {tcode} observation")[:400],
                                mapping_version=MAPPING_VERSION,
                                environment_scope=batch.environment_scope,
                                created_at=now,
                            )
                        )

                rec.target_entity_type = "grant"
                rec.target_entity_id = grant.id

        elif batch.target_entity == "expenditure":
            if batch.organization_id is None:
                raise validation_error([{"field": "organization_id", "message": "Expenditure ingestion requires organization scope."}])
            await set_rls_context(db, str(actor_user_id), str(batch.organization_id))
            # Match grant and project cleanly within organization
            grants = (await db.execute(select(Grant).where(Grant.organization_id == batch.organization_id))).scalars().all()
            projs = (await db.execute(select(Project).where(Project.organization_id == batch.organization_id))).scalars().all()
            if not grants or not projs:
                raise validation_error([{"field": "organization_id", "message": "Organization must have at least one grant and project to commit expenditures."}])
            g_ref = str(norm.get("grant_reference") or "").lower()
            p_ref = str(norm.get("project_reference") or "").lower()
            matched_g = next((g for g in grants if str(g.id).lower() == g_ref or (g.sanction_reference or "").lower() == g_ref or g.grant_name.lower() == g_ref), grants[0])
            matched_p = next((p for p in projs if str(p.id).lower() == p_ref or p.name.lower() == p_ref), projs[0])

            src = SourceRecord(
                id=uuid.uuid4(),
                organization_id=batch.organization_id,
                source_type=batch.source_key.upper(),
                source_name=f"{batch.source_key} ({batch.ingest_format})",
                source_url=batch.source_url,
                source_status="NGO_SUBMITTED" if batch.data_origin == "NGO_SUBMITTED" else "EXTERNAL_SOURCE_OBSERVED",
                observed_at=now,
                dataset_identifier=dataset_identifier or batch.source_key,
                external_record_id=rec.external_record_id,
                import_batch_id=batch.id,
                file_checksum=batch.file_sha256,
                license_info=license_info,
                data_origin=batch.data_origin,
                human_review_status="unreviewed",
                environment_scope=batch.environment_scope,
                recorded_by=actor_user_id,
                created_at=now,
            )
            db.add(src)
            await db.flush()

            exp = Expenditure(
                id=uuid.uuid4(),
                organization_id=batch.organization_id,
                grant_id=matched_g.id,
                project_id=matched_p.id,
                transaction_reference=str(norm["transaction_reference"]),
                invoice_reference=norm.get("invoice_reference"),
                expense_date=date.fromisoformat(str(norm["expense_date"])),
                description=str(norm["description"]),
                category=str(norm["category"]),
                budget_category=norm.get("budget_category"),
                payment_method=norm.get("payment_method"),
                financial_year=norm.get("financial_year"),
                amount=Decimal(str(norm["amount"])),
                currency=str(norm["currency"]),
                data_origin=batch.data_origin,
                source_record_id=src.id,
                environment_scope=batch.environment_scope,
                status="draft",
                created_by=actor_user_id,
                created_at=now,
                updated_at=now,
            )
            db.add(exp)
            await db.flush()
            rec.source_record_id = src.id
            rec.target_entity_type = "expenditure"
            rec.target_entity_id = exp.id

        rec.validation_status = "committed"
        committed += 1

    batch.status = "committed"
    batch.committed_records = committed
    batch.committed_at = now
    await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
    await record_audit_event(
        db,
        event_type="ingestion.batch_committed",
        entity_type="ingestion_batch",
        entity_id=batch.id,
        actor_user_id=actor_user_id,
        organization_id=batch.organization_id,
        change_summary={
            "source_key": batch.source_key,
            "target_entity": batch.target_entity,
            "committed_records": committed,
            "environment_scope": batch.environment_scope,
        },
    )
    await db.flush()
    return _batch_to_dict(batch, reused=False)


async def rollback_ingestion_batch(
    db: AsyncSession,
    *,
    batch_id: UUID,
    actor_user_id: UUID,
    reason: str,
    expected_organization_id: UUID | None = None,
) -> dict[str, Any]:
    """
    Safely roll back an ingestion batch.
    Refuses (409 STATE_CONFLICT) if committed operational financial records have already been
    posted or superseded, protecting historical financial immutability.
    """
    if expected_organization_id is not None:
        await set_rls_context(db, str(actor_user_id), str(expected_organization_id))
    else:
        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))

    batch = (
        await db.execute(select(IngestionBatch).where(IngestionBatch.id == batch_id))
    ).scalar_one_or_none()
    if batch is None:
        raise not_found("Ingestion batch")
    if expected_organization_id is not None and batch.organization_id != expected_organization_id:
        raise not_found("Ingestion batch")
    if batch.status == "rolled_back":
        return _batch_to_dict(batch, reused=True)

    raw_rows = (
        await db.execute(
            select(RawIngestionRecord).where(RawIngestionRecord.batch_id == batch.id)
        )
    ).scalars().all()

    # Guard financial immutability BEFORE voiding anything: never rewrite posted/active ledgers via generic rollback
    if batch.status == "committed":
        for rec in raw_rows:
            if rec.target_entity_type == "expenditure" and rec.target_entity_id is not None and batch.organization_id:
                await set_rls_context(db, str(actor_user_id), str(batch.organization_id))
                exp = (
                    await db.execute(select(Expenditure).where(Expenditure.id == rec.target_entity_id))
                ).scalar_one_or_none()
                if exp is not None and exp.status in ("posted", "superseded"):
                    raise state_conflict(
                        "Cannot roll back a batch containing posted/superseded expenditures; use explicit historical corrections instead."
                    )
            elif rec.target_entity_type == "grant" and rec.target_entity_id is not None and batch.organization_id:
                await set_rls_context(db, str(actor_user_id), str(batch.organization_id))
                has_posted = (
                    await db.execute(
                        select(Expenditure.id).where(
                            Expenditure.organization_id == batch.organization_id,
                            Expenditure.grant_id == rec.target_entity_id,
                            Expenditure.status == "posted",
                        ).limit(1)
                    )
                ).scalar_one_or_none()
                has_rec = (
                    await db.execute(
                        select(FundingReceipt.id).where(
                            FundingReceipt.organization_id == batch.organization_id,
                            FundingReceipt.grant_id == rec.target_entity_id,
                        ).limit(1)
                    )
                ).scalar_one_or_none()
                has_alloc = (
                    await db.execute(
                        select(BudgetAllocation.id).where(
                            BudgetAllocation.organization_id == batch.organization_id,
                            BudgetAllocation.grant_id == rec.target_entity_id,
                        ).limit(1)
                    )
                ).scalar_one_or_none()
                if has_posted or has_rec or has_alloc:
                    raise state_conflict(
                        "Cannot roll back a committed grant batch that has active receipts, allocations, or posted expenditures."
                    )

    voided = 0
    for rec in raw_rows:
        if rec.target_entity_type == "expenditure" and rec.target_entity_id is not None and batch.organization_id:
            await set_rls_context(db, str(actor_user_id), str(batch.organization_id))
            exp = (
                await db.execute(select(Expenditure).where(Expenditure.id == rec.target_entity_id))
            ).scalar_one_or_none()
            if exp is not None and exp.status == "draft":
                exp.status = "void"
                exp.correction_reason = f"Ingestion batch rolled back: {reason}"
                voided += 1
        rec.validation_status = "rolled_back"

    now = datetime.now(UTC)
    batch.status = "rolled_back"
    batch.rolled_back_at = now
    await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
    await record_audit_event(
        db,
        event_type="ingestion.batch_rolled_back",
        entity_type="ingestion_batch",
        entity_id=batch.id,
        actor_user_id=actor_user_id,
        organization_id=batch.organization_id,
        change_summary={"reason": reason, "voided_drafts": voided},
    )
    await db.flush()
    return _batch_to_dict(batch, reused=False)


async def sync_real_public_source(
    db: AsyncSession,
    *,
    source_key: str,
    actor_user_id: UUID,
    limit: int = 120,
) -> dict[str, Any]:
    """Fetch genuine open public data from an authorized open API/XML feed and ingest cleanly."""
    await ensure_default_data_sources(db)
    src_def = (
        await db.execute(select(DataSource).where(DataSource.source_key == source_key))
    ).scalar_one_or_none()
    if src_def is None:
        raise not_found("Data source")
    if src_def.status != "PUBLIC_DATA_AVAILABLE":
        raise AppError(
            status_code=403,
            code="SOURCE_NOT_PUBLIC_OR_APPROVAL_REQUIRED",
            message=f"Source '{source_key}' has status {src_def.status}; automated unauthenticated sync is disabled.",
        )

    if source_key == "world_bank_india":
        records = await fetch_world_bank_india_projects(max_projects=limit)
        fmt = "rest_api"
    elif source_key == "iati_public_xml":
        records = await fetch_iati_india_xml_feed(max_activities=limit)
        fmt = "xml"
    elif source_key == "un_sdg_india":
        records = await fetch_un_sdg_india_data(page_size=min(limit, 50))
        fmt = "rest_api"
    else:
        raise validation_error([{"field": "source_key", "message": f"No live public connector registered for {source_key}"}])

    idem_key = f"observation-v1:{source_key}:{_sha256_json(records)}"
    return await stage_ingestion_batch(
        db,
        source_key=source_key,
        ingest_format=fmt,
        target_entity="source_observation",
        data_origin=src_def.data_origin,
        environment_scope="real_world",
        raw_records=records,
        idempotency_key=idem_key,
        source_url=src_def.official_url,
        created_by=actor_user_id,
        preview_only=False,
    )


def build_failed_records_csv(batch: IngestionBatch) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["record_index", "external_record_id", "error"])
    for err in batch.failed_report or []:
        writer.writerow([
            sanitize_csv_cell(err.get("record_index") or ""),
            sanitize_csv_cell(err.get("external_record_id") or ""),
            sanitize_csv_cell(err.get("error") or ""),
        ])
    return buf.getvalue().encode("utf-8-sig")


def _batch_to_dict(b: IngestionBatch, *, reused: bool = False) -> dict[str, Any]:
    return {
        "id": str(b.id),
        "organization_id": str(b.organization_id) if b.organization_id else None,
        "source_key": b.source_key,
        "ingest_format": b.ingest_format,
        "target_entity": b.target_entity,
        "environment_scope": b.environment_scope,
        "data_origin": b.data_origin,
        "mapping_version": getattr(b, "mapping_version", "1.0.0"),
        "status": b.status,
        "total_records": b.total_records,
        "valid_records": b.valid_records,
        "duplicate_records": b.duplicate_records,
        "failed_records": b.failed_records,
        "committed_records": b.committed_records,
        "failed_report": b.failed_report,
        "preview_summary": b.preview_summary,
        "preview_rows": (b.preview_summary or {}).get("sample", []),
        "original_filename": b.original_filename,
        "source_url": b.source_url,
        "file_sha256": b.file_sha256,
        "reused": reused,
        "created_at": b.created_at.isoformat(),
        "committed_at": b.committed_at.isoformat() if b.committed_at else None,
        "rolled_back_at": b.rolled_back_at.isoformat() if b.rolled_back_at else None,
    }
