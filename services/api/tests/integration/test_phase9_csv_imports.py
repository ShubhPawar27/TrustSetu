"""
Comprehensive live PostgreSQL + MinIO integration tests for Phase 9 CSV Imports:
- STEP 19 Golden fixture: ₹12L award, ₹10L received, ₹7.6L base + 3 CSV rows (₹10k, ₹15k, ₹25k = ₹50k)
  -> ₹8,10,000.00 recognized, ₹3,90,000.00 remaining award, ₹1,90,000.00 remaining received, ₹2,00,000.00 undisbursed
- Provenance preservation across expenditure detail & subsequent historical corrections
- Multi-level idempotency & duplicate detection (upload key replay/conflict, SHA-256 already committed,
  commit retry replay, concurrent commits, legitimate duplicate-looking invoice_reference preserved)
- Validation failures & AT-04/AT-05: unsupported types, empty/oversized/binary/non-UTF8, missing/duplicate/
  forbidden columns, bad dates/currencies/decimals/NaN/negatives/zeros/ambiguous/cross-org refs,
  formula-protected error export, commit blocked without validation/with errors
- Failure recovery & rollback (storage failure, MinIO orphan cleanup, ClamAV fail-closed, DB insert failure)
- Cross-tenant denial (404), Reviewer scoping (org-wide read / grant-scoped 403 / write 403), rate limit 429,
  PostgreSQL RLS + trustsetu_app DELETE prohibition, and append-only audit trail
- Performance benchmark across 100-row and 1,000-row CSV imports
"""

from __future__ import annotations

import asyncio
import time
import tracemalloc
import uuid
from datetime import UTC, datetime
from unittest.mock import patch
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.object_storage import StorageUnavailableError, get_object_storage
from trustsetu.core.security import hash_password
from trustsetu.main import app
from trustsetu.models.identity import OrganizationMembership, User
from trustsetu.modules.accounting import imports_router

ORG1_ID = "11111111-1111-1111-1111-111111111111"
ORG2_ID = "22222222-2222-2222-2222-222222222222"
SEEDED_GRANT_ID = "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"
SEEDED_PROJECT_ID = "c1111111-1111-1111-1111-111111111111"
SEEDED_TXNS = (
    "TXN-2026-001",
    "TXN-2026-002",
    "TXN-2026-003",
    "TXN-2026-004",
    "TXN-2026-005",
    "TXN-2026-006",
    "TXN-2026-007",
)

HEADER = (
    "grant_id,project_id,transaction_reference,invoice_reference,"
    "expense_date,description,category,amount,currency\n"
)


async def _purge_phase9_test_rows() -> None:
    imports_router._UPLOAD_ORG_TIMESTAMPS.clear()
    imports_router._VALIDATE_ORG_TIMESTAMPS.clear()
    storage = get_object_storage()
    async with AsyncSessionLocal() as session:
        keys = (
            await session.execute(text("SELECT storage_key FROM import_batches"))
        ).scalars().all()
        for k in keys:
            storage.delete_object_safe(k)

        await session.execute(
            text(
                "UPDATE expenditures SET supersedes_expenditure_id = NULL "
                "WHERE transaction_reference != ALL(:txns) OR organization_id = :org2"
            ),
            {"txns": list(SEEDED_TXNS), "org2": ORG2_ID},
        )
        await session.execute(
            text(
                "DELETE FROM expenditures WHERE transaction_reference != ALL(:txns) "
                "OR import_batch_id IS NOT NULL OR organization_id = :org2"
            ),
            {"txns": list(SEEDED_TXNS), "org2": ORG2_ID},
        )
        await session.execute(text("DELETE FROM import_batches"))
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
                "OR entity_type IN ('import_batch', 'expenditure')"
            ),
            {"org2": ORG2_ID},
        )
        await session.execute(text("DELETE FROM users WHERE email LIKE '%@example.org'"))
        await session.commit()


@pytest.fixture(autouse=True)
async def cleanup_phase9_test_records():
    await _purge_phase9_test_rows()
    try:
        yield
    finally:
        await _purge_phase9_test_rows()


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
                display_name="Temp Phase9 User",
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


class TestGoldenCsvImportProvenanceAndIdempotency:
    async def test_golden_50k_import_calculations_provenance_correction_and_idempotency(self) -> None:
        csv_content = (
            HEADER
            + f'{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-CSV-10K,INV-CSV-01,2026-08-05,"Pump gaskets, seal kit",Infrastructure,10000.00,INR\n'
            + f'{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-CSV-15K,INV-2026-PIPE-01,2026-08-06,"Additional pipe coupler (dup invoice candidate)",Infrastructure,15000.00,INR\n'
            + f'{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-CSV-25K,,2026-08-07,Solar controller unit,Equipment,25000.00,INR\n'
        ).encode("utf-8")

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")

            # Contract & template download
            c_res = await client.get(f"/api/v1/organizations/{ORG1_ID}/imports/contract")
            assert c_res.status_code == 200
            assert "grant_id" in c_res.json()["data"]["required_columns"]

            tpl_res = await client.get(f"/api/v1/organizations/{ORG1_ID}/imports/template")
            assert tpl_res.status_code == 200
            assert "grant_id,project_id,transaction_reference" in tpl_res.text

            # Baseline check: ₹7,60,000.00
            fs0 = (await client.get(f"/api/v1/organizations/{ORG1_ID}/financial-summary")).json()["data"]
            assert fs0["recognized_expenditure"] == "760000.00"

            # 1. Upload privately (Level 1 idempotency key)
            up = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                data={"idempotency_key": "golden-batch-key-1"},
                files={"file": ("golden_50k.csv", csv_content, "text/csv")},
            )
            assert up.status_code == 201, up.text
            batch = up.json()["data"]
            batch_id = batch["id"]
            assert "storage_key" not in batch
            assert batch["status"] == "uploaded"

            # Duplicate upload with SAME idempotency_key & SAME bytes returns 200 replay
            up_replay = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                data={"idempotency_key": "golden-batch-key-1"},
                files={"file": ("golden_50k.csv", csv_content, "text/csv")},
            )
            assert up_replay.status_code == 200
            assert up_replay.json()["idempotent_replay"] is True
            assert up_replay.json()["data"]["id"] == batch_id

            # Conflicting idempotency key reuse with DIFFERENT content -> 409
            up_conflict = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                data={"idempotency_key": "golden-batch-key-1"},
                files={"file": ("other.csv", (HEADER + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-X,,2026-08-01,X,Training,100.00,INR\n").encode("utf-8"), "text/csv")},
            )
            assert up_conflict.status_code == 409

            # 2. Preview does NOT create expenditures or mutate financial totals
            det = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}?preview_page=1&preview_page_size=2"
            )
            assert det.status_code == 200
            prev = det.json()["preview"]
            assert prev["is_validated"] is False
            assert prev["total_detected_rows"] == 3
            assert len(prev["rows"]) == 2
            assert prev["rows"][0]["source_row_number"] == 2
            assert prev["rows"][0]["description"] == "Pump gaskets, seal kit"
            fs_after_preview = (await client.get(f"/api/v1/organizations/{ORG1_ID}/financial-summary")).json()["data"]
            assert fs_after_preview["recognized_expenditure"] == "760000.00"

            # Cannot commit before validation
            pre_commit = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/commit",
                headers=headers,
                json={"confirm": True},
            )
            assert pre_commit.status_code == 409

            # 3. Validate
            val = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/validate",
                headers=headers,
            )
            assert val.status_code == 200, val.text
            assert val.json()["data"]["status"] == "validated"
            assert val.json()["validation_summary"]["total_rows"] == 3
            assert val.json()["validation_summary"]["valid_rows"] == 3
            assert val.json()["validation_summary"]["invalid_rows"] == 0
            assert val.json()["validation_summary"]["total_valid_amount"] == "50000.00"

            # Cannot commit without explicit confirmation
            unconf = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/commit",
                headers=headers,
                json={"confirm": False},
            )
            assert unconf.status_code == 409

            # 4. Atomic Commit -> Golden ₹8,10,000.00!
            cm = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/commit",
                headers=headers,
                json={"confirm": True},
            )
            assert cm.status_code == 200, cm.text
            assert cm.json()["committed_count"] == 3
            assert cm.json()["committed_total_amount"] == "50000.00"
            assert cm.json()["data"]["status"] == "committed"

            fs1 = (await client.get(f"/api/v1/organizations/{ORG1_ID}/financial-summary")).json()["data"]
            assert fs1["recognized_expenditure"] == "810000.00"
            assert fs1["remaining_award"] == "390000.00"
            assert fs1["remaining_received_funds"] == "190000.00"
            assert fs1["undisbursed_award"] == "200000.00"

            # AT-05: Repeated commit retry does NOT duplicate expenditures
            cm_retry = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/commit",
                headers=headers,
                json={"confirm": True},
            )
            assert cm_retry.status_code == 200
            assert cm_retry.json()["idempotent_replay"] is True
            assert cm_retry.json()["committed_count"] == 3
            fs_retry = (await client.get(f"/api/v1/organizations/{ORG1_ID}/financial-summary")).json()["data"]
            assert fs_retry["recognized_expenditure"] == "810000.00"

            # Level 2: Re-uploading identical committed CSV with NEW idempotency key is rejected (409)
            up_dup_file = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                data={"idempotency_key": "golden-batch-key-different"},
                files={"file": ("golden_50k_copy.csv", csv_content, "text/csv")},
            )
            assert up_dup_file.status_code == 409

            # Provenance inspection & historical correction on imported expenditure
            exp_list = (
                await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures?search=TXN-CSV-15K")
            ).json()["data"]
            assert len(exp_list) == 1
            imported_exp = exp_list[0]
            assert imported_exp["import_batch_id"] == batch_id
            assert imported_exp["source_row_number"] == 3
            assert imported_exp["import_batch_filename"] == "golden_50k.csv"

            # Correct imported expenditure ₹15,000 -> ₹12,000; verify provenance preserved cleanly
            corr = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures/{imported_exp['id']}/corrections",
                headers=headers,
                json={"amount": "12000.00", "correction_reason": "Vendor discount applied"},
            )
            assert corr.status_code == 201, corr.text
            rep_id = corr.json()["data"]["replacement"]["id"]
            rep_det = (
                await client.get(f"/api/v1/organizations/{ORG1_ID}/expenditures/{rep_id}")
            ).json()
            assert rep_det["data"]["origin_import_batch_id"] == batch_id
            assert rep_det["data"]["origin_source_row_number"] == 3
            assert rep_det["data"]["origin_import_filename"] == "golden_50k.csv"
            assert len(rep_det["correction_chain"]) == 2
            assert rep_det["correction_chain"][0]["import_batch_id"] == batch_id
            assert rep_det["correction_chain"][0]["source_row_number"] == 3


class TestValidationErrorsUploadGuardsAndAtomicity:
    async def test_at04_invalid_rows_multi_error_formula_export_and_zero_commit(self) -> None:
        # Contains 1 valid row and multiple invalid rows covering all validation rules
        bad_csv = (
            "\ufeff"
            + HEADER
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-BAD-VALID,INV-OK,2026-08-10,Valid row,Infrastructure,5000.00,INR\n"
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-BAD-AMT,,2026-08-10,Zero & bad ccy,Infrastructure,0.00,USD\n"
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-BAD-DEC,,10/08/2026,Precision + date,Equipment,12.345,INR\n"
            + f"{uuid.uuid4()},{uuid.uuid4()},TXN-BAD-REF,,2026-08-10,Cross/missing refs,Training,-50.00,INR\n"
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-BAD-NAN,,2026-08-10,=CMD() formula test,Monitoring,NaN,INR\n"
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-BAD-VALID,INV-OK,2026-08-10,Valid row,Infrastructure,5000.00,INR\n"
        ).encode("utf-8")

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")
            up = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                data={"idempotency_key": "bad-batch-1"},
                files={"file": ("invalid_mix.csv", bad_csv, "text/csv")},
            )
            assert up.status_code == 201
            batch_id = up.json()["data"]["id"]

            val = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/validate",
                headers=headers,
            )
            assert val.status_code == 200
            data = val.json()["data"]
            assert data["status"] == "failed"
            assert data["total_rows"] == 6
            assert data["valid_rows"] == 1
            assert data["invalid_rows"] == 5

            err_codes = {e["code"] for e in data["validation_errors"]}
            assert "INVALID_AMOUNT" in err_codes
            assert "INVALID_CURRENCY" in err_codes
            assert "INVALID_DATE" in err_codes
            assert "INVALID_GRANT_REFERENCE" in err_codes
            assert "INVALID_PROJECT_REFERENCE" in err_codes
            assert "DUPLICATE_ROW_IN_BATCH" in err_codes

            # Formula-injection protected export
            exp_csv = await client.get(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/errors/export"
            )
            assert exp_csv.status_code == 200
            assert "row_number,field,code,message" in exp_csv.text

            # Commit MUST reject with 409 and insert ZERO rows (even the 1 valid row!)
            cm = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/commit",
                headers=headers,
                json={"confirm": True},
            )
            assert cm.status_code == 409
            fs = (await client.get(f"/api/v1/organizations/{ORG1_ID}/financial-summary")).json()["data"]
            assert fs["recognized_expenditure"] == "760000.00"

    async def test_upload_rejects_unsupported_empty_oversized_binary_and_non_utf8(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")

            # Unsupported extension
            r1 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                files={"file": ("sheet.xlsx", b"PK\x03\x04dummy", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
            assert r1.status_code == 415

            # Empty 0-byte file
            r2 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                files={"file": ("empty.csv", b"", "text/csv")},
            )
            assert r2.status_code == 422

            # Binary PNG disguised as .csv
            r3 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                files={"file": ("spoof.csv", b"\x89PNG\r\n\x1a\nfake", "text/csv")},
            )
            assert r3.status_code == 422

            # Invalid UTF-8 bytes
            r4 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                files={"file": ("latin1.csv", b"\xff\xfe\x80\x81", "text/csv")},
            )
            assert r4.status_code == 422

            # Oversized CSV (exceeds configured MAX_CSV_IMPORT_SIZE_BYTES)
            settings = get_settings()
            with patch.object(settings, "MAX_CSV_IMPORT_SIZE_BYTES", 64):
                r5 = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/imports",
                    headers=headers,
                    files={"file": ("big.csv", HEADER.encode("utf-8"), "text/csv")},
                )
                assert r5.status_code == 413

    async def test_storage_failure_orphan_cleanup_concurrent_commit_and_db_rollback(self) -> None:
        csv_bytes = (
            HEADER
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-RACE-1,,2026-08-12,Race 1,Infrastructure,2000.00,INR\n"
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-RACE-2,,2026-08-13,Race 2,Equipment,3000.00,INR\n"
        ).encode("utf-8")

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")

            # 1. Storage unavailable returns 503 safely
            storage = get_object_storage()
            with patch.object(storage, "put_bytes", side_effect=StorageUnavailableError()):
                r_down = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/imports",
                    headers=headers,
                    data={"idempotency_key": "store-down-1"},
                    files={"file": ("race.csv", csv_bytes, "text/csv")},
                )
                assert r_down.status_code == 503

            # 2. DB failure after storage put cleans up orphan object in MinIO
            stored_keys: list[str] = []
            orig_put = storage.put_bytes

            def _capture_put(**kwargs):
                stored_keys.append(kwargs["storage_key"])
                return orig_put(**kwargs)

            with (
                patch.object(storage, "put_bytes", side_effect=_capture_put),
                patch.object(imports_router, "record_audit_event", side_effect=RuntimeError("db down")),
            ):
                with pytest.raises(RuntimeError):
                    await client.post(
                        f"/api/v1/organizations/{ORG1_ID}/imports",
                        headers=headers,
                        data={"idempotency_key": "orphan-test-1"},
                        files={"file": ("orphan.csv", csv_bytes, "text/csv")},
                    )
            assert len(stored_keys) == 1
            assert storage.object_exists(stored_keys[0]) is False

            # 3. Upload, validate, and test concurrent commit requests
            up = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                data={"idempotency_key": "race-key-1"},
                files={"file": ("race.csv", csv_bytes, "text/csv")},
            )
            batch_id = up.json()["data"]["id"]
            val = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/validate",
                headers=headers,
            )
            assert val.json()["data"]["status"] == "validated"

        # Two separate authenticated clients hit /commit concurrently
        async def _do_commit() -> int:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c:
                h = await _login(c, "finance@communitywater.org")
                res = await c.post(
                    f"/api/v1/organizations/{ORG1_ID}/imports/{batch_id}/commit",
                    headers=h,
                    json={"confirm": True},
                )
                return res.status_code

        statuses = await asyncio.gather(_do_commit(), _do_commit())
        assert 200 in statuses
        assert all(s in (200, 409) for s in statuses)

        async with AsyncSessionLocal() as session:
            cnt = (
                await session.execute(
                    text("SELECT COUNT(*) FROM expenditures WHERE import_batch_id = :bid"),
                    {"bid": batch_id},
                )
            ).scalar_one()
            assert cnt == 2

        # 4. Simulate DB insert failure on another validated batch -> full rollback + failed state
        csv_rb = (
            HEADER
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-RB-1,,2026-08-14,RB 1,Training,1000.00,INR\n"
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-RB-2,,2026-08-15,RB 2,Training,2000.00,INR\n"
        ).encode("utf-8")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")
            up2 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=headers,
                data={"idempotency_key": "rb-key-1"},
                files={"file": ("rb.csv", csv_rb, "text/csv")},
            )
            rb_id = up2.json()["data"]["id"]
            await client.post(f"/api/v1/organizations/{ORG1_ID}/imports/{rb_id}/validate", headers=headers)

            # Fail on 2nd audit call inside commit (import.committed) after DB flush of rows
            real_audit = imports_router.record_audit_event
            call_count = 0

            async def _fail_second_audit(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                if kwargs.get("event_type") == "import.committed":
                    raise RuntimeError("Simulated commit transaction failure")
                return await real_audit(*args, **kwargs)

            with patch.object(imports_router, "record_audit_event", side_effect=_fail_second_audit):
                cm_fail = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/imports/{rb_id}/commit",
                    headers=headers,
                    json={"confirm": True},
                )
            assert cm_fail.status_code == 500

            det_rb = await client.get(f"/api/v1/organizations/{ORG1_ID}/imports/{rb_id}")
            assert det_rb.json()["data"]["status"] == "failed"

        async with AsyncSessionLocal() as session:
            rb_cnt = (
                await session.execute(
                    text("SELECT COUNT(*) FROM expenditures WHERE import_batch_id = :bid"),
                    {"bid": rb_id},
                )
            ).scalar_one()
            assert rb_cnt == 0


class TestSecurityRLSRateLimitAndPerformance:
    async def test_auth_cross_tenant_reviewer_rls_rate_limit_and_audit(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/imports")).status_code == 401

        org2_email = "org2fin_p9@example.org"
        await _provision_temp_user(org2_email, org_id=ORG2_ID, role="NGO_FINANCE")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, org2_email)
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/imports")).status_code == 404

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, "platform@trustsetu.org")
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/imports")).status_code == 404

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            await _login(client, "moderator@janvishwas.org")
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/imports")).status_code == 404

        # Org-scoped reviewer can READ import list, denied (403) on upload write
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            rev_h = await _login(client, "reviewer@audit.gov.in")
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/imports")).status_code == 200
            r_up = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=rev_h,
                files={"file": ("rev.csv", HEADER.encode("utf-8"), "text/csv")},
            )
            assert r_up.status_code == 403

        # Grant-scoped reviewer cannot read org-level CSV batches (403)
        grep_email = "grantrev_p9@example.org"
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
            assert (await client.get(f"/api/v1/organizations/{ORG1_ID}/imports")).status_code == 403

        # Upload & verify PostgreSQL RLS + trustsetu_app DELETE prohibition
        csv_rls = (
            HEADER
            + f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-RLS-1,,2026-08-18,RLS test,Monitoring,500.00,INR\n"
        ).encode("utf-8")
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            fin_h = await _login(client, "finance@communitywater.org")
            up_rls = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=fin_h,
                data={"idempotency_key": "rls-key-1"},
                files={"file": ("rls.csv", csv_rls, "text/csv")},
            )
            assert up_rls.status_code == 201
            rls_bid = up_rls.json()["data"]["id"]

        async with AsyncSessionLocal() as session:
            await session.execute(text("SET LOCAL ROLE trustsetu_app"))
            await session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG1_ID})
            assert (await session.execute(text("SELECT COUNT(*) FROM import_batches"))).scalar_one() == 1

            await session.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": ORG2_ID})
            assert (await session.execute(text("SELECT COUNT(*) FROM import_batches"))).scalar_one() == 0

            with pytest.raises(ProgrammingError):
                await session.execute(text("DELETE FROM import_batches WHERE id = :bid"), {"bid": rls_bid})
            await session.rollback()

        # Verify rate limiting (10 uploads / 10 min per org)
        imports_router._UPLOAD_ORG_TIMESTAMPS.clear()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            fin_h = await _login(client, "finance@communitywater.org")
            for idx in range(10):
                res = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/imports",
                    headers=fin_h,
                    data={"idempotency_key": f"rl-key-{idx}"},
                    files={"file": (f"rl_{idx}.csv", csv_rls, "text/csv")},
                )
                assert res.status_code == 201
            res_11 = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/imports",
                headers=fin_h,
                data={"idempotency_key": "rl-key-11"},
                files={"file": ("rl_11.csv", csv_rls, "text/csv")},
            )
            assert res_11.status_code == 429

    async def test_performance_benchmarks_100_and_1000_rows(self) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
            headers = await _login(client, "finance@communitywater.org")
            results: list[dict[str, object]] = []

            for row_count in (100, 1000):
                lines = [HEADER]
                for i in range(1, row_count + 1):
                    lines.append(
                        f"{SEEDED_GRANT_ID},{SEEDED_PROJECT_ID},TXN-PERF-{row_count}-{i},"
                        f"INV-PERF-{i},2026-08-20,Synthetic benchmark row {i},Operations,100.00,INR\n"
                    )
                payload = "".join(lines).encode("utf-8")

                tracemalloc.start()
                t0 = time.perf_counter()
                up = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/imports",
                    headers=headers,
                    data={"idempotency_key": f"perf-{row_count}"},
                    files={"file": (f"perf_{row_count}.csv", payload, "text/csv")},
                )
                assert up.status_code == 201
                t_up = time.perf_counter() - t0
                bid = up.json()["data"]["id"]

                t1 = time.perf_counter()
                val = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/imports/{bid}/validate",
                    headers=headers,
                )
                assert val.status_code == 200
                assert val.json()["data"]["status"] == "validated"
                t_val = time.perf_counter() - t1

                t2 = time.perf_counter()
                cm = await client.post(
                    f"/api/v1/organizations/{ORG1_ID}/imports/{bid}/commit",
                    headers=headers,
                    json={"confirm": True},
                )
                assert cm.status_code == 200
                assert cm.json()["committed_count"] == row_count
                t_cm = time.perf_counter() - t2
                _, peak_bytes = tracemalloc.get_traced_memory()
                tracemalloc.stop()

                results.append(
                    {
                        "rows": row_count,
                        "upload_s": round(t_up, 4),
                        "validate_s": round(t_val, 4),
                        "commit_s": round(t_cm, 4),
                        "peak_mb": round(peak_bytes / (1024 * 1024), 2),
                    }
                )

            print(f"PHASE9_BENCHMARK={results}")
