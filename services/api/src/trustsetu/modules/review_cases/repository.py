"""
GrantTrace & Review Case Repository — TrustSetu360 × JANVISHWAS (Phase 11).

Provides batched, zero-N+1 queries for:
- Scoped reviewer workload and queue filtering (enforcing active org/grant/project coverage)
- Full case detail assembly preserving verbatim historical Finding/RuleRun outputs
  alongside live Expenditure correction chains, CSV import provenance (no storage_key),
  linked EvidenceLinks, and append-only ReviewEvent timelines
- NGO clarification inbox & detail (filtering out internal reviewer 'note' events)
- Safe Platform Admin assignment metadata (no private financial amounts/ledger/evidence)
"""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.models.evidence import Document, DocumentVersion, EvidenceLink, SourceRecord
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
    ImportBatch,
    Project,
)
from trustsetu.models.identity import (
    Organization,
    OrganizationMembership,
    PlatformRole,
    ReviewerAssignment,
    User,
)
from trustsetu.models.review_publication import (
    Finding,
    FindingRecord,
    ReviewCase,
    ReviewEvent,
    RuleRun,
)
from trustsetu.modules.review_cases.permissions import (
    FindingScopeInfo,
    assignment_covers_scope,
)
from trustsetu.modules.review_cases.schemas import (
    ReviewCaseDetailDto,
    ReviewCaseListItemDto,
    ReviewEventDto,
    ReviewQueueWorkloadDto,
)
from trustsetu.modules.review_cases.state_machine import (
    ALL_CASE_STATUSES,
    get_available_actions_for_status,
)


def _format_dt(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


def _money_str(val: Decimal | None) -> str | None:
    return f"{val:.2f}" if val is not None else None


async def clear_org_rls_context(db: AsyncSession, user_id: str) -> None:
    """
    Set app.current_user_id and explicitly clear app.current_org_id in the current transaction
    so dual-mode RLS policies allow cross-organization reviewer-owned queries strictly
    limited to assigned_reviewer_user_id = current_user_id.
    """
    await db.execute(
        text("SELECT set_config('app.current_user_id', :uid, true)"),
        {"uid": user_id},
    )
    await db.execute(
        text("SELECT set_config('app.current_org_id', '', true)"),
    )


async def _batch_resolve_finding_scopes(
    db: AsyncSession,
    findings_with_runs: list[tuple[Finding, RuleRun]],
) -> dict[UUID, FindingScopeInfo]:
    """
    Compute FindingScopeInfo for a batch of (Finding, RuleRun) pairs in constant query count.
    """
    if not findings_with_runs:
        return {}

    finding_ids = [f.id for f, _ in findings_with_runs]
    rec_rows = (
        await db.execute(
            select(FindingRecord).where(FindingRecord.finding_id.in_(finding_ids))
        )
    ).scalars().all()

    exp_ids = {r.expenditure_id for r in rec_rows if r.expenditure_id}
    alloc_ids = {r.budget_allocation_id for r in rec_rows if r.budget_allocation_id}

    exp_proj_map: dict[UUID, UUID] = {}
    if exp_ids:
        for eid, pid in (
            await db.execute(
                select(Expenditure.id, Expenditure.project_id).where(Expenditure.id.in_(exp_ids))
            )
        ).all():
            if pid is not None:
                exp_proj_map[eid] = pid

    alloc_proj_map: dict[UUID, UUID] = {}
    if alloc_ids:
        for aid, pid in (
            await db.execute(
                select(BudgetAllocation.id, BudgetAllocation.project_id).where(
                    BudgetAllocation.id.in_(alloc_ids)
                )
            )
        ).all():
            if pid is not None:
                alloc_proj_map[aid] = pid

    recs_by_finding: dict[UUID, list[FindingRecord]] = {}
    for rec in rec_rows:
        recs_by_finding.setdefault(rec.finding_id, []).append(rec)

    scopes: dict[UUID, FindingScopeInfo] = {}
    for finding, rule_run in findings_with_runs:
        f_recs = recs_by_finding.get(finding.id, [])
        project_ids: set[UUID] = set()
        has_receipt = False
        for r in f_recs:
            if r.funding_receipt_id is not None:
                has_receipt = True
            if r.expenditure_id and r.expenditure_id in exp_proj_map:
                project_ids.add(exp_proj_map[r.expenditure_id])
            if r.budget_allocation_id and r.budget_allocation_id in alloc_proj_map:
                project_ids.add(alloc_proj_map[r.budget_allocation_id])

        requires_grant_or_org = has_receipt or len(project_ids) == 0
        scopes[finding.id] = FindingScopeInfo(
            organization_id=finding.organization_id,
            grant_id=rule_run.grant_id,
            project_ids=frozenset(project_ids),
            requires_grant_or_org_scope=requires_grant_or_org,
        )
    return scopes


async def _serialize_review_events(
    db: AsyncSession,
    events: list[ReviewEvent],
) -> list[ReviewEventDto]:
    """
    Serialize ReviewEvent rows with actor display names, role labels, and linked Document metadata.
    Never exposes emails or document storage_key.
    """
    if not events:
        return []

    actor_ids = {e.actor_user_id for e in events}
    org_ids = {e.organization_id for e in events}
    doc_ver_ids = {e.document_version_id for e in events if e.document_version_id is not None}

    user_names: dict[UUID, str] = {}
    if actor_ids:
        for uid, name in (
            await db.execute(select(User.id, User.display_name).where(User.id.in_(actor_ids)))
        ).all():
            user_names[uid] = name

    platform_roles_by_user: dict[UUID, set[str]] = {}
    if actor_ids:
        for uid, role in (
            await db.execute(
                select(PlatformRole.user_id, PlatformRole.role).where(
                    PlatformRole.user_id.in_(actor_ids),
                    PlatformRole.revoked_at.is_(None),
                )
            )
        ).all():
            platform_roles_by_user.setdefault(uid, set()).add(role)

    org_roles_map: dict[tuple[UUID, UUID], set[str]] = {}
    if actor_ids and org_ids:
        for uid, oid, role in (
            await db.execute(
                select(
                    OrganizationMembership.user_id,
                    OrganizationMembership.organization_id,
                    OrganizationMembership.role,
                ).where(
                    OrganizationMembership.user_id.in_(actor_ids),
                    OrganizationMembership.organization_id.in_(org_ids),
                    OrganizationMembership.revoked_at.is_(None),
                    OrganizationMembership.invitation_status == "active",
                )
            )
        ).all():
            org_roles_map.setdefault((uid, oid), set()).add(role)

    reviewer_org_pairs: set[tuple[UUID, UUID]] = set()
    if actor_ids and org_ids:
        for uid, oid in (
            await db.execute(
                select(
                    ReviewerAssignment.reviewer_user_id,
                    ReviewerAssignment.organization_id,
                ).where(
                    ReviewerAssignment.reviewer_user_id.in_(actor_ids),
                    ReviewerAssignment.organization_id.in_(org_ids),
                    ReviewerAssignment.revoked_at.is_(None),
                )
            )
        ).all():
            reviewer_org_pairs.add((uid, oid))

    doc_meta: dict[UUID, tuple[str, str, str, str]] = {}
    if doc_ver_ids:
        for ver_id, doc_id, title, fname, proc_status in (
            await db.execute(
                select(
                    DocumentVersion.id,
                    Document.id,
                    Document.title,
                    DocumentVersion.original_filename,
                    DocumentVersion.processing_status,
                )
                .join(Document, DocumentVersion.document_id == Document.id)
                .where(DocumentVersion.id.in_(doc_ver_ids))
            )
        ).all():
            doc_meta[ver_id] = (str(doc_id), title, fname, proc_status)

    def _role_label(event: ReviewEvent) -> str:
        if event.event_type == "ngo_response":
            roles = org_roles_map.get((event.actor_user_id, event.organization_id), set())
            if "NGO_FINANCE" in roles:
                return "NGO Finance"
            if "NGO_ADMIN" in roles:
                return "NGO Admin"
            return "NGO Representative"
        if event.event_type == "assigned":
            if "PLATFORM_ADMIN" in platform_roles_by_user.get(event.actor_user_id, set()):
                return "Platform Admin"
            return "Case Assigner"
        if (event.actor_user_id, event.organization_id) in reviewer_org_pairs:
            return "Scoped Reviewer"
        roles = org_roles_map.get((event.actor_user_id, event.organization_id), set())
        if "NGO_ADMIN" in roles or "NGO_FINANCE" in roles:
            return "NGO Representative"
        if "PLATFORM_ADMIN" in platform_roles_by_user.get(event.actor_user_id, set()):
            return "Platform Admin"
        return "Reviewer"

    dtos: list[ReviewEventDto] = []
    for ev in events:
        d_info = doc_meta.get(ev.document_version_id) if ev.document_version_id else None
        dtos.append(
            ReviewEventDto(
                id=str(ev.id),
                organization_id=str(ev.organization_id),
                review_case_id=str(ev.review_case_id),
                actor_user_id=str(ev.actor_user_id),
                actor_display_name=user_names.get(ev.actor_user_id),
                actor_role_label=_role_label(ev),
                event_type=ev.event_type,
                previous_status=ev.previous_status,
                new_status=ev.new_status,
                message=ev.message,
                document_version_id=str(ev.document_version_id) if ev.document_version_id else None,
                document_id=d_info[0] if d_info else None,
                document_title=d_info[1] if d_info else None,
                document_filename=d_info[2] if d_info else None,
                document_processing_status=d_info[3] if d_info else None,
                parent_event_id=str(ev.parent_event_id) if ev.parent_event_id else None,
                created_at=_format_dt(ev.created_at) or "",
            )
        )
    return dtos


async def _batch_build_case_list_items(
    db: AsyncSession,
    rows: list[tuple[ReviewCase, Finding, RuleRun, FindingScopeInfo]],
) -> list[ReviewCaseListItemDto]:
    """
    Build ReviewCaseListItemDto items in batched queries for a list of scoped cases.
    """
    if not rows:
        return []

    org_ids = {rc.organization_id for rc, _, _, _ in rows}
    grant_ids = {rr.grant_id for _, _, rr, _ in rows}
    reviewer_ids = {rc.assigned_reviewer_user_id for rc, _, _, _ in rows if rc.assigned_reviewer_user_id}
    case_ids = [rc.id for rc, _, _, _ in rows]

    org_names: dict[UUID, str] = {}
    for oid, name in (
        await db.execute(select(Organization.id, Organization.name).where(Organization.id.in_(org_ids)))
    ).all():
        org_names[oid] = name

    grant_names: dict[UUID, str] = {}
    for gid, gname in (
        await db.execute(select(Grant.id, Grant.grant_name).where(Grant.id.in_(grant_ids)))
    ).all():
        grant_names[gid] = gname

    reviewer_names: dict[UUID, str] = {}
    if reviewer_ids:
        for uid, dname in (
            await db.execute(select(User.id, User.display_name).where(User.id.in_(reviewer_ids)))
        ).all():
            reviewer_names[uid] = dname

    clar_events = (
        await db.execute(
            select(ReviewEvent)
            .where(
                ReviewEvent.review_case_id.in_(case_ids),
                ReviewEvent.event_type == "clarification_requested",
            )
            .order_by(ReviewEvent.created_at.asc(), ReviewEvent.id.asc())
        )
    ).scalars().all()

    clar_counts: dict[UUID, int] = {}
    latest_clar: dict[UUID, ReviewEvent] = {}
    for ev in clar_events:
        clar_counts[ev.review_case_id] = clar_counts.get(ev.review_case_id, 0) + 1
        latest_clar[ev.review_case_id] = ev

    result: list[ReviewCaseListItemDto] = []
    for rc, f, rr, scope in rows:
        l_ev = latest_clar.get(rc.id)
        result.append(
            ReviewCaseListItemDto(
                id=str(rc.id),
                organization_id=str(rc.organization_id),
                organization_name=org_names.get(rc.organization_id, "Organization"),
                finding_id=str(f.id),
                rule_run_id=str(rr.id),
                grant_id=str(rr.grant_id),
                grant_name=grant_names.get(rr.grant_id, "Grant"),
                project_ids=sorted(str(pid) for pid in scope.project_ids),
                rule_code=f.rule_code,
                rule_version=f.rule_version,
                ruleset_version=rr.ruleset_version,
                finding_summary=f.summary,
                observed_amount=_money_str(f.observed_amount),
                expected_amount=_money_str(f.expected_amount),
                difference_amount=_money_str(f.difference_amount),
                assigned_reviewer_user_id=(
                    str(rc.assigned_reviewer_user_id) if rc.assigned_reviewer_user_id else None
                ),
                assigned_reviewer_name=(
                    reviewer_names.get(rc.assigned_reviewer_user_id)
                    if rc.assigned_reviewer_user_id
                    else None
                ),
                status=rc.status,
                version=rc.version,
                clarification_rounds=clar_counts.get(rc.id, 0),
                latest_clarification_message=l_ev.message if l_ev else None,
                latest_clarification_at=_format_dt(l_ev.created_at) if l_ev else None,
                created_at=_format_dt(rc.created_at) or "",
                updated_at=_format_dt(rc.updated_at) or "",
                closed_at=_format_dt(rc.closed_at),
            )
        )
    return result


async def _fetch_verified_reviewer_cases(
    db: AsyncSession,
    *,
    reviewer_user_id: UUID,
    active_assignments: list[ReviewerAssignment],
    status_filter: str | None = None,
    organization_id: UUID | None = None,
    grant_id: UUID | None = None,
    rule_code: str | None = None,
) -> list[tuple[ReviewCase, Finding, RuleRun, FindingScopeInfo]]:
    """
    Fetch assigned ReviewCase rows and strictly verify active scope coverage per case.
    """
    if not active_assignments:
        return []

    assigned_org_ids = {a.organization_id for a in active_assignments}
    if organization_id is not None and organization_id not in assigned_org_ids:
        return []

    stmt = (
        select(ReviewCase, Finding, RuleRun)
        .join(Finding, ReviewCase.finding_id == Finding.id)
        .join(RuleRun, Finding.rule_run_id == RuleRun.id)
        .where(
            ReviewCase.assigned_reviewer_user_id == reviewer_user_id,
            ReviewCase.organization_id.in_(assigned_org_ids),
        )
        .order_by(ReviewCase.updated_at.desc(), ReviewCase.created_at.desc(), ReviewCase.id.desc())
    )
    if status_filter:
        stmt = stmt.where(ReviewCase.status == status_filter)
    if organization_id is not None:
        stmt = stmt.where(ReviewCase.organization_id == organization_id)
    if grant_id is not None:
        stmt = stmt.where(RuleRun.grant_id == grant_id)
    if rule_code:
        stmt = stmt.where(Finding.rule_code == rule_code)

    raw_rows = (await db.execute(stmt)).all()
    if not raw_rows:
        return []

    scopes = await _batch_resolve_finding_scopes(db, [(f, rr) for _, f, rr in raw_rows])
    verified: list[tuple[ReviewCase, Finding, RuleRun, FindingScopeInfo]] = []
    for rc, f, rr in raw_rows:
        scope = scopes[f.id]
        if assignment_covers_scope(active_assignments, scope):
            verified.append((rc, f, rr, scope))
    return verified


async def get_reviewer_queue(
    db: AsyncSession,
    *,
    reviewer_user_id: UUID,
    active_assignments: list[ReviewerAssignment],
    status_filter: str | None = None,
    organization_id: UUID | None = None,
    grant_id: UUID | None = None,
    rule_code: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[ReviewCaseListItemDto], int]:
    verified = await _fetch_verified_reviewer_cases(
        db,
        reviewer_user_id=reviewer_user_id,
        active_assignments=active_assignments,
        status_filter=status_filter,
        organization_id=organization_id,
        grant_id=grant_id,
        rule_code=rule_code,
    )
    total = len(verified)
    offset = (page - 1) * page_size
    page_rows = verified[offset : offset + page_size]
    dtos = await _batch_build_case_list_items(db, page_rows)
    return dtos, total


async def get_reviewer_workload(
    db: AsyncSession,
    *,
    reviewer_user_id: UUID,
    active_assignments: list[ReviewerAssignment],
) -> ReviewQueueWorkloadDto:
    verified = await _fetch_verified_reviewer_cases(
        db,
        reviewer_user_id=reviewer_user_id,
        active_assignments=active_assignments,
    )
    counts = dict.fromkeys(sorted(ALL_CASE_STATUSES), 0)
    for rc, _, _, _ in verified:
        counts[rc.status] = counts.get(rc.status, 0) + 1

    scoped_case_ids = [rc.id for rc, _, _, _ in verified]
    recent_event_dtos: list[ReviewEventDto] = []
    if scoped_case_ids:
        recent_rows = (
            await db.execute(
                select(ReviewEvent)
                .where(ReviewEvent.review_case_id.in_(scoped_case_ids))
                .order_by(ReviewEvent.created_at.desc(), ReviewEvent.id.desc())
                .limit(10)
            )
        ).scalars().all()
        recent_event_dtos = await _serialize_review_events(db, list(recent_rows))

    # Scoped metrics across actively assigned organizations (respecting org RLS)
    assigned_org_ids = list({a.organization_id for a in active_assignments})
    org_name_map: dict[UUID, str] = {}
    if assigned_org_ids:
        for oid, oname in (
            await db.execute(
                select(Organization.id, Organization.name).where(Organization.id.in_(assigned_org_ids))
            )
        ).all():
            org_name_map[oid] = oname

    total_grants_under_review = 0
    total_exps = 0
    evidenced_exps = 0
    open_findings_count = sum(
        1 for rc, _, _, _ in verified if rc.status in ("new", "under_review", "clarification_requested", "response_received")
    )
    upcoming_deadlines_count = sum(1 for rc, _, _, _ in verified if rc.review_deadline is not None and rc.closed_at is None)

    org_grant_counts: dict[UUID, int] = {}
    for oid in assigned_org_ids:
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(oid)})
        g_stmt = select(Grant.id).where(Grant.organization_id == oid)
        scoped_grant_ids = {a.grant_id for a in active_assignments if a.organization_id == oid and a.grant_id}
        has_org_scope = any(a.organization_id == oid and a.scope_type == "organization" for a in active_assignments)
        if not has_org_scope and scoped_grant_ids:
            g_stmt = g_stmt.where(Grant.id.in_(scoped_grant_ids))
        g_ids = [row[0] for row in (await db.execute(g_stmt)).all()]
        org_grant_counts[oid] = len(g_ids)
        total_grants_under_review += len(g_ids)

        if g_ids:
            exp_rows = (
                await db.execute(
                    select(Expenditure.id).where(
                        Expenditure.organization_id == oid,
                        Expenditure.grant_id.in_(g_ids),
                        Expenditure.status == "posted",
                    )
                )
            ).scalars().all()
            total_exps += len(exp_rows)
            if exp_rows:
                ev_exp_count = int(
                    (
                        await db.execute(
                            select(func.count(func.distinct(EvidenceLink.expenditure_id))).where(
                                EvidenceLink.organization_id == oid,
                                EvidenceLink.expenditure_id.in_(exp_rows),
                            )
                        )
                    ).scalar_one()
                )
                evidenced_exps += ev_exp_count

    await clear_org_rls_context(db, str(reviewer_user_id))

    missing_evidence_count = max(0, total_exps - evidenced_exps)
    data_completeness_pct = int(round((evidenced_exps / total_exps) * 100)) if total_exps > 0 else None

    assigned_orgs_summary = [
        {
            "organization_id": str(oid),
            "organization_name": org_name_map.get(oid, "Assigned Organization"),
            "grants_count": org_grant_counts.get(oid, 0),
        }
        for oid in sorted(assigned_org_ids, key=lambda x: org_name_map.get(x, ""))
    ]

    return ReviewQueueWorkloadDto(
        total_assigned=len(verified),
        counts_by_status=counts,
        recent_events=recent_event_dtos,
        assigned_organizations_count=len(assigned_org_ids),
        total_grants_under_review=total_grants_under_review,
        open_findings_count=open_findings_count,
        missing_evidence_count=missing_evidence_count,
        data_completeness_pct=data_completeness_pct,
        upcoming_deadlines_count=upcoming_deadlines_count,
        assigned_organizations=assigned_orgs_summary,
    )


async def get_case_events(
    db: AsyncSession,
    *,
    case_id: UUID,
    org_id: UUID,
    include_internal_notes: bool,
) -> list[ReviewEventDto]:
    stmt = (
        select(ReviewEvent)
        .where(
            ReviewEvent.review_case_id == case_id,
            ReviewEvent.organization_id == org_id,
        )
        .order_by(ReviewEvent.created_at.asc(), ReviewEvent.id.asc())
    )
    if not include_internal_notes:
        stmt = stmt.where(ReviewEvent.event_type != "note")
    rows = list((await db.execute(stmt)).scalars().all())
    return await _serialize_review_events(db, rows)


async def get_case_detail_dto(
    db: AsyncSession,
    *,
    review_case: ReviewCase,
    finding: Finding,
    rule_run: RuleRun,
    scope_info: FindingScopeInfo,
    include_internal_notes: bool,
    actor_kind: str,
) -> ReviewCaseDetailDto:
    """
    Assemble complete ReviewCaseDetailDto preserving historical RuleRun/Finding values
    alongside live Expenditure correction context, CSV batch provenance (no storage_key),
    EvidenceLinks, SourceRecords, and deterministic ReviewEvent timeline.
    """
    org_id = review_case.organization_id
    list_dtos = await _batch_build_case_list_items(
        db, [(review_case, finding, rule_run, scope_info)]
    )
    base_dto = list_dtos[0]

    rec_rows = (
        await db.execute(
            select(FindingRecord).where(
                FindingRecord.organization_id == org_id,
                FindingRecord.finding_id == finding.id,
            )
        )
    ).scalars().all()

    exp_ids = {r.expenditure_id for r in rec_rows if r.expenditure_id}
    alloc_ids = {r.budget_allocation_id for r in rec_rows if r.budget_allocation_id}
    receipt_ids = {r.funding_receipt_id for r in rec_rows if r.funding_receipt_id}
    direct_doc_ver_ids = {r.document_version_id for r in rec_rows if r.document_version_id}

    exp_map: dict[UUID, Expenditure] = {}
    batch_map: dict[UUID, ImportBatch] = {}
    superseding_map: dict[UUID, list[dict[str, Any]]] = {}
    if exp_ids:
        exps = (
            await db.execute(
                select(Expenditure).where(
                    Expenditure.organization_id == org_id,
                    Expenditure.id.in_(exp_ids),
                )
            )
        ).scalars().all()
        exp_map = {e.id: e for e in exps}

        batch_ids = {e.import_batch_id for e in exps if e.import_batch_id is not None}
        if batch_ids:
            for b in (
                await db.execute(
                    select(ImportBatch).where(
                        ImportBatch.organization_id == org_id,
                        ImportBatch.id.in_(batch_ids),
                    )
                )
            ).scalars().all():
                batch_map[b.id] = b

        # Fetch live superseding entries if any linked expenditure was later corrected
        sup_children = (
            await db.execute(
                select(Expenditure)
                .where(
                    Expenditure.organization_id == org_id,
                    Expenditure.supersedes_expenditure_id.in_(exp_ids),
                )
                .order_by(Expenditure.created_at.asc())
            )
        ).scalars().all()
        for child in sup_children:
            if child.supersedes_expenditure_id is not None:
                superseding_map.setdefault(child.supersedes_expenditure_id, []).append(
                    {
                        "id": str(child.id),
                        "transaction_reference": child.transaction_reference,
                        "amount": _money_str(child.amount),
                        "status": child.status,
                        "correction_reason": child.correction_reason,
                        "created_at": _format_dt(child.created_at),
                    }
                )

    alloc_map: dict[UUID, BudgetAllocation] = {}
    if alloc_ids:
        for a in (
            await db.execute(
                select(BudgetAllocation).where(
                    BudgetAllocation.organization_id == org_id,
                    BudgetAllocation.id.in_(alloc_ids),
                )
            )
        ).scalars().all():
            alloc_map[a.id] = a

    receipt_map: dict[UUID, FundingReceipt] = {}
    if receipt_ids:
        for fr in (
            await db.execute(
                select(FundingReceipt).where(
                    FundingReceipt.organization_id == org_id,
                    FundingReceipt.id.in_(receipt_ids),
                )
            )
        ).scalars().all():
            receipt_map[fr.id] = fr

    project_ids = set(scope_info.project_ids)
    project_ids.update(e.project_id for e in exp_map.values() if e.project_id)
    project_ids.update(a.project_id for a in alloc_map.values() if a.project_id)
    project_names: dict[UUID, str] = {}
    if project_ids:
        for pid, pname in (
            await db.execute(
                select(Project.id, Project.name).where(
                    Project.organization_id == org_id,
                    Project.id.in_(project_ids),
                )
            )
        ).all():
            project_names[pid] = pname

    # Gather evidence links across review_case + finding scope entities
    link_conditions = [
        EvidenceLink.review_case_id == review_case.id,
        EvidenceLink.grant_id == rule_run.grant_id,
    ]
    if exp_ids:
        link_conditions.append(EvidenceLink.expenditure_id.in_(exp_ids))
    if receipt_ids:
        link_conditions.append(EvidenceLink.funding_receipt_id.in_(receipt_ids))
    if project_ids:
        link_conditions.append(EvidenceLink.project_id.in_(project_ids))

    ev_rows = (
        await db.execute(
            select(EvidenceLink, DocumentVersion, Document)
            .join(DocumentVersion, EvidenceLink.document_version_id == DocumentVersion.id)
            .join(Document, DocumentVersion.document_id == Document.id)
            .where(
                EvidenceLink.organization_id == org_id,
                or_(*link_conditions),
            )
            .order_by(EvidenceLink.created_at.desc(), EvidenceLink.id.desc())
        )
    ).all()

    all_doc_ver_ids = set(direct_doc_ver_ids) | {ver.id for _, ver, _ in ev_rows}
    doc_ver_meta: dict[UUID, tuple[DocumentVersion, Document]] = {}
    if direct_doc_ver_ids:
        for ver, doc in (
            await db.execute(
                select(DocumentVersion, Document)
                .join(Document, DocumentVersion.document_id == Document.id)
                .where(
                    DocumentVersion.organization_id == org_id,
                    DocumentVersion.id.in_(direct_doc_ver_ids),
                )
            )
        ).all():
            doc_ver_meta[ver.id] = (ver, doc)
    for _, ver, doc in ev_rows:
        doc_ver_meta[ver.id] = (ver, doc)

    # Also gather document versions attached on events (included in all_doc_ver_ids for source observations)
    events_dto = await get_case_events(
        db,
        case_id=review_case.id,
        org_id=org_id,
        include_internal_notes=include_internal_notes,
    )
    for ev in events_dto:
        if ev.document_version_id:
            all_doc_ver_ids.add(uuid.UUID(ev.document_version_id))

    supporting_records: list[dict[str, Any]] = []
    for rec in rec_rows:
        detail: dict[str, Any] = {}
        if rec.expenditure_id and rec.expenditure_id in exp_map:
            exp = exp_map[rec.expenditure_id]
            batch = batch_map.get(exp.import_batch_id) if exp.import_batch_id else None
            detail = {
                "entity_type": "expenditure",
                "transaction_reference": exp.transaction_reference,
                "invoice_reference": exp.invoice_reference,
                "expense_date": exp.expense_date.isoformat(),
                "category": exp.category,
                "amount": _money_str(exp.amount),
                "current_status": exp.status,
                "description": exp.description,
                "project_id": str(exp.project_id),
                "project_name": project_names.get(exp.project_id),
                "supersedes_expenditure_id": (
                    str(exp.supersedes_expenditure_id) if exp.supersedes_expenditure_id else None
                ),
                "correction_reason": exp.correction_reason,
                "superseded_by": superseding_map.get(exp.id, []),
                "csv_import_provenance": (
                    {
                        "import_batch_id": str(batch.id),
                        "original_filename": batch.original_filename,
                        "source_row_number": exp.source_row_number,
                        "file_sha256": batch.file_sha256,
                    }
                    if batch is not None
                    else None
                ),
            }
        elif rec.budget_allocation_id and rec.budget_allocation_id in alloc_map:
            alloc = alloc_map[rec.budget_allocation_id]
            detail = {
                "entity_type": "budget_allocation",
                "category": alloc.category,
                "allocated_amount": _money_str(alloc.allocated_amount),
                "effective_date": alloc.effective_date.isoformat(),
                "revision_number": alloc.revision_number,
                "is_current": alloc.is_current,
                "project_id": str(alloc.project_id),
                "project_name": project_names.get(alloc.project_id),
            }
        elif rec.funding_receipt_id and rec.funding_receipt_id in receipt_map:
            fr = receipt_map[rec.funding_receipt_id]
            detail = {
                "entity_type": "funding_receipt",
                "amount": _money_str(fr.amount),
                "received_date": fr.received_date.isoformat(),
                "reference_number": fr.reference_number,
                "funding_source_reference": fr.funding_source_reference,
            }
        elif rec.document_version_id and rec.document_version_id in doc_ver_meta:
            ver, doc = doc_ver_meta[rec.document_version_id]
            detail = {
                "entity_type": "document_version",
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

        supporting_records.append(
            {
                "id": str(rec.id),
                "record_role": rec.record_role,
                "expenditure_id": str(rec.expenditure_id) if rec.expenditure_id else None,
                "funding_receipt_id": str(rec.funding_receipt_id) if rec.funding_receipt_id else None,
                "budget_allocation_id": str(rec.budget_allocation_id) if rec.budget_allocation_id else None,
                "document_version_id": str(rec.document_version_id) if rec.document_version_id else None,
                "detail": detail,
            }
        )

    case_evidence_links: list[dict[str, Any]] = []
    for link, ver, doc in ev_rows:
        if link.review_case_id:
            target_type, target_id = "review_case", str(link.review_case_id)
        elif link.expenditure_id:
            target_type, target_id = "expenditure", str(link.expenditure_id)
        elif link.funding_receipt_id:
            target_type, target_id = "funding_receipt", str(link.funding_receipt_id)
        elif link.project_id:
            target_type, target_id = "project", str(link.project_id)
        else:
            target_type, target_id = "grant", str(link.grant_id)

        case_evidence_links.append(
            {
                "id": str(link.id),
                "organization_id": str(link.organization_id),
                "target_type": target_type,
                "target_id": target_id,
                "document_version_id": str(ver.id),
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
                "uploaded_at": _format_dt(ver.uploaded_at),
                "created_at": _format_dt(link.created_at),
            }
        )

    source_observations: list[dict[str, Any]] = []
    if all_doc_ver_ids:
        src_rows = (
            await db.execute(
                select(SourceRecord)
                .where(
                    SourceRecord.organization_id == org_id,
                    SourceRecord.document_version_id.in_(all_doc_ver_ids),
                )
                .order_by(SourceRecord.observed_at.desc(), SourceRecord.created_at.desc())
            )
        ).scalars().all()
        for src in src_rows:
            source_observations.append(
                {
                    "id": str(src.id),
                    "document_version_id": str(src.document_version_id) if src.document_version_id else None,
                    "source_type": src.source_type,
                    "source_name": src.source_name,
                    "source_url": src.source_url,
                    "source_status": src.source_status,
                    "observed_at": _format_dt(src.observed_at),
                    "reporting_period_start": _format_dt(src.reporting_period_start),
                    "reporting_period_end": _format_dt(src.reporting_period_end),
                    "notes": src.notes,
                }
            )

    return ReviewCaseDetailDto(
        **base_dto.model_dump(),
        reconciliation_started_at=_format_dt(rule_run.started_at) or "",
        reconciliation_completed_at=_format_dt(rule_run.completed_at),
        input_fingerprint=rule_run.input_fingerprint,
        finding_fingerprint=finding.finding_fingerprint,
        calculation_details=finding.calculation_details or {},
        supporting_records=supporting_records,
        case_evidence_links=case_evidence_links,
        source_observations=source_observations,
        events=events_dto,
        available_actions=get_available_actions_for_status(review_case.status, actor_kind),
    )


async def get_ngo_cases_list(
    db: AsyncSession,
    *,
    org_id: UUID,
    status_filter: str | None = None,
    grant_id: UUID | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[ReviewCaseListItemDto], int]:
    base_stmt = (
        select(ReviewCase, Finding, RuleRun)
        .join(Finding, ReviewCase.finding_id == Finding.id)
        .join(RuleRun, Finding.rule_run_id == RuleRun.id)
        .where(ReviewCase.organization_id == org_id)
    )
    if status_filter:
        base_stmt = base_stmt.where(ReviewCase.status == status_filter)
    if grant_id is not None:
        base_stmt = base_stmt.where(RuleRun.grant_id == grant_id)

    total = int(
        (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()
    )

    offset = (page - 1) * page_size
    raw_rows = (
        await db.execute(
            base_stmt.order_by(
                ReviewCase.updated_at.desc(),
                ReviewCase.created_at.desc(),
                ReviewCase.id.desc(),
            )
            .offset(offset)
            .limit(page_size)
        )
    ).all()

    if not raw_rows:
        return [], total

    scopes = await _batch_resolve_finding_scopes(db, [(f, rr) for _, f, rr in raw_rows])
    scoped_rows = [(rc, f, rr, scopes[f.id]) for rc, f, rr in raw_rows]
    dtos = await _batch_build_case_list_items(db, scoped_rows)
    return dtos, total


async def get_admin_review_cases_list(
    db: AsyncSession,
    *,
    organization_id: UUID | None = None,
    status_filter: str | None = None,
    unassigned_only: bool = False,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """
    Platform Admin non-financial case assignment metadata list.
    Excludes observed/expected/difference amounts, finding_summary, ledger details,
    internal reviewer notes, and evidence files to honor Platform Admin boundaries.
    """
    base_stmt = (
        select(ReviewCase, Finding, RuleRun)
        .join(Finding, ReviewCase.finding_id == Finding.id)
        .join(RuleRun, Finding.rule_run_id == RuleRun.id)
    )
    if organization_id is not None:
        base_stmt = base_stmt.where(ReviewCase.organization_id == organization_id)
    if status_filter:
        base_stmt = base_stmt.where(ReviewCase.status == status_filter)
    if unassigned_only:
        base_stmt = base_stmt.where(ReviewCase.assigned_reviewer_user_id.is_(None))

    total = int(
        (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()
    )
    offset = (page - 1) * page_size
    raw_rows = (
        await db.execute(
            base_stmt.order_by(ReviewCase.updated_at.desc(), ReviewCase.id.desc())
            .offset(offset)
            .limit(page_size)
        )
    ).all()
    if not raw_rows:
        return [], total

    scopes = await _batch_resolve_finding_scopes(db, [(f, rr) for _, f, rr in raw_rows])
    org_ids = {rc.organization_id for rc, _, _ in raw_rows}
    grant_ids = {rr.grant_id for _, _, rr in raw_rows}
    rev_ids = {rc.assigned_reviewer_user_id for rc, _, _ in raw_rows if rc.assigned_reviewer_user_id}

    org_names = dict(
        (
            await db.execute(select(Organization.id, Organization.name).where(Organization.id.in_(org_ids)))
        ).all()
    )
    grant_names = dict(
        (await db.execute(select(Grant.id, Grant.grant_name).where(Grant.id.in_(grant_ids)))).all()
    )
    rev_names = (
        dict(
            (await db.execute(select(User.id, User.display_name).where(User.id.in_(rev_ids)))).all()
        )
        if rev_ids
        else {}
    )

    items: list[dict[str, Any]] = []
    for rc, f, rr in raw_rows:
        scope = scopes[f.id]
        items.append(
            {
                "id": str(rc.id),
                "organization_id": str(rc.organization_id),
                "organization_name": org_names.get(rc.organization_id, "Organization"),
                "finding_id": str(f.id),
                "grant_id": str(rr.grant_id),
                "grant_name": grant_names.get(rr.grant_id, "Grant"),
                "rule_code": f.rule_code,
                "status": rc.status,
                "version": rc.version,
                "assigned_reviewer_user_id": (
                    str(rc.assigned_reviewer_user_id) if rc.assigned_reviewer_user_id else None
                ),
                "assigned_reviewer_name": (
                    rev_names.get(rc.assigned_reviewer_user_id)
                    if rc.assigned_reviewer_user_id
                    else None
                ),
                "requires_grant_or_org_scope": scope.requires_grant_or_org_scope,
                "project_ids": sorted(str(pid) for pid in scope.project_ids),
                "created_at": _format_dt(rc.created_at),
                "updated_at": _format_dt(rc.updated_at),
                "closed_at": _format_dt(rc.closed_at),
            }
        )
    return items, total
