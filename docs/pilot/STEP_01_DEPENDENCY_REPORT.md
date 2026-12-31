# STEP 01 — Dependency Verification, Reproducibility & Stabilization Report

**Project:** TrustSetu360 × JANVISHWAS  
**Project Root:** `d:\Projects\TrustSetu360`  
**Git Reference (`HEAD`):** `eca3acf08a8960ee0e7ea57ac060942707cb120f` (`main`, uncommitted working tree preserved)  
**Date:** 2026-12-26

---

## 1. Environment & Interpreter Summary

| Component | Path / Version | Status | Notes |
|---|---|---|---|
| Operating System / Shell | `Microsoft Windows NT 10.0.26300.0`, PowerShell `5.1.26100.10248` | PASS | Drive `D:` has `290.95 GB` free of `336.23 GB` |
| System Python | `Python 3.13.7` (`C:\Users\Dell\AppData\Local\Programs\Python\Python313\python.exe`, `pip 26.0.1`) | PASS | `3.13`, `3.11`, `3.10` also registered via `py -0p` |
| Backend Virtual Environment | `d:\Projects\TrustSetu360\services\api\.venv\Scripts\python.exe` (`Python 3.13.7`, `pip 25.2`) | PASS | Isolated (`include-system-site-packages = false`) |
| ML Virtual Environment | `d:\Projects\TrustSetu360\ml\.venv\Scripts\python.exe` (`Python 3.13.7`, `pip 26.3`) | PASS | Isolated from API runtime (`include-system-site-packages = false`) |
| Node.js / npm | `Node v22.13.1`, `npm 10.9.2` | PASS | `C:\Program Files\nodejs\node.exe` |
| Git / Docker CLI | `git 2.48.1.windows.1`, `Docker 29.9.3`, `Compose v5.7.1` | CLI PASS / Engine OFFLINE | Docker Desktop Linux engine pipe offline (`Step 02` prerequisite) |

---

## 2. Previous Installation Status & Conflicts Discovered

- **Previous Installation Baseline:** **COMPLETED** (environments already populated locally, `pip check` = `No broken requirements found` for both `.venv`s, `npm ls --depth=0` = exit `0`).
- **Specific Issues Found & Remediated in Step 01:**
  1. **Broken `ruff` binary in `services/api/.venv`:** Package metadata `ruff 0.17.6` existed without `services/api/.venv/Scripts/ruff.exe`, causing `RuffNotFound` (`RUFF_EXIT=1`). **Fixed** by reinstalling `ruff==0.17.6` (`pip install --force-reinstall --no-deps ruff==0.17.6`).
  2. **Stale `ml/requirements.lock`:** `ml/requirements.txt` and `ml/.venv` contained `psycopg==3.3.9` and `psycopg-binary==3.3.9`, which were missing from `ml/requirements.lock`. **Fixed** by pinning both in `ml/requirements.lock`.
  3. **Hardcoded Developer Paths in Batch Scripts:** `start_project.bat` hardcoded `C:\Users\Dell\AppData\Local\Programs\Python\Python313\python.exe` and `d:\Projects\TrustSetu360`; `8` sibling `.bat` scripts (`check_imports.bat`, `run_clean.bat`, `run_frontend_checks.bat`, `run_migrate.bat`, `run_project.bat`, `run_single.bat`, `start_backend.bat`, `start_frontend.bat`) hardcoded `d:\Projects\TrustSetu360`. **Fixed** using portable `%~dp0` relative resolution and `node`.
  4. **Non-Breaking npm Security Advisories:** Initial `npm audit` reported `14` advisories (`4` runtime: `axios`, `react-router`/`react-router-dom`, `zod`). **Fixed safe non-breaking items** via `npm audit fix` (without `--force`), upgrading `axios` `1.21.1 -> 1.23.0`, `cross-spawn` `7.0.6 -> 7.1.2`, and `minimatch` `11.0.9 -> 11.0.27`.
  5. **Windows `python-magic` Native `libmagic` Absence:** Importing `magic` in `services/api/.venv` raises `ImportError: failed to find libmagic`. Safe at runtime because [file_validation.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/core/file_validation.py) and [parsers.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ingestion/parsers.py) perform pure-Python magic-byte verification on Windows while [services/api/Dockerfile](file:///d:/Projects/TrustSetu360/services/api/Dockerfile) installs `libmagic1` for Linux containers.

---

## 3. Reproducibility & Verification Commands Executed

- **Disposable Clean-Copy Reproducibility (verified outside workspace under scratch & removed cleanly):**
  - Frontend clean copy: `npm ci --no-audit --no-fund` -> exit `0` (`added 398 packages in 23s`).
  - Backend clean venv (`requirements.lock` + editable `services/api` + `pip check` + `from trustsetu.main import app`): exits `0/0/0/0` (`CLEAN_BE_APP_IMPORT_OK 25`).
  - ML clean venv (`ml/requirements.lock` + `pip check`): exits `0/0` (`No broken requirements found`).
- **Backend Verification (`services/api`):**
  - `python -m pip check` -> exit `0` (`No broken requirements found`).
  - `python -m compileall -q src tests` -> exit `0`.
  - `python -m mypy src` -> exit `0` (`Success: no issues found in 144 source files`).
  - Safe module + in-memory PDF/PNG/XML smoke test (`30` core/router/parser imports + `PdfWriter`/`PIL`/`defusedxml`) -> exit `0`.
  - `python -m pytest tests/unit/ -v --tb=short` -> exit `0` (**`166` passed, `0` failed, `0` skipped** in `10.63s`). *(Integration tests requiring PostgreSQL/MinIO not executed in Step 01 because Docker Desktop is offline.)*
  - `python -m ruff check src tests` -> exit `1` (**`1622` pre-existing code lint warnings**, dominated by `1196 E501`, `149 UP017`, `75 F401`, `40 S608`, plus `1 F821` string forward-ref in `reconciliation/rules/base.py:51`). Kept untouched to preserve application source during dependency stabilization.
- **ML Verification (`ml`):**
  - `ml\.venv\Scripts\python.exe -m pip check` -> exit `0`.
  - `ml\.venv\Scripts\python.exe -m compileall -q src tests` -> exit `0`.
  - Full ML runtime & in-memory smoke (`IsolationForest`, `StatisticalBaselineSuite`, `ExplainMyAlertEngine`, `parse_public_query`, `inspect_and_verify_ocr_artifacts`, `ModelRegistry`) -> exit `0`.
  - `ml\.venv\Scripts\python.exe -m pytest -q` -> exit `0` (**`121` passed, `0` failed, `0` skipped** in `55.25s`, across `14` test files).
- **Frontend Verification (`apps/web`, re-run post `npm audit fix`):**
  - `npm run type-check` (`tsc --noEmit`) -> exit `0`.
  - `npm run lint` (`eslint . --max-warnings 0`) -> exit `0`.
  - `npx vitest run --pool=vmThreads --testTimeout=30000 --hookTimeout=30000` -> exit `0` (**`17` files / `68` tests passed, `0` failed** in `18.82s`).
  - `npm run build` (`tsc && vite build`) -> exit `0` (`830 modules transformed`, `9.32s`).

---

## 4. Security & Blocker Summary

- **Frontend (`npm audit --omit=dev` post-fix):** `3` runtime advisories remain (`1` moderate, `2` high: `react-router` / `react-router-dom` and `zod`), both requiring breaking major-version upgrades (`v7` / `v4` via `--force`), intentionally deferred per Step 01 policy. Dev-only advisories bring total `npm audit` count to `11` (`4 moderate, 4 high, 3 critical` including `@vitest/mocker`, `esbuild`, `parse5`, `tinypool`). Deprecation warnings noted on `recharts@2.15.4`, `eslint@9.39.5`, and `whatwg-encoding@3.1.1`.
- **Python CVE Scanning (`pip-audit`):** `pip-audit` is **NOT INSTALLED** in either `services/api/.venv` or `ml/.venv` (`pip show pip-audit` exit `1`); Python package CVEs remain **UNVERIFIED** locally until executed via Linux CI ([.github/workflows/security_scan.yml](file:///d:/Projects/TrustSetu360/.github/workflows/security_scan.yml)).
- **Optional Runtime Deps Intentionally Uninstalled / Guarded:**
  - `prometheus_client` in `services/api` ([telemetry.py](file:///d:/Projects/TrustSetu360/services/api/src/trustsetu/modules/ai_governance/telemetry.py)) has a clean `ImportError` fallback.
  - `psutil` and `boto3` in `ml` ([benchmark.py](file:///d:/Projects/TrustSetu360/ml/src/ml/document_ai/benchmark.py), [mlops_metrics.py](file:///d:/Projects/TrustSetu360/ml/src/ml/evaluation/mlops_metrics.py), [artifact_store.py](file:///d:/Projects/TrustSetu360/ml/src/ml/mlops/artifact_store.py)) have optional fallback/unavailable handling; no `xgboost`, `lightgbm`, `shap`, `torch`, `transformers`, or `mlflow` bloat is installed or needed.

---

## 5. Files Modified or Created in Step 01

- Updated: `ml/requirements.lock`, `apps/web/package-lock.json`
- Updated (portable `%~dp0` + `node` paths): `start_project.bat`, `run_project.bat`, `start_backend.bat`, `start_frontend.bat`, `check_imports.bat`, `run_clean.bat`, `run_frontend_checks.bat`, `run_migrate.bat`, `run_single.bat`
- Repaired local environment binary: `services/api/.venv/Scripts/ruff.exe` (via `ruff==0.17.6` reinstall)
- Created: `docs/pilot/STATUS.md`, `docs/pilot/STEP_01_DEPENDENCY_REPORT.md`

## 6. Prerequisites for Step 02

1. Start Docker Desktop so `//./pipe/dockerDesktopLinuxEngine` is active.
2. Bring up `db` and `minio` containers (`docker compose up -d db minio`) and confirm healthy ports (`5432`, `9000`).
3. Verify Alembic state (`alembic current`), run PostgreSQL/MinIO integration test suites (`services/api/tests/integration`), and remediate/triage `ruff` lint errors & remaining runtime `npm audit` major-upgrade plan when explicitly authorized.
