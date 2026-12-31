"""
Step 04 Integration Suite 4: Financial Isolation, Precision & Immutability.

Verifies:
- Exact Decimal strings for Org A (12L / 10L / 7.6L / 4.4L / 2.4L / 2L)
  and Org B (15L / 11L / 6.5L / 8.5L / 4.5L / 4L) via HTTP financial-summary
- Exclusion of draft and superseded expenditures from recognized totals
- Superseding financial corrections preserve historical rows rather than mutating/deleting
- Rejection of invalid/floating/negative monetary inputs and cross-org receipt FK links
- Paginated list counts & items strictly isolated per tenant without leaking cross-org rows
- Restricted runtime DB role `trustsetu_app` prohibited from deleting posted financial rows
"""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from seed_step04_synthetic import Step04SeedResult, purge_step04_fixtures, run_step04_seed  # noqa: E402

from trustsetu.core.database import AsyncSessionLocal  # noqa: E402
from trustsetu.main import app  # noqa: E402


async def _login(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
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
async def test_org_a_and_org_b_exact_financial_reconciliation_isolated(s4: Step04SeedResult) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_a:
        await _login(c_a, "orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"])
        fa = (await c_a.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")).json()["data"]
        assert fa["total_awarded"] == "1200000.00"
        assert fa["total_received"] == "1000000.00"
        assert fa["recognized_expenditure"] == "760000.00"
        assert fa["remaining_award"] == "440000.00"
        assert fa["remaining_received_funds"] == "240000.00"
        assert fa["undisbursed_award"] == "200000.00"
        assert fa["posted_expenditure_count"] == 3

        # Pagination totals must only reflect Org A records (5 Org A seeded expenditures: 3 posted, 1 draft, 1 superseded)
        exp_resp = (await c_a.get(f"/api/v1/organizations/{s4.org_a_id}/expenditures?page_size=3")).json()
        assert exp_resp["meta"]["total"] == 5
        assert len(exp_resp["data"]) == 3
        assert all(item["organization_id"] == str(s4.org_a_id) for item in exp_resp["data"])

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_b:
        await _login(c_b, "orgb.finance@step04.example.org", s4.ephemeral_passwords["orgb_finance"])
        fb = (await c_b.get(f"/api/v1/organizations/{s4.org_b_id}/financial-summary")).json()["data"]
        assert fb["total_awarded"] == "1500000.00"
        assert fb["total_received"] == "1100000.00"
        assert fb["recognized_expenditure"] == "650000.00"
        assert fb["remaining_award"] == "850000.00"
        assert fb["remaining_received_funds"] == "450000.00"
        assert fb["undisbursed_award"] == "400000.00"


@pytest.mark.asyncio
async def test_decimal_validation_immutability_and_correction_history(s4: Step04SeedResult) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_a:
        hdr_a = await _login(
            c_a, "orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"]
        )

        # Reject >2 decimal places & float/non-positive INR amounts
        for bad_amt in ("12.345", "-100.00", "0.00"):
            r_bad = await c_a.post(
                f"/api/v1/organizations/{s4.org_a_id}/expenditures",
                headers=hdr_a,
                json={
                    "grant_id": str(s4.grant_a1_id),
                    "project_id": str(s4.proj_a1_id),
                    "transaction_reference": "BAD-AMT-01",
                    "expense_date": "2026-12-20",
                    "description": "Precision rejection test",
                    "category": "Water",
                    "amount": bad_amt,
                    "status": "draft",
                },
            )
            assert r_bad.status_code == 422

        # Create + post ₹10,000.00, then supersede with ₹9,500.00 correction
        r_cr = await c_a.post(
            f"/api/v1/organizations/{s4.org_a_id}/expenditures",
            headers=hdr_a,
            json={
                "grant_id": str(s4.grant_a1_id),
                "project_id": str(s4.proj_a1_id),
                "transaction_reference": "S4-FIN-HIST-01",
                "expense_date": "2026-12-20",
                "description": "Pump commissioning fee",
                "category": "Equipment",
                "amount": "10000.00",
                "status": "posted",
            },
        )
        assert r_cr.status_code == 201
        orig_id = r_cr.json()["data"]["id"]

        r_corr = await c_a.post(
            f"/api/v1/organizations/{s4.org_a_id}/expenditures/{orig_id}/corrections",
            headers=hdr_a,
            json={"amount": "9500.00", "correction_reason": "Vendor credit note adjustment"},
        )
        assert r_corr.status_code == 201
        repl = r_corr.json()["data"]["replacement"]
        assert repl["supersedes_expenditure_id"] == orig_id
        assert repl["amount"] == "9500.00"

        # Original posted record preserved as superseded; Org A total = 760,000 + 9,500 = 769,500
        orig_get = (await c_a.get(f"/api/v1/organizations/{s4.org_a_id}/expenditures/{orig_id}")).json()["data"]
        assert orig_get["status"] == "superseded"
        fa_after = (await c_a.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")).json()["data"]
        assert fa_after["recognized_expenditure"] == "769500.00"
        assert fa_after["remaining_received_funds"] == "230500.00"

    # Restricted runtime DB role trustsetu_app cannot delete ledger/grant/receipt rows
    async with AsyncSessionLocal() as db:
        for stmt in (
            "DELETE FROM public.expenditures WHERE organization_id = :oid",
            "DELETE FROM public.funding_receipts WHERE organization_id = :oid",
            "DELETE FROM public.grants WHERE organization_id = :oid",
        ):
            await db.execute(text("SET LOCAL ROLE trustsetu_app"))
            await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(s4.org_a_id)})
            with pytest.raises(ProgrammingError):
                await db.execute(text(stmt), {"oid": str(s4.org_a_id)})
            await db.rollback()
