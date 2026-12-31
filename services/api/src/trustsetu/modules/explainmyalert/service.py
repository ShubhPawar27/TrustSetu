"""
ExplainMyAlert backend service (Phase 15.3).

Invariants:
- Reuses authoritative Finding/RuleRun inputs and GrantTrace input_fingerprint staleness.
- Never mutates historical findings, posted expenditures, or review cases.
- Re-checks tenant ownership and scoped record visibility; never exposes storage_key,
  signed download URLs, or internal reviewer working notes ('note' events).
- Persists immutable versioned explanations in `finding_explanations` with idempotent reuse
  when (context_fingerprint, template_version, language) match.
- Optional LLM usage defaults to DISABLED and fails closed to verified deterministic templates.
"""
from __future__ import annotations

import logging
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.audit import record_audit_event
from trustsetu.core.config import get_settings
from trustsetu.core.errors import AppError, not_found
from trustsetu.core.object_storage import get_object_storage
from trustsetu.models.evidence import Document, DocumentVersion, EvidenceLink, SourceRecord
from trustsetu.models.explainmyalert import FindingExplanation
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
    ReportedBalance,
)
from trustsetu.models.proofextract import DocumentExtraction
from trustsetu.models.review_publication import Finding, FindingRecord, RuleRun
from trustsetu.modules.accounting.calculations import get_grant_financial_summary
from trustsetu.modules.ai_governance.policy import assert_capability_allowed
from trustsetu.modules.ai_governance.telemetry import get_ai_telemetry
from trustsetu.modules.explainmyalert.ml_bridge import get_explanation_ml_module
from trustsetu.modules.explainmyalert.schemas import (
    ExplainValidationRequest,
    ExplanationVersionMetaDto,
    FindingExplanationDto,
    InvalidInputExplanationDto,
)
from trustsetu.modules.reconciliation.fingerprints import compute_input_fingerprint
from trustsetu.modules.reconciliation.input_snapshot import build_input_snapshot
from trustsetu.modules.reconciliation.registry import RULESET_VERSION

logger = logging.getLogger(__name__)

_RATE_WINDOW_SECONDS = 600.0
_EXPLAIN_TIMESTAMPS: dict[UUID, list[float]] = defaultdict(list)


def reset_explain_rate_limiter() -> None:
    _EXPLAIN_TIMESTAMPS.clear()


def _enforce_explain_rate_limit(organization_id: UUID) -> None:
    settings = get_settings()
    now = time.monotonic()
    cutoff = now - _RATE_WINDOW_SECONDS
    recent = [ts for ts in _EXPLAIN_TIMESTAMPS[organization_id] if ts > cutoff]
    if len(recent) >= settings.EXPLAINMYALERT_MAX_REQUESTS_PER_10_MIN:
        _EXPLAIN_TIMESTAMPS[organization_id] = recent
        raise AppError(
            status_code=429,
            code="RATE_LIMIT_EXCEEDED",
            message="ExplainMyAlert rate limit exceeded for this organization.",
        )
    recent.append(now)
    _EXPLAIN_TIMESTAMPS[organization_id] = recent


def assert_explainmyalert_enabled() -> None:
    assert_capability_allowed(
        "explainmyalert_deterministic",
        data_classification="synthetic",
        settings_override=get_settings(),
    )


def _map_proofextract_state(extraction: DocumentExtraction | None) -> str:
    if extraction is None:
        return "not_run"
    if extraction.status == "confirmed":
        return "human_confirmed"
    if extraction.reviewed_fields:
        return "human_corrected"
    if extraction.status in ("suggested", "needs_manual_review"):
        return "unconfirmed_candidate"
    return "blocked_or_unavailable"


async def load_finding_scope(
    db: AsyncSession,
    organization_id: UUID,
    finding_id: UUID,
) -> tuple[Finding, RuleRun, Grant]:
    row = (
        await db.execute(
            select(Finding, RuleRun, Grant)
            .join(RuleRun, Finding.rule_run_id == RuleRun.id)
            .join(Grant, RuleRun.grant_id == Grant.id)
            .where(
                Finding.id == finding_id,
                Finding.organization_id == organization_id,
                Grant.organization_id == organization_id,
            )
        )
    ).first()
    if row is None:
        raise not_found("Finding")
    return row[0], row[1], row[2]


async def _assemble_authorized_context(
    db: AsyncSession,
    organization_id: UUID,
    finding: Finding,
    run: RuleRun,
    grant: Grant,
) -> tuple[Any, bool, str]:
    """Assemble scoped, exact-Decimal ExplanationContext + current staleness indicator."""
    ml_exp = get_explanation_ml_module()

    # Check live staleness vs historical RuleRun without modifying historical finding values
    is_stale = False
    stale_reason: str | None = None
    if run.status == "completed":
        snap = await build_input_snapshot(
            db,
            organization_id=organization_id,
            grant_id=grant.id,
            ruleset_version=RULESET_VERSION,
        )
        curr_fp = compute_input_fingerprint(snap.to_fingerprint_dict())
        is_stale = (run.input_fingerprint != curr_fp) or (run.ruleset_version != RULESET_VERSION)
        if is_stale:
            stale_reason = (
                "Underlying grant expenditures, allocations, evidence links, or reported balances "
                "changed after this reconciliation run completed."
            )

    # Current grant summary (explicitly labeled as current context note, distinct from historical)
    summary_obj = await get_grant_financial_summary(db, organization_id, grant)
    fin_dict = summary_obj.to_dict(currency=grant.currency)
    current_note = (
        f"Current live grant totals as of now: Award INR {fin_dict['award_amount']}, "
        f"Received INR {fin_dict['funds_received']}, "
        f"Recognized Expenditure INR {fin_dict['recognized_expenditure'] or 'Unavailable'}."
    )

    records = (
        await db.execute(
            select(FindingRecord).where(
                FindingRecord.finding_id == finding.id,
                FindingRecord.organization_id == organization_id,
            )
        )
    ).scalars().all()

    exp_ids = [r.expenditure_id for r in records if r.expenditure_id]
    alloc_ids = [r.budget_allocation_id for r in records if r.budget_allocation_id]
    rec_ids = [r.funding_receipt_id for r in records if r.funding_receipt_id]
    dv_ids = [r.document_version_id for r in records if r.document_version_id]

    calc_details = dict(finding.calculation_details or {})
    if calc_details.get("reported_balance_id"):
        try:
            rb_uuid = UUID(str(calc_details["reported_balance_id"]))
        except ValueError:
            rb_uuid = None
    else:
        rb_uuid = None

    exp_map: dict[UUID, Expenditure] = {}
    if exp_ids:
        for e in (
            await db.execute(
                select(Expenditure).where(
                    Expenditure.organization_id == organization_id,
                    Expenditure.id.in_(exp_ids),
                )
            )
        ).scalars().all():
            exp_map[e.id] = e

    alloc_map: dict[UUID, BudgetAllocation] = {}
    if alloc_ids:
        for a in (
            await db.execute(
                select(BudgetAllocation).where(
                    BudgetAllocation.organization_id == organization_id,
                    BudgetAllocation.id.in_(alloc_ids),
                )
            )
        ).scalars().all():
            alloc_map[a.id] = a

    rec_map: dict[UUID, FundingReceipt] = {}
    if rec_ids:
        for fr in (
            await db.execute(
                select(FundingReceipt).where(
                    FundingReceipt.organization_id == organization_id,
                    FundingReceipt.id.in_(rec_ids),
                )
            )
        ).scalars().all():
            rec_map[fr.id] = fr

    # Gather EvidenceLinks pointing to flagged expenditures OR direct finding document_versions
    linked_dv_ids: set[UUID] = set(dv_ids)
    if exp_ids:
        ev_links = (
            await db.execute(
                select(EvidenceLink.document_version_id).where(
                    EvidenceLink.organization_id == organization_id,
                    EvidenceLink.expenditure_id.in_(exp_ids),
                )
            )
        ).scalars().all()
        linked_dv_ids.update(ev_links)

    supporting_raw: list[dict[str, Any]] = []
    project_ids_set: set[str] = set()
    for r in records:
        if r.expenditure_id and r.expenditure_id in exp_map:
            e = exp_map[r.expenditure_id]
            project_ids_set.add(str(e.project_id))
            supporting_raw.append({
                "record_role": r.record_role,
                "record_type": "expenditure",
                "record_id": str(e.id),
                "transaction_reference": e.transaction_reference,
                "invoice_reference": e.invoice_reference,
                "category": e.category,
                "record_date": e.expense_date.isoformat() if e.expense_date else None,
                "amount_inr": f"{e.amount:.2f}",
                "status": e.status,
                "summary_label": f"{e.transaction_reference} ({e.category})",
                "navigate_path": f"/dashboard/{organization_id}/expenditures/{e.id}",
            })
        elif r.budget_allocation_id and r.budget_allocation_id in alloc_map:
            a = alloc_map[r.budget_allocation_id]
            project_ids_set.add(str(a.project_id))
            supporting_raw.append({
                "record_role": r.record_role,
                "record_type": "budget_allocation",
                "record_id": str(a.id),
                "category": a.category,
                "amount_inr": f"{a.allocated_amount:.2f}",
                "status": "current" if a.is_current else f"rev_{a.revision_number}",
                "summary_label": f"{a.category} (Rev {a.revision_number})",
                "navigate_path": f"/dashboard/{organization_id}/grants/{grant.id}",
            })
        elif r.funding_receipt_id and r.funding_receipt_id in rec_map:
            fr = rec_map[r.funding_receipt_id]
            supporting_raw.append({
                "record_role": r.record_role,
                "record_type": "funding_receipt",
                "record_id": str(fr.id),
                "transaction_reference": fr.reference_number,
                "record_date": fr.received_date.isoformat(),
                "amount_inr": f"{fr.amount:.2f}",
                "summary_label": f"Funding receipt {fr.reference_number or fr.id}",
                "navigate_path": f"/dashboard/{organization_id}/grants/{grant.id}",
            })

    rb_obj: ReportedBalance | None = None
    if rb_uuid is not None:
        rb_obj = (
            await db.execute(
                select(ReportedBalance).where(
                    ReportedBalance.id == rb_uuid,
                    ReportedBalance.organization_id == organization_id,
                    ReportedBalance.grant_id == grant.id,
                )
            )
        ).scalar_one_or_none()
        if rb_obj is not None:
            supporting_raw.append({
                "record_role": "subject",
                "record_type": "reported_balance",
                "record_id": str(rb_obj.id),
                "category": rb_obj.balance_type,
                "amount_inr": f"{rb_obj.reported_amount:.2f}",
                "summary_label": rb_obj.source_description or f"Reported {rb_obj.balance_type}",
                "navigate_path": f"/dashboard/{organization_id}/grants/{grant.id}",
            })

    # Batch load DocumentVersion + Document + latest ProofExtract run (never include storage_key)
    evidence_raw: list[dict[str, Any]] = []
    if linked_dv_ids:
        dv_rows = (
            await db.execute(
                select(DocumentVersion, Document.title)
                .join(Document, DocumentVersion.document_id == Document.id)
                .where(
                    DocumentVersion.organization_id == organization_id,
                    DocumentVersion.id.in_(list(linked_dv_ids)),
                )
            )
        ).all()

        ext_rows = (
            await db.execute(
                select(DocumentExtraction)
                .where(
                    DocumentExtraction.organization_id == organization_id,
                    DocumentExtraction.document_version_id.in_(list(linked_dv_ids)),
                )
                .order_by(DocumentExtraction.created_at.desc())
            )
        ).scalars().all()
        latest_ext_by_dv: dict[UUID, DocumentExtraction] = {}
        for ex in ext_rows:
            if ex.document_version_id not in latest_ext_by_dv:
                latest_ext_by_dv[ex.document_version_id] = ex

        for dv, doc_title in dv_rows:
            pe = latest_ext_by_dv.get(dv.id)
            pe_state = _map_proofextract_state(pe)
            evidence_raw.append({
                "document_version_id": str(dv.id),
                "document_id": str(dv.document_id),
                "document_title": doc_title,
                "original_filename": dv.original_filename,
                "version_number": dv.version_number,
                "processing_status": dv.processing_status,
                "scan_status": dv.scan_status,
                "sha256_checksum": dv.sha256_checksum,
                "proofextract_state": pe_state,
                "proofextract_extraction_id": str(pe.id) if pe else None,
                "proofextract_pipeline_version": pe.pipeline_version if pe else None,
                "proofextract_summary": (
                    f"ProofExtract {pe.status} ({len(pe.extracted_fields or [])} candidate fields)"
                    if pe
                    else None
                ),
            })

    # Optional same-org SourceRecords referenced for linked documents or grant context
    source_raw: list[dict[str, Any]] = []
    if linked_dv_ids:
        src_rows = (
            await db.execute(
                select(SourceRecord).where(
                    SourceRecord.organization_id == organization_id,
                    SourceRecord.document_version_id.in_(list(linked_dv_ids)),
                )
            )
        ).scalars().all()
        for src in src_rows:
            source_raw.append({
                "source_record_id": str(src.id),
                "source_name": src.source_name,
                "source_type": src.source_type,
                "source_status": src.source_status,
                "observation_date": src.observed_at.date().isoformat() if src.observed_at else None,
            })

    # Check object storage health safely for RULE-04 availability semantics
    storage_unavailable = False
    if finding.rule_code == "RULE-04":
        try:
            storage_unavailable = not get_object_storage().health_check()
        except Exception:
            storage_unavailable = True

    grant_snapshot_for_rule05: dict[str, Any] | None = None
    if finding.rule_code == "RULE-05":
        grant_snapshot_for_rule05 = {
            "award_amount": fin_dict.get("award_amount"),
            "funds_received": fin_dict.get("funds_received"),
            "recognized_expenditure": fin_dict.get("recognized_expenditure"),
            "remaining_award": fin_dict.get("remaining_award"),
            "remaining_received_funds": fin_dict.get("remaining_received_funds"),
            "undisbursed_award": fin_dict.get("undisbursed_award"),
        }

    ctx = ml_exp.build_explanation_context(
        finding_id=str(finding.id),
        organization_id=str(organization_id),
        grant_id=str(grant.id),
        grant_name=grant.grant_name,
        project_ids=sorted(project_ids_set),
        rule_code=finding.rule_code,
        rule_version=finding.rule_version,
        ruleset_version=run.ruleset_version,
        reconciliation_run_id=str(run.id),
        evaluation_timestamp=(run.completed_at or run.started_at).isoformat(),
        reporting_period_start=(
            rb_obj.reporting_period_start.isoformat()
            if rb_obj and rb_obj.reporting_period_start
            else (grant.start_date.isoformat() if grant.start_date else None)
        ),
        reporting_period_end=(
            rb_obj.reporting_period_end.isoformat()
            if rb_obj and rb_obj.reporting_period_end
            else (grant.end_date.isoformat() if grant.end_date else None)
        ),
        input_fingerprint=run.input_fingerprint,
        finding_fingerprint=finding.finding_fingerprint,
        historical_summary=finding.summary,
        observed_amount=f"{finding.observed_amount:.2f}" if finding.observed_amount is not None else None,
        expected_amount=f"{finding.expected_amount:.2f}" if finding.expected_amount is not None else None,
        difference_amount=f"{finding.difference_amount:.2f}" if finding.difference_amount is not None else None,
        calculation_details=calc_details,
        supporting_records_raw=supporting_raw,
        evidence_items_raw=evidence_raw,
        source_items_raw=source_raw,
        grant_financial_snapshot=grant_snapshot_for_rule05,
        is_stale=is_stale,
        stale_reason=stale_reason,
        current_financial_note=current_note,
        evidence_store_unavailable=storage_unavailable,
    )
    return ctx, is_stale, current_note


def _row_to_dto(
    row: FindingExplanation,
    *,
    grant_id: UUID,
    live_is_stale: bool,
    current_financial_note: str | None,
    reused: bool,
) -> FindingExplanationDto:
    payload = dict(row.explanation_payload or {})
    stale_warning = payload.get("stale_warning")
    if live_is_stale and not stale_warning:
        stale_warning = (
            "Historical Snapshot Warning: Grant ledger records changed after this reconciliation run. "
            "Historical calculation values remain preserved."
        )
    return FindingExplanationDto(
        id=str(row.id),
        explanation_id=str(row.id),
        finding_id=str(row.finding_id),
        organization_id=str(row.organization_id),
        grant_id=str(grant_id),
        version_number=row.version_number,
        context_fingerprint=row.context_fingerprint,
        rule_code=row.rule_code,
        rule_version=row.rule_version,
        ruleset_version=row.ruleset_version,
        generation_method=row.generation_method,
        explanation_version=str(payload.get("explanation_version") or "15.3.0"),
        template_version=row.template_version,
        prompt_version=row.prompt_version,
        language=row.language,
        summary=str(payload.get("summary") or ""),
        reason_for_finding=str(payload.get("reason_for_finding") or ""),
        financial_calculation=dict(payload.get("financial_calculation") or {}),
        supporting_records=list(payload.get("supporting_records") or []),
        evidence_references=list(payload.get("evidence_references") or []),
        source_references=list(payload.get("source_references") or []),
        limitations=list(payload.get("limitations") or []),
        suggested_review_questions=list(payload.get("suggested_review_questions") or []),
        citation_ids_used=list(row.citation_ids or []),
        evaluation_timestamp=str(payload.get("evaluation_timestamp") or ""),
        is_stale=live_is_stale,
        is_stale_at_generation=row.is_stale_at_generation,
        stale_warning=stale_warning,
        current_financial_note=current_financial_note,
        validation_status=row.validation_status,
        fallback_reason=row.fallback_reason,
        provider_name=row.provider_name,
        model_version=row.model_version,
        disclaimer=str(payload.get("disclaimer") or ""),
        reused=reused,
        created_at=row.created_at.isoformat(),
    )


async def get_or_generate_finding_explanation(
    db: AsyncSession,
    *,
    organization_id: UUID,
    finding_id: UUID,
    actor_id: UUID,
    language: str = "en",
    force_regenerate: bool = False,
    use_optional_llm: bool = False,
) -> FindingExplanationDto:
    assert_explainmyalert_enabled()
    _enforce_explain_rate_limit(organization_id)

    finding, run, grant = await load_finding_scope(db, organization_id, finding_id)
    ctx, live_is_stale, current_note = await _assemble_authorized_context(
        db, organization_id, finding, run, grant
    )

    ml_exp = get_explanation_ml_module()
    template_ver = str(ml_exp.TEMPLATE_VERSION)

    # Check idempotent reuse for same context_fingerprint + template_version + language
    if not force_regenerate and not use_optional_llm:
        existing = (
            await db.execute(
                select(FindingExplanation)
                .where(
                    FindingExplanation.organization_id == organization_id,
                    FindingExplanation.finding_id == finding_id,
                    FindingExplanation.context_fingerprint == ctx.context_fingerprint,
                    FindingExplanation.template_version == template_ver,
                    FindingExplanation.language == language,
                )
                .order_by(FindingExplanation.version_number.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return _row_to_dto(
                existing,
                grant_id=grant.id,
                live_is_stale=live_is_stale,
                current_financial_note=current_note,
                reused=True,
            )

    # Lock parent finding row cleanly to allocate sequential version_number safely
    await db.execute(
        select(Finding.id)
        .where(Finding.id == finding_id, Finding.organization_id == organization_id)
        .with_for_update()
    )
    max_ver = (
        await db.execute(
            select(func.coalesce(func.max(FindingExplanation.version_number), 0)).where(
                FindingExplanation.finding_id == finding_id,
                FindingExplanation.organization_id == organization_id,
            )
        )
    ).scalar_one()
    next_ver = int(max_ver) + 1

    settings = get_settings()
    provider = ml_exp.resolve_provider(
        ai_provider=settings.AI_PROVIDER,
        llm_enabled=settings.EXPLAINMYALERT_LLM_ENABLED,
        app_env=settings.APP_ENV,
        allow_in_production=settings.EXPLAINMYALERT_ALLOW_LLM_IN_PRODUCTION,
        privacy_approved=settings.AI_PROVIDER_PRIVACY_APPROVED,
        api_key=settings.AI_API_KEY,
        base_url=settings.AI_PROVIDER_BASE_URL,
        model_id=settings.AI_MODEL_ID,
        timeout_seconds=settings.AI_TIMEOUT_SECONDS,
    )
    t_em0 = time.perf_counter()
    engine = ml_exp.ExplainMyAlertEngine(provider=provider)
    exp_obj, _vreport = engine.explain(
        ctx,
        language=language,
        use_optional_llm=use_optional_llm,
    )
    get_ai_telemetry().record_execution(
        capability="explainmyalert",
        model_version=str(exp_obj.model_version or exp_obj.template_version),
        status="ok",
        latency_ms=(time.perf_counter() - t_em0) * 1000.0,
        fallback_reason=exp_obj.fallback_reason,
        validation_failed=exp_obj.validation_status != "passed",
    )

    now = datetime.now(UTC)
    row_id = uuid.uuid4()
    payload_dict = exp_obj.model_dump()
    payload_dict["explanation_id"] = str(row_id)

    row = FindingExplanation(
        id=row_id,
        organization_id=organization_id,
        finding_id=finding_id,
        version_number=next_ver,
        context_fingerprint=ctx.context_fingerprint,
        rule_code=exp_obj.rule_code,
        rule_version=exp_obj.rule_version,
        ruleset_version=exp_obj.ruleset_version,
        template_version=exp_obj.template_version,
        prompt_version=exp_obj.prompt_version,
        language=exp_obj.language,
        generation_method=exp_obj.generation_method,
        provider_name=exp_obj.provider_name,
        model_version=exp_obj.model_version,
        validation_status=exp_obj.validation_status,
        fallback_reason=exp_obj.fallback_reason,
        is_stale_at_generation=live_is_stale,
        explanation_payload=payload_dict,
        citation_ids=list(exp_obj.citation_ids_used),
        requested_by=actor_id,
        created_at=now,
    )
    db.add(row)

    event_type = (
        "explainmyalert.fallback_applied"
        if exp_obj.generation_method == "deterministic_fallback"
        else "explainmyalert.generated"
    )
    await record_audit_event(
        db,
        event_type=event_type,
        entity_type="finding_explanation",
        entity_id=row.id,
        actor_user_id=actor_id,
        organization_id=organization_id,
        change_summary={
            "finding_id": str(finding_id),
            "version_number": next_ver,
            "rule_code": exp_obj.rule_code,
            "template_version": exp_obj.template_version,
            "generation_method": exp_obj.generation_method,
            "validation_status": exp_obj.validation_status,
            "fallback_reason": exp_obj.fallback_reason,
        },
    )
    await db.commit()
    return _row_to_dto(
        row,
        grant_id=grant.id,
        live_is_stale=live_is_stale,
        current_financial_note=current_note,
        reused=False,
    )


async def list_finding_explanation_versions(
    db: AsyncSession,
    *,
    organization_id: UUID,
    finding_id: UUID,
) -> list[ExplanationVersionMetaDto]:
    assert_explainmyalert_enabled()
    rows = (
        await db.execute(
            select(FindingExplanation)
            .where(
                FindingExplanation.organization_id == organization_id,
                FindingExplanation.finding_id == finding_id,
            )
            .order_by(FindingExplanation.version_number.desc())
        )
    ).scalars().all()
    return [
        ExplanationVersionMetaDto(
            id=str(r.id),
            finding_id=str(r.finding_id),
            organization_id=str(r.organization_id),
            version_number=r.version_number,
            context_fingerprint=r.context_fingerprint,
            rule_code=r.rule_code,
            rule_version=r.rule_version,
            ruleset_version=r.ruleset_version,
            template_version=r.template_version,
            prompt_version=r.prompt_version,
            language=r.language,
            generation_method=r.generation_method,
            provider_name=r.provider_name,
            model_version=r.model_version,
            validation_status=r.validation_status,
            fallback_reason=r.fallback_reason,
            is_stale_at_generation=r.is_stale_at_generation,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]


def build_validation_explanation(payload: ExplainValidationRequest) -> InvalidInputExplanationDto:
    assert_explainmyalert_enabled()
    ml_exp = get_explanation_ml_module()
    res = ml_exp.explain_invalid_input(
        error_code=payload.error_code.strip(),
        message=payload.message.strip(),
        field_name=payload.field_name,
        source_row_number=payload.source_row_number,
    )
    return InvalidInputExplanationDto(**res.model_dump())
