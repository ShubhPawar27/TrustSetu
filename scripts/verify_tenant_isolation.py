"""
Step 04 Reusable Tenant Isolation, RBAC, RLS, Financial & Security Verification Script.

Connects ONLY to an isolated verification database (`trustsetu_step04_20261227` by
default, refusing primary `trustsetu`, `postgres`, or `APP_ENV=production`) and executes
end-to-end checks across PostgreSQL RLS, API multi-tenancy, scoped reviewers, separation
of duties, decimal financial integrity, MinIO private storage, public/synthetic
isolation, and append-only audit immutability.

Redacts all secrets, credentials, passwords, and session tokens.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

REPO_ROOT = Path(__file__).resolve().parents[1]
API_SRC = str(REPO_ROOT / "services" / "api" / "src")
API_VENV_SITE = str(REPO_ROOT / "services" / "api" / ".venv" / "Lib" / "site-packages")
SCRIPTS_DIR = str(REPO_ROOT / "scripts")
for p in (API_SRC, API_VENV_SITE, SCRIPTS_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)


def _configure_isolated_env(target_db_arg: str) -> None:
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            s = raw.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

    if os.environ.get("APP_ENV", "").strip().lower() == "production":
        raise RuntimeError("REFUSED: verify_tenant_isolation cannot execute when APP_ENV=production.")

    raw_url = os.environ.get("DATABASE_URL", "")
    parsed = urlparse(raw_url)
    target_db = target_db_arg.strip() or "trustsetu_step04_20261227"
    if target_db in ("trustsetu", "postgres", ""):
        raise RuntimeError(f"REFUSED: Target database '{target_db}' is protected.")

    if parsed.hostname:
        os.environ["DATABASE_URL"] = (
            f"{parsed.scheme}://{parsed.username}:{parsed.password}@{parsed.hostname}:{parsed.port}/{target_db}"
        )
    os.environ["APP_ENV"] = "testing"


async def _run_checks(target_db_arg: str) -> int:
    _configure_isolated_env(target_db_arg)

    import httpx
    from httpx import ASGITransport, AsyncClient
    from seed_step04_synthetic import run_step04_seed, validate_isolated_target
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError, ProgrammingError
    from trustsetu.core.config import get_settings
    from trustsetu.core.database import AsyncSessionLocal
    from trustsetu.core.object_storage import get_object_storage
    from trustsetu.main import app

    get_settings.cache_clear()
    settings = get_settings()
    target_db = validate_isolated_target(settings.DATABASE_URL, settings.APP_ENV)

    checks: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))
        tag = "PASS" if ok else "FAIL"
        print(f"[{tag}] {name}: {detail}")

    # 1. Isolated DB confirmation & idempotent synthetic seed check
    s4_1 = await run_step04_seed(upload_minio=True)
    s4_2 = await run_step04_seed(upload_minio=True)
    record(
        "isolated_db_and_idempotency",
        s4_1.target_database == target_db and s4_2.inserted_records == 0 and s4_1.counts_after == s4_2.counts_after,
        f"db={target_db}, rerun_inserted={s4_2.inserted_records}, existing={s4_2.existing_records}",
    )

    # 2. PostgreSQL runtime roles, RLS pooled-connection rollback safety, and immutability
    async with AsyncSessionLocal() as db:
        r_role = (
            await db.execute(
                text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = 'trustsetu_app'")
            )
        ).one()
        role_safe = (r_role[0] is False) and (r_role[1] is False)

        await db.execute(text("SET LOCAL ROLE trustsetu_app"))
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(s4_2.org_a_id)})
        cnt_a = (await db.execute(text("SELECT count(*) FROM public.grants"))).scalar_one()
        try:
            await db.execute(text("SELECT 1 / 0"))
        except DBAPIError:
            await db.rollback()
        await db.execute(text("SET LOCAL ROLE trustsetu_app"))
        cnt_reset = (await db.execute(text("SELECT count(*) FROM public.grants"))).scalar_one()
        await db.rollback()

        del_blocked = True
        for stmt in (
            "DELETE FROM public.expenditures WHERE organization_id = :oid",
            "UPDATE public.audit_events SET event_type = 'x' WHERE organization_id = :oid",
            "DELETE FROM public.audit_events WHERE organization_id = :oid",
        ):
            await db.execute(text("SET LOCAL ROLE trustsetu_app"))
            await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(s4_2.org_a_id)})
            try:
                await db.execute(text(stmt), {"oid": str(s4_2.org_a_id)})
                del_blocked = False
            except ProgrammingError:
                pass
            await db.rollback()

        # Public role cannot SELECT private ledger tables
        await db.execute(text("SET LOCAL ROLE janvishwas_public"))
        pub_denied = True
        try:
            await db.execute(text("SELECT count(*) FROM public.expenditures"))
            pub_denied = False
        except ProgrammingError:
            pass
        await db.rollback()

    record(
        "postgres_rls_and_role_privileges",
        role_safe and cnt_a == 2 and cnt_reset == 0 and del_blocked and pub_denied,
        f"trustsetu_app_safe={role_safe}, rls_a={cnt_a}, reset_zero={cnt_reset == 0}, immutable={del_blocked}, pub_denied={pub_denied}",
    )

    async def api_login(client: AsyncClient, user_key: str, email: str) -> tuple[int, dict[str, str]]:
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": s4_2.ephemeral_passwords[user_key]},
        )
        return resp.status_code, {"X-CSRF-Token": resp.headers.get("X-CSRF-Token", "")}

    # 3. API Multi-tenancy, roles, scoped reviewers, financials, storage, public exclusion
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_a,
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_b,
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_multi,
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_rev_gr,
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_pa,
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_mod,
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_pub,
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c_exp,
    ):
        assert (await api_login(c_a, "orga_finance", "orga.finance@step04.example.org"))[0] == 200
        assert (await api_login(c_b, "orgb_finance", "orgb.finance@step04.example.org"))[0] == 200
        assert (await api_login(c_multi, "multiorg_user", "multiorg.step04@step04.example.org"))[0] == 200
        assert (await api_login(c_rev_gr, "reviewer_grant_a1", "rev.granta1@step04.example.org"))[0] == 200
        assert (await api_login(c_pa, "platform_admin", "admin.step04@step04.example.org"))[0] == 200
        assert (await api_login(c_mod, "moderator", "mod.step04@step04.example.org"))[0] == 200
        assert (await api_login(c_exp, "expired_member", "expired.step04@step04.example.org"))[0] == 200
        dis_status, _ = await api_login(c_pub, "disabled_user", "disabled.step04@step04.example.org")

        # Tenant isolation + multi-org
        r_cross_ab = await c_a.get(f"/api/v1/organizations/{s4_2.org_b_id}/expenditures")
        r_cross_ba = await c_b.get(f"/api/v1/organizations/{s4_2.org_a_id}/grants")
        r_mo_a = await c_multi.get(f"/api/v1/organizations/{s4_2.org_a_id}/financial-summary")
        r_mo_b = await c_multi.get(f"/api/v1/organizations/{s4_2.org_b_id}/financial-summary")
        record(
            "api_tenant_and_multiorg_isolation",
            r_cross_ab.status_code == 404
            and r_cross_ba.status_code == 404
            and r_mo_a.status_code == 200
            and r_mo_b.status_code == 200,
            f"A->B={r_cross_ab.status_code}, B->A={r_cross_ba.status_code}, multi=(200,200)",
        )

        # Disabled/expired + separation of duties
        r_exp_fin = await c_exp.get(f"/api/v1/organizations/{s4_2.org_a_id}/financial-summary")
        r_pa_fin = await c_pa.get(f"/api/v1/organizations/{s4_2.org_a_id}/expenditures")
        r_mod_fin = await c_mod.get(f"/api/v1/organizations/{s4_2.org_a_id}/financial-summary")
        record(
            "rbac_separation_and_disabled_expired",
            dis_status == 401
            and r_exp_fin.status_code in (403, 404)
            and r_pa_fin.status_code in (403, 404)
            and r_mod_fin.status_code in (403, 404),
            f"disabled={dis_status}, expired={r_exp_fin.status_code}, pa={r_pa_fin.status_code}, mod={r_mod_fin.status_code}",
        )

        # Scoped reviewer boundaries (Grant A1 allowed vs Grant A2 / org-wide denied)
        r_gr1 = await c_rev_gr.get(f"/api/v1/organizations/{s4_2.org_a_id}/grants/{s4_2.grant_a1_id}")
        r_gr2 = await c_rev_gr.get(f"/api/v1/organizations/{s4_2.org_a_id}/grants/{s4_2.grant_a2_id}")
        r_prof = await c_rev_gr.get(f"/api/v1/organizations/{s4_2.org_a_id}/profile-summary")
        r_ngo_case = await c_a.get(f"/api/v1/organizations/{s4_2.org_a_id}/review-cases/{s4_2.case_a1_id}")
        note_hidden = "INTERNAL_REVIEWER_NOTE_CONFIDENTIAL_DO_NOT_EXPOSE_TO_NGO" not in r_ngo_case.text
        record(
            "reviewer_scope_and_note_redaction",
            r_gr1.status_code == 200 and r_gr2.status_code == 403 and r_prof.status_code == 403 and note_hidden,
            f"grant_a1={r_gr1.status_code}, grant_a2={r_gr2.status_code}, org_profile={r_prof.status_code}, note_redacted={note_hidden}",
        )

        # Financial accuracy
        fa = r_mo_a.json()["data"]
        fb = r_mo_b.json()["data"]
        fin_ok = (
            fa["total_awarded"] == "1200000.00"
            and fa["total_received"] == "1000000.00"
            and fa["recognized_expenditure"] == "760000.00"
            and fa["remaining_award"] == "440000.00"
            and fa["remaining_received_funds"] == "240000.00"
            and fa["undisbursed_award"] == "200000.00"
            and fb["total_awarded"] == "1500000.00"
            and fb["total_received"] == "1100000.00"
            and fb["recognized_expenditure"] == "650000.00"
            and fb["remaining_award"] == "850000.00"
            and fb["remaining_received_funds"] == "450000.00"
            and fb["undisbursed_award"] == "400000.00"
        )
        record(
            "financial_totals_and_isolation",
            fin_ok,
            f"orgA_recognized={fa['recognized_expenditure']}, orgB_recognized={fb['recognized_expenditure']}",
        )

        # MinIO private storage + API scoping
        storage = get_object_storage()
        key_a1 = f"step04-test/{s4_2.target_database}/orgs/{s4_2.org_a_id}/docs/{s4_2.doc_a1_id}/v1/evidence_a1.pdf"
        obj_ok = storage.object_exists(key_a1)
        anon_url = f"{settings.STORAGE_ENDPOINT.rstrip('/')}/{settings.STORAGE_BUCKET}/{key_a1}"
        async with httpx.AsyncClient(timeout=5.0) as http:
            r_minio_anon = await http.get(anon_url)
        r_dl_ok = await c_rev_gr.get(
            f"/api/v1/organizations/{s4_2.org_a_id}/documents/{s4_2.doc_a1_id}/versions/{s4_2.doc_a1_ver_id}/download"
        )
        r_dl_denied = await c_rev_gr.get(
            f"/api/v1/organizations/{s4_2.org_a_id}/documents/{s4_2.doc_a2_id}/versions/{s4_2.doc_a2_ver_id}/download"
        )
        record(
            "minio_private_storage_isolation",
            obj_ok and r_minio_anon.status_code in (401, 403) and r_dl_ok.status_code == 200 and r_dl_denied.status_code == 403,
            f"exists={obj_ok}, minio_anon={r_minio_anon.status_code}, grant1_dl={r_dl_ok.status_code}, grant2_dl={r_dl_denied.status_code}",
        )

        # Public & synthetic isolation
        r_pub_a = await c_pub.get(f"/api/v1/public/ngos/{s4_2.org_a_id}")
        r_pub_b = await c_pub.get(f"/api/v1/public/ngos/{s4_2.org_b_id}")
        record(
            "public_and_synthetic_isolation",
            r_pub_a.status_code == 404 and r_pub_b.status_code == 404 and settings.AI_PROVIDER == "disabled",
            f"pub_org_a={r_pub_a.status_code}, pub_org_b={r_pub_b.status_code}, ai_provider={settings.AI_PROVIDER}",
        )

    passed = sum(1 for _, ok, _ in checks if ok)
    total = len(checks)
    print(f"\nTENANT ISOLATION VERIFICATION: {passed}/{total} checks passed on isolated DB '{target_db}'.")
    return 0 if passed == total else 1


def main() -> int:
    arg = sys.argv[1] if len(sys.argv) > 1 else "trustsetu_step04_20261227"
    return asyncio.run(_run_checks(arg))


if __name__ == "__main__":
    raise SystemExit(main())
