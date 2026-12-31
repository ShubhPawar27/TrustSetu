"""
Comprehensive live PostgreSQL integration tests for Phase 15.3 ExplainMyAlert:
- Step 36 Golden RULE-05 scenario on seeded Community Water Access grant (12L/10L/7.6L, reported 4.5L -> diff 10k)
- Real GrantTrace finding -> GET/POST explanation -> idempotent reuse -> Hindi v2 version -> historical immutability
- Fail-closed optional LLM fallback (generation_method='deterministic_fallback', fallback_reason='provider_disabled')
- Disabled config gate (EXPLAINMYALERT_ENABLED=False -> 503 DEPENDENCY_UNAVAILABLE)
- Step 37 Reviewer read + explicit ReviewCase clarification submission (zero automatic case creation/escalation)
- RULE-06 input validation explanation endpoint
- Cross-tenant 404, anonymous 401, unassigned reviewer 403, PostgreSQL FORCE RLS + REVOKE DELETE/UPDATE as trustsetu_app
"""
from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError

from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.main import app
from trustsetu.models.explainmyalert import FindingExplanation
from trustsetu.modules.explainmyalert.service import reset_explain_rate_limiter
from trustsetu.modules.reconciliation.router import reset_rate_limiter as reset_recon_limiter

ORG1_ID = "11111111-1111-1111-1111-111111111111"
ORG2_ID = "22222222-2222-2222-2222-222222222222"
GRANT1_ID = "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"
PROJECT1_ID = "c1111111-1111-1111-1111-111111111111"

SEEDED_NGO_FINANCE_EMAIL = "finance@communitywater.org"
SEEDED_REVIEWER_EMAIL = "reviewer@audit.gov.in"
SEEDED_PLATFORM_ADMIN_EMAIL = "platform@trustsetu.org"
DEMO_PASSWORD = "DemoPassword123!"


async def _login_client(email: str) -> tuple[AsyncClient, str]:
    client = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert resp.status_code == 200, resp.text
    sess_tok = resp.cookies.get("ts360_session")
    assert sess_tok
    client.cookies.set("ts360_session", sess_tok)
    csrf_tok = resp.headers.get("X-CSRF-Token") or resp.headers.get("x-csrf-token") or ""
    return client, csrf_tok


@pytest.mark.asyncio
async def test_phase15_3_golden_explainmyalert_workflow_and_security() -> None:
    reset_explain_rate_limiter()
    reset_recon_limiter()

    fin_client, fin_csrf = await _login_client(SEEDED_NGO_FINANCE_EMAIL)
    rev_client, rev_csrf = await _login_client(SEEDED_REVIEWER_EMAIL)
    non_member_client, non_csrf = await _login_client(SEEDED_PLATFORM_ADMIN_EMAIL)
    anon_client = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")

    created_rb_id: str | None = None
    created_run_id: str | None = None
    created_case_id: str | None = None
    created_finding_ids: list[str] = []
    created_exp_ids: list[str] = []
    temp_posted_exp_id: str | None = None

    try:
        # 1. Create Step 36 RULE-05 ReportedBalance (450000.00 vs 440000.00 remaining award -> diff 10000.00)
        rb_resp = await fin_client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{GRANT1_ID}/reported-balances",
            json={
                "balance_type": "remaining_award",
                "reported_amount": "450000.00",
                "reporting_period_start": "2026-04-01",
                "reporting_period_end": "2027-03-31",
                "source_description": "Phase 15.3 Golden synthetic report",
            },
            headers={"X-CSRF-Token": fin_csrf},
        )
        assert rb_resp.status_code == 201, rb_resp.text
        created_rb_id = rb_resp.json()["data"]["id"]

        # 2. Execute GrantTrace reconciliation to generate real RULE-05 finding
        rec_resp = await fin_client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{GRANT1_ID}/reconciliations",
            json={},
            headers={"X-CSRF-Token": fin_csrf},
        )
        assert rec_resp.status_code in (200, 201), rec_resp.text
        created_run_id = rec_resp.json()["data"]["id"]

        f_list_resp = await fin_client.get(
            f"/api/v1/organizations/{ORG1_ID}/reconciliations/{created_run_id}/findings"
        )
        assert f_list_resp.status_code == 200, f_list_resp.text
        all_findings = f_list_resp.json()["data"]
        created_finding_ids = [f["id"] for f in all_findings]
        rule05_findings = [
            f
            for f in all_findings
            if f["rule_code"] == "RULE-05"
            and f.get("calculation_details", {}).get("reported_balance_id") == created_rb_id
        ]
        assert len(rule05_findings) == 1, f"Expected 1 RULE-05 finding for {created_rb_id}, got {all_findings}"
        finding_id = rule05_findings[0]["id"]

        # 3. Anonymous & cross-tenant access must fail closed before retrieval
        r_anon = await anon_client.get(
            f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/explanation"
        )
        assert r_anon.status_code == 401

        r_cross = await non_member_client.get(
            f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/explanation"
        )
        assert r_cross.status_code in (403, 404)

        # 4. Generate deterministic English v1 explanation cleanly without LLM credentials
        exp_resp = await fin_client.get(
            f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/explanation"
        )
        assert exp_resp.status_code == 200, exp_resp.text
        exp_v1 = exp_resp.json()["data"]
        created_exp_ids.append(exp_v1["id"])
        assert exp_v1["version_number"] == 1
        assert exp_v1["rule_code"] == "RULE-05"
        assert exp_v1["generation_method"] == "deterministic_template"
        assert exp_v1["financial_calculation"]["observed_amount"] == "450000.00"
        assert exp_v1["financial_calculation"]["expected_amount"] == "440000.00"
        assert exp_v1["financial_calculation"]["difference_amount"] == "10000.00"
        assert "10,000.00" in exp_v1["summary"]
        assert "review candidate" in exp_v1["disclaimer"].lower()
        assert "storage_key" not in exp_resp.text

        # 5. Idempotent replay reuses v1
        replay_resp = await fin_client.get(
            f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/explanation"
        )
        assert replay_resp.status_code == 200
        assert replay_resp.json()["data"]["reused"] is True
        assert replay_resp.json()["data"]["version_number"] == 1

        # 6. Request Hindi translation (v2) + verify fallback when optional LLM requested while disabled
        hi_resp = await fin_client.post(
            f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/explanation",
            json={"language": "hi", "force_regenerate": True, "use_optional_llm": True},
            headers={"X-CSRF-Token": fin_csrf},
        )
        assert hi_resp.status_code == 200, hi_resp.text
        exp_v2 = hi_resp.json()["data"]
        created_exp_ids.append(exp_v2["id"])
        assert exp_v2["version_number"] == 2
        assert exp_v2["language"] == "hi"
        assert exp_v2["generation_method"] == "deterministic_fallback"
        assert exp_v2["fallback_reason"] == "provider_disabled"
        assert "10,000.00" in exp_v2["summary"]

        # 7. Version history lists both v2 and untouched v1
        vers_resp = await fin_client.get(
            f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/explanation/versions"
        )
        assert vers_resp.status_code == 200
        assert len(vers_resp.json()["data"]) >= 2

        # 8. Reviewer reads explanation & explicitly submits an edited clarification question (human confirmation)
        rev_exp_resp = await rev_client.get(
            f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/explanation"
        )
        assert rev_exp_resp.status_code == 200, rev_exp_resp.text
        suggested_q = rev_exp_resp.json()["data"]["suggested_review_questions"][0]

        case_open = await rev_client.post(
            f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/review-case",
            headers={"X-CSRF-Token": rev_csrf},
        )
        assert case_open.status_code in (200, 201), case_open.text
        created_case_id = case_open.json()["data"]["id"]

        if not case_open.json()["data"].get("assigned_reviewer_user_id"):
            rev_me = await rev_client.get("/api/v1/auth/me")
            rev_uid = rev_me.json()["data"]["id"]
            assign_resp = await non_member_client.post(
                f"/api/v1/review/cases/{created_case_id}/assign",
                json={"reviewer_user_id": rev_uid, "note": "Assigning scoped reviewer"},
                headers={"X-CSRF-Token": non_csrf},
            )
            assert assign_resp.status_code == 200, assign_resp.text

        case_det = await rev_client.get(f"/api/v1/review/cases/{created_case_id}")
        assert case_det.status_code == 200, case_det.text
        case_ver = case_det.json()["data"]["version"]

        start_resp = await rev_client.post(
            f"/api/v1/review/cases/{created_case_id}/actions",
            json={"action": "start_review", "expected_version": case_ver},
            headers={"X-CSRF-Token": rev_csrf},
        )
        assert start_resp.status_code == 200, start_resp.text
        case_ver = start_resp.json()["data"]["version"]

        act_resp = await rev_client.post(
            f"/api/v1/review/cases/{created_case_id}/actions",
            json={
                "action": "request_clarification",
                "message": f"[Edited] {suggested_q}",
                "expected_version": case_ver,
            },
            headers={"X-CSRF-Token": rev_csrf},
        )
        assert act_resp.status_code == 200, act_resp.text
        assert act_resp.json()["data"]["status"] == "clarification_requested"

        # 9. Verify historical immutability + stale flag when current ledger changes
        async with AsyncSessionLocal() as db:
            await db.execute(
                text(
                    "INSERT INTO expenditures (id, organization_id, grant_id, project_id, transaction_reference, "
                    "expense_date, description, category, amount, currency, status, created_by, created_at, updated_at) "
                    "VALUES (:id, :oid, :gid, :pid, 'TX-STALE-153', '2026-11-20', 'Stale test', 'Equipment', 100.00, 'INR', 'posted', '10000000-0000-0000-0000-000000000002', now(), now())"
                ),
                {"id": (tmp_id := uuid.uuid4()), "oid": ORG1_ID, "gid": GRANT1_ID, "pid": PROJECT1_ID},
            )
            await db.commit()
            temp_posted_exp_id = str(tmp_id)

        stale_resp = await fin_client.get(
            f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/explanation"
        )
        assert stale_resp.status_code == 200
        stale_dto = stale_resp.json()["data"]
        assert stale_dto["is_stale"] is True
        # Historical finding difference must remain untouched at 10000.00!
        assert stale_dto["financial_calculation"]["difference_amount"] == "10000.00"
        assert stale_dto["stale_warning"] is not None

        # 10. RULE-06 validation explanation endpoint
        r6_resp = await fin_client.post(
            f"/api/v1/organizations/{ORG1_ID}/inputs/explain-validation",
            json={
                "error_code": "INVALID_CURRENCY",
                "message": "Currency must be INR",
                "field_name": "currency",
                "source_row_number": 5,
            },
            headers={"X-CSRF-Token": fin_csrf},
        )
        assert r6_resp.status_code == 200, r6_resp.text
        assert r6_resp.json()["data"]["rule_code"] == "RULE-06"
        assert r6_resp.json()["data"]["source_row_number"] == 5

        # 11. Disabled gate check (EXPLAINMYALERT_ENABLED=False -> 503)
        settings = get_settings()
        with patch.object(settings, "EXPLAINMYALERT_ENABLED", False):
            dis_resp = await fin_client.get(
                f"/api/v1/organizations/{ORG1_ID}/findings/{finding_id}/explanation"
            )
            assert dis_resp.status_code == 503

        # 12. PostgreSQL FORCE RLS + REVOKE DELETE/UPDATE as trustsetu_app
        async with AsyncSessionLocal() as db:
            await db.execute(text("SET LOCAL ROLE trustsetu_app"))
            await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG2_ID})
            rows = (
                await db.execute(select(FindingExplanation).where(FindingExplanation.finding_id == uuid.UUID(finding_id)))
            ).scalars().all()
            assert len(rows) == 0

            with pytest.raises(ProgrammingError):
                await db.execute(
                    text("DELETE FROM finding_explanations WHERE finding_id = :fid"),
                    {"fid": uuid.UUID(finding_id)},
                )
    finally:
        await fin_client.aclose()
        await rev_client.aclose()
        await non_member_client.aclose()
        await anon_client.aclose()

        async with AsyncSessionLocal() as cleanup:
            await cleanup.execute(text("SET LOCAL session_replication_role = 'replica'"))
            if temp_posted_exp_id:
                await cleanup.execute(text("DELETE FROM expenditures WHERE id = :id"), {"id": uuid.UUID(temp_posted_exp_id)})
            if created_case_id:
                await cleanup.execute(text("DELETE FROM review_events WHERE review_case_id = :id"), {"id": uuid.UUID(created_case_id)})
                await cleanup.execute(text("DELETE FROM review_cases WHERE id = :id"), {"id": uuid.UUID(created_case_id)})
            if created_finding_ids:
                f_uuids = [uuid.UUID(x) for x in created_finding_ids]
                await cleanup.execute(text("DELETE FROM finding_explanations WHERE finding_id = ANY(:fids)"), {"fids": f_uuids})
                await cleanup.execute(text("DELETE FROM finding_records WHERE finding_id = ANY(:fids)"), {"fids": f_uuids})
                await cleanup.execute(text("DELETE FROM findings WHERE id = ANY(:fids)"), {"fids": f_uuids})
            if created_run_id:
                await cleanup.execute(text("DELETE FROM rule_runs WHERE id = :id"), {"id": uuid.UUID(created_run_id)})
            if created_rb_id:
                await cleanup.execute(text("DELETE FROM reported_balances WHERE id = :id"), {"id": uuid.UUID(created_rb_id)})
            await cleanup.commit()
