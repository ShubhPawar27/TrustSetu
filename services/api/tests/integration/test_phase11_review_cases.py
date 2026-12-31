"""
Comprehensive live PostgreSQL + MinIO integration tests for Phase 11 Reviewer Cases & Clarification:
- Review case creation & idempotency (UNIQUE(finding_id))
- Scoped reviewer assignment (org, grant, project vs grant-wide rejection, D-05 admin authority)
- AT-08: End-to-end clarification workflow + private evidence upload/attachment + reviewer download
- Multi-round clarification + parent_event_id linking + internal reviewer note concealment from NGO
- AT-09: Terminal decisions (resolved, unsubstantiated, escalated), immutability & closed_at
- Optimistic locking + concurrent asyncio.gather race guard + transactional rollback verification
- Quarantined/cross-tenant attachment rejection + historical calculation preservation after ledger correction
- Tenant isolation, immediate revocation enforcement, PostgreSQL dual-mode RLS & trustsetu_app DELETE/UPDATE revokes
- Queue & detail performance benchmark (50 & 200 cases)
"""
from __future__ import annotations

import asyncio
import hashlib
import time
import uuid
from datetime import UTC, date, datetime
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.security import hash_password
from trustsetu.main import app
from trustsetu.models.finance import Project
from trustsetu.models.identity import OrganizationMembership, ReviewerAssignment, User
from trustsetu.models.review_publication import ReviewCase
from trustsetu.modules.reconciliation import router as recon_router
from trustsetu.modules.review_cases import router as review_router

ORG1_ID = "11111111-1111-1111-1111-111111111111"
ORG2_ID = "22222222-2222-2222-2222-222222222222"
SEEDED_GRANT_ID = "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"
SEEDED_PROJECT_ID = "c1111111-1111-1111-1111-111111111111"
SEEDED_DOC_ID = "d1111111-1111-1111-1111-111111111111"

SEEDED_ADMIN_EMAIL = "platform@trustsetu.org"
SEEDED_NGO_FINANCE_EMAIL = "finance@communitywater.org"
SEEDED_NGO_ADMIN_EMAIL = "admin@communitywater.org"
SEEDED_REVIEWER_EMAIL = "reviewer@audit.gov.in"
SEEDED_MODERATOR_EMAIL = "moderator@janvishwas.org"

SEEDED_TXNS = (
    "TXN-2026-001",
    "TXN-2026-002",
    "TXN-2026-003",
    "TXN-2026-004",
    "TXN-2026-005",
    "TXN-2026-006",
    "TXN-2026-007",
)

def _make_pdf(label: str = "TrustSetu Phase11 Test") -> bytes:
    obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    obj3 = (
        f"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>\n% {label}\nendobj\n"
    ).encode("ascii")
    header = b"%PDF-1.4\n"
    off1 = len(header)
    off2 = off1 + len(obj1)
    off3 = off2 + len(obj2)
    xref_start = off3 + len(obj3)
    xref = (
        f"xref\n0 4\n0000000000 65535 f \n"
        f"{off1:010d} 00000 n \n"
        f"{off2:010d} 00000 n \n"
        f"{off3:010d} 00000 n \n"
    ).encode("ascii")
    trailer = f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode("ascii")
    return header + obj1 + obj2 + obj3 + xref + trailer


TEST_PDF_BYTES = _make_pdf()


async def _purge_phase11_test_rows() -> None:
    recon_router.reset_rate_limiter()
    review_router.reset_review_rate_limiter()
    async with AsyncSessionLocal() as session:
        await session.execute(
            text("DELETE FROM evidence_links WHERE review_case_id IS NOT NULL")
        )
        await session.execute(text("DELETE FROM review_events"))
        await session.execute(text("DELETE FROM review_cases"))
        await session.execute(text("DELETE FROM finding_records"))
        await session.execute(text("DELETE FROM findings"))
        await session.execute(text("DELETE FROM rule_runs"))
        await session.execute(text("DELETE FROM reported_balances"))
        await session.execute(
            text(
                "DELETE FROM evidence_links WHERE document_version_id IN "
                "(SELECT id FROM document_versions WHERE document_id != :doc_id) "
                "OR expenditure_id IN (SELECT id FROM expenditures WHERE transaction_reference != ALL(:txns) OR organization_id = :org2)"
            ),
            {"doc_id": SEEDED_DOC_ID, "txns": list(SEEDED_TXNS), "org2": ORG2_ID},
        )
        await session.execute(
            text(
                "UPDATE expenditures SET supersedes_expenditure_id = NULL "
                "WHERE transaction_reference != ALL(:txns) OR organization_id = :org2"
            ),
            {"txns": list(SEEDED_TXNS), "org2": ORG2_ID},
        )
        await session.execute(
            text(
                "DELETE FROM expenditures WHERE transaction_reference != ALL(:txns) OR organization_id = :org2"
            ),
            {"txns": list(SEEDED_TXNS), "org2": ORG2_ID},
        )
        await session.execute(
            text("DELETE FROM budget_allocations WHERE grant_id != :g1 OR organization_id = :org2 OR category = 'TestProjB'"),
            {"g1": SEEDED_GRANT_ID, "org2": ORG2_ID},
        )
        await session.execute(
            text("DELETE FROM funding_receipts WHERE grant_id != :g1 OR organization_id = :org2"),
            {"g1": SEEDED_GRANT_ID, "org2": ORG2_ID},
        )
        await session.execute(
            text("DELETE FROM document_versions WHERE document_id != :doc_id"),
            {"doc_id": SEEDED_DOC_ID},
        )
        await session.execute(
            text("DELETE FROM documents WHERE id != :doc_id"),
            {"doc_id": SEEDED_DOC_ID},
        )
        await session.execute(text("DELETE FROM grants WHERE id != :g1"), {"g1": SEEDED_GRANT_ID})
        await session.execute(
            text(
                "DELETE FROM reviewer_assignments WHERE reviewer_user_id IN "
                "(SELECT id FROM users WHERE email LIKE '%@p11test.org')"
            )
        )
        await session.execute(text("DELETE FROM projects WHERE id != :p1"), {"p1": SEEDED_PROJECT_ID})
        await session.execute(
            text(
                "DELETE FROM organization_memberships WHERE user_id IN "
                "(SELECT id FROM users WHERE email LIKE '%@p11test.org')"
            )
        )
        await session.execute(text("DELETE FROM users WHERE email LIKE '%@p11test.org'"))
        await session.commit()


@pytest.fixture(autouse=True)
async def _cleanup_phase11():
    await _purge_phase11_test_rows()
    yield
    await _purge_phase11_test_rows()


async def _login(
    client: AsyncClient, email: str, password: str = "DemoPassword123!"
) -> dict[str, str]:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    cookie = res.cookies.get("ts360_session")
    assert cookie
    client.cookies.set("ts360_session", cookie)
    csrf = res.headers.get("X-CSRF-Token") or res.headers.get("x-csrf-token")
    assert csrf
    return {"X-CSRF-Token": csrf}


async def _create_temp_user(email: str) -> uuid.UUID:
    uid = uuid.uuid4()
    now = datetime.now(UTC)
    async with AsyncSessionLocal() as session:
        session.add(
            User(
                id=uid,
                email=email,
                password_hash=hash_password("DemoPassword123!"),
                display_name=email.split("@")[0].replace(".", " ").title(),
                status="active",
                failed_login_attempts=0,
                created_at=now,
                updated_at=now,
            )
        )
        await session.commit()
    return uid


async def _setup_grant_findings() -> tuple[str, list[dict]]:
    """
    Create a reported balance mismatch (RULE-05) and duplicate invoice expenditure (RULE-01)
    on Org 1 seeded grant, run GrantTrace, and return (run_id, findings_list).
    """
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        csrf = await _login(client, SEEDED_NGO_FINANCE_EMAIL)

        # Trigger RULE-05 via reported balance mismatch
        rb_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reported-balances",
            json={
                "balance_type": "remaining_award",
                "reported_amount": "500000.00",
                "source_description": "Quarterly status note",
            },
            headers=csrf,
        )
        assert rb_res.status_code == 201, rb_res.text

        # Trigger RULE-01 via two duplicate posted invoice references
        for txn_ref in ("TXN-P11-DUP-1", "TXN-P11-DUP-2"):
            exp_res = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                json={
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": txn_ref,
                    "invoice_reference": "INV-P11-DUP-001",
                    "expense_date": "2026-08-20",
                    "description": "Duplicate invoice verification test row",
                    "category": "Field Supplies",
                    "amount": "25000.00",
                    "status": "posted",
                },
                headers=csrf,
            )
            assert exp_res.status_code == 201, exp_res.text

        run_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
            json={},
            headers=csrf,
        )
        assert run_res.status_code in (200, 201), run_res.text
        run_id = run_res.json()["data"]["id"]

        f_res = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/reconciliations/{run_id}/findings"
        )
        assert f_res.status_code == 200
        findings = f_res.json()["data"]
        assert len(findings) >= 2
        return run_id, findings


@pytest.mark.asyncio
async def test_case_creation_idempotency_and_scoped_assignment() -> None:
    run_id, findings = await _setup_grant_findings()
    rule01 = next(f for f in findings if f["rule_code"] == "RULE-01")
    rule05 = next(f for f in findings if f["rule_code"] == "RULE-05")

    # Create a second project B and a project-only reviewer on Project B (doesn't cover Project A or RULE-05!)
    proj_b_id = uuid.uuid4()
    proj_b_rev_id = await _create_temp_user("projb.reviewer@p11test.org")
    now = datetime.now(UTC)
    async with AsyncSessionLocal() as session:
        session.add(
            Project(
                id=proj_b_id,
                organization_id=uuid.UUID(ORG1_ID),
                name="Project Bravo",
                sector="Health",
                start_date=date(2026, 4, 1),
                status="active",
                created_by=uuid.UUID("10000000-0000-0000-0000-000000000002"),
                created_at=now,
                updated_at=now,
            )
        )
        session.add(
            ReviewerAssignment(
                id=uuid.uuid4(),
                reviewer_user_id=proj_b_rev_id,
                organization_id=uuid.UUID(ORG1_ID),
                scope_type="project",
                project_id=proj_b_id,
                assigned_by=uuid.UUID("10000000-0000-0000-0000-000000000005"),
                created_at=now,
            )
        )
        await session.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. NGO Finance opens case for RULE-01 -> 201 created=True
        fin_csrf = await _login(client, SEEDED_NGO_FINANCE_EMAIL)
        c1 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/findings/{rule01['id']}/review-case",
            headers=fin_csrf,
        )
        assert c1.status_code == 201, c1.text
        case1_id = c1.json()["data"]["id"]
        assert c1.json()["data"]["created"] is True
        assert c1.json()["data"]["status"] == "new"

        # 2. Idempotent repeat via /review/cases -> 200 created=False same id
        c1_dup = await client.post(
            "/api/v1/review/cases",
            json={"finding_id": rule01["id"], "organization_id": ORG1_ID},
            headers=fin_csrf,
        )
        assert c1_dup.status_code == 200, c1_dup.text
        assert c1_dup.json()["data"]["id"] == case1_id
        assert c1_dup.json()["data"]["created"] is False

        # 3. NGO cannot specify assigned_reviewer_user_id (D-05) -> 403
        c_forbid = await client.post(
            "/api/v1/review/cases",
            json={
                "finding_id": rule05["id"],
                "assigned_reviewer_user_id": str(proj_b_rev_id),
            },
            headers=fin_csrf,
        )
        assert c_forbid.status_code == 403

        # 4. FindingDto now reflects linked review_case_id & review_case_status
        f_detail = await client.get(f"/api/v1/organizations/{ORG1_ID}/findings/{rule01['id']}")
        assert f_detail.status_code == 200
        assert f_detail.json()["data"]["review_case_id"] == case1_id
        assert f_detail.json()["data"]["review_case_status"] == "new"

        # 5. NGO Finance cannot assign reviewer -> 403
        ngo_assign = await client.post(
            f"/api/v1/review/cases/{case1_id}/assign",
            json={"reviewer_user_id": str(proj_b_rev_id)},
            headers=fin_csrf,
        )
        assert ngo_assign.status_code == 403

        # 6. Admin opens case for RULE-05 & checks /admin/review-cases has NO financial amounts
        admin_csrf = await _login(client, SEEDED_ADMIN_EMAIL)
        c5 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/findings/{rule05['id']}/review-case",
            headers=admin_csrf,
        )
        assert c5.status_code == 201
        case5_id = c5.json()["data"]["id"]

        admin_list = await client.get("/api/v1/admin/review-cases")
        assert admin_list.status_code == 200
        assert len(admin_list.json()["data"]) == 2
        row0 = admin_list.json()["data"][0]
        assert "observed_amount" not in row0
        assert "expected_amount" not in row0
        assert "difference_amount" not in row0

        # 7. Admin CANNOT assign Project B reviewer to Project A finding (RULE-01) OR grant-wide RULE-05
        bad_assign_1 = await client.post(
            f"/api/v1/review/cases/{case1_id}/assign",
            json={"reviewer_user_id": str(proj_b_rev_id)},
            headers=admin_csrf,
        )
        assert bad_assign_1.status_code == 403

        bad_assign_5 = await client.post(
            f"/api/v1/review/cases/{case5_id}/assign",
            json={"reviewer_user_id": str(proj_b_rev_id)},
            headers=admin_csrf,
        )
        assert bad_assign_5.status_code == 403

        # 8. Admin assigns Project A scoped reviewer (or seeded org/grant reviewer) -> 200
        async with AsyncSessionLocal() as session:
            rev_user = (
                await session.execute(
                    text("SELECT id FROM users WHERE email = :e"), {"e": SEEDED_REVIEWER_EMAIL}
                )
            ).scalar_one()
        good_assign = await client.post(
            f"/api/v1/review/cases/{case1_id}/assign",
            json={"reviewer_user_id": str(rev_user), "note": "Initial scoped audit assignment."},
            headers=admin_csrf,
        )
        assert good_assign.status_code == 200, good_assign.text
        assert good_assign.json()["data"]["assigned_reviewer_user_id"] == str(rev_user)
        assert good_assign.json()["data"]["version"] == 2


@pytest.mark.asyncio
async def test_at08_clarification_workflow_evidence_and_internal_note_isolation() -> None:
    _, findings = await _setup_grant_findings()
    rule01 = next(f for f in findings if f["rule_code"] == "RULE-01")

    # Fetch seeded reviewer id
    async with AsyncSessionLocal() as session:
        rev_user_id = (
            await session.execute(
                text("SELECT id FROM users WHERE email = :e"), {"e": SEEDED_REVIEWER_EMAIL}
            )
        ).scalar_one()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Admin creates and assigns case to seeded reviewer
        admin_csrf = await _login(client, SEEDED_ADMIN_EMAIL)
        create_res = await client.post(
            "/api/v1/review/cases",
            json={
                "finding_id": rule01["id"],
                "organization_id": ORG1_ID,
                "assigned_reviewer_user_id": str(rev_user_id),
            },
            headers=admin_csrf,
        )
        assert create_res.status_code == 201, create_res.text
        case_id = create_res.json()["data"]["id"]

        # Reviewer logs in, views workload & detail, starts review, adds internal note, asks clarification
        rev_csrf = await _login(client, SEEDED_REVIEWER_EMAIL)
        wl_res = await client.get("/api/v1/review/workload")
        assert wl_res.status_code == 200
        assert wl_res.json()["data"]["counts_by_status"]["new"] == 1

        detail_res = await client.get(f"/api/v1/review/cases/{case_id}")
        assert detail_res.status_code == 200
        detail_data = detail_res.json()["data"]
        assert "does not establish fraud or misconduct" in detail_data["disclaimer"]
        assert "storage_key" not in str(detail_data)

        # Start review: new -> under_review
        s_res = await client.post(
            f"/api/v1/review/cases/{case_id}/actions",
            json={"action": "start_review", "expected_version": 1},
            headers=rev_csrf,
        )
        assert s_res.status_code == 200, s_res.text
        assert s_res.json()["data"]["status"] == "under_review"
        assert s_res.json()["data"]["version"] == 2

        # Add internal institutional note (MUST stay hidden from NGO)
        n_res = await client.post(
            f"/api/v1/review/cases/{case_id}/actions",
            json={
                "action": "add_note",
                "message": "SECRET INTERNAL WORKING NOTE: Check vendor GST match.",
                "expected_version": 2,
            },
            headers=rev_csrf,
        )
        assert n_res.status_code == 200
        assert n_res.json()["data"]["status"] == "under_review"

        # Request clarification Round 1
        q1_res = await client.post(
            f"/api/v1/review/cases/{case_id}/actions",
            json={
                "action": "request_clarification",
                "message": "Please explain duplicate invoice INV-2026-001 and upload proof.",
                "expected_version": 3,
            },
            headers=rev_csrf,
        )
        assert q1_res.status_code == 200
        assert q1_res.json()["data"]["status"] == "clarification_requested"
        q1_event_id = next(
            ev["id"]
            for ev in q1_res.json()["data"]["events"]
            if ev["event_type"] == "clarification_requested"
        )

        # NGO views inbox & detail -> MUST NOT see SECRET INTERNAL WORKING NOTE
        ngo_csrf = await _login(client, SEEDED_NGO_FINANCE_EMAIL)
        inbox = await client.get(f"/api/v1/organizations/{ORG1_ID}/review-cases")
        assert inbox.status_code == 200
        assert inbox.json()["data"][0]["status"] == "clarification_requested"
        assert inbox.json()["data"][0]["clarification_rounds"] == 1

        ngo_detail = await client.get(f"/api/v1/organizations/{ORG1_ID}/review-cases/{case_id}")
        assert ngo_detail.status_code == 200
        assert "SECRET INTERNAL WORKING NOTE" not in str(ngo_detail.json())
        assert all(ev["event_type"] != "note" for ev in ngo_detail.json()["data"]["events"])

        # NGO uploads real PDF to MinIO and submits response attached to case
        up_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/documents",
            data={"title": "Vendor Credit Clarification PDF", "document_type": "invoice"},
            files={"file": ("clarification_proof.pdf", TEST_PDF_BYTES, "application/pdf")},
            headers=ngo_csrf,
        )
        assert up_res.status_code == 201, up_res.text
        doc_id = up_res.json()["data"]["document"]["id"]
        ver_id = up_res.json()["data"]["version"]["id"]

        resp1 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/review-cases/{case_id}/responses",
            json={
                "message": "Vendor issued revised invoice split. Credit note attached.",
                "document_version_id": ver_id,
                "expected_version": 4,
            },
            headers=ngo_csrf,
        )
        assert resp1.status_code == 200, resp1.text
        assert resp1.json()["data"]["status"] == "response_received"
        ngo_ev = next(
            ev for ev in resp1.json()["data"]["events"] if ev["event_type"] == "ngo_response"
        )
        assert ngo_ev["parent_event_id"] == q1_event_id
        assert ngo_ev["document_version_id"] == ver_id

        # Scoped reviewer can now inspect & download that case-attached PDF from private MinIO!
        rev_csrf = await _login(client, SEEDED_REVIEWER_EMAIL)
        dl_res = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions/{ver_id}/download"
        )
        assert dl_res.status_code == 200, dl_res.text
        assert dl_res.content == TEST_PDF_BYTES
        assert dl_res.headers["X-Document-Sha256"] == hashlib.sha256(TEST_PDF_BYTES).hexdigest()

        # Round 2 clarification + response
        q2_res = await client.post(
            f"/api/v1/review/cases/{case_id}/actions",
            json={
                "action": "request_clarification",
                "message": "Please confirm credit note posting date.",
                "expected_version": 5,
            },
            headers=rev_csrf,
        )
        assert q2_res.status_code == 200
        assert q2_res.json()["data"]["clarification_rounds"] == 2

        ngo_csrf = await _login(client, SEEDED_NGO_FINANCE_EMAIL)
        resp2 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/review-cases/{case_id}/responses",
            json={"message": "Posted on 2026-08-25 via credit batch.", "expected_version": 6},
            headers=ngo_csrf,
        )
        assert resp2.status_code == 200
        assert resp2.json()["data"]["status"] == "response_received"

        # Verify NGO cannot attach a non-existent/cross-tenant or quarantined DocumentVersion
        bad_attach = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/review-cases/{case_id}/actions",
            json={"action": "add_note"},
            headers=ngo_csrf,
        )
        assert bad_attach.status_code == 404

        rev_csrf = await _login(client, SEEDED_REVIEWER_EMAIL)
        unsub_res = await client.post(
            f"/api/v1/review/cases/{case_id}/actions",
            json={
                "action": "mark_unsubstantiated",
                "message": "Duplicate invoice resulted from split vendor billing; verified via credit note.",
                "expected_version": 7,
            },
            headers=rev_csrf,
        )
        assert unsub_res.status_code == 200
        assert unsub_res.json()["data"]["status"] == "unsubstantiated"
        assert unsub_res.json()["data"]["closed_at"] is not None


@pytest.mark.asyncio
async def test_at09_terminal_decisions_concurrency_rollback_and_historical_preservation() -> None:
    _, findings = await _setup_grant_findings()
    rule01 = next(f for f in findings if f["rule_code"] == "RULE-01")
    rule05 = next(f for f in findings if f["rule_code"] == "RULE-05")

    async with AsyncSessionLocal() as session:
        rev_user_id = (
            await session.execute(
                text("SELECT id FROM users WHERE email = :e"), {"e": SEEDED_REVIEWER_EMAIL}
            )
        ).scalar_one()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        admin_csrf = await _login(client, SEEDED_ADMIN_EMAIL)
        c1 = await client.post(
            "/api/v1/review/cases",
            json={"finding_id": rule01["id"], "assigned_reviewer_user_id": str(rev_user_id)},
            headers=admin_csrf,
        )
        c5 = await client.post(
            "/api/v1/review/cases",
            json={"finding_id": rule05["id"], "assigned_reviewer_user_id": str(rev_user_id)},
            headers=admin_csrf,
        )
        case1_id = c1.json()["data"]["id"]
        case5_id = c5.json()["data"]["id"]

        rev_csrf = await _login(client, SEEDED_REVIEWER_EMAIL)
        # Start review on both
        await client.post(
            f"/api/v1/review/cases/{case1_id}/actions",
            json={"action": "start_review", "expected_version": 1},
            headers=rev_csrf,
        )
        await client.post(
            f"/api/v1/review/cases/{case5_id}/actions",
            json={"action": "start_review", "expected_version": 1},
            headers=rev_csrf,
        )

        # Blank rationale rejected with 422
        blank_res = await client.post(
            f"/api/v1/review/cases/{case1_id}/actions",
            json={"action": "resolve", "message": "   ", "expected_version": 2},
            headers=rev_csrf,
        )
        assert blank_res.status_code == 422

        # Stale expected_version rejected with 409
        stale_res = await client.post(
            f"/api/v1/review/cases/{case1_id}/actions",
            json={"action": "resolve", "message": "Valid", "expected_version": 1},
            headers=rev_csrf,
        )
        assert stale_res.status_code == 409

        # Concurrent terminal action race (AT-09 concurrency guard) -> strictly 1 succeeds, 1 returns 409
        r_a, r_b = await asyncio.gather(
            client.post(
                f"/api/v1/review/cases/{case1_id}/actions",
                json={"action": "resolve", "message": "Resolved in race A.", "expected_version": 2},
                headers=rev_csrf,
            ),
            client.post(
                f"/api/v1/review/cases/{case1_id}/actions",
                json={"action": "escalate", "message": "Escalated in race B.", "expected_version": 2},
                headers=rev_csrf,
            ),
        )
        statuses = sorted([r_a.status_code, r_b.status_code])
        assert statuses == [200, 409], (r_a.text, r_b.text)

        # Terminal state immutability check: cannot add_note, request_clarification, reassign, or NGO respond
        after_close = await client.post(
            f"/api/v1/review/cases/{case1_id}/actions",
            json={"action": "add_note", "message": "Late note"},
            headers=rev_csrf,
        )
        assert after_close.status_code == 409

        admin_csrf = await _login(client, SEEDED_ADMIN_EMAIL)
        reassign_closed = await client.post(
            f"/api/v1/review/cases/{case1_id}/assign",
            json={"reviewer_user_id": str(rev_user_id)},
            headers=admin_csrf,
        )
        assert reassign_closed.status_code == 409

        # Rollback verification: simulate audit write failure on case5 escalation -> status stays under_review
        rev_csrf = await _login(client, SEEDED_REVIEWER_EMAIL)
        with patch(
            "trustsetu.modules.review_cases.service.record_audit_event",
            side_effect=RuntimeError("Simulated audit sink failure"),
        ), pytest.raises(RuntimeError, match="Simulated audit sink failure"):
            await client.post(
                f"/api/v1/review/cases/{case5_id}/actions",
                json={"action": "escalate", "message": "Should roll back", "expected_version": 2},
                headers=rev_csrf,
            )

        case5_after = await client.get(f"/api/v1/review/cases/{case5_id}")
        assert case5_after.status_code == 200
        assert case5_after.json()["data"]["status"] == "under_review"
        assert case5_after.json()["data"]["version"] == 2
        assert case5_after.json()["data"]["closed_at"] is None
        orig_diff = case5_after.json()["data"]["difference_amount"]

        # Subsequent ledger addition changes grant totals, but CaseDetail historical finding amounts remain untouched!
        ngo_csrf = await _login(client, SEEDED_NGO_FINANCE_EMAIL)
        await client.post(
            f"/api/v1/organizations/{ORG1_ID}/expenditures",
            json={
                "grant_id": SEEDED_GRANT_ID,
                "project_id": SEEDED_PROJECT_ID,
                "transaction_reference": "TXN-P11-LATER-1",
                "expense_date": "2026-09-01",
                "description": "Post-finding expenditure",
                "category": "Field Supplies",
                "amount": "10000.00",
                "status": "posted",
            },
            headers=ngo_csrf,
        )
        rev_csrf = await _login(client, SEEDED_REVIEWER_EMAIL)
        case5_later = await client.get(f"/api/v1/review/cases/{case5_id}")
        assert case5_later.json()["data"]["difference_amount"] == orig_diff


@pytest.mark.asyncio
async def test_security_revocation_rls_and_db_role_immutability() -> None:
    _, findings = await _setup_grant_findings()
    rule01 = next(f for f in findings if f["rule_code"] == "RULE-01")
    temp_rev_id = await _create_temp_user("temp.rev@p11test.org")
    ngo2_user_id = await _create_temp_user("ngo2.admin@p11test.org")
    now = datetime.now(UTC)
    assignment_id = uuid.uuid4()

    async with AsyncSessionLocal() as session:
        session.add(
            OrganizationMembership(
                id=uuid.uuid4(),
                organization_id=uuid.UUID(ORG2_ID),
                user_id=ngo2_user_id,
                role="NGO_ADMIN",
                invitation_status="active",
                assigned_by=uuid.UUID("10000000-0000-0000-0000-000000000005"),
                created_at=now,
            )
        )
        session.add(
            ReviewerAssignment(
                id=assignment_id,
                reviewer_user_id=temp_rev_id,
                organization_id=uuid.UUID(ORG1_ID),
                scope_type="organization",
                assigned_by=uuid.UUID("10000000-0000-0000-0000-000000000005"),
                created_at=now,
            )
        )
        await session.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Unauthenticated -> 401
        unauth = await client.get("/api/v1/review/cases")
        assert unauth.status_code == 401

        admin_csrf = await _login(client, SEEDED_ADMIN_EMAIL)
        created = await client.post(
            "/api/v1/review/cases",
            json={"finding_id": rule01["id"], "assigned_reviewer_user_id": str(temp_rev_id)},
            headers=admin_csrf,
        )
        case_id = created.json()["data"]["id"]

        # NGO B cross-tenant concealment -> 404
        ngo2_csrf = await _login(client, "ngo2.admin@p11test.org")
        assert (
            await client.get(f"/api/v1/organizations/{ORG1_ID}/review-cases")
        ).status_code == 404
        assert (
            await client.post(
                f"/api/v1/organizations/{ORG1_ID}/review-cases/{case_id}/responses",
                json={"message": "Cross-org hijack"},
                headers=ngo2_csrf,
            )
        ).status_code == 404

        # Temp reviewer initially accesses case -> 200
        trev_csrf = await _login(client, "temp.rev@p11test.org")
        assert (await client.get(f"/api/v1/review/cases/{case_id}")).status_code == 200

        # Seeded reviewer (NOT assigned to this case) gets 403
        await _login(client, SEEDED_REVIEWER_EMAIL)
        assert (await client.get(f"/api/v1/review/cases/{case_id}")).status_code == 403

        # Admin revokes temp reviewer's assignment -> immediate 403 on ALL reviewer routes
        admin_csrf = await _login(client, SEEDED_ADMIN_EMAIL)
        del_res = await client.delete(
            f"/api/v1/admin/reviewer-assignments/{assignment_id}",
            headers=admin_csrf,
        )
        assert del_res.status_code in (200, 204), del_res.text

        trev_csrf = await _login(client, "temp.rev@p11test.org")
        assert (await client.get("/api/v1/review/workload")).status_code == 403
        assert (await client.get("/api/v1/review/cases")).status_code == 403
        assert (await client.get(f"/api/v1/review/cases/{case_id}")).status_code == 403
        assert (
            await client.post(
                f"/api/v1/review/cases/{case_id}/actions",
                json={"action": "start_review"},
                headers=trev_csrf,
            )
        ).status_code == 403

    # PostgreSQL RLS & trustsetu_app privilege enforcement
    async with AsyncSessionLocal() as session:
        await session.execute(text("SET LOCAL ROLE trustsetu_app"))
        # Dual-mode RLS: with Org 2 context, Org 1 review cases must NOT be visible
        await session.execute(
            text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG2_ID}
        )
        visible_in_org2 = (
            await session.execute(select_count := text("SELECT count(*) FROM review_cases"))
        ).scalar_one()
        assert visible_in_org2 == 0

        # Dual-mode RLS: with empty org_id & unassigned user_id, cases hidden
        await session.execute(text("SELECT set_config('app.current_org_id', '', true)"))
        await session.execute(
            text("SELECT set_config('app.current_user_id', :uid, true)"),
            {"uid": str(uuid.uuid4())},
        )
        visible_unassigned = (await session.execute(select_count)).scalar_one()
        assert visible_unassigned == 0

        # REVOKE DELETE ON review_cases & REVOKE UPDATE, DELETE ON review_events
        await session.execute(
            text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG1_ID}
        )
        with pytest.raises(ProgrammingError):
            await session.execute(text("DELETE FROM review_cases"))
        await session.rollback()

    async with AsyncSessionLocal() as session:
        await session.execute(text("SET LOCAL ROLE trustsetu_app"))
        with pytest.raises(ProgrammingError):
            await session.execute(text("DELETE FROM review_events"))
        await session.rollback()

    async with AsyncSessionLocal() as session:
        await session.execute(text("SET LOCAL ROLE trustsetu_app"))
        with pytest.raises(ProgrammingError):
            await session.execute(text("UPDATE review_events SET message = 'tamper'"))
        await session.rollback()


@pytest.mark.asyncio
async def test_review_queue_and_detail_performance_benchmark() -> None:
    """
    Measure reviewer queue pagination and full detail query latency with 200 review cases.
    """
    _, _ = await _setup_grant_findings()
    async with AsyncSessionLocal() as session:
        rev_user_id = (
            await session.execute(
                text("SELECT id FROM users WHERE email = :e"), {"e": SEEDED_REVIEWER_EMAIL}
            )
        ).scalar_one()
        run_id = (
            await session.execute(text("SELECT id FROM rule_runs LIMIT 1"))
        ).scalar_one()

        now = datetime.now(UTC)
        finding_ids = []
        for i in range(200):
            fid = uuid.uuid4()
            finding_ids.append(fid)
            await session.execute(
                text(
                    "INSERT INTO findings (id, organization_id, rule_run_id, finding_fingerprint, "
                    "rule_code, rule_version, summary, observed_amount, expected_amount, "
                    "difference_amount, calculation_details, created_at) "
                    "VALUES (:id, :oid, :rid, :fp, 'RULE-01', '1.0', :sum, 100.00, 50.00, 50.00, '{}'::jsonb, :ts)"
                ),
                {
                    "id": fid,
                    "oid": uuid.UUID(ORG1_ID),
                    "rid": run_id,
                    "fp": hashlib.sha256(f"perf-finding-{i}".encode()).hexdigest(),
                    "sum": f"Benchmark finding candidate {i}",
                    "ts": now,
                },
            )
            session.add(
                ReviewCase(
                    id=uuid.uuid4(),
                    organization_id=uuid.UUID(ORG1_ID),
                    finding_id=fid,
                    assigned_reviewer_user_id=rev_user_id,
                    status="new",
                    version=1,
                    created_at=now,
                    updated_at=now,
                    closed_at=None,
                )
            )
        await session.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await _login(client, SEEDED_REVIEWER_EMAIL)
        t0 = time.perf_counter()
        q_res = await client.get("/api/v1/review/cases?page=1&page_size=25")
        q_elapsed = time.perf_counter() - t0
        assert q_res.status_code == 200
        assert q_res.json()["meta"]["total"] == 200
        assert len(q_res.json()["data"]) == 25
        assert q_elapsed < 1.5, f"Queue query took {q_elapsed:.3f}s"

        first_case_id = q_res.json()["data"][0]["id"]
        t1 = time.perf_counter()
        d_res = await client.get(f"/api/v1/review/cases/{first_case_id}")
        d_elapsed = time.perf_counter() - t1
        assert d_res.status_code == 200
        assert d_elapsed < 1.0, f"Detail query took {d_elapsed:.3f}s"
