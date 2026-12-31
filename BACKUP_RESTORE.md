# TrustSetu360 × JANVISHWAS — Backup & Restore Guide

## Non-Destructive Local Backup
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\backup-local.ps1
```
Calls [`scripts/backup_platform.py`](./scripts/backup_platform.py) to dump PostgreSQL & MinIO manifests safely.

## Isolated Restore Verification (Never Overwrites `trustsetu`)
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\restore-local.ps1 -BackupDir <path> -TargetDb trustsetu_restore_verify
```
Refuses protected names (`trustsetu`, `postgres`, `template0`, `template1`). Verifies golden checksums (`1200000.00 / 1000000.00 / 760000.00`) and MinIO object SHA-256 hashes. See [BACKUP_RESTORE_REPORT.md](./BACKUP_RESTORE_REPORT.md) and [DISASTER_RECOVERY_RUNBOOK.md](./DISASTER_RECOVERY_RUNBOOK.md).
