"""Step 06 Full-Stack Backend Integration, Security, Notifications & Compliance Tests.

Runs strictly against isolated `trustsetu_full_pytest` (enforced by tests/conftest.py)
and cleans up transient test rows so Golden seeded state stays intact.
"""
from __future__ import annotations

import uuid
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.main import app
from trustsetu.models.evidence import SourceRecord
from trustsetu.models.finance import Grant
from trustsetu.models.review_publication import AuditEvent
from trustsetu.modules.disclosures.cache_invalidation import reset_public_snapshot_cache
from trustsetu.modules.integrations.policies.engine import reset_integration_rate_limiter

ORG1_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
ORG2_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
GRANT1_ID = uuid.UUID("aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa")
PROJECT1_ID = uuid.UUID("c1111111-1111-1111-1111-111111111111")
SEEDED_CRED = "DemoPassword123!"

ADMIN_EMAIL = "platform@trustsetu.org"
NGO1_ADMIN_EMAIL = "admin@communitywater.org"
NGO1_FIN_EMAIL = "finance@communitywater.org"
REVIEWER_EMAIL = "reviewer@audit.gov.in"
MODERATOR_EMAIL = "moderator@janvishwas.org"


async def _login_client(email: str) -> tuple[AsyncClient, str]:
    client = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": SEEDED_CRED})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    session_cookie = res.cookies.get("ts360_session")
    assert session_cookie
    client.cookies.set("ts360_session", session_cookie)
    csrf = res.headers.get("X-CSRF-Token") or res.headers.get("x-csrf-token") or ""
    return client, csrf


async def _cleanup_step06_transient(
    *,
    notif_ids: list[uuid.UUID] | None = None,
    snapshot_ids: list[uuid.UUID] | None = None,
    milestone_ids: list[uuid.UUID] | None = None,
) -> None:
    async with AsyncSessionLocal() as db:
        await db.execute(text("SET LOCAL session_replication_role = 'replica'"))
        if notif_ids:
            await db.execute(
                text("DELETE FROM notification_outbox WHERE id = ANY(:ids)"),
                {"ids": notif_ids},
            )
        if snapshot_ids:
            await db.execute(
                text("DELETE FROM public_snapshot_items WHERE snapshot_id = ANY(:ids)"),
                {"ids": snapshot_ids},
            )
            await db.execute(
                text("DELETE FROM public_snapshots WHERE id = ANY(:ids)"),
                {"ids": snapshot_ids},
            )
        if milestone_ids:
            await db.execute(
                text("DELETE FROM project_milestones WHERE id = ANY(:ids)"),
                {"ids": milestone_ids},
            )
        await db.commit()


@pytest.mark.asyncio
async def test_step06_admin_summary_and_ai_ops_readiness() -> None:
    """Verify /admin/summary, /admin/metrics, and enhanced /admin/ai-ops/overview contracts & RBAC."""
    anon = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    assert (await anon.get("/api/v1/admin/summary")).status_code == 401
    await anon.aclose()

    ngo_c, _ = await _login_client(NGO1_ADMIN_EMAIL)
    try:
        assert (await ngo_c.get("/api/v1/admin/summary")).status_code == 403
    finally:
        await ngo_c.aclose()

    rev_c, _ = await _login_client(REVIEWER_EMAIL)
    try:
        assert (await rev_c.get("/api/v1/admin/summary")).status_code == 403
    finally:
        await rev_c.aclose()

    adm_c, adm_csrf = await _login_client(ADMIN_EMAIL)
    try:
        r_sum = await adm_c.get("/api/v1/admin/summary")
        assert r_sum.status_code == 200, r_sum.text
        body: dict[str, Any] = r_sum.json()["data"]
        assert body["users"]["total"] >= 5
        assert body["organizations"]["total"] >= 2
        assert "recognized_expenditure" not in str(body)
        assert "award_amount" not in str(body)
        assert body["public_disclosures"]["published"] >= 1

        r_met = await adm_c.get("/api/v1/admin/metrics")
        assert r_met.status_code == 200

        r_ai = await adm_c.get("/api/v1/admin/ai-ops/overview")
        assert r_ai.status_code == 200
        ai_data = r_ai.json()["data"]
        assert ai_data["production_ai_verdict"] == "NO-GO"
        assert ai_data["provider_readiness"]["explainmyalert"]["status"] == "disabled"
        assert ai_data["provider_readiness"]["askjanvishwas"]["status"] == "disabled"
        if ai_data["anomalylab_evaluation"] is not None:
            assert ai_data["anomalylab_evaluation"]["mode"] == "offline_research_only"
            assert ai_data["anomalylab_evaluation"]["experiment_id"] == "exp_15_5_001"

        # AskJANVISHWAS ONNX SHA-256 verification now hashes both cached ONNX models
        r_ver = await adm_c.post(
            "/api/v1/admin/ai-ops/models/askjanvishwas_hybrid/verify",
            json={"version": "15.4.0"},
            headers={"X-CSRF-Token": adm_csrf},
        )
        assert r_ver.status_code == 200
        ver_data = r_ver.json()["data"]
        assert ver_data["valid"] is True
        assert ver_data["verified"] == 2
    finally:
        await adm_c.aclose()


@pytest.mark.asyncio
async def test_step06_compliance_readiness_and_isolation() -> None:
    """Verify PostgreSQL compliance-readiness endpoint and strict cross-tenant isolation."""
    anon = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    assert (await anon.get(f"/api/v1/organizations/{ORG1_ID}/compliance-readiness")).status_code == 401
    await anon.aclose()

    ngo1_c, _ = await _login_client(NGO1_FIN_EMAIL)
    try:
        r_ok = await ngo1_c.get(f"/api/v1/organizations/{ORG1_ID}/compliance-readiness")
        assert r_ok.status_code == 200, r_ok.text
        data = r_ok.json()["data"]
        assert data["organization_id"] == str(ORG1_ID)
        assert len(data["checks"]) == 6
        assert "not a legal" in data["disclaimer"].lower()
        assert {c["key"] for c in data["checks"]} >= {
            "registration_identity",
            "evidence_hygiene",
            "granttrace_reconciliation",
            "milestone_timeliness",
            "review_clarifications",
            "public_disclosure",
        }
        # Tenant isolation: NGO 1 cannot read NGO 2 readiness (404 concealment)
        assert (await ngo1_c.get(f"/api/v1/organizations/{ORG2_ID}/compliance-readiness")).status_code == 404
    finally:
        await ngo1_c.aclose()

    rev_c, _ = await _login_client(REVIEWER_EMAIL)
    try:
        r_rev = await rev_c.get(f"/api/v1/organizations/{ORG1_ID}/compliance-readiness")
        assert r_rev.status_code == 200
        assert (await rev_c.get(f"/api/v1/organizations/{ORG2_ID}/compliance-readiness")).status_code == 404
    finally:
        await rev_c.aclose()

    adm_c, _ = await _login_client(ADMIN_EMAIL)
    try:
        assert (await adm_c.get(f"/api/v1/organizations/{ORG1_ID}/compliance-readiness")).status_code == 404
    finally:
        await adm_c.aclose()


@pytest.mark.asyncio
async def test_step06_notifications_workflow_read_retry_and_isolation() -> None:
    """Verify NotificationOutbox org read-tracking, admin retry, disclosure events, and RLS."""
    reset_integration_rate_limiter()
    reset_public_snapshot_cache()
    created_notifs: list[uuid.UUID] = []
    created_snaps: list[uuid.UUID] = []

    adm_c, adm_csrf = await _login_client(ADMIN_EMAIL)
    ngo1_c, ngo1_csrf = await _login_client(NGO1_ADMIN_EMAIL)
    mod_c, mod_csrf = await _login_client(MODERATOR_EMAIL)
    rev_c, _ = await _login_client(REVIEWER_EMAIL)

    try:
        # 1. Admin dispatches SMS (fail-closed blocked_disabled) and retries without fake delivery
        sms_key = f"step06-sms-{uuid.uuid4()}"
        r_sms = await adm_c.post(
            "/api/v1/admin/integrations/notifications/dispatch",
            json={
                "channel_type": "sms",
                "recipient": "+919999900001",
                "subject": "Step 06 SMS Probe",
                "event_type": "system_probe",
                "payload_summary": "SMS policy probe",
                "idempotency_key": sms_key,
            },
            headers={"X-CSRF-Token": adm_csrf},
        )
        assert r_sms.status_code == 201, r_sms.text
        sms_id = uuid.UUID(r_sms.json()["data"]["id"])
        created_notifs.append(sms_id)
        assert r_sms.json()["data"]["status"] == "blocked_disabled"

        r_retry = await adm_c.post(
            f"/api/v1/admin/integrations/notifications/{sms_id}/retry",
            json={},
            headers={"X-CSRF-Token": adm_csrf},
        )
        assert r_retry.status_code == 200
        assert r_retry.json()["data"]["status"] == "blocked_disabled"
        assert r_retry.json()["data"]["attempts"] == 1

        r_adm_list = await adm_c.get("/api/v1/admin/notifications")
        assert r_adm_list.status_code == 200
        assert any(n["id"] == str(sms_id) for n in r_adm_list.json()["data"])

        # 2. NGO Admin creates, populates, submits disclosure, Moderator returns it -> triggers NotificationOutbox
        async with AsyncSessionLocal() as db:
            src_row = (
                await db.execute(
                    select(SourceRecord).where(SourceRecord.organization_id == ORG1_ID).limit(1)
                )
            ).scalar_one()
            grant_row = (
                await db.execute(select(Grant).where(Grant.id == GRANT1_ID))
            ).scalar_one()
            src_id = str(src_row.id)
            award_str = f"{grant_row.award_amount:.2f}"

        r_draft = await ngo1_c.post(
            f"/api/v1/organizations/{ORG1_ID}/disclosures",
            json={
                "public_name": "Community Water Access Initiative",
                "public_state": "Maharashtra",
                "public_district": "Amravati",
                "public_sector": "Rural Water & Sanitation",
                "public_description": "Step 06 disclosure notification verification.",
                "reporting_period_start": "2026-04-01",
                "reporting_period_end": "2027-03-31",
            },
            headers={"X-CSRF-Token": ngo1_csrf},
        )
        assert r_draft.status_code == 201, r_draft.text
        snap_id = uuid.UUID(r_draft.json()["data"]["id"])
        created_snaps.append(snap_id)

        r_item = await ngo1_c.post(
            f"/api/v1/organizations/{ORG1_ID}/disclosures/{snap_id}/items",
            json={
                "item_type": "funding_award",
                "label": "Golden Grant Award",
                "amount_value": award_str,
                "currency": "INR",
                "source_record_id": src_id,
                "public_source_name": "NGO Annual Audited Filing",
                "public_source_status": "NGO_SUBMITTED",
            },
            headers={"X-CSRF-Token": ngo1_csrf},
        )
        assert r_item.status_code == 201, r_item.text

        r_sub = await ngo1_c.post(
            f"/api/v1/organizations/{ORG1_ID}/disclosures/{snap_id}/submit",
            json={"confirm": True},
            headers={"X-CSRF-Token": ngo1_csrf},
        )
        assert r_sub.status_code == 200, r_sub.text

        r_ret = await mod_c.post(
            f"/api/v1/moderation/disclosures/{snap_id}/return",
            json={"reason": "Step 06 integration verification return test."},
            headers={"X-CSRF-Token": mod_csrf},
        )
        assert r_ret.status_code == 200, r_ret.text

        # Check Org notifications
        r_org_notifs = await ngo1_c.get(f"/api/v1/organizations/{ORG1_ID}/notifications")
        assert r_org_notifs.status_code == 200
        org_notifs = r_org_notifs.json()["data"]
        for item in org_notifs:
            created_notifs.append(uuid.UUID(item["id"]))

        events = {n["event_type"]: n for n in org_notifs}
        assert "disclosure_submitted" in events
        assert "disclosure_returned" in events
        ret_notif_id = events["disclosure_returned"]["id"]
        assert events["disclosure_returned"]["read_at"] is None

        # Mark read & persist
        r_read = await ngo1_c.post(
            f"/api/v1/organizations/{ORG1_ID}/notifications/{ret_notif_id}/read",
            json={},
            headers={"X-CSRF-Token": ngo1_csrf},
        )
        assert r_read.status_code == 200
        assert r_read.json()["data"]["read_at"] is not None

        # Reviewer denied on NGO org notifications (403); Org 2 / Admin concealed (404)
        assert (await rev_c.get(f"/api/v1/organizations/{ORG1_ID}/notifications")).status_code == 403
        assert (await ngo1_c.get(f"/api/v1/organizations/{ORG2_ID}/notifications")).status_code == 404
        assert (await adm_c.get(f"/api/v1/organizations/{ORG1_ID}/notifications")).status_code == 404

        # Verify audit event persisted
        async with AsyncSessionLocal() as db:
            aud = (
                await db.execute(
                    select(AuditEvent).where(
                        AuditEvent.organization_id == ORG1_ID,
                        AuditEvent.event_type == "notification.read",
                        AuditEvent.entity_id == uuid.UUID(ret_notif_id),
                    )
                )
            ).scalar_one_or_none()
            assert aud is not None
    finally:
        await adm_c.aclose()
        await ngo1_c.aclose()
        await mod_c.aclose()
        await rev_c.aclose()
        await _cleanup_step06_transient(notif_ids=created_notifs, snapshot_ids=created_snaps)


@pytest.mark.asyncio
async def test_step06_explain_validation_milestones_and_json_exports() -> None:
    """Verify ExplainMyAlert validation guidance, milestone PATCH progress, and JSON/CSV exports."""
    created_milestones: list[uuid.UUID] = []
    ngo_c, ngo_csrf = await _login_client(NGO1_FIN_EMAIL)

    try:
        r_exp = await ngo_c.post(
            f"/api/v1/organizations/{ORG1_ID}/inputs/explain-validation",
            json={
                "error_code": "INVALID_AMOUNT",
                "message": "Amount must be strictly greater than zero.",
                "field_name": "amount",
                "source_row_number": 3,
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert r_exp.status_code == 200, r_exp.text
        exp_data = r_exp.json()["data"]
        assert exp_data["error_code"] == "INVALID_AMOUNT"
        assert len(exp_data["remediation_steps"]) >= 1

        # Cross-tenant denied (404)
        assert (
            await ngo_c.post(
                f"/api/v1/organizations/{ORG2_ID}/inputs/explain-validation",
                json={"error_code": "INVALID_AMOUNT", "message": "Amount invalid"},
                headers={"X-CSRF-Token": ngo_csrf},
            )
        ).status_code == 404

        # Grant JSON export
        r_gjson = await ngo_c.get(
            f"/api/v1/organizations/{ORG1_ID}/grants/{GRANT1_ID}/export",
            params={"format": "json"},
        )
        assert r_gjson.status_code == 200
        g_payload = r_gjson.json()["data"]
        assert g_payload["grant"]["id"] == str(GRANT1_ID)

        # Milestone create -> update progress -> project JSON export
        r_ms = await ngo_c.post(
            f"/api/v1/organizations/{ORG1_ID}/projects/{PROJECT1_ID}/milestones",
            json={
                "title": "Step 06 Water Tank Commissioning",
                "description": "Initial test milestone",
                "planned_date": "2026-08-15",
                "status": "in_progress",
                "progress_percent": 35,
                "progress_source_status": "NGO_SUBMITTED",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert r_ms.status_code == 201, r_ms.text
        ms_id = uuid.UUID(r_ms.json()["data"]["id"])
        created_milestones.append(ms_id)

        r_ms_upd = await ngo_c.patch(
            f"/api/v1/organizations/{ORG1_ID}/projects/{PROJECT1_ID}/milestones/{ms_id}",
            json={"status": "completed", "progress_percent": 100, "actual_date": "2026-08-10"},
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert r_ms_upd.status_code == 200
        assert r_ms_upd.json()["data"]["progress_percent"] == 100
        assert r_ms_upd.json()["data"]["status"] == "completed"

        r_pjson = await ngo_c.get(
            f"/api/v1/organizations/{ORG1_ID}/projects/{PROJECT1_ID}/export",
            params={"format": "json"},
        )
        assert r_pjson.status_code == 200
        assert r_pjson.json()["data"]["project"]["id"] == str(PROJECT1_ID)
    finally:
        await ngo_c.aclose()
        await _cleanup_step06_transient(milestone_ids=created_milestones)
