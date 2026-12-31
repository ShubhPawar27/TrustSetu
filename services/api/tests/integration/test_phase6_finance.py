"""
Comprehensive PostgreSQL integration tests for Phase 6:
- Projects CRUD, date validation, lifecycle transitions, search/pagination
- Grants CRUD, monetary precision, duplicate sanction reference prevention
- Funding receipts, idempotent retries, duplicate conflict detection
- Budget allocations, revision history chains, FOR UPDATE concurrency safety
- Cross-organization FK & API denial (404 concealment)
- Role matrix enforcement (NGO Admin, NGO Finance, Scoped Reviewer, Platform Admin, Moderator)
- CSRF enforcement negative test
- PostgreSQL Row-Level Security (RLS) & least-privilege tests executed as `trustsetu_app`
- Golden financial verification & end-to-end persisted workflow
"""

import asyncio
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.security import create_csrf_token
from trustsetu.main import app
from trustsetu.models.finance import (
    BudgetAllocation,
)

ORG1_ID = "11111111-1111-1111-1111-111111111111"
ORG2_ID = "22222222-2222-2222-2222-222222222222"
SEEDED_GRANT_ID = "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"
SEEDED_PROJECT_ID = "c1111111-1111-1111-1111-111111111111"


@pytest.fixture(autouse=True)
async def cleanup_phase6_test_records():
    """Remove records created during Phase 6 tests without touching seeded fixtures."""
    yield
    async with AsyncSessionLocal() as session:
        # Remove test audit events created by Phase 6 tests
        await session.execute(
            text(
                "DELETE FROM audit_events WHERE "
                "(entity_type IN ('project', 'grant', 'funding_receipt', 'budget_allocation') "
                "AND entity_id NOT IN (:p1, :g1) "
                "AND (organization_id = :org2 OR created_at > NOW() - INTERVAL '1 hour' AND entity_id NOT IN "
                "(SELECT id FROM funding_receipts WHERE grant_id = :g1 AND reference_number IN ('NEFT-JJSC-2026-001', 'NEFT-JJSC-2026-042')) "
                "AND entity_id NOT IN (SELECT id FROM budget_allocations WHERE grant_id = :g1 AND revision_number = 1)))"
            ),
            {"p1": SEEDED_PROJECT_ID, "g1": SEEDED_GRANT_ID, "org2": ORG2_ID},
        )
        # Clean test allocations created on non-seeded grants/projects or in org2
        await session.execute(
            text(
                "DELETE FROM budget_allocations WHERE organization_id = :org2 "
                "OR grant_id != :g1 OR project_id != :p1"
            ),
            {"org2": ORG2_ID, "g1": SEEDED_GRANT_ID, "p1": SEEDED_PROJECT_ID},
        )
        await session.execute(
            text(
                "DELETE FROM funding_receipts WHERE organization_id = :org2 "
                "OR grant_id != :g1"
            ),
            {"org2": ORG2_ID, "g1": SEEDED_GRANT_ID},
        )
        await session.execute(
            text("DELETE FROM grants WHERE id != :g1"),
            {"g1": SEEDED_GRANT_ID},
        )
        await session.execute(
            text("DELETE FROM projects WHERE id != :p1"),
            {"p1": SEEDED_PROJECT_ID},
        )
        await session.execute(
            text(
                "DELETE FROM organization_memberships WHERE user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org')"
            )
        )
        await session.execute(
            text(
                "DELETE FROM reviewer_assignments WHERE reviewer_user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org')"
            )
        )
        await session.execute(
            text("DELETE FROM audit_events WHERE actor_user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org')")
        )
        await session.execute(
            text("DELETE FROM users WHERE email LIKE '%@example.org'")
        )
        await session.commit()


async def _login(client: AsyncClient, email: str, password: str = "DemoPassword123!") -> tuple[str, dict[str, str]]:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    cookie = res.cookies["ts360_session"]
    return cookie, {"X-CSRF-Token": create_csrf_token(cookie)}


@pytest.mark.asyncio
async def test_projects_crud_date_validation_and_lifecycle():
    """Verify project creation, date checks, search/pagination, edit, and lifecycle transitions."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        cookie, csrf = await _login(client, "admin@communitywater.org")

        # 1. Invalid date range rejected (422)
        bad_dates = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/projects",
            json={
                "name": "Invalid Date Project",
                "sector": "Water",
                "start_date": "2026-06-01",
                "end_date": "2026-05-01",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert bad_dates.status_code == 422
        assert bad_dates.json()["error"]["code"] == "VALIDATION_ERROR"

        # 2. Blank name rejected (422)
        blank_name = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/projects",
            json={"name": "   ", "sector": "Water", "start_date": "2026-06-01"},
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert blank_name.status_code == 422

        # 3. Valid project creation
        create_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/projects",
            json={
                "name": "Phase 6 Borewell Solarization",
                "sector": "Clean Energy",
                "operational_area": "Wardha Block",
                "objectives": "Install 15 solar pumps",
                "description": "Pilot solar water pumping stations",
                "start_date": "2026-05-01",
                "end_date": "2027-04-30",
                "status": "planned",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert create_res.status_code == 201
        proj = create_res.json()["data"]
        proj_id = proj["id"]
        assert proj["status"] == "planned"
        assert proj["total_allocated"] == "0.00"

        # 4. Search & list
        list_res = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/projects?search=Solarization",
            cookies={"ts360_session": cookie},
        )
        assert list_res.status_code == 200
        assert list_res.json()["meta"]["total"] == 1
        assert list_res.json()["data"][0]["id"] == proj_id

        # 5. Lifecycle transition: planned -> active -> closed -> active (rejected 409)
        upd_active = await client.patch(
            f"/api/v1/organizations/{ORG1_ID}/projects/{proj_id}",
            json={"status": "active", "operational_area": "Wardha & Hinganghat"},
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert upd_active.status_code == 200
        assert upd_active.json()["data"]["status"] == "active"

        upd_closed = await client.patch(
            f"/api/v1/organizations/{ORG1_ID}/projects/{proj_id}",
            json={"status": "closed"},
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert upd_closed.status_code == 200

        invalid_reopen = await client.patch(
            f"/api/v1/organizations/{ORG1_ID}/projects/{proj_id}",
            json={"status": "active"},
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert invalid_reopen.status_code == 409
        assert invalid_reopen.json()["error"]["code"] == "STATE_CONFLICT"


@pytest.mark.asyncio
async def test_grants_monetary_precision_and_duplicate_sanction_ref():
    """Verify grant creation, INR precision, float rejection, and duplicate sanction ref."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        cookie, csrf = await _login(client, "finance@communitywater.org")

        # 1. Non-INR currency rejected
        bad_curr = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants",
            json={
                "grant_name": "USD Grant",
                "funding_source": "Foreign Donor",
                "award_amount": "1000.00",
                "currency": "USD",
                "start_date": "2026-04-01",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert bad_curr.status_code == 422

        # 2. Excessive decimal precision (>2 decimal places) rejected
        bad_prec = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants",
            json={
                "grant_name": "Precision Grant",
                "funding_source": "Test Donor",
                "award_amount": "1000.125",
                "currency": "INR",
                "start_date": "2026-04-01",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert bad_prec.status_code == 422

        # 3. Valid grant with exact decimal paise
        sanction = f"REF-{uuid4().hex[:8]}"
        create_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants",
            json={
                "grant_name": "Phase 6 Water Quality Grant",
                "funding_source": "Maharashtra CSR Pool",
                "sanction_reference": sanction,
                "reporting_period": "FY2026-27",
                "award_amount": "1200000.75",
                "currency": "INR",
                "start_date": "2026-04-01",
                "end_date": "2027-03-31",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert create_res.status_code == 201
        grant_data = create_res.json()["data"]
        assert grant_data["award_amount"] == "1200000.75"
        assert grant_data["financial_summary"]["funds_received"] == "0.00"
        assert grant_data["financial_summary"]["undisbursed_award"] == "1200000.75"
        assert grant_data["financial_summary"]["recognized_expenditure"] is None

        # 4. Duplicate sanction_reference in same org rejected (409 DUPLICATE_RESOURCE)
        dup_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants",
            json={
                "grant_name": "Duplicate Ref Grant",
                "funding_source": "Another Donor",
                "sanction_reference": sanction.lower(),
                "award_amount": "50000.00",
                "currency": "INR",
                "start_date": "2026-04-01",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert dup_res.status_code == 409
        assert dup_res.json()["error"]["code"] == "DUPLICATE_RESOURCE"


@pytest.mark.asyncio
async def test_funding_receipts_and_idempotent_duplicate_prevention():
    """Verify receipt recording, exact summation, zero rejection, and idempotency."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        cookie, csrf = await _login(client, "finance@communitywater.org")

        # Create a fresh grant for ₹12,00,000.00
        g_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants",
            json={
                "grant_name": "Idempotency Test Grant",
                "funding_source": "CSR Trust",
                "award_amount": "1200000.00",
                "currency": "INR",
                "start_date": "2026-04-01",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert g_res.status_code == 201
        grant_id = g_res.json()["data"]["id"]

        # 1. Zero receipt rejected (422)
        zero_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/receipts",
            json={"amount": "0.00", "received_date": "2026-04-15"},
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert zero_res.status_code == 422

        # 2. Record Tranche 1: ₹6,00,000.00 with idempotency key
        idem_key = f"idem-{uuid4().hex[:12]}"
        r1 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/receipts",
            json={
                "amount": "600000.00",
                "received_date": "2026-04-15",
                "reference_number": "UTR-001",
                "idempotency_key": idem_key,
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert r1.status_code == 201
        assert r1.json()["summary"]["funds_received"] == "600000.00"
        assert r1.json()["summary"]["undisbursed_award"] == "600000.00"

        # 3. Retry identical payload with same idempotency_key -> 200 idempotent replay, no duplicate!
        replay = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/receipts",
            json={
                "amount": "600000.00",
                "received_date": "2026-04-15",
                "reference_number": "UTR-001",
                "idempotency_key": idem_key,
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert replay.status_code == 200
        assert replay.json()["idempotent_replay"] is True
        assert replay.json()["data"]["id"] == r1.json()["data"]["id"]
        assert replay.json()["summary"]["receipt_count"] == 1

        # 4. Reuse same idempotency_key with different amount -> 409 DUPLICATE_RESOURCE
        conflict = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/receipts",
            json={
                "amount": "400000.00",
                "received_date": "2026-04-15",
                "reference_number": "UTR-001",
                "idempotency_key": idem_key,
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert conflict.status_code == 409

        # 5. Record Tranche 2: ₹4,00,000.00 -> Total received = ₹10,00,000.00, Undisbursed = ₹2,00,000.00
        r2 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/receipts",
            json={
                "amount": "400000.00",
                "received_date": "2026-06-01",
                "reference_number": "UTR-002",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert r2.status_code == 201
        assert r2.json()["summary"]["funds_received"] == "1000000.00"
        assert r2.json()["summary"]["undisbursed_award"] == "200000.00"


@pytest.mark.asyncio
async def test_budget_allocation_revisions_history_and_concurrency():
    """
    Verify allocation creation, revision history preservation, current uniqueness,
    and concurrent revision safety (SELECT ... FOR UPDATE + partial unique index).
    """
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        cookie, csrf = await _login(client, "admin@communitywater.org")

        # Create fresh project & grant
        p_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/projects",
            json={"name": "Allocation Test Project", "sector": "Water", "start_date": "2026-04-01"},
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        proj_id = p_res.json()["data"]["id"]

        g_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants",
            json={
                "grant_name": "Allocation Test Grant",
                "funding_source": "CSR",
                "award_amount": "1000000.00",
                "currency": "INR",
                "start_date": "2026-04-01",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        grant_id = g_res.json()["data"]["id"]

        # 1. Create v1 allocation
        a1 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/allocations",
            json={
                "project_id": proj_id,
                "category": "Infrastructure",
                "allocated_amount": "400000.00",
                "effective_date": "2026-04-05",
                "notes": "Initial baseline",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert a1.status_code == 201
        v1_id = a1.json()["data"]["id"]
        assert a1.json()["data"]["revision_number"] == 1
        assert a1.json()["data"]["is_current"] is True

        # 2. Duplicate current allocation for same (grant, project, category) rejected (409)
        dup_alloc = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/allocations",
            json={
                "project_id": proj_id,
                "category": "Infrastructure",
                "allocated_amount": "500000.00",
            },
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert dup_alloc.status_code == 409

        # 3. Concurrent revisions targeting v1_id: exactly one succeeds (201) and one gets 409 STATE_CONFLICT
        res_a, res_b = await asyncio.gather(
            client.post(
                f"/api/v1/organizations/{ORG1_ID}/allocations/{v1_id}/revisions",
                json={"allocated_amount": "450000.00", "notes": "Concurrent rev A"},
                cookies={"ts360_session": cookie},
                headers=csrf,
            ),
            client.post(
                f"/api/v1/organizations/{ORG1_ID}/allocations/{v1_id}/revisions",
                json={"allocated_amount": "475000.00", "notes": "Concurrent rev B"},
                cookies={"ts360_session": cookie},
                headers=csrf,
            ),
        )
        statuses = sorted([res_a.status_code, res_b.status_code])
        assert statuses == [201, 409], f"Expected [201, 409], got {[res_a.status_code, res_b.status_code]}"
        v2_data = res_a.json()["data"] if res_a.status_code == 201 else res_b.json()["data"]
        v2_id = v2_data["id"]
        assert v2_data["revision_number"] == 2
        assert v2_data["supersedes_allocation_id"] == v1_id

        # 4. Revise v2 -> v3
        v3 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/allocations/{v2_id}/revisions",
            json={"allocated_amount": "520000.00", "notes": "Scope expansion"},
            cookies={"ts360_session": cookie},
            headers=csrf,
        )
        assert v3.status_code == 201
        v3_id = v3.json()["data"]["id"]
        assert v3.json()["data"]["revision_number"] == 3
        assert v3.json()["data"]["supersedes_allocation_id"] == v2_id

        # 5. History contains all 3 versions, only v3 is_current=True
        hist = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/allocations/{v3_id}/history",
            cookies={"ts360_session": cookie},
        )
        assert hist.status_code == 200
        rows = hist.json()["data"]
        assert [r["revision_number"] for r in rows] == [3, 2, 1]
        assert [r["is_current"] for r in rows] == [True, False, False]

        # 6. Current allocations list returns only v3 and totals match 520000.00
        list_cur = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/allocations",
            cookies={"ts360_session": cookie},
        )
        assert list_cur.status_code == 200
        assert len(list_cur.json()["data"]) == 1
        assert list_cur.json()["summary"]["total_allocated"] == "520000.00"
        assert list_cur.json()["summary"]["unallocated_award"] == "480000.00"


@pytest.mark.asyncio
async def test_cross_organization_relationships_authorization_and_csrf():
    """
    Verify:
    - Cross-org project reference in Org1 grant allocation rejected (422 at API, IntegrityError at DB)
    - Unrelated NGO B, Platform Admin, and Moderator concealed with 404
    - Assigned Reviewer can read scoped resources, denied 403 on financial writes
    - Missing/invalid CSRF header rejected with 403
    """
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ngo1_admin, csrf1 = await _login(client, "admin@communitywater.org")
        pa_cookie, csrf_pa = await _login(client, "platform@trustsetu.org")
        mod_cookie, _ = await _login(client, "moderator@janvishwas.org")
        rev_cookie, csrf_rev = await _login(client, "reviewer@audit.gov.in")

        # Create a project inside Org 2 using a temporary Org 2 admin
        org2_email = f"org2_admin_{uuid4().hex[:8]}@example.org"
        u_res = await client.post(
            "/api/v1/admin/users",
            json={"email": org2_email, "display_name": "Org 2 Admin", "initial_password": "Password123!"},
            cookies={"ts360_session": pa_cookie},
            headers=csrf_pa,
        )
        org2_user_id = u_res.json()["data"]["id"]

        async with AsyncSessionLocal() as session:
            await session.execute(
                text(
                    "INSERT INTO organization_memberships (organization_id, user_id, role, invitation_status, created_at) "
                    "VALUES (:org_id, :uid, 'NGO_ADMIN', 'active', NOW())"
                ),
                {"org_id": ORG2_ID, "uid": org2_user_id},
            )
            await session.commit()

        org2_cookie, csrf2 = await _login(client, org2_email, "Password123!")

        p2_res = await client.post(
            f"/api/v1/organizations/{ORG2_ID}/projects",
            json={"name": "Org2 Private Project", "sector": "Education", "start_date": "2026-04-01"},
            cookies={"ts360_session": org2_cookie},
            headers=csrf2,
        )
        assert p2_res.status_code == 201
        org2_proj_id = p2_res.json()["data"]["id"]

        # 1. Cross-organization project allocation rejected at API (422)
        cross_alloc = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/allocations",
            json={"project_id": org2_proj_id, "category": "CrossTenant", "allocated_amount": "1000.00"},
            cookies={"ts360_session": ngo1_admin},
            headers=csrf1,
        )
        assert cross_alloc.status_code == 422

        # 2. Cross-organization project FK rejected directly at PostgreSQL level!
        async with AsyncSessionLocal() as session:
            bad_alloc = BudgetAllocation(
                organization_id=UUID(ORG1_ID),
                grant_id=UUID(SEEDED_GRANT_ID),
                project_id=UUID(org2_proj_id),
                category="CrossDBTest",
                allocated_amount=Decimal("100.00"),
                effective_date=date(2026, 4, 1),
                revision_number=1,
                is_current=True,
                created_by=UUID("10000000-0000-0000-0000-000000000001"),
                created_at=datetime.now(tz=UTC),
            )
            session.add(bad_alloc)
            with pytest.raises(IntegrityError):
                await session.flush()
            await session.rollback()

        # 3. Org 2 user, Platform Admin, and Moderator receive 404 on Org 1 financial routes
        for bad_cookie in (org2_cookie, pa_cookie, mod_cookie):
            r_grants = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/grants",
                cookies={"ts360_session": bad_cookie},
            )
            assert r_grants.status_code == 404
            r_summary = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/financial-summary",
                cookies={"ts360_session": bad_cookie},
            )
            assert r_summary.status_code == 404

        # 4. Scoped Reviewer can READ Org 1 grants, but is DENIED (403) on WRITE
        rev_read = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}",
            cookies={"ts360_session": rev_cookie},
        )
        assert rev_read.status_code == 200
        assert rev_read.json()["data"]["financial_summary"]["award_amount"] == "1200000.00"

        rev_write = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/receipts",
            json={"amount": "100.00", "received_date": "2026-05-01"},
            cookies={"ts360_session": rev_cookie},
            headers=csrf_rev,
        )
        assert rev_write.status_code == 403

        # 5. Missing CSRF token rejected with 403
        no_csrf = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/projects",
            json={"name": "No CSRF", "sector": "Water", "start_date": "2026-04-01"},
            cookies={"ts360_session": ngo1_admin},
        )
        assert no_csrf.status_code == 403


@pytest.mark.asyncio
async def test_postgresql_rls_enforcement_as_app_role():
    """
    Execute direct SQL queries as restricted application DB role `trustsetu_app`
    (NOBYPASSRLS) to verify PostgreSQL Row-Level Security and DELETE restrictions.
    """
    async with AsyncSessionLocal() as session:
        # Ensure we are inside a transaction and switch role locally to trustsetu_app
        await session.execute(text("SET LOCAL ROLE trustsetu_app"))

        # 1. Without app.current_org_id set, trustsetu_app sees ZERO rows
        no_ctx_count = (await session.execute(text("SELECT count(*) FROM grants"))).scalar_one()
        assert no_ctx_count == 0

        # 2. With app.current_org_id = ORG1_ID, sees ORG1 grants only
        await session.execute(text(f"SET LOCAL app.current_org_id = '{ORG1_ID}'"))
        org1_count = (await session.execute(text("SELECT count(*) FROM grants"))).scalar_one()
        assert org1_count >= 1
        org2_leak = (
            await session.execute(text(f"SELECT count(*) FROM projects WHERE organization_id = '{ORG2_ID}'"))
        ).scalar_one()
        assert org2_leak == 0

        # 3. Attempting to INSERT a project for ORG2 while RLS context is ORG1 fails!
        with pytest.raises(ProgrammingError):
            await session.execute(
                text(
                    "INSERT INTO projects (organization_id, name, sector, start_date, created_by) "
                    "VALUES (:org2, 'RLS Bypass Attempt', 'Water', '2026-04-01', '10000000-0000-0000-0000-000000000001')"
                ),
                {"org2": ORG2_ID},
            )
        await session.rollback()

    # 4. Verify trustsetu_app cannot DELETE from funding_receipts, budget_allocations, or audit_events
    async with AsyncSessionLocal() as session:
        await session.execute(text("SET LOCAL ROLE trustsetu_app"))
        await session.execute(text(f"SET LOCAL app.current_org_id = '{ORG1_ID}'"))
        for immutable_tbl in ("funding_receipts", "budget_allocations", "audit_events"):
            with pytest.raises(ProgrammingError):
                await session.execute(text(f"DELETE FROM {immutable_tbl}"))
            await session.rollback()
            await session.execute(text("SET LOCAL ROLE trustsetu_app"))
            await session.execute(text(f"SET LOCAL app.current_org_id = '{ORG1_ID}'"))


@pytest.mark.asyncio
async def test_full_phase6_e2e_workflow_and_audit_trail():
    """
    End-to-end Phase 6 workflow:
    Login NGO Admin -> Create Project -> Create Grant -> Record Receipts ->
    Allocate Budget -> Revise Allocation -> Verify Revision History ->
    Verify Financial Dashboard Summary -> Verify Audit Events ->
    Verify NGO Finance permitted operations & Persistence across sessions.
    """
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        admin_cookie, admin_csrf = await _login(client, "admin@communitywater.org")

        # 1. Create Project
        proj_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/projects",
            json={
                "name": "E2E Village Watershed",
                "sector": "Water",
                "operational_area": "Amravati East",
                "objectives": "Check-dam construction",
                "start_date": "2026-04-01",
                "end_date": "2027-03-31",
                "status": "active",
            },
            cookies={"ts360_session": admin_cookie},
            headers=admin_csrf,
        )
        assert proj_res.status_code == 201
        project_id = proj_res.json()["data"]["id"]

        # 2. Create Grant (₹12,00,000.00) in reporting_period FY2027-28 to also verify period filtering
        grant_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants",
            json={
                "grant_name": "E2E Watershed Grant",
                "funding_source": "National CSR Fund",
                "sanction_reference": f"E2E-{uuid4().hex[:6]}",
                "reporting_period": "FY2027-28",
                "award_amount": "1200000.00",
                "currency": "INR",
                "start_date": "2027-04-01",
                "end_date": "2028-03-31",
            },
            cookies={"ts360_session": admin_cookie},
            headers=admin_csrf,
        )
        assert grant_res.status_code == 201
        grant_id = grant_res.json()["data"]["id"]

        # 3. Record Receipts totaling ₹10,00,000.00 (Admin + Finance user)
        r1 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/receipts",
            json={"amount": "600000.00", "received_date": "2026-04-10", "reference_number": "E2E-R1"},
            cookies={"ts360_session": admin_cookie},
            headers=admin_csrf,
        )
        assert r1.status_code == 201

        fin_cookie, fin_csrf = await _login(client, "finance@communitywater.org")
        r2 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/receipts",
            json={"amount": "400000.00", "received_date": "2026-05-15", "reference_number": "E2E-R2"},
            cookies={"ts360_session": fin_cookie},
            headers=fin_csrf,
        )
        assert r2.status_code == 201
        assert r2.json()["summary"]["funds_received"] == "1000000.00"
        assert r2.json()["summary"]["undisbursed_award"] == "200000.00"

        # 4. Allocate Budget & Revise as NGO Finance
        alloc_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/allocations",
            json={
                "project_id": project_id,
                "category": "Civil Works",
                "allocated_amount": "500000.00",
                "effective_date": "2026-04-12",
            },
            cookies={"ts360_session": fin_cookie},
            headers=fin_csrf,
        )
        assert alloc_res.status_code == 201
        alloc_v1_id = alloc_res.json()["data"]["id"]

        rev_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/allocations/{alloc_v1_id}/revisions",
            json={
                "allocated_amount": "750000.00",
                "effective_date": "2026-05-20",
                "notes": "Expanded retaining wall scope",
            },
            cookies={"ts360_session": fin_cookie},
            headers=fin_csrf,
        )
        assert rev_res.status_code == 201
        alloc_v2_id = rev_res.json()["data"]["id"]

        # 5. Verify Revision History
        hist_res = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/allocations/{alloc_v2_id}/history",
            cookies={"ts360_session": admin_cookie},
        )
        assert hist_res.status_code == 200
        assert len(hist_res.json()["data"]) == 2
        assert hist_res.json()["data"][0]["allocated_amount"] == "750000.00"
        assert hist_res.json()["data"][1]["allocated_amount"] == "500000.00"

        # 6. Verify Financial Summary Dashboard (both unfiltered and period-filtered)
        dash_all_res = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/financial-summary",
            cookies={"ts360_session": admin_cookie},
        )
        assert dash_all_res.status_code == 200
        dash_all = dash_all_res.json()["data"]
        assert dash_all["total_awarded"] == "2400000.00"
        assert dash_all["total_received"] == "2000000.00"
        assert dash_all["total_allocated"] == "1950000.00"
        assert dash_all["undisbursed_award"] == "400000.00"

        dash_res = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/financial-summary?reporting_period=FY2027-28",
            cookies={"ts360_session": admin_cookie},
        )
        assert dash_res.status_code == 200
        dash = dash_res.json()["data"]
        assert dash["total_awarded"] == "1200000.00"
        assert dash["total_received"] == "1000000.00"
        assert dash["total_allocated"] == "750000.00"
        assert dash["undisbursed_award"] == "200000.00"

        # 7. Verify Audit Events recorded for all actions
        audit_res = await client.get(
            f"/api/v1/organizations/{ORG1_ID}/audit-events?page_size=20",
            cookies={"ts360_session": admin_cookie},
        )
        assert audit_res.status_code == 200
        events = {e["event_type"] for e in audit_res.json()["data"]}
        assert {
            "project.created",
            "grant.created",
            "funding_receipt.created",
            "budget_allocation.created",
            "budget_allocation.revised",
        }.issubset(events)
