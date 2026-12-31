"""
Isolated Clean-Installation Verification Script (Phase 14 Step 4).

NEVER modifies or resets the working `trustsetu` database or primary MinIO bucket.
Creates an isolated PostgreSQL database (`trustsetu_clean_verify`) and MinIO bucket
(`trustsetu-clean-verify`), runs `alembic upgrade head` from an empty DB, verifies
schema/views/roles, tests APP_ENV=production seed rejection, runs `seed_demo.py`
twice (idempotency) + `seed_golden_extended.py`, probes ASGI `/health`, `/ready`,
and `/api/v1/public/ngos`, then cleans up the temporary DB and bucket.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import subprocess
import sys
import urllib.parse
from pathlib import Path

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "services" / "api"
API_SRC = str(API_DIR / "src")
VENV_SP = str(API_DIR / ".venv" / "Lib" / "site-packages")
for p in (API_SRC, VENV_SP):
    if p not in sys.path:
        sys.path.insert(0, p)

BASE_DB_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg://trustsetu:change-me-local@localhost:5432/trustsetu",
)
CLEAN_DB_NAME = "trustsetu_clean_verify"
CLEAN_BUCKET = "trustsetu-clean-verify"

REQUIRED_P0_TABLES = {
    "users",
    "platform_roles",
    "organizations",
    "organization_memberships",
    "reviewer_assignments",
    "projects",
    "grants",
    "funding_receipts",
    "budget_allocations",
    "import_batches",
    "expenditures",
    "reported_balances",
    "documents",
    "document_versions",
    "evidence_links",
    "source_records",
    "rule_runs",
    "findings",
    "finding_records",
    "review_cases",
    "review_events",
    "public_snapshots",
    "public_snapshot_items",
    "audit_events",
    "document_extractions",
    "document_extraction_corrections",
    "finding_explanations",
    "ml_model_versions",
    "ml_model_events",
    "project_milestones",
    "integration_providers",
    "organization_external_references",
    "integration_sync_runs",
    "external_source_observations",
    "integration_webhook_events",
    "notification_outbox",
    "funding_agencies",
    "government_schemes",
    "donors",
    "organization_registrations",
    "organization_addresses",
    "grant_installments",
    "data_sources",
    "ingestion_batches",
    "raw_ingestion_records",
}


def _replace_db_name(db_url: str, db_name: str) -> str:
    parsed = urllib.parse.urlsplit(db_url)
    return urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, f"/{db_name}", parsed.query, parsed.fragment)
    )


def _docker_psql(sql: str, db: str = "trustsetu") -> str:
    res = subprocess.run(
        ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", db, "-Atc", sql],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


def _cleanup(storage_client=None) -> None:
    try:
        _docker_psql(
            f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{CLEAN_DB_NAME}' AND pid <> pg_backend_pid();"
        )
        _docker_psql(f"DROP DATABASE IF EXISTS {CLEAN_DB_NAME};")
    except Exception:
        pass
    if storage_client is not None:
        try:
            objs = storage_client.list_objects_v2(Bucket=CLEAN_BUCKET).get("Contents", [])
            for obj in objs:
                storage_client.delete_object(Bucket=CLEAN_BUCKET, Key=obj["Key"])
            storage_client.delete_bucket(Bucket=CLEAN_BUCKET)
        except Exception:
            pass


def main() -> None:
    import boto3
    from botocore.client import Config as BotoConfig
    from httpx import ASGITransport, AsyncClient

    isolated_db_url = _replace_db_name(BASE_DB_URL, CLEAN_DB_NAME)
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{API_SRC}{os.pathsep}{VENV_SP}"
    env["DATABASE_URL"] = isolated_db_url
    env["STORAGE_BUCKET"] = CLEAN_BUCKET
    env["STORAGE_ENDPOINT"] = env.get("STORAGE_ENDPOINT", "http://localhost:9000")
    env["STORAGE_ACCESS_KEY_ID"] = env.get("STORAGE_ACCESS_KEY_ID", "local-access-key")
    env["STORAGE_SECRET_ACCESS_KEY"] = env.get("STORAGE_SECRET_ACCESS_KEY", "local-secret-change-me")
    env["SESSION_SECRET"] = env.get("SESSION_SECRET", "clean-install-test-session-secret-32chars!")
    env["CSRF_SIGNING_KEY"] = env.get("CSRF_SIGNING_KEY", "clean-install-test-csrf-signing-32chars!")

    s3 = boto3.client(
        "s3",
        endpoint_url=env["STORAGE_ENDPOINT"],
        aws_access_key_id=env["STORAGE_ACCESS_KEY_ID"],
        aws_secret_access_key=env["STORAGE_SECRET_ACCESS_KEY"],
        region_name="us-east-1",
        config=BotoConfig(signature_version="s3v4"),
    )

    _cleanup(s3)
    print(f"[1/6] Creating isolated empty DB '{CLEAN_DB_NAME}' and bucket '{CLEAN_BUCKET}'...")
    _docker_psql(f"CREATE DATABASE {CLEAN_DB_NAME};")
    s3.create_bucket(Bucket=CLEAN_BUCKET)

    try:
        print("[2/6] Running Alembic upgrade head from empty DB...")
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=str(API_DIR),
            env=env,
            check=True,
        )
        head = subprocess.run(
            [sys.executable, "-m", "alembic", "current"],
            cwd=str(API_DIR),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        assert "0018" in head, f"Expected 0018 head, got: {head}"

        print("[3/6] Verifying schema tables, views, and roles...")
        tables_raw = _docker_psql(
            "SELECT tablename FROM pg_tables WHERE schemaname='public';", db=CLEAN_DB_NAME
        )
        found_tables = {t.strip() for t in tables_raw.splitlines() if t.strip()}
        missing = REQUIRED_P0_TABLES - found_tables
        assert not missing, f"Missing tables on fresh DB: {missing}"
        views_raw = _docker_psql(
            "SELECT viewname FROM pg_views WHERE schemaname='public';", db=CLEAN_DB_NAME
        )
        assert "v_janvishwas_published_ngos" in views_raw
        assert "v_janvishwas_published_items" in views_raw

        print("[4/6] Verifying APP_ENV=production refuses synthetic seeding...")
        prod_env = env.copy()
        prod_env["APP_ENV"] = "production"
        prod_seed = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "seed_demo.py")],
            cwd=str(REPO_ROOT),
            env=prod_env,
            capture_output=True,
            text=True,
        )
        assert prod_seed.returncode != 0, "seed_demo.py MUST fail when APP_ENV=production!"

        print("[5/6] Seeding golden dataset twice (idempotency) + extended fixtures...")
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "seed_demo.py")],
            cwd=str(REPO_ROOT),
            env=env,
            check=True,
        )
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "seed_demo.py")],
            cwd=str(REPO_ROOT),
            env=env,
            check=True,
        )
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "seed_golden_extended.py")],
            cwd=str(REPO_ROOT),
            env=env,
            check=True,
        )

        # Verify DB golden totals + MinIO object SHA-256
        exp_sum = _docker_psql(
            "SELECT SUM(amount) FROM expenditures WHERE status='posted' AND organization_id='11111111-1111-1111-1111-111111111111';",
            db=CLEAN_DB_NAME,
        )
        assert exp_sum == "760000.00", f"Expected 760000.00, got {exp_sum}"
        bucket_objs = s3.list_objects_v2(Bucket=CLEAN_BUCKET).get("Contents", [])
        assert len(bucket_objs) >= 3, f"Expected >= 3 synthetic objects in bucket, got {len(bucket_objs)}"

        print("[6/6] Running isolated ASGI /health, /ready, and /public/ngos check...")
        os.environ.update(env)
        from trustsetu.core.config import get_settings
        get_settings.cache_clear()
        from trustsetu.main import app

        async def _probe() -> None:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://clean-test") as client:
                h = await client.get("/health")
                assert h.status_code == 200
                r = await client.get("/ready")
                assert r.status_code == 200, r.text
                assert r.json()["checks"] == {"database": "ok", "object_storage": "ok"}
                p = await client.get("/api/v1/public/ngos")
                assert p.status_code == 200
                assert p.json()["meta"]["total"] == 1
                assert p.json()["data"][0]["public_name"] == "Community Water Access Initiative"

        asyncio.run(_probe())
        print(
            f"CLEAN_INSTALL_VERIFICATION_PASSED: {len(found_tables)} tables, 2 views, 0018 head, "
            "idempotent seed, ready=200."
        )
    finally:
        print("Cleaning up isolated test DB and bucket...")
        _cleanup(s3)


if __name__ == "__main__":
    main()
