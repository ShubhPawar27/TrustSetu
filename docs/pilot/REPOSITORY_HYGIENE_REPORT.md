# TrustSetu360 × JANVISHWAS — Repository Hygiene Report (Step 12)

**Date:** 2026-12-30  
**Git HEAD:** `eca3acf` (`524` uncommitted paths preserved untouched — zero resets, zero destructive deletions)  
**Scope Check (`NYAYASETU`):** **`0`** references across `apps/web/src`, `services/api/src`, and `ml/src`.

## 1. `.gitignore` & Release Exclusions Updated

Appended to [`.gitignore`](../../.gitignore):
- `.local-runtime/` (PID files and local server logs)
- `releases/` (packaged pre-pilot ZIP artifacts)
- `*.sha256` (release checksum files)
- `.playwright-cli/` (transient Playwright CLI cache)

Hardened [`scripts/build_release_zip.py`](../../scripts/build_release_zip.py) to prune:
- Directories: `.git`, `.venv`, `venv`, `node_modules`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.local-runtime`, `dist`, `releases`, `models_cache`, `backups`, `test-results`, `playwright-report`, `.playwright-cli`, `.tmp_cache`, `pgdata`, `miniodata`, `uploads`, `private-evidence`, `logs`, `pg_backups`, `htmlcov`.
- Sensitive/disposable files: `.env`, `.env.local`, `.env.production`, `.env.staging`, `.env.*` (except `.env.example` / `.env.staging.example`), `.secrets`, `cookies.txt`, `.coverage`, `coverage.xml`, `junit.xml`, and suffixes `.pyc`, `.pyo`, `.log`, `.pid`, `.pem`, `.key`, `.p12`, `.pfx`, `.dump`, `.sql.gz`, `.zip`, `.tar.gz`, `.joblib`, `.onnx`, `.parquet`.
- Regeneratable bulk synthetic datasets (`ml/datasets/proofextract_v2/documents/`, `ml/datasets/raw/financial/large/`, `ml/datasets/processed/financial/large/`, `ml/datasets/processed/features/large/`) — reduced package size by **92.7%** (`254.02 MB` → `18.45 MB`).

## 2. Historical & Root Disposable Files Classified (Preserved, Excluded from Release ZIP)

| File(s) | Classification | Action |
|---|---|---|
| `backend.log` (`~1.07 MB`), `frontend.log` | Disposable runtime log | Preserved locally; ignored by `.gitignore` & release packager |
| `clean_output.txt`, `fe_test_output.txt`, `fe_typecheck.txt`, `security_check_output.txt`, `test_output.txt` | Historical verification capture | Preserved locally; ignored by `*_output.txt` / release rules |
| `TRUSTSETU360_IMPLEMENTATION_AUDIT.md`, `CHANGELOG.md`, `TASKS.md`, `PRD.md`, `AGENTS.md` | Authoritative history & policy | Preserved in repo & included in release ZIP |
| `QUICK_START.md`, `INSTALLATION.md`, `BACKUP_RESTORE.md`, `TROUBLESHOOTING.md`, `RELEASE_NOTES.md`, `CONTRIBUTING.md` | Consolidated root pilot guides (Step 12) | Created & packaged |

## 3. Secret Hygiene Verification

Fresh run of [`scripts/security_check.py`](../../scripts/security_check.py): **`7/7 PASS` (`924` files inspected, zero secrets found)**.
