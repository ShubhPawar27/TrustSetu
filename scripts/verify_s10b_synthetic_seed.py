"""
Isolated Step 10B proof test for fixed `scripts/seed_synthetic_demo_env.py`.
Creates disposable DB `trustsetu_s10b_seedcheck` (schema-only clone of `trustsetu`),
seeds synthetic demo data, verifies zero `receipts > award` and zero `posted_exp > award`
across all 300 INR & USD grants, and drops the disposable DB in `finally`.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

DB = "trustsetu_s10b_seedcheck"
PROTECTED = frozenset({"trustsetu", "postgres", "template0", "template1", ""})


def main() -> int:
    assert DB not in PROTECTED
    root = Path(__file__).resolve().parents[1]
    env_map: dict[str, str] = {}
    for raw in (root / ".env").read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            env_map[k.strip()] = v.strip()

    p = urlparse(env_map["DATABASE_URL"])
    iso_url = f"{p.scheme}://{p.username}:{p.password}@{p.hostname}:{p.port}/{DB}"
    try:
        subprocess.run(
            ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {DB};"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        subprocess.run(
            ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"CREATE DATABASE {DB} OWNER trustsetu;"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        subprocess.run(
            ["docker", "exec", "trustsetu360-db-1", "sh", "-c", f"pg_dump -U trustsetu -d trustsetu --schema-only | psql -U trustsetu -d {DB} -v ON_ERROR_STOP=1 >/dev/null"],
            check=True,
        )
        subprocess.run(
            ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"GRANT CONNECT ON DATABASE {DB} TO trustsetu_app;"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        # Seed only required actor user via copy from trustsetu users table (1 admin user ID)
        env = os.environ.copy()
        env.update(env_map)
        env["DATABASE_URL"] = iso_url
        env["PYTHONPATH"] = str(root / "services" / "api" / "src")
        # Copy users table rows so FK created_by resolves cleanly inside isolated DB
        subprocess.run(
            ["docker", "exec", "trustsetu360-db-1", "sh", "-c", f"pg_dump -U trustsetu -d trustsetu --data-only -t users | psql -U trustsetu -d {DB} -v ON_ERROR_STOP=1 >/dev/null"],
            check=True,
        )
        res = subprocess.run(
            [str(root / "services" / "api" / ".venv" / "Scripts" / "python.exe"), str(root / "scripts" / "seed_synthetic_demo_env.py")],
            env=env,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            print(json.dumps({"seed_rc": res.returncode, "stderr": res.stderr[-1500:], "stdout": res.stdout[-500:]}, indent=2))
            return res.returncode

        sql = (
            "SELECT COUNT(*) FROM grants; "
            "SELECT COUNT(*) FROM (SELECT g.id FROM grants g LEFT JOIN funding_receipts fr ON fr.grant_id=g.id GROUP BY g.id, g.award_amount HAVING COALESCE(SUM(fr.amount),0) > g.award_amount) t; "
            "SELECT COUNT(*) FROM (SELECT g.id FROM grants g LEFT JOIN expenditures e ON e.grant_id=g.id AND e.status='posted' GROUP BY g.id, g.award_amount HAVING COALESCE(SUM(e.amount),0) > g.award_amount) t; "
            "SELECT currency, COUNT(*), SUM(award_amount) FROM grants GROUP BY 1 ORDER BY 1;"
        )
        out = subprocess.check_output(
            ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", DB, "-t", "-A", "-c", sql],
            text=True,
        ).strip().splitlines()
        total_grants = int(out[0])
        receipts_gt = int(out[1])
        exp_gt = int(out[2])
        print(json.dumps({
            "db": DB,
            "total_grants": total_grants,
            "receipts_exceed_award": receipts_gt,
            "posted_exp_exceed_award": exp_gt,
            "currency_breakdown": out[3:],
            "passed": total_grants == 300 and receipts_gt == 0 and exp_gt == 0,
        }, indent=2))
        return 0 if (receipts_gt == 0 and exp_gt == 0) else 1
    finally:
        subprocess.run(
            ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='{DB}' AND pid <> pg_backend_pid();"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {DB};"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


if __name__ == "__main__":
    raise SystemExit(main())
