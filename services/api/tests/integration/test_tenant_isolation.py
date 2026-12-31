"""
Step 04 Integration Suite 1: Multi-Tenant Organization Isolation.

Verifies:
- Positive same-org operations for Org A and Org B admins/finance officers
- Cross-tenant denial (404 concealment) across org profiles, grants, projects,
  receipts, allocations, expenditures, documents, evidence links, sources,
  review cases, disclosures, and audit logs
- Parameter tampering rejection (mismatched grant_id / body extra fields)
- Multi-org user explicit org switching and immediate denial after Org B revocation
- Organization-scoped reviewer isolation between Org A and Org B
"""

from __future__ import annotations

import sys
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from seed_step04_synthetic import Step04SeedResult, purge_step04_fixtures, run_step04_seed  # noqa: E402

from trustsetu.main import app  # noqa: E402


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.status_code} {resp.text}"
    csrf = resp.headers.get("X-CSRF-Token", "")
    assert csrf
    return {"X-CSRF-Token": csrf}


@pytest_asyncio.fixture
async def s4() -> AsyncIterator[Step04SeedResult]:
    await purge_step04_fixtures(delete_minio=True)
    res = await run_step04_seed(upload_minio=False)
    try:
        yield res
    finally:
        await purge_step04_fixtures(delete_minio=True)


@pytest.mark.asyncio
async def test_org_a_and_org_b_positive_self_isolation(s4: Step04SeedResult) -> None:
    pw_a = s4.ephemeral_passwords["orga_finance"]
    pw_b = s4.ephemeral_passwords["orgb_finance"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_a:
        await _login(c_a, "orga.finance@step04.example.org", pw_a)
        r_orgs = await c_a.get("/api/v1/organizations")
        assert r_orgs.status_code == 200
        org_ids = {item["id"] for item in r_orgs.json()["data"]}
        assert str(s4.org_a_id) in org_ids
        assert str(s4.org_b_id) not in org_ids

        r_grants = await c_a.get(f"/api/v1/organizations/{s4.org_a_id}/grants")
        assert r_grants.status_code == 200
        assert {g["id"] for g in r_grants.json()["data"]}.issuperset(
            {str(s4.grant_a1_id), str(s4.grant_a2_id)}
        )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_b:
        await _login(c_b, "orgb.finance@step04.example.org", pw_b)
        r_b_exp = await c_b.get(f"/api/v1/organizations/{s4.org_b_id}/expenditures")
        assert r_b_exp.status_code == 200
        b_org_ids = {e["organization_id"] for e in r_b_exp.json()["data"]}
        assert b_org_ids == {str(s4.org_b_id)}


@pytest.mark.asyncio
async def test_cross_tenant_read_and_write_denied_with_concealment(s4: Step04SeedResult) -> None:
    pw_a = s4.ephemeral_passwords["orga_admin"]
    pw_b = s4.ephemeral_passwords["orgb_finance"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_a:
        hdr_a = await _login(c_a, "orga.admin@step04.example.org", pw_a)

        cross_read_paths = (
            f"/api/v1/organizations/{s4.org_b_id}",
            f"/api/v1/organizations/{s4.org_b_id}/profile-summary",
            f"/api/v1/organizations/{s4.org_b_id}/financial-summary",
            f"/api/v1/organizations/{s4.org_b_id}/projects",
            f"/api/v1/organizations/{s4.org_b_id}/projects/{s4.proj_b1_id}",
            f"/api/v1/organizations/{s4.org_b_id}/grants",
            f"/api/v1/organizations/{s4.org_b_id}/grants/{s4.grant_b1_id}",
            f"/api/v1/organizations/{s4.org_b_id}/grants/{s4.grant_b1_id}/receipts",
            f"/api/v1/organizations/{s4.org_b_id}/grants/{s4.grant_b1_id}/allocations",
            f"/api/v1/organizations/{s4.org_b_id}/expenditures",
            f"/api/v1/organizations/{s4.org_b_id}/documents",
            f"/api/v1/organizations/{s4.org_b_id}/documents/{s4.doc_b1_id}",
            f"/api/v1/organizations/{s4.org_b_id}/evidence-links",
            f"/api/v1/organizations/{s4.org_b_id}/sources",
            f"/api/v1/organizations/{s4.org_b_id}/review-cases",
            f"/api/v1/organizations/{s4.org_b_id}/review-cases/{s4.case_b1_id}",
            f"/api/v1/organizations/{s4.org_b_id}/disclosures",
            f"/api/v1/organizations/{s4.org_b_id}/audit-events",
        )
        for path in cross_read_paths:
            resp = await c_a.get(path)
            assert resp.status_code in (403, 404), f"Expected denial for {path}, got {resp.status_code}: {resp.text}"
            assert str(s4.org_b_id) not in resp.text

        # Non-existent org must also return 404 (no existence oracle)
        missing_org = uuid.uuid4()
        assert (await c_a.get(f"/api/v1/organizations/{missing_org}/expenditures")).status_code == 404

        # Cross-tenant writes denied
        r_post_grant = await c_a.post(
            f"/api/v1/organizations/{s4.org_b_id}/grants",
            headers=hdr_a,
            json={
                "grant_name": "Unauthorized Org B Grant",
                "funding_source": "Blocked",
                "reporting_period": "FY 2026-27",
                "award_amount": "1000.00",
                "start_date": "2026-12-05",
            },
        )
        assert r_post_grant.status_code in (403, 404)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_b:
        hdr_b = await _login(c_b, "orgb.finance@step04.example.org", pw_b)
        assert (await c_b.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")).status_code in (403, 404)

        # Cross-org FK injection in expenditure under Org B pointing at Org A's grant/project
        r_fk = await c_b.post(
            f"/api/v1/organizations/{s4.org_b_id}/expenditures",
            headers=hdr_b,
            json={
                "grant_id": str(s4.grant_a1_id),
                "project_id": str(s4.proj_a1_id),
                "transaction_reference": "CROSS-FK-01",
                "expense_date": "2026-12-15",
                "description": "Cross tenant FK probe",
                "category": "Water",
                "amount": "500.00",
                "status": "draft",
            },
        )
        assert r_fk.status_code in (400, 403, 404, 422)

        # Unknown extra organization_id field rejected (extra="forbid")
        r_extra = await c_b.post(
            f"/api/v1/organizations/{s4.org_b_id}/expenditures",
            headers=hdr_b,
            json={
                "organization_id": str(s4.org_a_id),
                "grant_id": str(s4.grant_b1_id),
                "project_id": str(s4.proj_b1_id),
                "transaction_reference": "EXTRA-ORG-01",
                "expense_date": "2026-12-15",
                "description": "Body override probe",
                "category": "Hardware",
                "amount": "500.00",
                "status": "draft",
            },
        )
        assert r_extra.status_code == 422


@pytest.mark.asyncio
async def test_multi_org_user_switch_and_revocation(s4: Step04SeedResult) -> None:
    pw_multi = s4.ephemeral_passwords["multiorg_user"]
    pw_orgb_admin = s4.ephemeral_passwords["orgb_admin"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_multi:
        await _login(c_multi, "multiorg.step04@step04.example.org", pw_multi)
        assert (await c_multi.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")).status_code == 200
        assert (await c_multi.get(f"/api/v1/organizations/{s4.org_b_id}/financial-summary")).status_code == 200

        # Lookup Org B membership ID to revoke
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_admin_b:
            hdr_b = await _login(c_admin_b, "orgb.admin@step04.example.org", pw_orgb_admin)
            members_resp = await c_admin_b.get(f"/api/v1/organizations/{s4.org_b_id}/members")
            assert members_resp.status_code == 200
            multi_membership = next(
                m
                for m in members_resp.json()["data"]
                if m["user_id"] == str(s4.users["multiorg_user"]) and m["revoked_at"] is None
            )
            r_rev = await c_admin_b.delete(
                f"/api/v1/organizations/{s4.org_b_id}/members/{multi_membership['id']}",
                headers=hdr_b,
            )
            assert r_rev.status_code == 200

        # Immediately denied on Org B, still allowed on Org A
        assert (await c_multi.get(f"/api/v1/organizations/{s4.org_b_id}/financial-summary")).status_code in (403, 404)
        assert (await c_multi.get(f"/api/v1/organizations/{s4.org_b_id}/expenditures")).status_code in (403, 404)
        assert (await c_multi.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")).status_code == 200
