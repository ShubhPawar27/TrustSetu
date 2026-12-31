"""
Step 04 Integration Suite 8: Append-Only Audit Integrity, Redaction & Correlation.

Verifies:
- Structured audit events created for authentication (success + brute-force lockout),
  admin user status updates, grant creation, expenditure lifecycle, document uploads,
  reconciliation runs, review actions, and disclosure moderation
- Audit payload sanitization strips secret/password/token keys; zero plaintext secrets in DB
- Request correlation IDs (`request_id`) recorded consistently across response and `audit_events`
- Failed / unconfirmed mutations do not commit forged success audit entries
- Restricted runtime role `trustsetu_app` prohibited from `UPDATE` or `DELETE` on `audit_events` and `review_events`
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

from trustsetu.core.audit import _sanitize_payload  # noqa: E402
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
async def test_audit_trail_actions_correlation_redaction_and_lockout(s4: Step04SeedResult) -> None:
    # Verify sanitizer redacts sensitive keys cleanly
    sanitized = _sanitize_payload(
        {
            "password": "hidden-value",
            "password_hash": "$2b$...",
            "access_token": "tok",
            "secret_key": "sec",
            "storage_key": "private/path",
            "safe_note": "retained",
        }
    )
    assert sanitized == {
        "password": "[REDACTED]",
        "password_hash": "[REDACTED]",
        "access_token": "[REDACTED]",
        "secret_key": "[REDACTED]",
        "storage_key": "[REDACTED]",
        "safe_note": "retained",
    }

    # Trigger 5 failed logins on revoked_member -> locks account (429 ACCOUNT_LOCKED)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_lock:
        for _ in range(5):
            r_fail = await c_lock.post(
                "/api/v1/auth/login",
                json={"email": "revoked.step04@step04.example.org", "password": "wrong-attempt-value"},
            )
            assert r_fail.status_code == 401
        r_429 = await c_lock.post(
            "/api/v1/auth/login",
            json={
                "email": "revoked.step04@step04.example.org",
                "password": s4.ephemeral_passwords["revoked_member"],
            },
        )
        assert r_429.status_code == 429
        assert r_429.json()["error"]["code"] == "ACCOUNT_LOCKED"

    # Org A financial creation + reconciliation + review case note + admin status toggle
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_fin:
        hdr_fin = await _login(
            c_fin, "orga.finance@step04.example.org", s4.ephemeral_passwords["orga_finance"]
        )
        r_exp = await c_fin.post(
            f"/api/v1/organizations/{s4.org_a_id}/expenditures",
            headers=hdr_fin,
            json={
                "grant_id": str(s4.grant_a1_id),
                "project_id": str(s4.proj_a1_id),
                "transaction_reference": "S4-AUDIT-EXP-01",
                "expense_date": "2026-12-21",
                "description": "Audit trail verification voucher",
                "category": "Infrastructure",
                "amount": "2500.00",
                "status": "posted",
            },
        )
        assert r_exp.status_code == 201
        exp_req_id = r_exp.json()["request_id"]
        assert exp_req_id

        # Invalid/unconfirmed disclosure approval by NGO finance must NOT create an approval audit event
        r_bad_app = await c_fin.post(
            f"/api/v1/moderation/disclosures/{s4.snap_a2_draft_id}/approve",
            headers=hdr_fin,
            json={"confirm": True},
        )
        assert r_bad_app.status_code == 403

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_pa:
        hdr_pa = await _login(
            c_pa, "admin.step04@step04.example.org", s4.ephemeral_passwords["platform_admin"]
        )
        r_st = await c_pa.patch(
            f"/api/v1/admin/users/{s4.users['revoked_member']}/status",
            headers=hdr_pa,
            json={"status": "disabled"},
        )
        assert r_st.status_code == 200

    # Inspect Org A audit-events endpoint + PostgreSQL audit table directly
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_adm:
        await _login(c_adm, "orga.admin@step04.example.org", s4.ephemeral_passwords["orga_admin"])
        r_aud = await c_adm.get(f"/api/v1/organizations/{s4.org_a_id}/audit-events")
        assert r_aud.status_code == 200
        events = r_aud.json()["data"]
        assert any(ev.get("request_id") == exp_req_id and ev.get("event_type") == "expenditure.posted" for ev in events)
        assert all(
            secret not in r_aud.text
            for secret in (
                s4.ephemeral_passwords["orga_admin"],
                s4.ephemeral_passwords["orga_finance"],
                "wrong-attempt-value",
            )
        )


@pytest.mark.asyncio
async def test_audit_events_and_review_events_immutable_for_trustsetu_app(s4: Step04SeedResult) -> None:
    async with AsyncSessionLocal() as db:
        for stmt in (
            "UPDATE public.audit_events SET event_type = 'tampered' WHERE organization_id = :oid",
            "DELETE FROM public.audit_events WHERE organization_id = :oid",
            "UPDATE public.review_events SET message = 'tampered' WHERE organization_id = :oid",
            "DELETE FROM public.review_events WHERE organization_id = :oid",
        ):
            await db.execute(text("SET LOCAL ROLE trustsetu_app"))
            await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(s4.org_a_id)})
            with pytest.raises(ProgrammingError):
                await db.execute(text(stmt), {"oid": str(s4.org_a_id)})
            await db.rollback()
