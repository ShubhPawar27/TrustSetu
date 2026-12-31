"""
Isolated Disaster Recovery & Restore Drill Script (Phase 14 Step 25).

Validates backup archive SHA-256 checksums, restores PostgreSQL dump and private MinIO
objects into an ISOLATED target DB (`trustsetu_restore_drill`) and isolated MinIO
bucket (`trustsetu-restore-drill`), never touching the primary working database unless
explicitly overridden, and executes comprehensive post-restore consistency & security checks.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.parse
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


def _docker_psql(sql: str, db: str = "trustsetu") -> str:
    res = subprocess.run(
        ["docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu", "-d", db, "-Atc", sql],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


def run_restore_drill(
    bundle_dir: Path,
    *,
    target_db: str = "trustsetu_restore_drill",
    target_bucket: str = "trustsetu-restore-drill",
    keep_restored: bool = False,
    strict_db_objects: bool = True,
) -> dict[str, object]:
    import boto3
    from botocore.client import Config as BotoConfig
    from trustsetu.core.config import get_settings
    from trustsetu.core.security import verify_password

    settings = get_settings()
    if target_db == "trustsetu" or target_bucket in {
        settings.STORAGE_BUCKET,
        "trustsetu-evidence",
        "private-evidence",
    }:
        raise RuntimeError("Refusing destructive restore over primary database/bucket!")

    t0 = time.perf_counter()

    # 1. Verify backup manifest checksums before touching anything
    manifest = json.loads((bundle_dir / "backup_manifest.json").read_text(encoding="utf-8"))
    for rel_name, meta in manifest["artifacts"].items():
        actual_sha = _sha256_file(bundle_dir / rel_name)
        assert actual_sha == meta["sha256"], f"Backup integrity check failed for {rel_name}"

    storage_manifest = json.loads((bundle_dir / "storage_manifest.json").read_text(encoding="utf-8"))

    s3 = boto3.client(
        "s3",
        endpoint_url=settings.STORAGE_ENDPOINT,
        aws_access_key_id=settings.STORAGE_ACCESS_KEY_ID,
        aws_secret_access_key=settings.STORAGE_SECRET_ACCESS_KEY,
        region_name=settings.STORAGE_REGION,
        config=BotoConfig(signature_version="s3v4"),
    )

    def _cleanup() -> None:
        try:
            _docker_psql(
                f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{target_db}' AND pid <> pg_backend_pid();"
            )
            _docker_psql(f"DROP DATABASE IF EXISTS {target_db};")
        except Exception:
            pass
        try:
            objs = s3.list_objects_v2(Bucket=target_bucket).get("Contents", [])
            for obj in objs:
                s3.delete_object(Bucket=target_bucket, Key=obj["Key"])
            s3.delete_bucket(Bucket=target_bucket)
        except Exception:
            pass

    _cleanup()
    try:
        # 2. Provision clean isolated target DB + roles check
        _docker_psql(f"CREATE DATABASE {target_db};")
        dump_bytes = (bundle_dir / "db_dump.dump").read_bytes()
        restore_proc = subprocess.run(
            ["docker", "exec", "-i", "trustsetu360-db-1", "pg_restore", "-U", "trustsetu", "-d", target_db, "--no-owner"],
            input=dump_bytes,
            capture_output=True,
        )
        assert restore_proc.returncode == 0, f"pg_restore failed: {restore_proc.stderr.decode(errors='ignore')}"

        # 3. Restore private objects into isolated bucket with SHA-256 verification
        s3.create_bucket(Bucket=target_bucket)
        restored_bucket_objects = 0
        for obj in storage_manifest["objects"]:
            key = obj["storage_key"]
            local_file = bundle_dir / "objects" / Path(key)
            data = local_file.read_bytes()
            assert hashlib.sha256(data).hexdigest() == obj["sha256"], f"Object checksum mismatch pre-upload: {key}"
            s3.put_object(
                Bucket=target_bucket,
                Key=key,
                Body=data,
                ContentType=obj.get("content_type", "application/octet-stream"),
                Metadata={"sha256": obj["sha256"]},
            )
            fetched = s3.get_object(Bucket=target_bucket, Key=key)["Body"].read()
            assert hashlib.sha256(fetched).hexdigest() == obj["sha256"], f"Post-upload bucket SHA mismatch: {key}"
            restored_bucket_objects += 1

        # 4. Post-restore integrity verification queries against restored DB & bucket
        table_count = int(_docker_psql("SELECT count(*) FROM pg_tables WHERE schemaname='public';", db=target_db))
        view_count = int(_docker_psql("SELECT count(*) FROM pg_views WHERE schemaname='public';", db=target_db))
        invalid_fk_count = int(_docker_psql("SELECT count(*) FROM pg_constraint WHERE NOT convalidated;", db=target_db))
        assert table_count >= 24, f"Expected >=24 tables, got {table_count}"
        assert view_count >= 2, f"Expected >=2 views, got {view_count}"
        assert invalid_fk_count == 0, f"Unvalidated FK/check constraints detected: {invalid_fk_count}"

        # Golden math check on ORG1
        award = _docker_psql(
            "SELECT award_amount FROM grants WHERE organization_id='11111111-1111-1111-1111-111111111111' LIMIT 1;",
            db=target_db,
        )
        received = _docker_psql(
            "SELECT COALESCE(SUM(amount),0) FROM funding_receipts WHERE organization_id='11111111-1111-1111-1111-111111111111';",
            db=target_db,
        )
        spent = _docker_psql(
            "SELECT COALESCE(SUM(amount),0) FROM expenditures WHERE status='posted' AND organization_id='11111111-1111-1111-1111-111111111111';",
            db=target_db,
        )
        assert award == "1200000.00" and received == "1000000.00" and spent == "760000.00", (
            f"Golden mismatch after restore: award={award} received={received} spent={spent}"
        )

        # Verify every DocumentVersion hash matches restored MinIO object bytes
        doc_rows = _docker_psql(
            "SELECT id || '|' || storage_key || '|' || sha256_checksum FROM document_versions;",
            db=target_db,
        ).splitlines()
        verified_docs = 0
        missing_doc_keys: list[str] = []
        for row in doc_rows:
            if not row.strip():
                continue
            _vid, skey, expected_sha = row.split("|", 2)
            try:
                live_bytes = s3.get_object(Bucket=target_bucket, Key=skey)["Body"].read()
                assert hashlib.sha256(live_bytes).hexdigest() == expected_sha, f"SHA mismatch after restore: {skey}"
                verified_docs += 1
            except Exception:
                missing_doc_keys.append(skey)

        if strict_db_objects and missing_doc_keys:
            raise AssertionError(
                f"Document versions missing objects in restored bucket: {missing_doc_keys}"
            )

        # Verify auth password verification & membership/reviewer/snapshot counts & RLS
        pwd_hash = _docker_psql("SELECT password_hash FROM users WHERE email='admin@communitywater.org';", db=target_db)
        assert verify_password("DemoPassword123!", pwd_hash)
        pub_count = int(_docker_psql("SELECT count(*) FROM v_janvishwas_published_ngos;", db=target_db))
        assert pub_count >= 1
        # Test trustsetu_app RLS cross-org isolation on restored DB
        rls_cross = int(
            subprocess.run(
                [
                    "docker", "exec", "trustsetu360-db-1", "psql", "-U", "trustsetu_app", "-d", target_db, "-Atc",
                    "BEGIN; SELECT set_config('app.current_org_id', '22222222-2222-2222-2222-222222222222', true); "
                    "SELECT count(*) FROM expenditures WHERE organization_id='11111111-1111-1111-1111-111111111111'; ROLLBACK;"
                ],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip().splitlines()[-2]
        )
        assert rls_cross == 0, f"RLS leaked ORG1 rows under ORG2 context: {rls_cross}"

        duration_s = round(time.perf_counter() - t0, 3)
        report = {
            "restore_status": "PASS" if not missing_doc_keys else "PASS_WITH_MISSING_OBJECTS",
            "target_db": target_db,
            "target_bucket": target_bucket,
            "alembic_revision": manifest["alembic_revision"],
            "tables": table_count,
            "views": view_count,
            "restored_bucket_objects": restored_bucket_objects,
            "verified_document_versions": verified_docs,
            "missing_db_document_keys": missing_doc_keys,
            "golden_math": {"award": award, "received": received, "spent": spent},
            "published_ngos": pub_count,
            "rls_cross_tenant_rows": rls_cross,
            "restore_duration_seconds": duration_s,
        }
        print("RESTORE_DRILL_PASSED", json.dumps(report))
        return report
    finally:
        if not keep_restored:
            _cleanup()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Isolated PostgreSQL + MinIO restore verification drill")
    parser.add_argument("bundle_dir", type=Path)
    parser.add_argument("--keep-restored", action="store_true")
    parser.add_argument("--allow-missing-db-objects", action="store_true")
    args = parser.parse_args()
    run_restore_drill(
        args.bundle_dir,
        keep_restored=args.keep_restored,
        strict_db_objects=not args.allow_missing_db_objects,
    )
