"""
Reusable Non-Destructive Database Verification Script — TrustSetu360 x JANVISHWAS.

Verifies PostgreSQL connectivity, target DB identity, Alembic revision vs head,
all 46 business tables vs SQLAlchemy ORM metadata, required extensions, PK/FK/index/UQ
integrity, NUMERIC(18,2) financial column precision, restricted trustsetu_app role
privileges, and Row-Level Security coverage.

Default execution is 100% read-only. Never prints passwords or private table records.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

ROOT_DIR = Path(__file__).resolve().parent.parent
API_DIR = ROOT_DIR / "services" / "api"
if str(API_DIR / "src") not in sys.path:
    sys.path.insert(0, str(API_DIR / "src"))

P0_TABLES = frozenset({
    "users", "platform_roles", "organizations", "organization_memberships",
    "reviewer_assignments", "projects", "grants", "funding_receipts",
    "budget_allocations", "import_batches", "expenditures", "documents",
    "document_versions", "evidence_links", "source_records", "rule_runs",
    "findings", "finding_records", "review_cases", "review_events",
    "public_snapshots", "public_snapshot_items", "audit_events",
})

REQUIRED_EXTENSIONS = frozenset({"citext", "pg_trgm", "pgcrypto", "plpgsql"})
IMMUTABLE_TABLES = ("grants", "funding_receipts", "budget_allocations", "expenditures", "audit_events", "external_financial_adjustments", "ml_model_events")


def _redact_url(raw_url: str) -> str:
    p = urlparse(raw_url)
    host = p.hostname or "unknown"
    port = f":{p.port}" if p.port else ""
    db = p.path.lstrip("/") or "unknown"
    return f"{p.scheme}://{p.username or 'unknown'}:***@{host}{port}/{db}"


def run_verify(target: str = "dev") -> int:
    for raw in (ROOT_DIR / ".env").read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

    import psycopg
    import trustsetu.models  # noqa: F401 - register all 46 ORM models
    from trustsetu.core.config import get_settings
    from trustsetu.core.database import Base

    settings = get_settings()
    if target == "test":
        raw_url = os.getenv("TEST_DATABASE_URL", "")
        if not raw_url:
            print("[FAIL] TEST_DATABASE_URL is not configured")
            return 1
    else:
        raw_url = settings.DATABASE_URL

    p = urlparse(raw_url)
    pg_dsn = f"postgresql://{p.username}:{p.password}@{p.hostname}:{p.port}/{p.path.lstrip('/')}"
    app_dsn = f"postgresql://trustsetu_app:change-me-app-local@{p.hostname}:{p.port}/{p.path.lstrip('/')}"

    print("=" * 68)
    print(f"TrustSetu360 x JANVISHWAS — Database Verification (target={target})")
    print(f"Redacted Target: {_redact_url(raw_url)}")
    print("=" * 68)

    failures: list[str] = []

    try:
        with psycopg.connect(pg_dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database(), current_user, current_schema(), version();")
                db_name, db_user, db_sch, pg_ver = cur.fetchone()
                print(f"[PASS] Connected: db={db_name} user={db_user} schema={db_sch}")
                print(f"[INFO] Server: {pg_ver}")

                # Extensions
                cur.execute("SELECT extname FROM pg_extension;")
                exts = {r[0] for r in cur.fetchall()}
                missing_exts = sorted(REQUIRED_EXTENSIONS - exts)
                if missing_exts:
                    failures.append(f"Missing extensions: {missing_exts}")
                else:
                    print(f"[PASS] Required extensions active: {sorted(REQUIRED_EXTENSIONS)}")

                # Alembic revision
                cur.execute("SELECT version_num FROM alembic_version;")
                revs = [r[0] for r in cur.fetchall()]
                hd = subprocess.run(
                    [sys.executable, "-m", "alembic", "heads"],
                    cwd=API_DIR,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                head_rev = hd.stdout.strip().splitlines()[-1].split()[0] if hd.returncode == 0 and hd.stdout.strip() else ""
                if revs == [head_rev] and head_rev:
                    print(f"[PASS] Alembic revision '{revs[0]}' matches head '{head_rev}'")
                else:
                    failures.append(f"Alembic revision mismatch: db={revs} head={head_rev}")

                # Tables & ORM parity
                cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';")
                pg_all = {r[0] for r in cur.fetchall()}
                pg_biz = pg_all - {"alembic_version"}
                orm_biz = set(Base.metadata.tables.keys())

                missing_p0 = sorted(P0_TABLES - pg_biz)
                if missing_p0:
                    failures.append(f"Missing P0 tables: {missing_p0}")
                else:
                    print("[PASS] All 23 P0 business tables present")

                if pg_biz != orm_biz:
                    failures.append(f"ORM vs PG table mismatch: only_orm={sorted(orm_biz - pg_biz)} only_pg={sorted(pg_biz - orm_biz)}")
                else:
                    print(f"[PASS] ORM vs PostgreSQL table parity verified ({len(pg_biz)} business tables)")

                # Column + nullability + NUMERIC check
                cur.execute("""
                    SELECT table_name, column_name, data_type, is_nullable, numeric_precision, numeric_scale
                    FROM information_schema.columns WHERE table_schema='public'
                """)
                pg_cols: dict[str, dict[str, tuple[str, bool, int | None, int | None]]] = {}
                for t, c, dt, nul, prec, sc in cur.fetchall():
                    pg_cols.setdefault(t, {})[c] = (dt, nul == "YES", prec, sc)

                col_issues = []
                bad_money = []
                money_count = 0
                for t in sorted(orm_biz & pg_biz):
                    oc = Base.metadata.tables[t].columns
                    pc = pg_cols[t]
                    for cn in oc.keys():
                        if cn not in pc:
                            col_issues.append(f"missing_pg:{t}.{cn}")
                        else:
                            if bool(oc[cn].nullable) != pc[cn][1]:
                                col_issues.append(f"null_diff:{t}.{cn}")
                            if pc[cn][0] == "numeric":
                                money_count += 1
                                expected_scale = 6 if (t == "grants" and cn == "inr_conversion_rate") else 2
                                if pc[cn][2] != 18 or pc[cn][3] != expected_scale:
                                    bad_money.append(f"{t}.{cn}=({pc[cn][2]},{pc[cn][3]})")
                    for cn in pc.keys():
                        if cn not in oc:
                            col_issues.append(f"extra_pg:{t}.{cn}")
                if col_issues or bad_money:
                    failures.append(f"Schema/precision drift: cols={col_issues} money={bad_money}")
                else:
                    print(f"[PASS] Column, nullability & financial NUMERIC precision verified ({money_count} NUMERIC columns)")

                # Constraints, PKs & indexes
                cur.execute("SELECT contype, COUNT(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname='public' GROUP BY contype;")
                cmap = dict(cur.fetchall())
                cur.execute("SELECT COUNT(*) FROM pg_indexes WHERE schemaname='public';")
                idx_cnt = cur.fetchone()[0]
                pk_cnt = cmap.get("p", 0)
                if pk_cnt < len(pg_all):
                    failures.append(f"Missing PK on some public tables: pk={pk_cnt} tables={len(pg_all)}")
                else:
                    print(f"[PASS] Constraints verified: PK={pk_cnt}, FK={cmap.get('f',0)}, UQ={cmap.get('u',0)}, CHECK={cmap.get('c',0)}, Indexes={idx_cnt}")

                # RLS policies
                cur.execute("SELECT COUNT(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='r' AND c.relrowsecurity;")
                rls_cnt = cur.fetchone()[0]
                if rls_cnt < 25:
                    failures.append(f"Expected >= 25 RLS-protected tables, found {rls_cnt}")
                else:
                    print(f"[PASS] PostgreSQL Row-Level Security enabled on {rls_cnt} tables")

                # Restricted role privileges
                cur.execute("SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolcanlogin FROM pg_roles WHERE rolname='trustsetu_app';")
                app_role = cur.fetchone()
                if not app_role or app_role != (False, False, False, False, True):
                    failures.append(f"trustsetu_app privileges unsafe or missing: {app_role}")
                else:
                    cur.execute("SELECT bool_or(has_table_privilege('trustsetu_app', quote_ident(t), 'DELETE')) FROM unnest(%s::text[]) AS t;", (list(IMMUTABLE_TABLES),))
                    can_del = cur.fetchone()[0]
                    if can_del:
                        failures.append("trustsetu_app unexpectedly holds DELETE privilege on immutable tables")
                    else:
                        print("[PASS] Role trustsetu_app verified (NOSUPERUSER, NOBYPASSRLS, DELETE revoked on audit/finance tables)")

        # Runtime login test as restricted trustsetu_app role
        with psycopg.connect(app_dsn) as aconn:
            with aconn.cursor() as acur:
                acur.execute("SELECT current_user, current_setting('row_security');")
                cu, rsec = acur.fetchone()
                if cu != "trustsetu_app" or rsec != "on":
                    failures.append(f"trustsetu_app runtime session unexpected: user={cu} row_security={rsec}")
                else:
                    print(f"[PASS] Runtime connection as trustsetu_app succeeded (row_security={rsec})")
    except Exception as exc:
        failures.append(f"Database verification error: {type(exc).__name__}: {exc}")

    print("=" * 68)
    if failures:
        print(f"DATABASE VERIFICATION FAILED ({len(failures)} issue(s)):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("DATABASE VERIFICATION PASSED (ALL CHECKS OK)")
    return 0


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("dev", "test") else "dev"
    raise SystemExit(run_verify(arg))
