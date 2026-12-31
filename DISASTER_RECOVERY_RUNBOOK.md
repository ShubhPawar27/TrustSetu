# DISASTER RECOVERY RUNBOOK — TrustSetu360 × JANVISHWAS

**Version:** 1.0 · **Date:** 2026-11-27 · **Targets (Provisional `D-14`):** `RPO <= 24 hours` · `RTO <= 4 hours`

---

## 1. Recovery Principles & Safety Rules

1. **Coordinated Recovery Required:** Never restore PostgreSQL without restoring the matching MinIO / S3 private evidence bucket from the **same point-in-time backup bundle** (`backup_manifest.json`); otherwise `document_versions.storage_key` and `import_batches.storage_key` will drift from object storage.
2. **Never Overwrite Live Primary In-Place Without Isolation Verification:** Always verify restoration first into `trustsetu_restore_drill` / `trustsetu-restore-drill` via `scripts/restore_platform.py`.
3. **Never Run `seed_demo.py` or `seed_golden_extended.py` in Production:** Both scripts enforce `APP_ENV != "production"`. Never bypass that guard on live infrastructure.

---

## 2. Backup Procedure (Daily & Pre-Upgrade)

1. Confirm Docker PostgreSQL (`trustsetu360-db-1`) and MinIO (`trustsetu360-minio-1`) are healthy (`docker compose ps` and `GET /ready` -> `200`).
2. Run coordinated backup:
   ```powershell
   $env:PYTHONPATH="services\api\src;services\api\.venv\Lib\site-packages"
   python scripts/backup_platform.py --output-dir backups\backup_YYYYMMDDTHHMMSSZ
   ```
3. Verify output logs `BACKUP_SUCCEEDED` and inspect `backup_manifest.json` (`db_dump.dump` + `storage_manifest.json` SHA-256 checksums).
4. Encrypt and replicate backup directory off-host to approved cold/immutable storage (`D-13`, `D-22`). Do **not** commit `backups/` to Git (`.gitignore` excludes `backups/` and `pg_backups/`).

---

## 3. Isolated Verification Drill Procedure

Run monthly (minimum) and before every schema migration or release upgrade:
```powershell
$env:PYTHONPATH="services\api\src;services\api\.venv\Lib\site-packages"
python scripts/restore_platform.py backups\backup_YYYYMMDDTHHMMSSZ
```
Expected result: `RESTORE_DRILL_PASSED` with `0` missing DB objects, `0` unvalidated constraints, exact golden/sample counts, `rls_cross_tenant_rows = 0`, and verified document SHA-256 parity.

---

## 4. Production Cutover / Emergency Full Recovery Procedure

1. **Halt API traffic & background workers** (`docker compose stop api` or load-balancer maintenance page) to freeze writes during restoration.
2. **Verify integrity of target backup bundle** (`backup_manifest.json` SHA-256 check).
3. **Run isolated restore drill with `--keep-restored`** (`python scripts/restore_platform.py <bundle_dir> --keep-restored`) and validate DB row counts, published JANVISHWAS views, and object parity.
4. **Promote restored database & bucket:**
   - Rotate or preserve KMS/encryption keys, `.env` secrets (`SESSION_SECRET`, `CSRF_SIGNING_KEY`, DB credentials, storage keys).
   - Point production PostgreSQL (`pg_restore` into clean target DB owned by schema owner, with runtime `trustsetu_app` & `janvishwas_public` privileges preserved) and sync verified bucket objects.
   - Run `alembic current` to confirm schema revision matches `backup_manifest.json` (`0010`).
5. **Re-enable API & Verify Readiness:**
   - Start API + Web containers (`APP_ENV=production`, `MALWARE_SCAN_POLICY=clamav_required` in pilot).
   - Confirm `GET /health` returns `200` and `GET /ready` returns `200 {"status": "ready", "checks": {"database": "ok", "object_storage": "ok"}}`.
   - Smoke-check `GET /api/v1/public/ngos`, login flow, and one private document download checksum (`X-Document-Sha256`).
6. **Record incident & restore telemetry** in operational audit log.
