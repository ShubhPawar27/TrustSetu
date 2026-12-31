"""
Read-only diagnostic verifying true uniqueness of `source_records` (Step 10).

Important: Bulk open-data XML feeds (e.g., IATI_PUBLIC_XML) legitimately share
one feed `source_url` across hundreds of distinct activity rows. This script
checks BOTH `(source_type, source_url)` AND composite
`(source_type, source_url, organization_id, source_name)` uniqueness without
deleting or mutating any primary database records.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import psycopg


def _load_db_url() -> str:
    env_url = os.environ.get("DATABASE_URL")
    if env_url:
        return env_url
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            s = raw.strip()
            if s.startswith("DATABASE_URL="):
                return s.split("=", 1)[1].strip()
    raise RuntimeError("DATABASE_URL not configured")


def main() -> int:
    p = urlparse(_load_db_url())
    dsn = f"postgresql://{p.username}:{p.password}@{p.hostname}:{p.port}/{p.path.lstrip('/')}"
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT source_type, COUNT(*) AS rows, COUNT(DISTINCT source_url) AS distinct_urls,
                       COUNT(DISTINCT organization_id) AS distinct_orgs
                FROM source_records
                GROUP BY 1
                ORDER BY 2 DESC;
                """
            )
            summary = [
                {"source_type": r[0], "rows": r[1], "distinct_urls": r[2], "distinct_orgs": r[3]}
                for r in cur.fetchall()
            ]
            cur.execute(
                """
                SELECT source_type, source_url, organization_id::text, source_name, COUNT(*)
                FROM source_records
                WHERE source_url IS NOT NULL AND source_url <> ''
                GROUP BY 1,2,3,4
                HAVING COUNT(*) > 1;
                """
            )
            composite_dups = [
                {
                    "source_type": r[0],
                    "source_url": r[1],
                    "organization_id": r[2],
                    "source_name": r[3],
                    "count": r[4],
                }
                for r in cur.fetchall()
            ]
    print(json.dumps({"summary": summary, "composite_duplicates": composite_dups}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
