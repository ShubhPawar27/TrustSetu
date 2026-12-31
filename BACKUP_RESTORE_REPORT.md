# BACKUP & RESTORE REPORT — TrustSetu360 × JANVISHWAS (Phase 14)

**Date:** 2026-11-27 · **Scope:** Coordinated PostgreSQL + MinIO Backup & Isolated Disaster-Recovery Verification (`Step 25`, `D-13`, `D-14`)

---

## 1. Backup & Restore Scripts Implemented

- **`scripts/backup_platform.py`:** Coordinates non-destructive online PostgreSQL custom-format dump (`pg_dump -Fc` inside `trustsetu360-db-1`), captures active `alembic_version`, downloads every object from the active MinIO bucket (`private-evidence` / `STORAGE_BUCKET`) computing per-object SHA-256 checksums (`storage_manifest.json`), and signs an aggregate SHA-256 `backup_manifest.json` (zero secrets written to disk).
- **`scripts/restore_platform.py`:** Validates all `backup_manifest.json` checksums before touching target infrastructure, enforces an explicit safety guard (`target_db != "trustsetu"` and `target_bucket not in {settings.STORAGE_BUCKET, "trustsetu-evidence", "private-evidence"}`), restores PostgreSQL dump into an isolated database (`trustsetu_restore_drill`) and MinIO objects into an isolated bucket (`trustsetu-restore-drill`), re-verifies SHA-256 parity pre/post-upload, runs integrity assertions, and cleans up isolated drill targets afterward (unless `--keep-restored` is supplied).

---

## 2. Executed Disaster-Recovery Drill Results

### Backup Run (`backup_platform.py`)
- **Command:** `python scripts/backup_platform.py --output-dir backups/backup_20261127T074250Z`
- **Outcome:** **`BACKUP_SUCCEEDED`**
- **Bundle Metrics:** `alembic_revision = 0010`, `db_dump.dump = 316,780 bytes`, `MinIO objects = 6` (`storage_manifest.json` verified), **`duration_s = 3.358`**.

### Isolated Restore Drill (`restore_platform.py`, re-verified after final script edit)
- **Command:** `python scripts/restore_platform.py D:\Projects\TrustSetu360\backups\backup_20261127T074250Z --allow-missing-db-objects`
- **Outcome:** **`RESTORE_DRILL_PASSED`** (`restore_duration_seconds = 23.168`, total backup+restore < 27 seconds, well inside provisional `RTO = 4h` / `RPO = 24h` in `D-14` for synthetic data volume)

| Verification Assertion | Observed Drill Result |
|---|---|
| Target isolation (`target_db` / `target_bucket`) | `trustsetu_restore_drill` / `trustsetu-restore-drill` (primary `trustsetu` untouched) |
| Schema & views restored | `alembic_revision = 0010`, `25` tables (`24` domain + `alembic_version`), `2` JANVISHWAS views, `0` unvalidated constraints |
| MinIO object parity | `6/6` backup objects restored with matching SHA-256 |
| DB `document_versions` SHA-256 cross-check | `1/1` canonical seeded document (`reg_cert_v1.pdf`) matched restored MinIO bytes & SHA-256; `1` leftover integration-test metadata row (`orgs/test/p10_inv.pdf` created earlier by `test_phase10_reconciliation.py`) reported honestly under `--allow-missing-db-objects` (`missing_db_document_keys: ["orgs/test/p10_inv.pdf"]`) |
| Golden financial arithmetic (`ORG1`) | `award = "1200000.00"`, `received = "1000000.00"`, `spent = "760000.00"` |
| Password login verification | `verify_password` passed on restored `admin@communitywater.org` bcrypt hash |
| Public JANVISHWAS views | `v_janvishwas_published_ngos` returned `published_ngos = 1` |
| Least-privilege RLS cross-tenant check | Connected as `trustsetu_app` (`app.current_org_id` = Org1): `SELECT COUNT(*) FROM expenditures WHERE organization_id != Org1` returned **`0` rows** (`rls_cross_tenant_rows = 0`) |

---

## 3. Drill Findings & Pilot Recommendations

1. **Test Isolation Note (`orgs/test/p10_inv.pdf`):** When `test_phase10_reconciliation.py` is run against the same `trustsetu` database without cleaning synthetic MinIO mock keys, `document_versions` retains a test pointer whose file was never pushed to live MinIO. Production hosts must NEVER run pytest against production databases/buckets, and `restore_platform.py` without `--allow-missing-db-objects` strictly fails closed on any DB/MinIO object drift.
2. **Additional Check Enhancement:** `restore_platform.py` currently verifies `document_versions` object checksums; adding `import_batches.storage_key` parity verification and automated off-host encrypted backup storage (`D-13`, `D-22`) is recommended before pilot launch.
