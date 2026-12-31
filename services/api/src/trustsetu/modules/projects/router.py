"""
Projects router — TrustSetu360 × JANVISHWAS (Phase 6).

Routes:
  GET    /organizations/{org_id}/projects
  POST   /organizations/{org_id}/projects
  GET    /organizations/{org_id}/projects/{project_id}
  PATCH  /organizations/{org_id}/projects/{project_id}
  GET    /organizations/{org_id}/projects/{project_id}/allocations
"""

from __future__ import annotations

import logging
import math
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.database import get_db, set_rls_context
from trustsetu.core.errors import not_found, state_conflict, validation_error
from trustsetu.core.permissions import (
    authorize_org_financial_read,
    authorize_org_financial_write,
)
from trustsetu.models.evidence import DocumentVersion
from trustsetu.models.finance import BudgetAllocation, Grant, Project, ProjectMilestone
from trustsetu.models.identity import User
from trustsetu.modules.accounting.calculations import ZERO, format_money_str, to_decimal_money
from trustsetu.modules.auth.router import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Projects"])

ALLOWED_PROJECT_STATUSES = {"planned", "active", "completed", "suspended", "closed"}
ALLOWED_PROJECT_TRANSITIONS: dict[str, set[str]] = {
    "planned": {"planned", "active", "suspended", "closed"},
    "active": {"active", "completed", "suspended", "closed"},
    "suspended": {"suspended", "active", "completed", "closed"},
    "completed": {"completed", "closed"},
    "closed": {"closed"},
}


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class CreateProjectRequest(BaseModel):
    name: str
    sector: str
    operational_area: str | None = None
    objectives: str | None = None
    description: str | None = None
    start_date: date
    end_date: date | None = None
    status: str = "planned"

    @field_validator("name", "sector")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Field must not be blank.")
        return v.strip()

    @field_validator("status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        if v not in {"planned", "active"}:
            raise ValueError("Initial project status must be 'planned' or 'active'.")
        return v


class UpdateProjectRequest(BaseModel):
    name: str | None = None
    sector: str | None = None
    operational_area: str | None = None
    objectives: str | None = None
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: str | None = None

    @field_validator("name", "sector")
    @classmethod
    def _nonempty_optional(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            raise ValueError("Field must not be blank.")
        return v.strip() if v is not None else None

    @field_validator("status")
    @classmethod
    def _valid_status_optional(cls, v: str | None) -> str | None:
        if v is not None and v not in ALLOWED_PROJECT_STATUSES:
            raise ValueError(
                f"Status must be one of: {', '.join(sorted(ALLOWED_PROJECT_STATUSES))}"
            )
        return v


def _project_response(
    project: Project,
    *,
    total_allocated: Decimal = ZERO,
    grant_count: int = 0,
) -> dict[str, Any]:
    return {
        "id": str(project.id),
        "organization_id": str(project.organization_id),
        "name": project.name,
        "sector": project.sector,
        "operational_area": project.operational_area,
        "objectives": project.objectives,
        "description": project.description,
        "start_date": project.start_date.isoformat(),
        "end_date": project.end_date.isoformat() if project.end_date else None,
        "status": project.status,
        "total_allocated": format_money_str(total_allocated),
        "grant_count": grant_count,
        "currency": "INR",
        "created_by": str(project.created_by),
        "created_at": project.created_at.isoformat(),
        "updated_at": project.updated_at.isoformat(),
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/organizations/{org_id}/projects", status_code=200)
async def list_projects(
    org_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    search: str | None = Query(default=None, max_length=200),
    status: str | None = Query(default=None, max_length=30),
    sector: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """List projects for an organization with search, filtering, and pagination."""
    request_id = getattr(request.state, "request_id", "unknown")
    _, role, assignments = await authorize_org_financial_read(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    query = select(Project).where(Project.organization_id == org_id)

    # Scoped reviewer filtering
    if role == "REVIEWER" and not any(a.scope_type == "organization" for a in assignments):
        assigned_project_ids = {a.project_id for a in assignments if a.scope_type == "project" and a.project_id}
        assigned_grant_ids = {a.grant_id for a in assignments if a.scope_type == "grant" and a.grant_id}
        if assigned_grant_ids:
            alloc_proj_rows = (
                await db.execute(
                    select(BudgetAllocation.project_id).where(
                        BudgetAllocation.organization_id == org_id,
                        BudgetAllocation.grant_id.in_(assigned_grant_ids),
                    )
                )
            ).scalars().all()
            assigned_project_ids.update(alloc_proj_rows)
        if not assigned_project_ids:
            return {
                "data": [],
                "meta": {"page": page, "page_size": page_size, "total": 0, "total_pages": 0},
                "request_id": request_id,
            }
        query = query.where(Project.id.in_(assigned_project_ids))

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Project.name.ilike(term),
                Project.sector.ilike(term),
                Project.operational_area.ilike(term),
                Project.description.ilike(term),
            )
        )
    if status and status.strip():
        query = query.where(Project.status == status.strip())
    if sector and sector.strip():
        query = query.where(Project.sector.ilike(f"%{sector.strip()}%"))

    total = int(
        (await db.execute(select(func.count()).select_from(query.subquery()))).scalar_one()
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0

    rows = (
        await db.execute(
            query.order_by(Project.start_date.desc(), Project.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    proj_ids = [p.id for p in rows]
    alloc_summary: dict[UUID, tuple[Decimal, int]] = {}
    if proj_ids:
        sum_rows = (
            await db.execute(
                select(
                    BudgetAllocation.project_id,
                    func.coalesce(func.sum(BudgetAllocation.allocated_amount), ZERO),
                    func.count(func.distinct(BudgetAllocation.grant_id)),
                )
                .where(
                    BudgetAllocation.organization_id == org_id,
                    BudgetAllocation.project_id.in_(proj_ids),
                    BudgetAllocation.is_current.is_(True),
                )
                .group_by(BudgetAllocation.project_id)
            )
        ).all()
        alloc_summary = {r[0]: (to_decimal_money(r[1]), int(r[2])) for r in sum_rows}

    data = [
        _project_response(
            p,
            total_allocated=alloc_summary.get(p.id, (ZERO, 0))[0],
            grant_count=alloc_summary.get(p.id, (ZERO, 0))[1],
        )
        for p in rows
    ]

    return {
        "data": data,
        "meta": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        },
        "request_id": request_id,
    }


@router.post("/organizations/{org_id}/projects", status_code=201)
async def create_project(
    org_id: UUID,
    body: CreateProjectRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Create a project inside the authorized organization."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    if body.end_date is not None and body.end_date < body.start_date:
        raise validation_error(
            [{"field": "end_date", "code": "INVALID_DATE_RANGE", "message": "End date cannot be earlier than start date."}]
        )

    now = datetime.now(tz=UTC)
    project = Project(
        organization_id=org_id,
        name=body.name,
        sector=body.sector,
        operational_area=body.operational_area.strip() if body.operational_area else None,
        objectives=body.objectives.strip() if body.objectives else None,
        description=body.description.strip() if body.description else None,
        start_date=body.start_date,
        end_date=body.end_date,
        status=body.status,
        created_by=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(project)
    await db.flush()

    await record_audit_event(
        db,
        event_type="project.created",
        entity_type="project",
        entity_id=project.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={
            "name": project.name,
            "sector": project.sector,
            "status": project.status,
            "start_date": project.start_date.isoformat(),
        },
        request_id=request_id,
    )
    await db.commit()

    return {"data": _project_response(project), "request_id": request_id}


@router.get("/organizations/{org_id}/projects/{project_id}", status_code=200)
async def get_project(
    org_id: UUID,
    project_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Retrieve a project and its current budget allocations across grants."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_read(db, current_user.id, org_id, project_id=project_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    project = (
        await db.execute(
            select(Project).where(Project.id == project_id, Project.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if project is None:
        raise not_found("Project")

    alloc_rows = (
        await db.execute(
            select(BudgetAllocation, Grant.grant_name)
            .join(Grant, Grant.id == BudgetAllocation.grant_id)
            .where(
                BudgetAllocation.organization_id == org_id,
                BudgetAllocation.project_id == project_id,
                BudgetAllocation.is_current.is_(True),
            )
            .order_by(Grant.grant_name, BudgetAllocation.category)
        )
    ).all()

    total_allocated = sum((to_decimal_money(a.allocated_amount) for a, _ in alloc_rows), ZERO)
    distinct_grants = {a.grant_id for a, _ in alloc_rows}

    allocations_payload = [
        {
            "id": str(a.id),
            "grant_id": str(a.grant_id),
            "grant_name": grant_name,
            "category": a.category,
            "allocated_amount": format_money_str(to_decimal_money(a.allocated_amount)),
            "effective_date": a.effective_date.isoformat(),
            "revision_number": a.revision_number,
            "is_current": a.is_current,
            "created_at": a.created_at.isoformat(),
        }
        for a, grant_name in alloc_rows
    ]

    result = _project_response(
        project,
        total_allocated=total_allocated,
        grant_count=len(distinct_grants),
    )
    result["allocations"] = allocations_payload

    return {"data": result, "request_id": request_id}


@router.patch("/organizations/{org_id}/projects/{project_id}", status_code=200)
async def update_project(
    org_id: UUID,
    project_id: UUID,
    body: UpdateProjectRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    """Update permitted project fields and lifecycle status."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    project = (
        await db.execute(
            select(Project).where(Project.id == project_id, Project.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if project is None:
        raise not_found("Project")

    new_start = body.start_date if body.start_date is not None else project.start_date
    new_end = body.end_date if body.end_date is not None else project.end_date
    if new_end is not None and new_end < new_start:
        raise validation_error(
            [{"field": "end_date", "code": "INVALID_DATE_RANGE", "message": "End date cannot be earlier than start date."}]
        )

    if body.status is not None:
        allowed_next = ALLOWED_PROJECT_TRANSITIONS.get(project.status, set())
        if body.status not in allowed_next:
            raise state_conflict(
                f"Cannot transition project status from '{project.status}' to '{body.status}'."
            )

    changes: dict[str, Any] = {}
    if body.name is not None and body.name != project.name:
        changes["name"] = {"from": project.name, "to": body.name}
        project.name = body.name
    if body.sector is not None and body.sector != project.sector:
        changes["sector"] = {"from": project.sector, "to": body.sector}
        project.sector = body.sector
    if body.operational_area is not None:
        changes["operational_area"] = True
        project.operational_area = body.operational_area.strip() or None
    if body.objectives is not None:
        changes["objectives"] = True
        project.objectives = body.objectives.strip() or None
    if body.description is not None:
        changes["description"] = True
        project.description = body.description.strip() or None
    if body.start_date is not None and body.start_date != project.start_date:
        changes["start_date"] = {"from": project.start_date.isoformat(), "to": body.start_date.isoformat()}
        project.start_date = body.start_date
    if body.end_date is not None and body.end_date != project.end_date:
        changes["end_date"] = {
            "from": project.end_date.isoformat() if project.end_date else None,
            "to": body.end_date.isoformat(),
        }
        project.end_date = body.end_date
    if body.status is not None and body.status != project.status:
        changes["status"] = {"from": project.status, "to": body.status}
        project.status = body.status

    project.updated_at = datetime.now(tz=UTC)
    db.add(project)

    await record_audit_event(
        db,
        event_type="project.updated",
        entity_type="project",
        entity_id=project.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary=changes or {"updated": True},
        request_id=request_id,
    )
    await db.commit()

    alloc_row = (
        await db.execute(
            select(
                func.coalesce(func.sum(BudgetAllocation.allocated_amount), ZERO),
                func.count(func.distinct(BudgetAllocation.grant_id)),
            ).where(
                BudgetAllocation.organization_id == org_id,
                BudgetAllocation.project_id == project.id,
                BudgetAllocation.is_current.is_(True),
            )
        )
    ).one()

    return {
        "data": _project_response(
            project,
            total_allocated=to_decimal_money(alloc_row[0]),
            grant_count=int(alloc_row[1]),
        ),
        "request_id": request_id,
    }


@router.get("/organizations/{org_id}/projects/{project_id}/allocations", status_code=200)
async def list_project_allocations(
    org_id: UUID,
    project_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    include_history: bool = Query(default=False),
) -> dict[str, Any]:
    """List budget allocations associated with a specific project."""
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_read(db, current_user.id, org_id, project_id=project_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    project = (
        await db.execute(
            select(Project).where(Project.id == project_id, Project.organization_id == org_id)
        )
    ).scalar_one_or_none()
    if project is None:
        raise not_found("Project")

    stmt = (
        select(BudgetAllocation, Grant.grant_name)
        .join(Grant, Grant.id == BudgetAllocation.grant_id)
        .where(
            BudgetAllocation.organization_id == org_id,
            BudgetAllocation.project_id == project_id,
        )
    )
    if not include_history:
        stmt = stmt.where(BudgetAllocation.is_current.is_(True))

    rows = (
        await db.execute(
            stmt.order_by(Grant.grant_name, BudgetAllocation.category, BudgetAllocation.revision_number.desc())
        )
    ).all()

    data = [
        {
            "id": str(a.id),
            "organization_id": str(a.organization_id),
            "grant_id": str(a.grant_id),
            "grant_name": grant_name,
            "project_id": str(a.project_id),
            "category": a.category,
            "allocated_amount": format_money_str(to_decimal_money(a.allocated_amount)),
            "effective_date": a.effective_date.isoformat(),
            "notes": a.notes,
            "revision_number": a.revision_number,
            "supersedes_allocation_id": str(a.supersedes_allocation_id) if a.supersedes_allocation_id else None,
            "is_current": a.is_current,
            "created_at": a.created_at.isoformat(),
        }
        for a, grant_name in rows
    ]
    current_total = sum(
        (to_decimal_money(a.allocated_amount) for a, _ in rows if a.is_current),
        ZERO,
    )

    return {
        "data": data,
        "summary": {
            "total_allocated": format_money_str(current_total),
            "currency": "INR",
        },
        "request_id": request_id,
    }


# ---------------------------------------------------------------------------
# P1 Project Milestones (US-17 / FR-05.6)
# ---------------------------------------------------------------------------

ALLOWED_MILESTONE_STATUSES = {"planned", "in_progress", "completed", "delayed", "cancelled"}
ALLOWED_MILESTONE_SOURCES = {"NGO_SUBMITTED", "NOT_ASSESSED"}


class CreateMilestoneRequest(BaseModel):
    title: str
    description: str | None = None
    planned_date: date
    actual_date: date | None = None
    status: str = "planned"
    progress_percent: int = 0
    progress_source_status: str = "NGO_SUBMITTED"
    evidence_document_version_id: UUID | None = None

    @field_validator("title")
    @classmethod
    def _nonempty_title(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title must not be blank.")
        return v.strip()

    @field_validator("status")
    @classmethod
    def _valid_m_status(cls, v: str) -> str:
        if v not in ALLOWED_MILESTONE_STATUSES:
            raise ValueError(f"status must be one of {sorted(ALLOWED_MILESTONE_STATUSES)}")
        return v

    @field_validator("progress_percent")
    @classmethod
    def _valid_progress(cls, v: int) -> int:
        if v < 0 or v > 100:
            raise ValueError("progress_percent must be between 0 and 100.")
        return v

    @field_validator("progress_source_status")
    @classmethod
    def _valid_source_status(cls, v: str) -> str:
        if v not in ALLOWED_MILESTONE_SOURCES:
            raise ValueError("NGO milestone submission must use NGO_SUBMITTED or NOT_ASSESSED.")
        return v


class UpdateMilestoneRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    planned_date: date | None = None
    actual_date: date | None = None
    status: str | None = None
    progress_percent: int | None = None
    evidence_document_version_id: UUID | None = None


def _milestone_dto(m: ProjectMilestone) -> dict[str, Any]:
    return {
        "id": str(m.id),
        "organization_id": str(m.organization_id),
        "project_id": str(m.project_id),
        "title": m.title,
        "description": m.description,
        "planned_date": m.planned_date.isoformat(),
        "actual_date": m.actual_date.isoformat() if m.actual_date else None,
        "status": m.status,
        "progress_percent": m.progress_percent,
        "progress_source_status": m.progress_source_status,
        "evidence_document_version_id": str(m.evidence_document_version_id) if m.evidence_document_version_id else None,
        "responsible_actor_id": str(m.responsible_actor_id) if m.responsible_actor_id else None,
        "created_at": m.created_at.isoformat(),
        "updated_at": m.updated_at.isoformat(),
    }


@router.get("/organizations/{org_id}/projects/{project_id}/milestones", status_code=200)
async def list_project_milestones(
    org_id: UUID,
    project_id: UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_read(db, current_user.id, org_id, project_id=project_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    project = (
        await db.execute(select(Project).where(Project.id == project_id, Project.organization_id == org_id))
    ).scalar_one_or_none()
    if project is None:
        raise not_found("Project")

    rows = (
        await db.execute(
            select(ProjectMilestone)
            .where(ProjectMilestone.organization_id == org_id, ProjectMilestone.project_id == project_id)
            .order_by(ProjectMilestone.planned_date.asc(), ProjectMilestone.created_at.asc())
        )
    ).scalars().all()
    return {"data": [_milestone_dto(m) for m in rows], "request_id": request_id}


@router.post("/organizations/{org_id}/projects/{project_id}/milestones", status_code=201)
async def create_project_milestone(
    org_id: UUID,
    project_id: UUID,
    body: CreateMilestoneRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    import uuid as _uuid

    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    project = (
        await db.execute(select(Project).where(Project.id == project_id, Project.organization_id == org_id))
    ).scalar_one_or_none()
    if project is None:
        raise not_found("Project")

    if body.evidence_document_version_id is not None:
        dv = (
            await db.execute(
                select(DocumentVersion).where(
                    DocumentVersion.id == body.evidence_document_version_id,
                    DocumentVersion.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if dv is None:
            raise validation_error([{"field": "evidence_document_version_id", "code": "NOT_FOUND", "message": "Evidence document version not found in this organization."}])

    now = datetime.now(tz=UTC)
    m = ProjectMilestone(
        id=_uuid.uuid4(),
        organization_id=org_id,
        project_id=project_id,
        title=body.title,
        description=body.description,
        planned_date=body.planned_date,
        actual_date=body.actual_date,
        status=body.status,
        progress_percent=body.progress_percent,
        progress_source_status=body.progress_source_status,
        evidence_document_version_id=body.evidence_document_version_id,
        responsible_actor_id=current_user.id,
        created_by=current_user.id,
        updated_by=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(m)
    await record_audit_event(
        db,
        event_type="project_milestone.created",
        entity_type="project_milestone",
        entity_id=m.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary={"project_id": str(project_id), "title": m.title, "status": m.status, "progress_percent": m.progress_percent},
        request_id=request_id,
    )
    await db.commit()
    return {"data": _milestone_dto(m), "request_id": request_id}


@router.patch("/organizations/{org_id}/projects/{project_id}/milestones/{milestone_id}", status_code=200)
async def update_project_milestone(
    org_id: UUID,
    project_id: UUID,
    milestone_id: UUID,
    body: UpdateMilestoneRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    request_id = getattr(request.state, "request_id", "unknown")
    await authorize_org_financial_write(db, current_user.id, org_id)
    await set_rls_context(db, str(current_user.id), str(org_id))

    m = (
        await db.execute(
            select(ProjectMilestone).where(
                ProjectMilestone.id == milestone_id,
                ProjectMilestone.project_id == project_id,
                ProjectMilestone.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if m is None:
        raise not_found("Project Milestone")

    changes: dict[str, Any] = {}
    if body.title is not None and body.title.strip():
        changes["title"] = {"from": m.title, "to": body.title.strip()}
        m.title = body.title.strip()
    if body.description is not None:
        m.description = body.description
    if body.planned_date is not None:
        m.planned_date = body.planned_date
    if body.actual_date is not None:
        m.actual_date = body.actual_date
    if body.status is not None:
        if body.status not in ALLOWED_MILESTONE_STATUSES:
            raise validation_error([{"field": "status", "code": "INVALID_STATUS", "message": "Invalid milestone status."}])
        changes["status"] = {"from": m.status, "to": body.status}
        m.status = body.status
    if body.progress_percent is not None:
        if body.progress_percent < 0 or body.progress_percent > 100:
            raise validation_error([{"field": "progress_percent", "code": "OUT_OF_RANGE", "message": "Progress must be 0..100."}])
        changes["progress_percent"] = {"from": m.progress_percent, "to": body.progress_percent}
        m.progress_percent = body.progress_percent
    if body.evidence_document_version_id is not None:
        dv = (
            await db.execute(
                select(DocumentVersion).where(
                    DocumentVersion.id == body.evidence_document_version_id,
                    DocumentVersion.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if dv is None:
            raise validation_error([{"field": "evidence_document_version_id", "code": "NOT_FOUND", "message": "Evidence document version not found in this organization."}])
        m.evidence_document_version_id = body.evidence_document_version_id

    m.updated_by = current_user.id
    m.updated_at = datetime.now(tz=UTC)
    await record_audit_event(
        db,
        event_type="project_milestone.updated",
        entity_type="project_milestone",
        entity_id=m.id,
        actor_user_id=current_user.id,
        organization_id=org_id,
        change_summary=changes or {"updated": True},
        request_id=request_id,
    )
    await db.commit()
    return {"data": _milestone_dto(m), "request_id": request_id}
