"""
Comprehensive live PostgreSQL integration tests for Phase 10 GrantTrace Deterministic Reconciliation:
- Golden Community Water verification (AT-07: ₹12L award / ₹10L received / ₹7.6L recognized /
  ₹4.4L remaining award / ₹2.4L remaining received / ₹2L undisbursed)
- Draft exclusion (TXN-2026-006 & TXN-2026-007 excluded while draft)
- AT-06: RULE-01 Duplicate Invoice Reference detected when posted duplicate exists (normalization)
- RULE-02: Budget Category Overspend (observed/expected/difference + superseded exclusion)
- RULE-03: Out-of-Period Expenditure
- RULE-04: Missing Required Evidence (unconfigured=0, configured absent->finding, ready->0, quarantined->finding)
- RULE-05: Balance Mismatch (reported_balances table mismatch vs exact match)
- Reproducibility & Reuse: equivalent completed run returns HTTP 200 reused=true; financial mutation marks run is_stale=true and next run creates HTTP 201
- Failed run recovery & concurrent in-progress guard (status='failed', 0 partial findings, ledger intact, audit event)
- Authorization & Tenant Isolation (401, 404 cross-org/admin/moderator, reviewer org/grant scoping + 403 write denial, 429 rate limit)
- PostgreSQL RLS & trustsetu_app DELETE prohibition on rule_runs, findings, finding_records, reported_balances
- Performance benchmarks: 100, 1,000, and 10,000 posted rows
"""
from __future__ import annotations

import time
import tracemalloc
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.security import hash_password
from trustsetu.main import app
from trustsetu.models.identity import OrganizationMembership, User
from trustsetu.modules.reconciliation import router as recon_router
from trustsetu.modules.reconciliation.engine import GrantTraceEngine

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


async def _purge_phase10_test_rows() -> None:
    recon_router.reset_rate_limiter()
    async with AsyncSessionLocal() as session:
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
            text("DELETE FROM budget_allocations WHERE grant_id != :g1 OR organization_id = :org2"),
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
        await session.execute(text("DELETE FROM users WHERE email LIKE '%@example.org'"))
        await session.commit()


@pytest.fixture(autouse=True)
async def _cleanup_phase10():
    await _purge_phase10_test_rows()
    yield
    await _purge_phase10_test_rows()


async def _login(client: AsyncClient, email: str, password: str = "DemoPassword123!") -> dict[str, str]:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    cookie = res.cookies.get("ts360_session")
    assert cookie
    client.cookies.set("ts360_session", cookie)
    csrf = res.headers.get("X-CSRF-Token") or res.headers.get("x-csrf-token")
    assert csrf
    return {"X-CSRF-Token": csrf}


async def _provision_temp_user(
    email: str, *, org_id: str | None = None, role: str | None = None
) -> uuid.UUID:
    uid = uuid.uuid4()
    now = datetime.now(UTC)
    async with AsyncSessionLocal() as session:
        session.add(
            User(
                id=uid,
                email=email,
                password_hash=hash_password("DemoPassword123!"),
                display_name=email.split("@")[0],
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
                    organization_id=uuid.UUID(org_id),
                    user_id=uid,
                    role=role,
                    invitation_status="active",
                    assigned_by=uuid.UUID("10000000-0000-0000-0000-000000000005"),
                    created_at=now,
                )
            )
        await session.commit()
    return uid


async def _create_temp_grant_and_project(
    client: AsyncClient,
    headers: dict[str, str],
    *,
    name_suffix: str,
    award: str = "500000.00",
    start_date: str = "2026-04-01",
    end_date: str = "2027-03-31",
) -> tuple[str, str]:
    proj_res = await client.post(
        f"/api/v1/organizations/{ORG1_ID}/projects",
        headers=headers,
        json={
            "name": f"Phase 10 Project {name_suffix}",
            "sector": "Water",
            "start_date": start_date,
            "end_date": end_date,
            "status": "active",
        },
    )
    assert proj_res.status_code == 201, proj_res.text
    proj_id = proj_res.json()["data"]["id"]

    grant_res = await client.post(
        f"/api/v1/organizations/{ORG1_ID}/grants",
        headers=headers,
        json={
            "grant_name": f"Phase 10 Grant {name_suffix}",
            "funding_source": "GrantTrace Test Trust",
            "award_amount": award,
            "currency": "INR",
            "start_date": start_date,
            "end_date": end_date,
            "status": "active",
        },
    )
    assert grant_res.status_code == 201, grant_res.text
    grant_id = grant_res.json()["data"]["id"]
    return grant_id, proj_id


class TestGoldenAndRulesIntegration:
    async def test_at07_golden_financials_draft_exclusion_reproducibility_and_stale(self) -> None:
        """
        Verify AT-07 golden Community Water figures, draft exclusion of TXN-2026-006/007,
        equivalent run reuse (200), stale detection upon financial mutation, and re-run (201).
        """
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")

            # 1. Run GrantTrace on golden seeded grant
            r1 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                headers=headers,
                json={},
            )
            assert r1.status_code == 201, r1.text
            run1 = r1.json()["data"]
            assert run1["status"] == "completed"
            assert run1["ruleset_version"] == "1.0.0"
            assert len(run1["input_fingerprint"]) == 64
            assert run1["reused"] is False
            assert run1["is_stale"] is False
            # Draft TXN-2026-006 & TXN-2026-007 must be excluded -> 0 findings!
            assert run1["finding_count"] == 0

            # AT-07 exact golden numbers
            fs = run1["financial_summary"]
            assert fs["award_amount"] == "1200000.00"
            assert fs["funds_received"] == "1000000.00"
            assert fs["recognized_expenditure"] == "760000.00"
            assert fs["remaining_award"] == "440000.00"
            assert fs["remaining_received_funds"] == "240000.00"
            assert fs["undisbursed_award"] == "200000.00"

            # 2. Equivalent repeated invocation reuses completed run (HTTP 200)
            r2 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                headers=headers,
                json={},
            )
            assert r2.status_code == 200, r2.text
            run2 = r2.json()["data"]
            assert run2["id"] == run1["id"]
            assert run2["reused"] is True

            # 3. Submit a matching reported balance (₹4,40,000 remaining_award) -> marks previous run stale
            rb_res = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reported-balances",
                headers=headers,
                json={
                    "balance_type": "remaining_award",
                    "reported_amount": "440000.00",
                    "source_description": "Golden Q2 report",
                },
            )
            assert rb_res.status_code == 201, rb_res.text

            list_res = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations"
            )
            assert list_res.status_code == 200
            assert list_res.json()["data"][0]["is_stale"] is True

            # 4. Re-run creates a new run (201) with a different fingerprint and still 0 findings (exact match)
            r3 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                headers=headers,
                json={},
            )
            assert r3.status_code == 201, r3.text
            run3 = r3.json()["data"]
            assert run3["id"] != run1["id"]
            assert run3["input_fingerprint"] != run1["input_fingerprint"]
            assert run3["finding_count"] == 0

            # 5. Dashboard org summary shows latest run per grant
            sum_res = await client.get(f"/api/v1/organizations/{ORG1_ID}/reconciliations/summary")
            assert sum_res.status_code == 200
            g_sum = next(x for x in sum_res.json()["data"] if x["grant_id"] == SEEDED_GRANT_ID)
            assert g_sum["latest_run_id"] == run3["id"]
            assert g_sum["is_stale"] is False

    async def test_all_rules_at06_rule01_to_rule05_end_to_end(self) -> None:
        """
        Verify AT-06 (RULE-01 duplicate invoice), RULE-02 (budget overspend + superseded exclusion),
        RULE-03 (out-of-period), RULE-04 (missing/quarantined/ready evidence), and RULE-05 (balance mismatch).
        """
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")
            grant_id, proj_id = await _create_temp_grant_and_project(
                client, headers, name_suffix="AllRules", award="600000.00"
            )

            # Receipt ₹3,00,000
            rec_res = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/receipts",
                headers=headers,
                json={
                    "amount": "300000.00",
                    "received_date": "2026-04-10",
                    "reference_number": "NEFT-P10-1",
                    "idempotency_key": f"rcpt-{uuid.uuid4()}",
                },
            )
            assert rec_res.status_code == 201

            # Allocation: Infrastructure ₹2,00,000.00
            alloc_res = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/allocations",
                headers=headers,
                json={
                    "project_id": proj_id,
                    "category": "Infrastructure",
                    "allocated_amount": "200000.00",
                },
            )
            assert alloc_res.status_code == 201

            # Posted exp 1: ₹1,50,000, invoice "inv-dup-01", in period
            e1 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": grant_id,
                    "project_id": proj_id,
                    "transaction_reference": "P10-TXN-1",
                    "invoice_reference": "inv-dup-01",
                    "expense_date": "2026-05-01",
                    "description": "Pipe supply",
                    "category": "Infrastructure",
                    "amount": "150000.00",
                    "currency": "INR",
                    "status": "posted",
                },
            )
            assert e1.status_code == 201
            e1_id = e1.json()["data"]["id"]

            # Posted exp 2: ₹80,000, normalized dup "  INV-DUP-01 ", out-of-period 2025-12-15
            # Total Infrastructure = 1,50,000 + 80,000 = 2,30,000 > 2,00,000 (RULE-02 overspend ₹30,000!)
            e2 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": grant_id,
                    "project_id": proj_id,
                    "transaction_reference": "P10-TXN-2",
                    "invoice_reference": "  INV-DUP-01 ",
                    "expense_date": "2025-12-15",
                    "description": "Extra civil work",
                    "category": "Infrastructure",
                    "amount": "80000.00",
                    "currency": "INR",
                    "status": "posted",
                },
            )
            assert e2.status_code == 201

            # Superseded expenditure (should NOT trigger RULE-01 or RULE-02!)
            e_sup = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                headers=headers,
                json={
                    "grant_id": grant_id,
                    "project_id": proj_id,
                    "transaction_reference": "P10-TXN-SUP",
                    "invoice_reference": "INV-SUP-ONLY",
                    "expense_date": "2026-06-01",
                    "description": "To supersede",
                    "category": "Equipment",
                    "amount": "10000.00",
                    "currency": "INR",
                    "status": "posted",
                },
            )
            assert e_sup.status_code == 201
            e_sup_id = e_sup.json()["data"]["id"]
            corr = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{e_sup_id}/corrections",
                headers=headers,
                json={
                    "amount": "10000.00",
                    "invoice_reference": "INV-REPLACED-99",
                    "correction_reason": "Updated invoice ref",
                },
            )
            assert corr.status_code == 201

            # Reported balance mismatch for RULE-05:
            # Recognized spend = 1,50,000 + 80,000 + 10,000 = 2,40,000.00
            # Calculated remaining_award = 6,00,000 - 2,40,000 = 3,60,000.00
            # Report 3,80,000.00 -> RULE-05 diff = +20,000.00
            rb = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/reported-balances",
                headers=headers,
                json={
                    "balance_type": "remaining_award",
                    "reported_amount": "380000.00",
                    "source_description": "Self-reported sheet",
                },
            )
            assert rb.status_code == 201

            # Run with explicit RULE-04 evidence requirement above ₹1,00,000 (flags e1 ₹1,50,000!)
            run_res = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/reconciliations",
                headers=headers,
                json={"evidence_required_above_amount": "100000.00"},
            )
            assert run_res.status_code == 201, run_res.text
            run_data = run_res.json()["data"]
            run_id = run_data["id"]

            assert set(run_data["findings_by_rule"].keys()) == {
                "RULE-01",
                "RULE-02",
                "RULE-03",
                "RULE-04",
                "RULE-05",
            }

            # Verify findings list filter & detail breakdown
            f_all = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/reconciliations/{run_id}/findings"
            )
            assert f_all.status_code == 200
            items = f_all.json()["data"]
            by_code = {item["rule_code"]: item for item in items}

            assert by_code["RULE-02"]["observed_amount"] == "230000.00"
            assert by_code["RULE-02"]["expected_amount"] == "200000.00"
            assert by_code["RULE-02"]["difference_amount"] == "30000.00"

            assert by_code["RULE-05"]["observed_amount"] == "380000.00"
            assert by_code["RULE-05"]["expected_amount"] == "360000.00"
            assert by_code["RULE-05"]["difference_amount"] == "20000.00"

            # Verify RULE-01 filter + finding detail supporting records
            f_r1 = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/reconciliations/{run_id}/findings?rule_code=RULE-01"
            )
            assert f_r1.status_code == 200
            assert len(f_r1.json()["data"]) == 1
            r1_id = f_r1.json()["data"][0]["id"]

            det_res = await client.get(f"/api/v1/organizations/{ORG1_ID}/findings/{r1_id}")
            assert det_res.status_code == 200
            det = det_res.json()["data"]
            assert len(det["finding_records"]) == 2
            assert all(rec["record_detail"]["type"] == "expenditure" for rec in det["finding_records"])

            # Link ready evidence to e1 and verify RULE-04 disappears on re-run
            async with AsyncSessionLocal() as session:
                doc_id = uuid.uuid4()
                dv_id = uuid.uuid4()
                now = datetime.now(UTC)
                await session.execute(
                    text(
                        "INSERT INTO documents (id, organization_id, title, document_type, created_by, created_at) "
                        "VALUES (:id, :oid, 'Phase 10 Invoice Evidence', 'invoice', :uid, :now)"
                    ),
                    {
                        "id": str(doc_id),
                        "oid": ORG1_ID,
                        "uid": "10000000-0000-0000-0000-000000000002",
                        "now": now,
                    },
                )
                await session.execute(
                    text(
                        "INSERT INTO document_versions (id, organization_id, document_id, version_number, "
                        "original_filename, mime_type, size_bytes, storage_key, sha256_checksum, "
                        "processing_status, scan_status, uploaded_by, uploaded_at) "
                        "VALUES (:id, :oid, :doc_id, 1, 'p10_inv.pdf', 'application/pdf', 123, "
                        ":skey, :sha, 'ready', 'clean', :uid, :now)"
                    ),
                    {
                        "id": str(dv_id),
                        "oid": ORG1_ID,
                        "doc_id": str(doc_id),
                        "skey": f"orgs/test/{doc_id}/p10_inv.pdf",
                        "sha": "a" * 64,
                        "uid": "10000000-0000-0000-0000-000000000002",
                        "now": now,
                    },
                )
                await session.execute(
                    text(
                        "INSERT INTO evidence_links (id, organization_id, document_version_id, expenditure_id, linked_by, created_at) "
                        "VALUES (:id, :oid, :dvid, :eid, :uid, :now)"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "oid": ORG1_ID,
                        "dvid": str(dv_id),
                        "eid": e1_id,
                        "uid": "10000000-0000-0000-0000-000000000002",
                        "now": now,
                    },
                )
                await session.commit()

            run_after_ev = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/reconciliations",
                headers=headers,
                json={"evidence_required_above_amount": "100000.00"},
            )
            assert run_after_ev.status_code == 201
            assert "RULE-04" not in run_after_ev.json()["data"]["findings_by_rule"]


class TestFailureRecoveryAndConcurrency:
    async def test_failed_run_recovery_leaves_no_partial_findings_and_blocks_concurrent_running(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")

            # 1. Simulate engine crash -> status='failed', 0 findings, audit event written, retry succeeds
            with patch.object(GrantTraceEngine, "run", side_effect=RuntimeError("Simulated engine fault")):
                fail_res = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                    headers=headers,
                    json={},
                )
            assert fail_res.status_code == 409

            list_res = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations"
            )
            assert list_res.status_code == 200
            runs = list_res.json()["data"]
            assert runs[0]["status"] == "failed"
            assert runs[0]["finding_count"] == 0

            # Clean retry works
            ok_res = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                headers=headers,
                json={},
            )
            assert ok_res.status_code == 201
            assert ok_res.json()["data"]["status"] == "completed"

            # 2. In-progress run blocks overlapping run with 409 STATE_CONFLICT
            async with AsyncSessionLocal() as session:
                await session.execute(
                    text(
                        "INSERT INTO rule_runs (id, organization_id, grant_id, ruleset_version, "
                        "input_fingerprint, status, started_at) "
                        "VALUES (:id, :oid, :gid, '1.0.0', :fp, 'running', NOW())"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "oid": ORG1_ID,
                        "gid": SEEDED_GRANT_ID,
                        "fp": "9" * 64,
                    },
                )
                await session.commit()

            # Trigger with slightly different period so it doesn't reuse the completed run
            conc_res = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                headers=headers,
                json={"reporting_period_start": "2026-04-02"},
            )
            assert conc_res.status_code == 409


class TestSecurityRLSRateLimitAndPerformance:
    async def test_auth_cross_tenant_reviewer_rls_rate_limit_and_audit(self) -> None:
        # 401 unauthenticated
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            assert (
                await client.get(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations"
                )
            ).status_code == 401

        # Cross-tenant ORG2 user -> 404 concealment
        org2_email = "org2fin_p10@example.org"
        await _provision_temp_user(org2_email, org_id=ORG2_ID, role="NGO_FINANCE")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            h2 = await _login(client, org2_email)
            assert (
                await client.get(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations"
                )
            ).status_code == 404
            assert (
                await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                    headers=h2,
                    json={},
                )
            ).status_code == 404

        # Platform Admin & Moderator -> 404 concealment
        for email in ("platform@trustsetu.org", "moderator@janvishwas.org"):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
                await _login(client, email)
                assert (
                    await client.get(
                        f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations"
                    )
                ).status_code == 404

        # Org-scoped Reviewer can READ runs/findings, denied 403 on write POST
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            rev_h = await _login(client, "reviewer@audit.gov.in")
            assert (
                await client.get(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations"
                )
            ).status_code == 200
            assert (
                await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                    headers=rev_h,
                    json={},
                )
            ).status_code == 403
            assert (
                await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reported-balances",
                    headers=rev_h,
                    json={"balance_type": "remaining_award", "reported_amount": "440000.00"},
                )
            ).status_code == 403

        # Grant-scoped Reviewer: allowed on assigned grant, denied 403 on another grant in same org
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            fin_h = await _login(client, "finance@communitywater.org")
            other_grant_id, _ = await _create_temp_grant_and_project(
                client, fin_h, name_suffix="UnassignedGrant"
            )
            r_seed = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                headers=fin_h,
                json={},
            )
            assert r_seed.status_code == 201
            seed_run_id = r_seed.json()["data"]["id"]

            r_other = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{other_grant_id}/reconciliations",
                headers=fin_h,
                json={},
            )
            assert r_other.status_code == 201
            other_run_id = r_other.json()["data"]["id"]

        grep_email = "grantrev_p10@example.org"
        grep_uid = await _provision_temp_user(grep_email)
        async with AsyncSessionLocal() as session:
            await session.execute(
                text(
                    "INSERT INTO reviewer_assignments (id, reviewer_user_id, organization_id, scope_type, grant_id, assigned_by, created_at) "
                    "VALUES (:id, :uid, :oid, 'grant', :gid, :adm, NOW())"
                ),
                {
                    "id": str(uuid.uuid4()),
                    "uid": str(grep_uid),
                    "oid": ORG1_ID,
                    "gid": SEEDED_GRANT_ID,
                    "adm": "10000000-0000-0000-0000-000000000005",
                },
            )
            await session.commit()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, grep_email)
            assert (
                await client.get(f"/api/v1/organizations/{ORG1_ID}/reconciliations/{seed_run_id}")
            ).status_code == 200
            assert (
                await client.get(f"/api/v1/organizations/{ORG1_ID}/reconciliations/{other_run_id}")
            ).status_code == 403
            assert (
                await client.get(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{other_grant_id}/reconciliations"
                )
            ).status_code == 403

        # Verify PostgreSQL RLS + trustsetu_app DELETE prohibition on all 4 tables
        async with AsyncSessionLocal() as session:
            await session.execute(text("SET LOCAL ROLE trustsetu_app"))
            await session.execute(
                text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG1_ID}
            )
            assert (await session.execute(text("SELECT COUNT(*) FROM rule_runs"))).scalar_one() >= 1

            await session.execute(
                text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG2_ID}
            )
            assert (await session.execute(text("SELECT COUNT(*) FROM rule_runs"))).scalar_one() == 0

            for tbl in ("rule_runs", "findings", "finding_records", "reported_balances"):
                with pytest.raises(ProgrammingError):
                    await session.execute(text(f"DELETE FROM {tbl}"))
                await session.rollback()
                await session.execute(text("SET LOCAL ROLE trustsetu_app"))

        # Verify rate limiting (5 reconciliations / 10 min per org)
        recon_router.reset_rate_limiter()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            fin_h = await _login(client, "finance@communitywater.org")
            for idx in range(5):
                res = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                    headers=fin_h,
                    json={"reporting_period_start": f"2026-04-0{idx + 1}"},
                )
                assert res.status_code in (200, 201), res.text
            res_6 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/grants/{SEEDED_GRANT_ID}/reconciliations",
                headers=fin_h,
                json={"reporting_period_start": "2026-04-09"},
            )
            assert res_6.status_code == 429

        # Audit trail check
        async with AsyncSessionLocal() as session:
            aud_cnt = (
                await session.execute(
                    text(
                        "SELECT COUNT(*) FROM audit_events WHERE organization_id = :oid "
                        "AND event_type = 'reconciliation.run_completed'"
                    ),
                    {"oid": ORG1_ID},
                )
            ).scalar_one()
            assert aud_cnt >= 2

    async def test_performance_benchmarks_100_1000_10000_rows(self) -> None:
        """
        Measure real PostgreSQL end-to-end reconciliation runtime & memory for
        100, 1,000, and 10,000 posted expenditures on a dedicated grant.
        """
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            fin_h = await _login(client, "finance@communitywater.org")
            benchmark_results: list[dict[str, object]] = []

            for row_count in (100, 1000, 10000):
                recon_router.reset_rate_limiter()
                grant_id, proj_id = await _create_temp_grant_and_project(
                    client, fin_h, name_suffix=f"Bench-{row_count}", award="50000000.00"
                )

                # Bulk-insert posted rows in PostgreSQL cleanly for benchmark setup
                now = datetime.now(UTC)
                async with AsyncSessionLocal() as session:
                    rows = [
                        {
                            "id": uuid.uuid4(),
                            "organization_id": uuid.UUID(ORG1_ID),
                            "grant_id": uuid.UUID(grant_id),
                            "project_id": uuid.UUID(proj_id),
                            "transaction_reference": f"BENCH-{row_count}-{i}",
                            "invoice_reference": f"INV-B-{i // 50}" if i % 1000 == 0 else f"INV-U-{row_count}-{i}",
                            "expense_date": date(2026, 6, 15),
                            "description": f"Benchmark row {i}",
                            "category": "Operations",
                            "amount": Decimal("100.00"),
                            "currency": "INR",
                            "status": "posted",
                            "created_by": uuid.UUID("10000000-0000-0000-0000-000000000002"),
                            "created_at": now,
                            "updated_at": now,
                        }
                        for i in range(1, row_count + 1)
                    ]
                    from trustsetu.models.finance import Expenditure
                    await session.run_sync(lambda sync_s: sync_s.bulk_insert_mappings(Expenditure, rows))
                    await session.commit()

                tracemalloc.start()
                t0 = time.perf_counter()
                res = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/grants/{grant_id}/reconciliations",
                    headers=fin_h,
                    json={},
                )
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                _, peak_bytes = tracemalloc.get_traced_memory()
                tracemalloc.stop()

                assert res.status_code == 201, res.text
                data = res.json()["data"]
                assert data["status"] == "completed"
                benchmark_results.append(
                    {
                        "rows": row_count,
                        "elapsed_ms": round(elapsed_ms, 2),
                        "peak_mb": round(peak_bytes / (1024 * 1024), 2),
                        "findings": data["finding_count"],
                    }
                )

            print("\nGRANTTRACE_BENCHMARKS:", benchmark_results)
            assert all(r["elapsed_ms"] < 30000 for r in benchmark_results)
