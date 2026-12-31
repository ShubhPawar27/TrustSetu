"""
Authorized Reporting & Export Router — TrustSetu360 × JANVISHWAS (P1 REV-06 / Release 1.1).

Routes (mounted under /api/v1):
  GET /organizations/{org_id}/grants/{grant_id}/export?format=csv|json
  GET /organizations/{org_id}/projects/{project_id}/export?format=csv|json
  GET /review/cases/{case_id}/export?format=csv|json

Security & Integrity:
- Server-side org membership / scoped reviewer authorization + PostgreSQL RLS.
- Never exposes private storage_key or internal reviewer 'note' events in NGO exports.
- Exact Decimal-serialized INR totals via calculations.py.
- Spreadsheet formula-injection neutralization (`sanitize_csv_cell`) on all exported CSV text cells.
- Explicit disclaimer: Application-generated report; not an official government-certified document.
"""
from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.errors import not_found
from trustsetu.core.permissions import authorize_org_financial_read, require_authenticated
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
    Project,
    ProjectMilestone,
)
from trustsetu.models.identity import User
from trustsetu.modules.accounting.calculations import (
    format_money_str,
    get_grant_financial_summary,
    to_decimal_money,
)
from trustsetu.modules.auth.router import get_current_user
from trustsetu.modules.review_cases.permissions import authorize_reviewer_case_access
from trustsetu.modules.review_cases.repository import clear_org_rls_context, get_case_detail_dto

router = APIRouter(tags=["Reporting & Exports (P1)"])

REPORT_WATERMARK = "Application-generated report from TrustSetu360; not an official government-certified document."


def sanitize_csv_cell(value: Any) -> str:
    """Prevent spreadsheet formula injection (=, +, -, @, tab, CR) on untrusted text cells."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def _rows_to_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["# Disclaimer", REPORT_WATERMARK])
    writer.writerow(["# GeneratedAtUTC", datetime.now(UTC).isoformat()])
    writer.writerow(headers)
    for row in rows:
        writer.writerow([sanitize_csv_cell(c) for c in row])
    return buf.getvalue().encode("utf-8")


@router.get("/organizations/{org_id}/grants/{grant_id}/export")
async def export_grant_summary_report(
    org_id: UUID,
    grant_id: UUID,
    request: Request,
    export_format: Literal["csv", "json"] = Query(default="json", alias="format"),
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> Any:
    user = await require_authenticated(current_user)
    await authorize_org_financial_read(db, user.id, org_id, grant_id=grant_id)
    await set_rls_context(db, str(user.id), str(org_id))

    grant = (
        await db.execute(select(Grant).where(Grant.id == grant_id, Grant.organization_id == org_id))
    ).scalar_one_or_none()
    if grant is None:
        raise not_found("Grant")

    summary_metrics = await get_grant_financial_summary(db, org_id, grant)
    summary = summary_metrics.to_dict(currency=grant.currency)

    receipts = (
        await db.execute(
            select(FundingReceipt)
            .where(FundingReceipt.organization_id == org_id, FundingReceipt.grant_id == grant_id)
            .order_by(FundingReceipt.received_date.asc())
        )
    ).scalars().all()
    exps = (
        await db.execute(
            select(Expenditure)
            .where(
                Expenditure.organization_id == org_id,
                Expenditure.grant_id == grant_id,
                Expenditure.status == "posted",
            )
            .order_by(Expenditure.expense_date.asc())
        )
    ).scalars().all()

    if export_format == "csv":
        headers = [
            "RecordType",
            "Reference",
            "Date",
            "Category",
            "Amount",
            "Currency",
            "Status",
            "Description",
        ]
        rows: list[list[Any]] = [
            [
                "GRANT_AWARD",
                grant.grant_name,
                grant.start_date.isoformat(),
                grant.funding_source,
                summary["award_amount"],
                grant.currency,
                summary["commitment_status"] if summary["commitment_status"] == "commitment_unavailable" else grant.status,
                f"Period: {grant.reporting_period or 'N/A'}",
            ],
            ["SUMMARY_FUNDS_RECEIVED", grant.grant_name, "", "", summary["funds_received"], grant.currency, "calculated", ""],
            ["SUMMARY_RECOGNIZED_EXPENDITURE", grant.grant_name, "", "", summary["recognized_expenditure"], grant.currency, "calculated", ""],
            ["SUMMARY_REMAINING_AWARD", grant.grant_name, "", "", summary["remaining_award"], grant.currency, "calculated", ""],
            ["SUMMARY_REMAINING_RECEIVED_FUNDS", grant.grant_name, "", "", summary["remaining_received_funds"], grant.currency, "calculated", ""],
            ["SUMMARY_UNDISBURSED_AWARD", grant.grant_name, "", "", summary["undisbursed_award"], grant.currency, "calculated", ""],
        ]
        for r in receipts:
            rows.append(["RECEIPT", r.reference_number or str(r.id), r.received_date.isoformat(), "Receipt", format_money_str(to_decimal_money(r.amount)), r.currency, "received", r.description or ""])
        for e in exps:
            rows.append(["EXPENDITURE", e.transaction_reference, e.expense_date.isoformat(), e.category, format_money_str(to_decimal_money(e.amount)), e.currency, e.status, e.description])

        csv_bytes = _rows_to_csv_bytes(headers, rows)
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="grant_{grant_id}_summary.csv"',
                "Cache-Control": "no-store",
            },
        )

    return {
        "data": {
            "disclaimer": REPORT_WATERMARK,
            "generated_at": datetime.now(UTC).isoformat(),
            "grant": {
                "id": str(grant.id),
                "grant_name": grant.grant_name,
                "funding_source": grant.funding_source,
                "reporting_period": grant.reporting_period,
                "currency": grant.currency,
            },
            "financial_summary": summary,
            "receipts_count": len(receipts),
            "posted_expenditures_count": len(exps),
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.get("/organizations/{org_id}/projects/{project_id}/export")
async def export_project_report(
    org_id: UUID,
    project_id: UUID,
    request: Request,
    export_format: Literal["csv", "json"] = Query(default="json", alias="format"),
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> Any:
    user = await require_authenticated(current_user)
    await authorize_org_financial_read(db, user.id, org_id, project_id=project_id)
    await set_rls_context(db, str(user.id), str(org_id))

    project = (
        await db.execute(select(Project).where(Project.id == project_id, Project.organization_id == org_id))
    ).scalar_one_or_none()
    if project is None:
        raise not_found("Project")

    allocs = (
        await db.execute(
            select(BudgetAllocation).where(
                BudgetAllocation.organization_id == org_id,
                BudgetAllocation.project_id == project_id,
                BudgetAllocation.is_current.is_(True),
            )
        )
    ).scalars().all()
    exps = (
        await db.execute(
            select(Expenditure).where(
                Expenditure.organization_id == org_id,
                Expenditure.project_id == project_id,
                Expenditure.status == "posted",
            )
        )
    ).scalars().all()
    milestones = (
        await db.execute(
            select(ProjectMilestone)
            .where(ProjectMilestone.organization_id == org_id, ProjectMilestone.project_id == project_id)
            .order_by(ProjectMilestone.planned_date.asc())
        )
    ).scalars().all()

    total_alloc = sum((to_decimal_money(a.allocated_amount) for a in allocs), to_decimal_money(0))
    total_exp = sum((to_decimal_money(e.amount) for e in exps), to_decimal_money(0))

    if export_format == "csv":
        headers = ["Section", "TitleOrReference", "DateOrPlanned", "CategoryOrStatus", "AmountOrProgress", "SourceStatus", "Notes"]
        rows: list[list[Any]] = [
            ["PROJECT_TOTAL_ALLOCATED", project.name, project.start_date.isoformat(), project.sector, format_money_str(total_alloc), "authoritative", "INR"],
            ["PROJECT_POSTED_EXPENDITURE", project.name, "", "", format_money_str(total_exp), "authoritative", "INR"],
        ]
        for m in milestones:
            rows.append(["MILESTONE", m.title, m.planned_date.isoformat(), m.status, f"{m.progress_percent}%", m.progress_source_status, m.description or ""])
        for e in exps:
            rows.append(["EXPENDITURE", e.transaction_reference, e.expense_date.isoformat(), e.category, format_money_str(to_decimal_money(e.amount)), e.status, e.description])

        csv_bytes = _rows_to_csv_bytes(headers, rows)
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="project_{project_id}_report.csv"',
                "Cache-Control": "no-store",
            },
        )

    return {
        "data": {
            "disclaimer": REPORT_WATERMARK,
            "generated_at": datetime.now(UTC).isoformat(),
            "project": {"id": str(project.id), "name": project.name, "sector": project.sector, "status": project.status},
            "total_allocated": format_money_str(total_alloc),
            "recognized_expenditure": format_money_str(total_exp),
            "currency": "INR",
            "milestones_count": len(milestones),
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }


@router.get("/review/cases/{case_id}/export")
async def export_reviewer_case_report(
    case_id: UUID,
    request: Request,
    export_format: Literal["csv", "json"] = Query(default="json", alias="format"),
    current_user: Annotated[User | None, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
) -> Any:
    user = await require_authenticated(current_user)
    await clear_org_rls_context(db, str(user.id))
    review_case, finding, rule_run, scope_info = await authorize_reviewer_case_access(db, user.id, case_id)
    await set_rls_context(db, str(user.id), str(review_case.organization_id))
    detail = await get_case_detail_dto(
        db,
        review_case=review_case,
        finding=finding,
        rule_run=rule_run,
        scope_info=scope_info,
        include_internal_notes=True,
        actor_kind="REVIEWER",
    )
    dto = detail.model_dump()

    if export_format == "csv":
        headers = ["Section", "Timestamp", "Actor", "TypeOrRule", "Status", "MessageOrSummary"]
        rows: list[list[Any]] = [
            ["CASE_HEADER", dto["created_at"], dto["organization_name"], dto["rule_code"], dto["status"], dto["finding_summary"]],
        ]
        for ev in dto.get("events", []):
            rows.append([
                "EVENT",
                ev.get("created_at", ""),
                ev.get("actor_display_name") or ev.get("actor_user_id", ""),
                ev.get("event_type", ""),
                ev.get("new_status") or "",
                ev.get("message") or "",
            ])
        csv_bytes = _rows_to_csv_bytes(headers, rows)
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="review_case_{case_id}.csv"',
                "Cache-Control": "no-store",
            },
        )

    return {
        "data": {
            "disclaimer": REPORT_WATERMARK,
            "generated_at": datetime.now(UTC).isoformat(),
            "case": dto,
        },
        "request_id": getattr(request.state, "request_id", "unknown"),
    }
