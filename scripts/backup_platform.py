"""
Coordinated Backup Script — PostgreSQL + Private MinIO Objects + Metadata Manifest (Phase 14 Step 24).

Produces an untracked timestamped backup bundle containing:
- db_dump.dump (PostgreSQL custom archive via container pg_dump)
- objects/<storage_key> (immutable private MinIO object bytes)
- storage_manifest.json (object keys, sizes, content types, ETags, SHA-256 checksums)
- backup_manifest.json (Alembic revision, timestamp, artifact SHA-256 checksums, backup duration)

NEVER stores credentials, SESSION_SECRET, CSRF_SIGNING_KEY, or STORAGE_SECRET_ACCESS_KEY.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "services" / "api"
API_SRC = str(API_DIR / "src")
VENV_SP = str(API_DIR / ".venv" / "Lib" / "site-packages")
for p in (API_SRC, VENV_SP):
    if p not in sys.path:
        sys.path.insert(0, p)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def run_backup(source_db: str | None = None, source_bucket: str | None = None, out_dir: str | None = None) -> Path:
    import boto3
    from botocore.client import Config as BotoConfig
    from trustsetu.core.config import get_settings

    t0 = time.perf_counter()
    settings = get_settings()
    parsed = urllib.parse.urlsplit(settings.DATABASE_URL)
    db_name = source_db or parsed.path.lstrip("/") or "trustsetu"
    bucket = source_bucket or settings.STORAGE_BUCKET

    ts = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bundle_dir = Path(out_dir) if out_dir else (REPO_ROOT / "backups" / f"backup_{ts}")
    objects_dir = bundle_dir / "objects"
    objects_dir.mkdir(parents=True, exist_ok=True)

    # 1. PostgreSQL binary custom dump (schema + data + grants)
    dump_path = bundle_dir / "db_dump.dump"
    dump_cmd = ["docker", "exec", "trustsetu360-db-1", "pg_dump", "-U", "trustsetu", "-d", db_name, "-Fc"]
    proc = subprocess.run(dump_cmd, capture_output=True, check=True)
    dump_path.write_bytes(proc.stdout)

    # 2. Record Alembic revision from live source DB
    rev_proc = subprocess.run(
        ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", db_name, "-Atc", "SELECT version_num FROM alembic_version;"],
        capture_output=True,
        text=True,
        check=True,
    )
    alembic_rev = rev_proc.stdout.strip()

    # 3. Export all private MinIO objects & metadata
    s3 = boto3.client(
        "s3",
        endpoint_url=settings.STORAGE_ENDPOINT,
        aws_access_key_id=settings.STORAGE_ACCESS_KEY_ID,
        aws_secret_access_key=settings.STORAGE_SECRET_ACCESS_KEY,
        region_name=settings.STORAGE_REGION,
        config=BotoConfig(signature_version="s3v4"),
    )

    storage_entries: list[dict[str, object]] = []
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            key = item["Key"]
            head = s3.head_object(Bucket=bucket, Key=key)
            body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
            local_obj = objects_dir / Path(key)
            local_obj.parent.mkdir(parents=True, exist_ok=True)
            local_obj.write_bytes(body)
            sha = hashlib.sha256(body).hexdigest()
            storage_entries.append({
                "storage_key": key,
                "size_bytes": len(body),
                "sha256": sha,
                "content_type": head.get("ContentType", "application/octet-stream"),
                "metadata": head.get("Metadata", {}),
                "version_id": head.get("VersionId"),
            })

    storage_manifest_path = bundle_dir / "storage_manifest.json"
    storage_manifest_path.write_text(
        json.dumps({"source_bucket": bucket, "objects": storage_entries}, indent=2),
        encoding="utf-8",
    )

    duration_s = round(time.perf_counter() - t0, 3)
    manifest = {
        "created_at_utc": datetime.now(tz=timezone.utc).isoformat(),
        "source_database": db_name,
        "source_bucket": bucket,
        "alembic_revision": alembic_rev,
        "backup_duration_seconds": duration_s,
        "object_count": len(storage_entries),
        "artifacts": {
            "db_dump.dump": {"sha256": _sha256_file(dump_path), "size_bytes": dump_path.stat().st_size},
            "storage_manifest.json": {"sha256": _sha256_file(storage_manifest_path), "size_bytes": storage_manifest_path.stat().st_size},
        },
        "note": "Credentials omitted deliberately; keep secrets separate from backup archives.",
    }
    manifest_path = bundle_dir / "backup_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(
        f"BACKUP_SUCCEEDED dir={bundle_dir} rev={alembic_rev} "
        f"objects={len(storage_entries)} db_bytes={dump_path.stat().st_size} duration_s={duration_s}"
    )
    return bundle_dir


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Coordinated PostgreSQL + MinIO backup")
    parser.add_argument("--source-db", default=None)
    parser.add_argument("--source-bucket", default=None)
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args()
    run_backup(source_db=args.source_db, source_bucket=args.source_bucket, out_dir=args.out_dir)
