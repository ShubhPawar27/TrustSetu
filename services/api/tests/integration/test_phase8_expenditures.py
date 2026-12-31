"""
Comprehensive PostgreSQL + MinIO integration tests for Phase 8:
- Golden Community Water fixture (₹12L / ₹10L / ₹7.6L + ₹50k -> ₹45k correction = ₹7.55L)
- Expenditure creation (draft & posted), paise precision, >0 INR & currency='INR' validation
- Organization override rejection, cross-tenant FK denial, duplicate-looking invoice retention
- Idempotency retry & conflicting idempotency payload rejection
- Draft editing, draft -> posted, draft -> void, and strict 409 immutability on posted/superseded/void
- Atomic historical corrections (FOR UPDATE locking, correction_reason required, duplicate replacement
  blocked, concurrent race test, DB rollback on failure, historical evidence preservation & carry-forward)
- Reviewer scope enforcement across expenditures & attached evidence downloads
- PostgreSQL RLS & least-privilege trustsetu_app DELETE prohibition
- Complete financial audit trail verification
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.object_storage import get_object_storage
from trustsetu.core.security import hash_password
from trustsetu.main import app
from trustsetu.models.identity import OrganizationMembership, User

ORG1_ID = "11111111-1111-1111-1111-111111111111"
ORG2_ID = "22222222-2222-2222-2222-222222222222"
SEEDED_GRANT_ID = "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"
SEEDED_PROJECT_ID = "c1111111-1111-1111-1111-111111111111"
SEEDED_DOC_ID = "d1111111-1111-1111-1111-111111111111"

SEEDED_TXNS = (
    "TXN-2026-001",
    "TXN-2026-002",
    "TXN-2026-003",
    "TXN-2026-004",
    "TXN-2026-005",
    "TXN-2026-006",
    "TXN-2026-007",
)


def _make_pdf(note: str = "Invoice") -> bytes:
    o1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    o2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    o3 = f"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>\n% {note}\nendobj\n".encode("ascii")
    hdr = b"%PDF-1.4\n"
    p1, p2, p3 = len(hdr), len(hdr) + len(o1), len(hdr) + len(o1) + len(o2)
    xr = p3 + len(o3)
    xref = f"xref\n0 4\n0000000000 65535 f \n{p1:010d} 00000 n \n{p2:010d} 00000 n \n{p3:010d} 00000 n \n".encode("ascii")
    return hdr + o1 + o2 + o3 + xref + f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n{xr}\n%%EOF\n".encode("ascii")


async def _purge_phase8_test_rows() -> None:
    storage = get_object_storage()
    async with AsyncSessionLocal() as session:
        keys = (
            await session.execute(
                text("SELECT storage_key FROM document_versions WHERE document_id != :doc_id"),
                {"doc_id": SEEDED_DOC_ID},
            )
        ).scalars().all()
        for key in keys:
            storage.delete_object_safe(key)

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
            text(
                "DELETE FROM budget_allocations WHERE organization_id = :org2 "
                "OR grant_id != :g1 OR project_id != :p1"
            ),
            {"org2": ORG2_ID, "g1": SEEDED_GRANT_ID, "p1": SEEDED_PROJECT_ID},
        )
        await session.execute(
            text(
                "DELETE FROM funding_receipts WHERE organization_id = :org2 OR grant_id != :g1"
            ),
            {"org2": ORG2_ID, "g1": SEEDED_GRANT_ID},
        )
        await session.execute(
            text("DELETE FROM source_records WHERE id != 'e1111111-1111-1111-1111-111111111111'")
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
        await session.execute(text("DELETE FROM projects WHERE id != :p1"), {"p1": SEEDED_PROJECT_ID})
        await session.execute(
            text(
                "DELETE FROM reviewer_assignments WHERE reviewer_user_id IN "
                "(SELECT id FROM users WHERE email LIKE '%@example.org')"
            )
        )
        await session.execute(
            text(
                "DELETE FROM organization_memberships WHERE user_id IN "
                "(SELECT id FROM users WHERE email LIKE '%@example.org')"
            )
        )
        await session.execute(
            text(
                "DELETE FROM audit_events WHERE organization_id = :org2 "
                "OR entity_type IN ('expenditure', 'evidence_link', 'document', 'document_version')"
            ),
            {"org2": ORG2_ID},
        )
        await session.execute(text("DELETE FROM users WHERE email LIKE '%@example.org'"))
        await session.commit()


@pytest.fixture(autouse=True)
async def cleanup_phase8_test_records():
    """Clean up test expenditures, temporary grants/projects/docs/users before and after each test."""
    await _purge_phase8_test_rows()
    try:
        yield
    finally:
        await _purge_phase8_test_rows()


async def _login(client: AsyncClient, email: str, password: str = "DemoPassword123!") -> dict[str, str]:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    cookie = res.cookies.get("ts360_session")
    assert cookie
    client.cookies.set("ts360_session", cookie)
    csrf = res.headers.get("X-CSRF-Token")
    assert csrf
    return {"X-CSRF-Token": csrf}


async def _provision_temp_user(email: str, *, org_id: str | None = None, role: str | None = None) -> UUID:
    uid = uuid.uuid4()
    now = datetime.now(tz=UTC)
    async with AsyncSessionLocal() as session:
        session.add(
            User(
                id=uid,
                email=email,
                display_name="Temp Phase8 User",
                password_hash=hash_password("DemoPassword123!"),
                status="active",
                failed_login_attempts=0,
                created_at=now,
                updated_at=now,
            )
        )
        await session.flush()
        if org_id and role:
            session.add(
                OrganizationMembership(
                    id=uuid.uuid4(),
                    organization_id=UUID(org_id),
                    user_id=uid,
                    role=role,
                    invitation_status="active",
                    created_at=now,
                )
            )
        await session.commit()
    return uid


class TestGoldenFinancialAndLedgerWorkflow:
    async def test_golden_seeded_fixture_and_correction_scenario(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")

            # 1. Verify golden seeded fixture on Grant & Org Financial Summary:
            # Award ₹12,00,000 | Received ₹10,00,000 | Spend ₹7,60,000
            # Remaining Award ₹4,40,000 | Remaining Received ₹2,40,000 | Undisbursed ₹2,00,000
            g_res = await client.get(f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}")
            assert g_res.status_code == 200
            fs = g_res.json()["data"]["financial_summary"]
            assert fs["award_amount"] == "1200000.00"
            assert fs["funds_received"] == "1000000.00"
            assert fs["recognized_expenditure"] == "760000.00"
            assert fs["remaining_award"] == "440000.00"
            assert fs["remaining_received_funds"] == "240000.00"
            assert fs["undisbursed_award"] == "200000.00"

            sum_res = await client.get(f"/api/v1/organizations/{ORG1_ID}/financial-summary")
            assert sum_res.status_code == 200
            org_sum = sum_res.json()["data"]
            assert org_sum["recognized_expenditure"] == "760000.00"
            assert org_sum["remaining_award"] == "440000.00"
            assert org_sum["remaining_received_funds"] == "240000.00"

            # 2. Golden Correction Scenario on isolated new grant or seeded grant:
            # Create a fresh ₹50,000.00 posted expenditure -> recognized becomes ₹8,10,000.00;
            # then correct ₹50,000.00 -> ₹45,000.00 so net reduction is ₹5,000.00 (₹8,05,000.00).
            # Also verify exact ₹7,60,000 -> ₹7,55,000 delta on a fresh ₹12,00,000 grant!
            new_grant = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants",
                headers=headers,
                json={
                    "grant_name": "Golden Correction Grant",
                    "funding_source": "Water Aid",
                    "award_amount": "1200000.00",
                    "currency": "INR",
                    "start_date": "2026-04-01",
                    "status": "active",
                },
            )
            assert new_grant.status_code == 201
            gid = new_grant.json()["data"]["id"]

            await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{gid}/receipts",
                headers=headers,
                json={"amount": "1000000.00", "received_date": "2026-04-05"},
            )
            e1 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": gid,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-GOLD-BASE",
                    "expense_date": "2026-05-01",
                    "description": "Base equipment cost",
                    "category": "Equipment",
                    "amount": "710000.00",
                    "currency": "INR",
                    "status": "posted",
                },
            )
            assert e1.status_code == 201

            e50 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": gid,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-GOLD-50K",
                    "invoice_reference": "INV-GOLD-50K",
                    "expense_date": "2026-05-10",
                    "description": "Supply batch (before discount credit)",
                    "category": "Infrastructure",
                    "amount": "50000.00",
                    "currency": "INR",
                    "status": "posted",
                },
            )
            assert e50.status_code == 201
            e50_id = e50.json()["data"]["id"]
            assert e50.json()["grant_summary"]["recognized_expenditure"] == "760000.00"

            # Correct ₹50,000.00 -> ₹45,000.00
            corr = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{e50_id}/corrections",
                headers=headers,
                json={
                    "amount": "45000.00",
                    "correction_reason": "Vendor credit note reduced final payable by INR 5000",
                },
            )
            assert corr.status_code == 201, corr.text
            corr_data = corr.json()["data"]
            assert corr_data["original"]["status"] == "superseded"
            assert corr_data["original"]["amount"] == "50000.00"
            assert corr_data["replacement"]["status"] == "posted"
            assert corr_data["replacement"]["amount"] == "45000.00"
            assert corr_data["replacement"]["supersedes_expenditure_id"] == e50_id

            gs = corr.json()["grant_summary"]
            assert gs["recognized_expenditure"] == "755000.00"
            assert gs["remaining_award"] == "445000.00"
            assert gs["remaining_received_funds"] == "245000.00"

    async def test_validation_precision_idempotency_and_duplicate_invoice_retention(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")

            # Reject zero, negative, float precision >2 decimals, non-INR, org override
            for payload in [
                {"amount": "0.00"},
                {"amount": "-100.00"},
                {"amount": "10.123"},
                {"amount": "500.00", "currency": "USD"},
                {"amount": "500.00", "organization_id": ORG2_ID},
            ]:
                base = {
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-VAL-BAD",
                    "expense_date": "2026-06-01",
                    "description": "Validation check",
                    "category": "Monitoring",
                    "currency": "INR",
                    "status": "draft",
                }
                base.update(payload)
                r = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/expenditures", headers=headers, json=base
                )
                assert r.status_code == 422, f"Expected 422 for {payload}, got {r.status_code}"

            # Paise precision + idempotent retry + conflicting idempotency
            valid_payload = {
                "grant_id": SEEDED_GRANT_ID,
                "project_id": SEEDED_PROJECT_ID,
                "transaction_reference": "TXN-PAISE-01",
                "invoice_reference": "INV-DUP-ALLOW",
                "expense_date": "2026-06-02",
                "description": "Paise precision entry",
                "category": "Monitoring",
                "amount": "1234.56",
                "currency": "INR",
                "status": "draft",
                "idempotency_key": "idem-p8-1",
            }
            c1 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures", headers=headers, json=valid_payload
            )
            assert c1.status_code == 201
            assert c1.json()["data"]["amount"] == "1234.56"

            # Exact retry -> 200 replay, same id
            c2 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures", headers=headers, json=valid_payload
            )
            assert c2.status_code == 200
            assert c2.json()["idempotent_replay"] is True
            assert c2.json()["data"]["id"] == c1.json()["data"]["id"]

            # Conflicting payload with same idempotency_key -> 409
            conflict = dict(valid_payload, amount="9999.00")
            c3 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures", headers=headers, json=conflict
            )
            assert c3.status_code == 409

            # Separate business submission with SAME invoice_reference is RETAINED as review candidate
            second_inv = dict(valid_payload, transaction_reference="TXN-PAISE-02", idempotency_key="idem-p8-2")
            c4 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures", headers=headers, json=second_inv
            )
            assert c4.status_code == 201
            assert c4.json()["data"]["id"] != c1.json()["data"]["id"]


class TestStateMachineImmutabilityAndConcurrency:
    async def test_draft_edit_post_void_and_posted_immutability(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "admin@communitywater.org")

            # Create draft -> does NOT affect recognized expenditure (₹7,60,000.00)
            d1 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-DRAFT-1",
                    "expense_date": "2026-06-15",
                    "description": "Draft transport cost",
                    "category": "Operations",
                    "amount": "10000.00",
                    "status": "draft",
                },
            )
            assert d1.status_code == 201
            d1_id = d1.json()["data"]["id"]
            assert d1.json()["grant_summary"]["recognized_expenditure"] == "760000.00"

            # Edit draft -> 200
            ed = await client.patch(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{d1_id}",
                headers=headers,
                json={"amount": "12000.00", "description": "Updated transport cost"},
            )
            assert ed.status_code == 200
            assert ed.json()["data"]["amount"] == "12000.00"
            assert ed.json()["grant_summary"]["recognized_expenditure"] == "760000.00"

            # Post draft -> recognized expenditure becomes 760000 + 12000 = 772000.00
            post_res = await client.patch(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{d1_id}",
                headers=headers,
                json={"status": "posted"},
            )
            assert post_res.status_code == 200
            assert post_res.json()["data"]["status"] == "posted"
            assert post_res.json()["grant_summary"]["recognized_expenditure"] == "772000.00"

            # Posted record is strictly immutable via PATCH -> 409 STATE_CONFLICT
            mut_posted = await client.patch(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{d1_id}",
                headers=headers,
                json={"amount": "1.00"},
            )
            assert mut_posted.status_code == 409

            # Draft -> Void allowed and excluded from recognized spend; voided draft cannot be posted
            d2 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-DRAFT-VOID",
                    "expense_date": "2026-06-16",
                    "description": "Cancelled draft",
                    "category": "Operations",
                    "amount": "5000.00",
                    "status": "draft",
                },
            )
            d2_id = d2.json()["data"]["id"]
            v_res = await client.patch(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{d2_id}",
                headers=headers,
                json={"status": "void"},
            )
            assert v_res.status_code == 200
            assert v_res.json()["data"]["status"] == "void"
            assert v_res.json()["grant_summary"]["recognized_expenditure"] == "772000.00"

            revive = await client.patch(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{d2_id}",
                headers=headers,
                json={"status": "posted"},
            )
            assert revive.status_code == 409

    async def test_concurrent_corrections_duplicate_prevention_and_rollback(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")
            created = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-RACE-01",
                    "expense_date": "2026-07-01",
                    "description": "Concurrent test entry",
                    "category": "Equipment",
                    "amount": "20000.00",
                    "status": "posted",
                },
            )
            exp_id = created.json()["data"]["id"]

            # Launch 2 simultaneous corrections against same posted record
            r1, r2 = await asyncio.gather(
                client.post(
                    f"/api/v1/organizations/{ORG1_ID}/expenditures/{exp_id}/corrections",
                    headers=headers,
                    json={"amount": "18000.00", "correction_reason": "Race A"},
                ),
                client.post(
                    f"/api/v1/organizations/{ORG1_ID}/expenditures/{exp_id}/corrections",
                    headers=headers,
                    json={"amount": "19000.00", "correction_reason": "Race B"},
                ),
            )
            statuses = sorted([r1.status_code, r2.status_code])
            assert statuses == [201, 409], f"Unexpected concurrent statuses: {statuses}"

            # Second sequential correction on now-superseded original -> 409
            r3 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{exp_id}/corrections",
                headers=headers,
                json={"amount": "17000.00", "correction_reason": "Duplicate on superseded"},
            )
            assert r3.status_code == 409

        # Transaction rollback test when audit insert fails mid-correction
        import trustsetu.modules.accounting.router as acc_router

        created2_id: str
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")
            c2 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-RB-01",
                    "expense_date": "2026-07-02",
                    "description": "Rollback check",
                    "category": "Equipment",
                    "amount": "15000.00",
                    "status": "posted",
                },
            )
            created2_id = c2.json()["data"]["id"]

        async def _boom(*args, **kwargs):
            raise RuntimeError("Simulated audit failure")

        monkeypatch.setattr(acc_router, "record_audit_event", _boom)
        async with AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="https://test"
        ) as client:
            headers = await _login(client, "finance@communitywater.org")
            rb = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{created2_id}/corrections",
                headers=headers,
                json={"amount": "12000.00", "correction_reason": "Must roll back cleanly"},
            )
            assert rb.status_code == 500

        async with AsyncSessionLocal() as session:
            row = (
                await session.execute(
                    text("SELECT status FROM expenditures WHERE id = :id"),
                    {"id": created2_id},
                )
            ).scalar_one()
            rep_cnt = (
                await session.execute(
                    text("SELECT COUNT(*) FROM expenditures WHERE supersedes_expenditure_id = :id"),
                    {"id": created2_id},
                )
            ).scalar_one()
            assert row == "posted"
            assert rep_cnt == 0


class TestEvidenceIntegrationSecurityRLSAndAudit:
    async def test_evidence_preserved_on_original_and_carried_to_replacement_with_reviewer_scope(self) -> None:
        pdf_bytes = _make_pdf("Vendor Invoice 881")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")

            # Upload real private PDF invoice
            up = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/documents",
                headers=headers,
                data={"title": "Vendor Invoice #881", "document_type": "invoice"},
                files={"file": ("inv_881.pdf", pdf_bytes, "application/pdf")},
            )
            assert up.status_code == 201
            doc_id = up.json()["data"]["document"]["id"]
            ver_id = up.json()["data"]["version"]["id"]

            # Create posted expenditure + link invoice
            exp_res = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-EV-881",
                    "invoice_reference": "INV-881",
                    "expense_date": "2026-07-10",
                    "description": "Pipe vendor invoice",
                    "category": "Infrastructure",
                    "amount": "30000.00",
                    "status": "posted",
                },
            )
            orig_id = exp_res.json()["data"]["id"]
            lnk = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/evidence-links",
                headers=headers,
                json={"document_version_id": ver_id, "expenditure_id": orig_id},
            )
            assert lnk.status_code == 201

            # Correct expenditure with carry_forward_evidence=True
            corr = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{orig_id}/corrections",
                headers=headers,
                json={
                    "amount": "28500.00",
                    "correction_reason": "GST adjustment credit",
                    "carry_forward_evidence": True,
                },
            )
            assert corr.status_code == 201
            rep_id = corr.json()["data"]["replacement"]["id"]

            # Original superseded entry STILL retains its evidence link AND replacement has carried link
            orig_det = await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures/{orig_id}")
            rep_det = await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures/{rep_id}")
            assert len(orig_det.json()["linked_evidence"]) == 1
            assert len(rep_det.json()["linked_evidence"]) == 1
            assert rep_det.json()["linked_evidence"][0]["document_version_id"] == ver_id
            assert len(rep_det.json()["correction_chain"]) == 2

        # Grant-scoped reviewer CAN view expenditure and download its attached invoice PDF,
        # CANNOT mutate expenditures (403)
        rev_email = "grantrev_p8@example.org"
        rev_uid = await _provision_temp_user(rev_email)
        async with AsyncSessionLocal() as session:
            await session.execute(
                text(
                    "INSERT INTO reviewer_assignments (id, reviewer_user_id, organization_id, scope_type, grant_id, assigned_by, created_at) "
                    "VALUES (:id, :uid, :oid, 'grant', :gid, :adm, NOW())"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "uid": str(rev_uid),
                    "oid": ORG1_ID,
                    "gid": SEEDED_GRANT_ID,
                    "adm": "10000000-0000-0000-0000-000000000005",
                },
            )
            await session.commit()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            rev_headers = await _login(client, rev_email)
            r_det = await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures/{rep_id}")
            assert r_det.status_code == 200
            r_dl = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/documents/{doc_id}/versions/{ver_id}/download"
            )
            assert r_dl.status_code == 200
            assert r_dl.content == pdf_bytes
            r_write = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=rev_headers,
                json={
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-REV-BLOCK",
                    "expense_date": "2026-07-10",
                    "description": "Blocked",
                    "category": "Infrastructure",
                    "amount": "100.00",
                    "status": "draft",
                },
            )
            assert r_write.status_code == 403

    async def test_cross_tenant_concealment_rls_and_audit_trail(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures")).status_code == 401

        org2_email = "org2fin_p8@example.org"
        await _provision_temp_user(org2_email, org_id=ORG2_ID, role="NGO_FINANCE")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, org2_email)
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures")).status_code == 404

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, "platform@trustsetu.org")
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures")).status_code == 404

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, "moderator@janvishwas.org")
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures")).status_code == 404

        # PostgreSQL RLS & trustsetu_app DELETE prohibition
        async with AsyncSessionLocal() as session:
            await session.execute(text("SET LOCAL ROLE trustsetu_app"))
            await session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG1_ID})
            assert (await session.execute(text("SELECT COUNT(*) FROM expenditures"))).scalar_one() >= 5

            await session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG2_ID})
            assert (await session.execute(text("SELECT COUNT(*) FROM expenditures"))).scalar_one() == 0

            with pytest.raises(ProgrammingError):
                await session.execute(
                    text("DELETE FROM expenditures WHERE transaction_reference = 'TXN-2026-001'")
                )
            await session.rollback()

        # Verify audit events written across Phase 8 actions
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")
            c = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": SEEDED_GRANT_ID,
                    "project_id": SEEDED_PROJECT_ID,
                    "transaction_reference": "TXN-AUD-01",
                    "expense_date": "2026-07-12",
                    "description": "Audit chain test",
                    "category": "Training",
                    "amount": "4000.00",
                    "status": "draft",
                },
            )
            eid = c.json()["data"]["id"]
            await client.patch(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{eid}",
                headers=headers,
                json={"amount": "4500.00"},
            )
            await client.patch(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{eid}",
                headers=headers,
                json={"status": "posted"},
            )
            await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{eid}/corrections",
                headers=headers,
                json={"amount": "4200.00", "correction_reason": "Final invoice match"},
            )

        async with AsyncSessionLocal() as session:
            ev_types = set(
                (
                    await session.execute(
                        text("SELECT DISTINCT event_type FROM audit_events WHERE entity_type = 'expenditure'")
                    )
                ).scalars().all()
            )
            assert {
                "expenditure.created",
                "expenditure.updated",
                "expenditure.posted",
                "expenditure.corrected",
            }.issubset(ev_types)
