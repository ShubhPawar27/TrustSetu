"""
GrantTrace repository — DB query helpers for reconciliation module.
TrustSetu360 × JANVISHWAS.
"""
from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.errors import not_found
from trustsetu.models.evidence import Document, DocumentVersion
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    ReportedBalance,
)
from trustsetu.models.review_publication import Finding, FindingRecord, ReviewCase, RuleRun
from trustsetu.modules.reconciliation.rules.base import FindingData
from trustsetu.modules.reconciliation.schemas import (
    FindingDetailDto,
    FindingDto,
    FindingRecordDto,
    ReconciliationRunDto,
    ReportedBalanceDto,
)

logger = logging.getLogger(__name__)


def _format_dt(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.isoformat()


def _money_str(v: Decimal | None) -> str | None:
    if v is None:
        return None
    return f"{v:.2f}"


def _run_to_dto(
    run: RuleRun,
    finding_count: int = 0,
    findings_by_rule: dict[str, int] | None = None,
    *,
    is_stale: bool = False,
    reused: bool = False,
    financial_summary: dict[str, Any] | None = None,
) -> ReconciliationRunDto:
    return ReconciliationRunDto(
        id=str(run.id),
        organization_id=str(run.organization_id),
        grant_id=str(run.grant_id),
        ruleset_version=run.ruleset_version,
        input_fingerprint=run.input_fingerprint,
        status=run.status,
        initiated_by=str(run.initiated_by) if run.initiated_by else None,
        started_at=_format_dt(run.started_at) or "",
        completed_at=_format_dt(run.completed_at),
        finding_count=finding_count,
        findings_by_rule=findings_by_rule or {},
        is_stale=is_stale,
        reused=reused,
        financial_summary=financial_summary,
    )


def _finding_to_dto(
    f: Finding,
    record_count: int = 0,
    *,
    grant_id: str | None = None,
    review_case_id: str | None = None,
    review_case_status: str | None = None,
) -> FindingDto:
    return FindingDto(
        id=str(f.id),
        rule_run_id=str(f.rule_run_id),
        organization_id=str(f.organization_id),
        grant_id=grant_id,
        finding_fingerprint=f.finding_fingerprint,
        rule_code=f.rule_code,
        rule_version=f.rule_version,
        summary=f.summary,
        observed_amount=_money_str(f.observed_amount),
        expected_amount=_money_str(f.expected_amount),
        difference_amount=_money_str(f.difference_amount),
        calculation_details=f.calculation_details or {},
        severity=getattr(f, "severity", "medium"),
        data_completeness=getattr(f, "data_completeness", "complete"),
        created_at=_format_dt(f.created_at) or "",
        finding_records_count=record_count,
        review_case_id=review_case_id,
        review_case_status=review_case_status,
    )


def _record_to_dto(
    r: FindingRecord,
    detail: dict[str, Any] | None = None,
) -> FindingRecordDto:
    return FindingRecordDto(
        id=str(r.id),
        record_role=r.record_role,
        expenditure_id=str(r.expenditure_id) if r.expenditure_id else None,
        funding_receipt_id=str(r.funding_receipt_id) if r.funding_receipt_id else None,
        budget_allocation_id=str(r.budget_allocation_id) if r.budget_allocation_id else None,
        document_version_id=str(r.document_version_id) if r.document_version_id else None,
        record_detail=detail,
    )


async def get_rule_run(
    db: AsyncSession,
    organization_id: uuid.UUID,
    run_id: uuid.UUID,
) -> RuleRun:
    run = (
        await db.execute(
            select(RuleRun).where(
                RuleRun.id == run_id,
                RuleRun.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if run is None:
        raise not_found("ReconciliationRun")
    return run


async def get_run_finding_stats(
    db: AsyncSession,
    run_ids: list[uuid.UUID],
) -> tuple[dict[uuid.UUID, int], dict[uuid.UUID, dict[str, int]]]:
    finding_counts: dict[uuid.UUID, int] = {}
    findings_by_rule_map: dict[uuid.UUID, dict[str, int]] = {}
    if not run_ids:
        return finding_counts, findings_by_rule_map

    count_rows = (
        await db.execute(
            select(Finding.rule_run_id, Finding.rule_code, func.count(Finding.id))
            .where(Finding.rule_run_id.in_(run_ids))
            .group_by(Finding.rule_run_id, Finding.rule_code)
        )
    ).all()
    for run_id_val, rule_code, cnt in count_rows:
        c = int(cnt)
        finding_counts[run_id_val] = finding_counts.get(run_id_val, 0) + c
        findings_by_rule_map.setdefault(run_id_val, {})[rule_code] = c

    return finding_counts, findings_by_rule_map


async def get_rule_runs_for_grant(
    db: AsyncSession,
    organization_id: uuid.UUID,
    grant_id: uuid.UUID,
    page: int,
    page_size: int,
    *,
    current_fingerprint: str | None = None,
) -> tuple[list[ReconciliationRunDto], int]:
    offset = (page - 1) * page_size

    total = int(
        (
            await db.execute(
                select(func.count(RuleRun.id)).where(
                    RuleRun.organization_id == organization_id,
                    RuleRun.grant_id == grant_id,
                )
            )
        ).scalar_one()
    )

    runs = (
        await db.execute(
            select(RuleRun)
            .where(
                RuleRun.organization_id == organization_id,
                RuleRun.grant_id == grant_id,
            )
            .order_by(RuleRun.started_at.desc(), RuleRun.id.desc())
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()

    run_ids = [r.id for r in runs]
    finding_counts, findings_by_rule_map = await get_run_finding_stats(db, run_ids)

    dtos = [
        _run_to_dto(
            run,
            finding_counts.get(run.id, 0),
            findings_by_rule_map.get(run.id, {}),
            is_stale=(
                current_fingerprint is not None
                and run.status == "completed"
                and run.input_fingerprint != current_fingerprint
            ),
        )
        for run in runs
    ]
    return dtos, total


async def get_findings_for_run(
    db: AsyncSession,
    organization_id: uuid.UUID,
    run_id: uuid.UUID,
    rule_code_filter: str | None,
    page: int,
    page_size: int,
    *,
    grant_id: str | None = None,
) -> tuple[list[FindingDto], int]:
    offset = (page - 1) * page_size

    base_where = [
        Finding.rule_run_id == run_id,
        Finding.organization_id == organization_id,
    ]
    if rule_code_filter:
        base_where.append(Finding.rule_code == rule_code_filter)

    total = int((await db.execute(select(func.count(Finding.id)).where(*base_where))).scalar_one())

    findings = (
        await db.execute(
            select(Finding)
            .where(*base_where)
            .order_by(Finding.rule_code.asc(), Finding.created_at.asc(), Finding.id.asc())
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()

    finding_ids = [f.id for f in findings]
    record_counts: dict[uuid.UUID, int] = {}
    case_map: dict[uuid.UUID, tuple[str, str]] = {}
    if finding_ids:
        rc_rows = (
            await db.execute(
                select(FindingRecord.finding_id, func.count(FindingRecord.id))
                .where(FindingRecord.finding_id.in_(finding_ids))
                .group_by(FindingRecord.finding_id)
            )
        ).all()
        record_counts = {fid: int(cnt) for fid, cnt in rc_rows}

        case_rows = (
            await db.execute(
                select(ReviewCase.finding_id, ReviewCase.id, ReviewCase.status).where(
                    ReviewCase.organization_id == organization_id,
                    ReviewCase.finding_id.in_(finding_ids),
                )
            )
        ).all()
        case_map = {fid: (str(cid), cstatus) for fid, cid, cstatus in case_rows}

    return [
        _finding_to_dto(
            f,
            record_counts.get(f.id, 0),
            grant_id=grant_id,
            review_case_id=case_map[f.id][0] if f.id in case_map else None,
            review_case_status=case_map[f.id][1] if f.id in case_map else None,
        )
        for f in findings
    ], total


async def get_finding_detail(
    db: AsyncSession,
    organization_id: uuid.UUID,
    finding_id: uuid.UUID,
) -> tuple[FindingDetailDto, uuid.UUID]:
    """Return FindingDetailDto and the parent RuleRun.grant_id for scope authorization."""
    row = (
        await db.execute(
            select(Finding, RuleRun.grant_id)
            .join(RuleRun, Finding.rule_run_id == RuleRun.id)
            .where(
                Finding.id == finding_id,
                Finding.organization_id == organization_id,
            )
        )
    ).first()
    if row is None:
        raise not_found("Finding")

    f, grant_id = row
    records = (
        await db.execute(
            select(FindingRecord).where(
                FindingRecord.finding_id == finding_id,
                FindingRecord.organization_id == organization_id,
            )
        )
    ).scalars().all()

    # Batch-enrich linked record details (never include private storage_key)
    exp_ids = [r.expenditure_id for r in records if r.expenditure_id]
    alloc_ids = [r.budget_allocation_id for r in records if r.budget_allocation_id]
    rec_ids = [r.funding_receipt_id for r in records if r.funding_receipt_id]
    dv_ids = [r.document_version_id for r in records if r.document_version_id]

    exp_map: dict[uuid.UUID, dict[str, Any]] = {}
    if exp_ids:
        for exp in (
            await db.execute(
                select(Expenditure).where(
                    Expenditure.organization_id == organization_id,
                    Expenditure.id.in_(exp_ids),
                )
            )
        ).scalars().all():
            exp_map[exp.id] = {
                "type": "expenditure",
                "transaction_reference": exp.transaction_reference,
                "invoice_reference": exp.invoice_reference,
                "expense_date": exp.expense_date.isoformat(),
                "category": exp.category,
                "amount": f"{exp.amount:.2f}",
                "currency": exp.currency,
                "status": exp.status,
                "description": exp.description,
            }

    alloc_map: dict[uuid.UUID, dict[str, Any]] = {}
    if alloc_ids:
        for al in (
            await db.execute(
                select(BudgetAllocation).where(
                    BudgetAllocation.organization_id == organization_id,
                    BudgetAllocation.id.in_(alloc_ids),
                )
            )
        ).scalars().all():
            alloc_map[al.id] = {
                "type": "budget_allocation",
                "category": al.category,
                "allocated_amount": f"{al.allocated_amount:.2f}",
                "revision_number": al.revision_number,
                "is_current": al.is_current,
            }

    receipt_map: dict[uuid.UUID, dict[str, Any]] = {}
    if rec_ids:
        for rc in (
            await db.execute(
                select(FundingReceipt).where(
                    FundingReceipt.organization_id == organization_id,
                    FundingReceipt.id.in_(rec_ids),
                )
            )
        ).scalars().all():
            receipt_map[rc.id] = {
                "type": "funding_receipt",
                "amount": f"{rc.amount:.2f}",
                "received_date": rc.received_date.isoformat(),
                "reference_number": rc.reference_number,
            }

    dv_map: dict[uuid.UUID, dict[str, Any]] = {}
    if dv_ids:
        dv_rows = (
            await db.execute(
                select(DocumentVersion, Document.title)
                .join(Document, DocumentVersion.document_id == Document.id)
                .where(
                    DocumentVersion.organization_id == organization_id,
                    DocumentVersion.id.in_(dv_ids),
                )
            )
        ).all()
        for dv, doc_title in dv_rows:
            dv_map[dv.id] = {
                "type": "document_version",
                "document_id": str(dv.document_id),
                "document_title": doc_title,
                "version_number": dv.version_number,
                "original_filename": dv.original_filename,
                "processing_status": dv.processing_status,
                "sha256_checksum": dv.sha256_checksum,
            }

    record_dtos: list[FindingRecordDto] = []
    for r in records:
        detail = None
        if r.expenditure_id:
            detail = exp_map.get(r.expenditure_id)
        elif r.budget_allocation_id:
            detail = alloc_map.get(r.budget_allocation_id)
        elif r.funding_receipt_id:
            detail = receipt_map.get(r.funding_receipt_id)
        elif r.document_version_id:
            detail = dv_map.get(r.document_version_id)
        record_dtos.append(_record_to_dto(r, detail=detail))

    case_row = (
        await db.execute(
            select(ReviewCase.id, ReviewCase.status).where(
                ReviewCase.organization_id == organization_id,
                ReviewCase.finding_id == f.id,
            )
        )
    ).first()
    base = _finding_to_dto(
        f,
        len(record_dtos),
        grant_id=str(grant_id),
        review_case_id=str(case_row[0]) if case_row else None,
        review_case_status=case_row[1] if case_row else None,
    )
    return (
        FindingDetailDto(
            **base.model_dump(),
            finding_records=record_dtos,
        ),
        grant_id,
    )


async def persist_findings(
    db: AsyncSession,
    findings: list[FindingData],
    rule_run_id: uuid.UUID,
    organization_id: uuid.UUID,
) -> list[Finding]:
    """
    Persist all findings and their supporting records atomically.
    """
    now = datetime.now(UTC)
    persisted: list[Finding] = []

    for fd in findings:
        f = Finding(
            id=uuid.uuid4(),
            organization_id=organization_id,
            rule_run_id=rule_run_id,
            finding_fingerprint=fd.finding_fingerprint,
            rule_code=fd.rule_code,
            rule_version=fd.rule_version,
            summary=fd.summary,
            observed_amount=fd.observed_amount,
            expected_amount=fd.expected_amount,
            difference_amount=fd.difference_amount,
            calculation_details=fd.calculation_details,
            severity=fd.severity,
            data_completeness=fd.data_completeness,
            created_at=now,
        )
        db.add(f)
        persisted.append(f)

    # Flush all findings first in one batch
    await db.flush()

    for f, fd in zip(persisted, findings, strict=True):
        seen_recs: set[tuple[str, str | None, str | None, str | None, str | None]] = set()
        for rec_data in fd.supporting_records:
            key = (
                rec_data.record_role,
                rec_data.expenditure_id,
                rec_data.funding_receipt_id,
                rec_data.budget_allocation_id,
                rec_data.document_version_id,
            )
            if key in seen_recs:
                continue
            seen_recs.add(key)
            rec = FindingRecord(
                id=uuid.uuid4(),
                organization_id=organization_id,
                finding_id=f.id,
                record_role=rec_data.record_role,
                expenditure_id=uuid.UUID(rec_data.expenditure_id) if rec_data.expenditure_id else None,
                funding_receipt_id=uuid.UUID(rec_data.funding_receipt_id) if rec_data.funding_receipt_id else None,
                budget_allocation_id=uuid.UUID(rec_data.budget_allocation_id) if rec_data.budget_allocation_id else None,
                document_version_id=uuid.UUID(rec_data.document_version_id) if rec_data.document_version_id else None,
            )
            db.add(rec)

    await db.flush()
    return persisted


async def get_reported_balances(
    db: AsyncSession,
    organization_id: uuid.UUID,
    grant_id: uuid.UUID,
    page: int,
    page_size: int,
) -> tuple[list[ReportedBalanceDto], int]:
    offset = (page - 1) * page_size

    total = int(
        (
            await db.execute(
                select(func.count(ReportedBalance.id)).where(
                    ReportedBalance.organization_id == organization_id,
                    ReportedBalance.grant_id == grant_id,
                )
            )
        ).scalar_one()
    )

    rows = (
        await db.execute(
            select(ReportedBalance)
            .where(
                ReportedBalance.organization_id == organization_id,
                ReportedBalance.grant_id == grant_id,
            )
            .order_by(ReportedBalance.created_at.desc(), ReportedBalance.id.desc())
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()

    dtos = [
        ReportedBalanceDto(
            id=str(rb.id),
            organization_id=str(rb.organization_id),
            grant_id=str(rb.grant_id),
            balance_type=rb.balance_type,
            reported_amount=f"{rb.reported_amount:.2f}",
            reporting_period_start=(
                rb.reporting_period_start.isoformat() if rb.reporting_period_start else None
            ),
            reporting_period_end=(
                rb.reporting_period_end.isoformat() if rb.reporting_period_end else None
            ),
            source_description=rb.source_description,
            created_by=str(rb.created_by) if rb.created_by else None,
            created_at=_format_dt(rb.created_at) or "",
        )
        for rb in rows
    ]
    return dtos, total
