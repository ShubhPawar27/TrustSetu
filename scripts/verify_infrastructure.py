"""
Non-destructive Local Infrastructure Verification Script — TrustSetu360 x JANVISHWAS.

Verifies Docker CLI, Docker Engine, Docker Compose configuration, PostgreSQL health
and connectivity, Alembic revision status, MinIO liveness/readiness, private storage
bucket access, persistent volumes, loopback port bindings, and dev/test DB separation.

NEVER prints secrets, NEVER runs migrations, and NEVER mutates database or bucket data.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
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


def _redact_url(raw_url: str) -> str:
    p = urlparse(raw_url)
    host = p.hostname or "unknown"
    port = f":{p.port}" if p.port else ""
    db = p.path.lstrip("/") or "unknown"
    return f"{p.scheme}://{p.username or 'unknown'}:***@{host}{port}/{db}"


def _check_tcp(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _run_cmd(args: list[str], cwd: Path = ROOT_DIR) -> tuple[int, str]:
    proc = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


async def run_checks() -> int:
    print("=" * 68)
    print("TrustSetu360 x JANVISHWAS — Infrastructure Verification")
    print("=" * 68)
    failures: list[str] = []

    # 1. Docker CLI, Engine & Compose validation
    rc, ver_out = _run_cmd(["docker", "--version"])
    if rc == 0:
        print(f"[PASS] Docker CLI: {ver_out}")
    else:
        failures.append(f"Docker CLI unavailable: {ver_out}")

    rc, info_out = _run_cmd(["docker", "info", "--format", "{{.ServerVersion}} ({{.OSType}})"])
    if rc == 0:
        print(f"[PASS] Docker Engine: {info_out}")
    else:
        failures.append(f"Docker Engine offline or unreachable: {info_out}")

    rc, cfg_out = _run_cmd(["docker", "compose", "config", "--quiet"])
    if rc == 0:
        print("[PASS] Docker Compose configuration valid (exit 0)")
    else:
        failures.append(f"Docker Compose config invalid: {cfg_out}")

    # 2. Container health & persistent volumes
    rc, ps_out = _run_cmd(["docker", "compose", "ps", "--format", "json"])
    if rc == 0 and ps_out:
        services: dict[str, dict[str, str]] = {}
        for line in ps_out.splitlines():
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            services[item.get("Service", "unknown")] = item
        for svc in ("db", "minio"):
            svc_info = services.get(svc)
            if svc_info and svc_info.get("Health", "").lower() == "healthy":
                print(f"[PASS] Service '{svc}' container '{svc_info.get('Name')}' is healthy")
            else:
                failures.append(f"Service '{svc}' missing or not healthy: {svc_info}")
    else:
        failures.append("Unable to inspect docker compose ps output")

    rc, vol_out = _run_cmd(["docker", "volume", "ls", "--format", "{{.Name}}"])
    vols = set(vol_out.splitlines()) if rc == 0 else set()
    for expected_vol in ("trustsetu360_pgdata", "trustsetu360_miniodata"):
        if expected_vol in vols:
            print(f"[PASS] Persistent volume present: {expected_vol}")
        else:
            failures.append(f"Expected persistent volume missing: {expected_vol}")

    # 3. Environment & separation check
    dotenv_path = ROOT_DIR / ".env"
    env_map: dict[str, str] = {}
    if dotenv_path.exists():
        for raw in dotenv_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env_map[k.strip()] = v.strip()
    else:
        failures.append(".env file is missing in repository root")

    from trustsetu.core.config import get_settings

    settings = get_settings()
    for req_key in ("APP_ENV", "DATABASE_URL", "SESSION_SECRET", "CSRF_SIGNING_KEY", "STORAGE_ENDPOINT", "STORAGE_BUCKET"):
        if not env_map.get(req_key):
            failures.append(f"Missing or empty required .env key: {req_key}")
    print(f"[PASS] Settings validated (APP_ENV={settings.APP_ENV}, DB={_redact_url(settings.DATABASE_URL)})")

    test_db_url = os.getenv("TEST_DATABASE_URL") or env_map.get("TEST_DATABASE_URL", "")
    if not test_db_url:
        failures.append("TEST_DATABASE_URL is not configured in environment or .env")
    elif urlparse(test_db_url).path == urlparse(settings.DATABASE_URL).path:
        failures.append("TEST_DATABASE_URL targets the exact same database name as DATABASE_URL")
    else:
        print(f"[PASS] Dev/Test DB separation verified: test DB -> {_redact_url(test_db_url)}")

    # 4. Port connectivity checks (loopback)
    for label, port in (("PostgreSQL", 5432), ("MinIO S3", 9000), ("MinIO Console", 9001)):
        if _check_tcp("127.0.0.1", port):
            print(f"[PASS] Port 127.0.0.1:{port} ({label}) reachable")
        else:
            failures.append(f"Port 127.0.0.1:{port} ({label}) unreachable")

    # 5. PostgreSQL pg_isready & SQLAlchemy async connectivity + read-only schema check
    rc, pg_out = _run_cmd(["docker", "compose", "exec", "-T", "db", "pg_isready", "-U", "trustsetu", "-d", "trustsetu"])
    if rc == 0:
        print(f"[PASS] pg_isready: {pg_out}")
    else:
        failures.append(f"pg_isready failed: {pg_out}")

    from sqlalchemy import text
    from trustsetu.core.database import AsyncSessionLocal, engine

    try:
        async with AsyncSessionLocal() as session:
            row = (await session.execute(text("SELECT 1, current_database(), current_user"))).first()
            tbl_count = (
                await session.execute(
                    text("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'")
                )
            ).scalar()
            rev = (await session.execute(text("SELECT version_num FROM alembic_version"))).scalar()
            print(f"[PASS] Backend AsyncSessionLocal: ok={row[0]} db={row[1]} tables={tbl_count} alembic_rev={rev}")
    except Exception as exc:
        failures.append(f"Backend SQLAlchemy DB connectivity failed: {type(exc).__name__}")
    finally:
        await engine.dispose()

    # 6. Alembic read-only head vs current check
    cur_proc = subprocess.run([sys.executable, "-m", "alembic", "current"], cwd=API_DIR, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    hd_proc = subprocess.run([sys.executable, "-m", "alembic", "heads"], cwd=API_DIR, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
    cur_rev = cur_proc.stdout.strip().splitlines()[-1] if cur_proc.stdout.strip() else ""
    hd_rev = hd_proc.stdout.strip().splitlines()[-1] if hd_proc.stdout.strip() else ""
    if cur_proc.returncode == 0 and hd_proc.returncode == 0 and cur_rev and cur_rev == hd_rev:
        print(f"[PASS] Alembic current='{cur_rev}' matches head='{hd_rev}'")
    elif cur_proc.returncode == 0 and hd_proc.returncode == 0 and cur_rev:
        print(f"[WARN] Alembic current='{cur_rev}' differs from head='{hd_rev}' (pending migration)")
    else:
        failures.append(f"Alembic check failed: current={cur_proc.stderr.strip()} heads={hd_proc.stderr.strip()}")

    # 7. MinIO HTTP health & PrivateObjectStorage bucket privacy check
    import httpx
    from botocore.exceptions import ClientError
    from trustsetu.core.object_storage import get_object_storage

    try:
        with httpx.Client(timeout=5.0) as client:
            live = client.get("http://127.0.0.1:9000/minio/health/live").status_code
            ready = client.get("http://127.0.0.1:9000/minio/health/ready").status_code
        if live == 200 and ready == 200:
            print(f"[PASS] MinIO HTTP health: live={live}, ready={ready}")
        else:
            failures.append(f"MinIO HTTP health unexpected: live={live}, ready={ready}")
    except Exception as exc:
        failures.append(f"MinIO HTTP probe failed: {type(exc).__name__}")

    try:
        storage = get_object_storage()
        if storage.health_check():
            print(f"[PASS] PrivateObjectStorage bucket '{storage.bucket}' accessible")
        else:
            failures.append(f"PrivateObjectStorage health_check returned False for bucket '{storage.bucket}'")
        try:
            storage._client.get_bucket_policy(Bucket=storage.bucket)
            failures.append(f"Unexpected bucket policy present on private bucket '{storage.bucket}'")
        except ClientError as ce:
            code = str(ce.response.get("Error", {}).get("Code", ""))
            if code == "NoSuchBucketPolicy":
                print(f"[PASS] Bucket '{storage.bucket}' privacy verified (NoSuchBucketPolicy)")
            else:
                failures.append(f"Unexpected bucket policy error code: {code}")
    except Exception as exc:
        failures.append(f"MinIO PrivateObjectStorage check failed: {type(exc).__name__}")

    print("=" * 68)
    if failures:
        print(f"INFRASTRUCTURE VERIFICATION FAILED ({len(failures)} issue(s)):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("INFRASTRUCTURE VERIFICATION PASSED (ALL CHECKS OK)")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run_checks()))
