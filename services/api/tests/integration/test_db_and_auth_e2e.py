"""
Integration test suite verifying database integrity, authentication, authorization,
financial correctness, and public JANVISHWAS transparency endpoints against real PostgreSQL.
"""

from decimal import Decimal
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.main import app
from trustsetu.models.evidence import Document, DocumentVersion, SourceRecord
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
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
    PublicSnapshot,
    PublicSnapshotItem,
)


@pytest.mark.asyncio
async def test_database_tables_and_seed_counts():
    """Verify seeded rows are present and accessible in PostgreSQL."""
    async with AsyncSessionLocal() as session:
        users_count = (await session.execute(select(func.count(User.id)))).scalar_one()
        assert users_count == 5

        orgs_count = (await session.execute(select(func.count(Organization.id)))).scalar_one()
        assert orgs_count == 2

        grants_count = (await session.execute(select(func.count(Grant.id)))).scalar_one()
        assert grants_count == 1

        receipts_count = (await session.execute(select(func.count(FundingReceipt.id)))).scalar_one()
        assert receipts_count == 2

        expenses_count = (await session.execute(select(func.count(Expenditure.id)))).scalar_one()
        assert expenses_count == 7

        snapshots_count = (await session.execute(select(func.count(PublicSnapshot.id)))).scalar_one()
        assert snapshots_count == 1


@pytest.mark.asyncio
async def test_golden_financial_arithmetic():
    """
    Verify the golden test financial totals match PRD §8.7 and DATABASE.md §7:
    Award: ₹12,00,000 | Received: ₹10,00,000 | Posted Spend: ₹7,60,000
    Remaining Award: ₹4,40,000 | Remaining Received: ₹2,40,000 | Undisbursed: ₹2,00,000
    """
    grant_id = UUID("aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa")

    async with AsyncSessionLocal() as session:
        grant = (await session.execute(select(Grant).where(Grant.id == grant_id))).scalar_one()
        award_amount = grant.award_amount

        receipts_sum = (
            await session.execute(
                select(func.sum(FundingReceipt.amount)).where(FundingReceipt.grant_id == grant_id)
            )
        ).scalar_one()

        posted_spend_sum = (
            await session.execute(
                select(func.sum(Expenditure.amount)).where(
                    Expenditure.grant_id == grant_id,
                    Expenditure.status == "posted",
                )
            )
        ).scalar_one()

        assert award_amount == Decimal("1200000.00")
        assert receipts_sum == Decimal("1000000.00")
        assert posted_spend_sum == Decimal("760000.00")

        # Deterministic formula derivations
        remaining_award = award_amount - posted_spend_sum
        remaining_received_funds = receipts_sum - posted_spend_sum
        undisbursed_award = award_amount - receipts_sum

        assert remaining_award == Decimal("440000.00")
        assert remaining_received_funds == Decimal("240000.00")
        assert undisbursed_award == Decimal("200000.00")


@pytest.mark.asyncio
async def test_auth_login_success():
    """Verify login with seeded credentials returns identity, session cookie, and CSRF token."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin@communitywater.org",
                "password": "DemoPassword123!",
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert "data" in body
        assert body["data"]["email"] == "admin@communitywater.org"
        assert body["data"]["display_name"] == "Ananya Sharma (NGO Admin)"
        assert len(body["data"]["organization_memberships"]) == 1
        assert body["data"]["organization_memberships"][0]["role"] == "NGO_ADMIN"

        # Check HttpOnly cookie
        assert "ts360_session" in response.cookies

        # Check CSRF token header
        assert "x-csrf-token" in response.headers


@pytest.mark.asyncio
async def test_auth_login_invalid_password():
    """Verify login with incorrect password fails with 401 and generic message."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin@communitywater.org",
                "password": "WrongPassword999!",
            },
        )
        assert response.status_code == 401
        body = response.json()
        assert body["error"]["code"] == "INVALID_CREDENTIALS"
        assert "ts360_session" not in response.cookies


@pytest.mark.asyncio
async def test_auth_session_lifecycle():
    """Verify login -> get /auth/me -> logout -> get /auth/me fails."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Login
        login_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "finance@communitywater.org",
                "password": "DemoPassword123!",
            },
        )
        assert login_res.status_code == 200
        session_token = login_res.cookies["ts360_session"]

        # 2. Get current identity with session cookie
        me_res = await client.get(
            "/api/v1/auth/me",
            cookies={"ts360_session": session_token},
        )
        assert me_res.status_code == 200
        assert me_res.json()["data"]["email"] == "finance@communitywater.org"

        # 3. Logout
        logout_res = await client.post("/api/v1/auth/logout")
        assert logout_res.status_code == 204

        # 4. Request without cookie returns 401
        unauth_res = await client.get("/api/v1/auth/me")
        assert unauth_res.status_code == 401
        assert unauth_res.json()["error"]["code"] == "AUTH_REQUIRED"


@pytest.mark.asyncio
async def test_tenant_isolation_membership():
    """Verify NGO Admin of Org 1 has no membership or rights in Org 2."""
    org1_id = UUID("11111111-1111-1111-1111-111111111111")
    org2_id = UUID("22222222-2222-2222-2222-222222222222")

    async with AsyncSessionLocal() as session:
        admin_user = (
            await session.execute(
                select(User).where(User.email == "admin@communitywater.org")
            )
        ).scalar_one()

        # Memberships for this user
        memberships = (
            await session.execute(
                select(OrganizationMembership).where(
                    OrganizationMembership.user_id == admin_user.id,
                    OrganizationMembership.revoked_at.is_(None),
                )
            )
        ).scalars().all()

        user_org_ids = {m.organization_id for m in memberships}
        assert org1_id in user_org_ids
        assert org2_id not in user_org_ids  # Tenant isolation verified


@pytest.mark.asyncio
async def test_public_janvishwas_search():
    """Verify anonymous discovery lists only published organizations."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Search all
        response = await client.get("/api/v1/public/ngos")
        assert response.status_code == 200
        body = response.json()
        assert body["meta"]["total"] >= 1
        org_names = [o["public_name"] for o in body["data"]]
        assert "Community Water Access Initiative" in org_names
        # Org 2 is NOT published (draft only), must not appear
        assert "Pratham Shiksha Foundation" not in org_names

        # 2. Search with filter
        filtered_res = await client.get("/api/v1/public/ngos?state=Maharashtra")
        assert filtered_res.status_code == 200
        assert len(filtered_res.json()["data"]) >= 1

        # 3. Search non-matching
        no_match_res = await client.get("/api/v1/public/ngos?search=NonExistentOrgName999")
        assert no_match_res.status_code == 200
        assert len(no_match_res.json()["data"]) == 0


@pytest.mark.asyncio
async def test_public_janvishwas_detail_profile():
    """Verify public profile retrieves only approved disclosure items with source provenance."""
    org1_id = "11111111-1111-1111-1111-111111111111"
    org2_id = "22222222-2222-2222-2222-222222222222"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Published profile returns 200
        res = await client.get(f"/api/v1/public/ngos/{org1_id}")
        assert res.status_code == 200
        profile = res.json()["data"]

        assert profile["organization"]["public_name"] == "Community Water Access Initiative"
        assert profile["publication"]["version_number"] == 1
        assert len(profile["funding"]) >= 2
        assert len(profile["expenditure"]) >= 1
        assert len(profile["transparency_indicators"]) >= 1

        # Verify source verification statuses are present and un-inflated
        statuses = {item["source_status"] for item in profile["funding"] + profile["expenditure"]}
        assert "REVIEWED_FOR_CONSISTENCY" in statuses

        # Unpublished profile returns 404
        unpub_res = await client.get(f"/api/v1/public/ngos/{org2_id}")
        assert unpub_res.status_code == 404
        assert unpub_res.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
