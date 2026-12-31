"""
Isolated Step 06B Playwright E2E Orchestrator — TrustSetu360 x JANVISHWAS.

Guarantees:
- Clones `trustsetu` into disposable database `trustsetu_e2e_step06b` (never writes to `trustsetu`).
- Creates disposable MinIO bucket `private-evidence-e2e-step06b` (never writes to `private-evidence`).
- Sets random ephemeral passwords ONLY inside `trustsetu_e2e_step06b` (never printed or persisted).
- Runs isolated FastAPI (`127.0.0.1:8020`) + Vite (`127.0.0.1:5174`) + `@playwright/test` (system Chrome).
- Tears down processes, drops disposable DB, and deletes disposable MinIO bucket in `finally`.
"""
from __future__ import annotations

import os
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import boto3
import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "services" / "api"
WEB_DIR = REPO_ROOT / "apps" / "web"
API_VENV_PYTHON = str(API_DIR / ".venv" / "Scripts" / "python.exe")
E2E_DB = "trustsetu_e2e_step06b"
E2E_BUCKET = "private-evidence-e2e-step06b"
E2E_API_PORT = 8020
E2E_WEB_PORT = 5174
PROTECTED_DBS = frozenset({"trustsetu", "postgres", "template0", "template1", ""})

ROLE_USERS = {
    "E2E_PW_NGO_ADMIN": "admin@communitywater.org",
    "E2E_PW_NGO_FINANCE": "finance@communitywater.org",
    "E2E_PW_REVIEWER": "reviewer@audit.gov.in",
    "E2E_PW_MODERATOR": "moderator@janvishwas.org",
    "E2E_PW_ADMIN": "platform@trustsetu.org",
}


def _load_env() -> dict[str, str]:
    out: dict[str, str] = {}
    env_path = REPO_ROOT / ".env"
    if env_path.exists():
        for raw in env_path.read_text(encoding="utf-8").splitlines():
            s = raw.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def _db_url(base_url: str, target_db: str) -> str:
    if target_db in PROTECTED_DBS:
        raise RuntimeError(f"REFUSED: target DB '{target_db}' is protected.")
    p = urlparse(base_url)
    return f"{p.scheme}://{p.username}:{p.password}@{p.hostname}:{p.port}/{target_db}"


def _s3_client(env_map: dict[str, str]):
    return boto3.client(
        "s3",
        endpoint_url=env_map.get("STORAGE_ENDPOINT_URL", "http://127.0.0.1:9000"),
        aws_access_key_id=env_map.get("STORAGE_ACCESS_KEY_ID", ""),
        aws_secret_access_key=env_map.get("STORAGE_SECRET_ACCESS_KEY", ""),
        region_name=env_map.get("STORAGE_REGION", "us-east-1"),
    )


def _wait_http(url: str, proc: subprocess.Popen | None = None, log_path: Path | None = None, timeout_s: float = 45.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_err = ""
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            tail = ""
            if log_path and log_path.exists():
                tail = "\n" + log_path.read_text(encoding="utf-8", errors="replace")[-2000:]
            raise RuntimeError(f"Process for {url} exited early with rc={proc.returncode}{tail}")
        try:
            r = httpx.get(url, timeout=3.0)
            if r.status_code < 500:
                return
            last_err = f"HTTP {r.status_code}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(0.5)
    tail = ""
    if log_path and log_path.exists():
        tail = "\n" + log_path.read_text(encoding="utf-8", errors="replace")[-2000:]
    raise RuntimeError(f"Timed out waiting for {url}: {last_err}{tail}")


def _terminate_tree(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            os.killpg(proc.pid, signal.SIGTERM)
    except Exception:
        proc.kill()
    try:
        proc.wait(timeout=10)
    except Exception:
        proc.kill()


def _create_isolated_db() -> None:
    subprocess.run(
        ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {E2E_DB};"],
        check=True,
    )
    subprocess.run(
        ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"CREATE DATABASE {E2E_DB} OWNER trustsetu;"],
        check=True,
    )
    subprocess.run(
        ["docker", "exec", "trustsetu360-db-1", "sh", "-c", f"pg_dump -U trustsetu -d trustsetu | psql -U trustsetu -d {E2E_DB} -v ON_ERROR_STOP=1 >/dev/null"],
        check=True,
    )
    subprocess.run(
        ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"GRANT CONNECT ON DATABASE {E2E_DB} TO trustsetu_app;"],
        check=True,
    )


def _drop_isolated_db() -> None:
    subprocess.run(
        ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='{E2E_DB}' AND pid <> pg_backend_pid();"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    subprocess.run(
        ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {E2E_DB};"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def _provision_ephemeral_passwords(e2e_db_url: str) -> dict[str, str]:
    sys.path.insert(0, str(API_DIR / "src"))
    import psycopg
    from trustsetu.core.security import hash_password

    p = urlparse(e2e_db_url)
    dsn = f"postgresql://{p.username}:{p.password}@{p.hostname}:{p.port}/{E2E_DB}"
    creds: dict[str, str] = {}
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            for env_key, email in ROLE_USERS.items():
                pw = f"E2e!{secrets.token_urlsafe(14)}9"
                cur.execute(
                    "UPDATE users SET password_hash = %s, failed_login_attempts = 0, locked_until = NULL WHERE email = %s",
                    (hash_password(pw), email),
                )
                if cur.rowcount != 1:
                    raise RuntimeError(f"Expected 1 user row for {email}, updated {cur.rowcount}")
                creds[env_key] = pw
        conn.commit()
    return creds


def main() -> int:
    env_map = _load_env()
    base_db = env_map.get("DATABASE_URL") or ""
    if not base_db:
        raise RuntimeError("DATABASE_URL missing in .env")
    e2e_db_url = _db_url(base_db, E2E_DB)
    s3 = _s3_client(env_map)

    api_proc: subprocess.Popen | None = None
    web_proc: subprocess.Popen | None = None
    rc = 1

    try:
        print(f"[STEP06B] Cloning trustsetu -> {E2E_DB} (isolated)...")
        _create_isolated_db()

        print(f"[STEP06B] Creating isolated MinIO bucket {E2E_BUCKET}...")
        try:
            s3.create_bucket(Bucket=E2E_BUCKET)
        except Exception:
            pass

        print("[STEP06B] Provisioning ephemeral passwords inside isolated DB only...")
        ephemeral_creds = _provision_ephemeral_passwords(e2e_db_url)

        api_env = os.environ.copy()
        api_env.update(env_map)
        api_env["APP_ENV"] = "development"
        api_env["DATABASE_URL"] = e2e_db_url
        api_env["STORAGE_BUCKET"] = E2E_BUCKET
        api_env["PROOFEXTRACT_ENABLED"] = "true"
        api_env["AI_PROVIDER"] = "disabled"
        api_env["PYTHONPATH"] = str(API_DIR / "src")
        api_env["CORS_ALLOWED_ORIGINS"] = f'["http://127.0.0.1:{E2E_WEB_PORT}","http://localhost:{E2E_WEB_PORT}"]'

        ev_dir = REPO_ROOT / "docs" / "evidence" / "step06b"
        ev_dir.mkdir(parents=True, exist_ok=True)
        api_log = ev_dir / "api_e2e.log"
        web_log = ev_dir / "web_e2e.log"

        print(f"[STEP06B] Starting isolated FastAPI on 127.0.0.1:{E2E_API_PORT}...")
        with api_log.open("w", encoding="utf-8") as afh:
            api_proc = subprocess.Popen(
                [
                    API_VENV_PYTHON,
                    "-m",
                    "uvicorn",
                    "trustsetu.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(E2E_API_PORT),
                    "--loop",
                    "trustsetu.main:selector_loop_factory",
                ],
                cwd=str(API_DIR),
                env=api_env,
                stdout=afh,
                stderr=subprocess.STDOUT,
            )
            _wait_http(f"http://127.0.0.1:{E2E_API_PORT}/health", proc=api_proc, log_path=api_log)

        web_env = os.environ.copy()
        web_env["VITE_API_BASE_URL"] = f"http://127.0.0.1:{E2E_API_PORT}"
        print(f"[STEP06B] Starting isolated Vite on 127.0.0.1:{E2E_WEB_PORT}...")
        with web_log.open("w", encoding="utf-8") as wfh:
            web_proc = subprocess.Popen(
                ["cmd.exe", "/c", "npx", "vite", "--host", "127.0.0.1", "--port", str(E2E_WEB_PORT), "--strictPort"],
                cwd=str(WEB_DIR),
                env=web_env,
                stdout=wfh,
                stderr=subprocess.STDOUT,
            )
            _wait_http(f"http://127.0.0.1:{E2E_WEB_PORT}/", proc=web_proc, log_path=web_log)

        pw_env = os.environ.copy()
        pw_env["E2E_BASE_URL"] = f"http://127.0.0.1:{E2E_WEB_PORT}"
        pw_env["E2E_API_URL"] = f"http://127.0.0.1:{E2E_API_PORT}"
        pw_env.update(ephemeral_creds)

        print("[STEP06B] Running Playwright authenticated E2E suite (system Chrome)...")
        proc = subprocess.run(
            ["cmd.exe", "/c", "npx", "playwright", "test", "--config=playwright.config.ts"],
            cwd=str(WEB_DIR),
            env=pw_env,
        )
        rc = proc.returncode
        print(f"[STEP06B] Playwright exit code: {rc}")
    finally:
        print("[STEP06B] Cleaning up isolated servers, DB, and MinIO bucket...")
        _terminate_tree(web_proc)
        _terminate_tree(api_proc)
        _drop_isolated_db()
        try:
            objs = s3.list_objects_v2(Bucket=E2E_BUCKET).get("Contents", [])
            for o in objs:
                s3.delete_object(Bucket=E2E_BUCKET, Key=o["Key"])
            s3.delete_bucket(Bucket=E2E_BUCKET)
        except Exception:
            pass
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
