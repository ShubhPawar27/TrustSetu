# KNOWN LIMITATIONS — TrustSetu360 × JANVISHWAS (P0 MVP Baseline)

**Date:** 2026-11-27 · **Release Label:** `v0.11.0` (Phase 14 Stabilization & Controlled Synthetic Release)

---

## 1. Deliberate P0 Architectural Scope Boundaries

1. **AI / ML Intentionally Excluded (`S-07`, `AI_PROVIDER=disabled`):** ProofExtract OCR, AskJANVISHWAS Q&A, LLM drafting, and P2 anomaly scoring are excluded from P0. Phase 15 readiness is assessed separately in `AI_READINESS_REPORT.md`.
2. **Manual External Source Attribution Only (`S-06`):** NGO-DARPAN, FCRA, and e-Anudaan references are human-recorded `SourceRecord` observations; no live government API sync exists in P0.
3. **Single Currency (`INR`) & Exact Decimal Strings (`D-11`):** Multi-currency FX conversion is out of P0 scope.
4. **English UI Only (`D-16`):** Multi-language localization (e.g., Noto Sans Devanagari) awaits post-MVP localization approval.

---

## 2. Engineering & Operational Limitations Observed in Phase 14 Audit

1. **ClamAV Malware Scanning Disabled by Default (`MALWARE_SCAN_POLICY=disabled`):** Uploaded binaries undergo magic-byte validation, dimension/JPEG/PNG checks, and PDF active-content (`/JavaScript`, `/JS`, `/Launch`, `/RichMedia`) blocking, and are recorded as `scan_status='not_scanned'` locally. Production requires ClamAV + `clamav_required` (`D-09`).
2. **In-Process Singletons (`D-15`, `D-22`):** Sliding-window rate limiters across modules (`RATE_LIMITED` / `RATE_LIMIT_EXCEEDED`), `PublicSnapshotCache` (`30s` TTL), and `OperationalMetrics` live in process memory. Multi-worker / multi-replica scaling requires sticky or external coordination (deferred until architecture approval).
3. **Single-Worker Dev Concurrency & Logging Formatters:**
   - Under `APP_ENV=development`, `core/database.py` enables SQLAlchemy `echo=True`, causing single-worker synchronous stdout overhead at `concurrency=8` (`expenditures_list` `1205.69ms` p95 at `c=8`, vs `75.34ms` p95 at `c=1`). Public portal read endpoints stay `< 70ms` p95 even at `c=8`.
   - `Settings.configure_logging()` applies JSON formatting to `root_logger`; Uvicorn's non-propagating loggers require an explicit `--log-config` if JSON formatting is wanted for ASGI access logs.
4. **Stateless Cookie Sessions & P0 Password Reset (`D-03`):** Cookie tokens (`URLSafeTimedSerializer`, `SESSION_TTL_SECONDS=28800`) expire cleanly and clear on logout, without server-side per-token blocklists before TTL expiry. `POST /auth/request-password-reset` writes reset tokens without email transport or dedicated IP rate limiting in P0.
5. **Minor Non-Blocking Code & Script Edge Cases Surfaced by Audit:**
   - `RATE_LIMIT_EXCEEDED` vs `RATE_LIMITED`: `modules/reconciliation/router.py` emits `RATE_LIMIT_EXCEEDED`, while `imports_router.py`, `documents/router.py`, `review_cases/router.py`, `disclosures/router.py`, and `janvishwas/service.py` emit `RATE_LIMITED` (both documented in `docs/API.md`).
   - `modules/reconciliation/input_snapshot.py:441` reads optional `GRANTTRACE_EVIDENCE_THRESHOLD` via `getattr(get_settings(), ...)` though `Settings` does not yet expose that env field (explicit per-run rule config works as designed).
   - `ExpendituresPage.tsx` `Reset` clears `search`/`startDate`/`endDate` state without auto-reloading unless dropdown filters also changed; `NgoDashboard.tsx`/`GrantDetailPage.tsx` degrade silently if summary/history calls fail; `OrganizationProfile.tsx` displays `Manage Team` link to `NGO_FINANCE` (blocked server-side with `403`).
   - `apps/web` `npm audit` reports `9` total advisories (`3` in prod dependencies: `zod` high, `react-router-dom`/`react-router` moderate; `6` dev-only `vitest`/`vite` advisories) deferred per `AGENTS.md §5`.
   - `services/api/Dockerfile` installs via `pip install .` (`pyproject.toml` ranges) rather than `requirements.lock` (which includes dev packages and an editable local line).
   - `restore_platform.py` verifies `document_versions` object checksums in MinIO (`import_batches.storage_key` parity is not separately checked), and operational helper scripts default Docker DB container name `trustsetu360-db-1`.
   - CI (`.github/workflows/ci.yml`) runs `ruff`, `mypy`, and unit tests only; PostgreSQL/MinIO integration suites run locally or require service containers.
   - `semgrep`, `gitleaks`, `pip-audit`, `trivy`, `k6`, and local `ruff.exe` were unavailable in the Windows workstation test environment (`NOT_RUN`).
   - **Windows Host Process Control (`WinError 5` in `worker_adapter.py`):** Consecutive Python subprocess spawns under Windows Defender/Antigravity sandbox intermittently trigger transient `[WinError 5] Access is denied`. `worker_adapter.py` now prefers `sys._base_executable` (avoiding double `CreateProcess` through `.venv\Scripts\python.exe`), retries transient `PermissionError` with bounded backoff (`0.5s`, `1.0s`), and fails closed to `WORKER_LAUNCH_DENIED` (manual-entry fallback); Linux CI (`ubuntu-latest`) does not exhibit this Windows host lock.
   - **AskJANVISHWAS Multilingual Dense Retrieval & Top Nav Mobile Width:** Monolingual `bge-small-en-v1.5` scores `0.1667` MRR (Hindi) and `0.0000` MRR (Marathi) on Devanagari dense probes against English source chunks (`paraphrase-multilingual-MiniLM-L12-v2` reaches `0.4167` HI / `0.5000` MR dense MRR); full cross-lingual dense parity requires localized chunk indexing and `D-16`/`D-19`/`D-20` approvals. On mobile (`320px`/`375px`), `/ask` card/input/citation elements wrap cleanly with zero page errors, while the shared single-row `PublicShell` top navbar measures `388px` minimum width (`Ask_page_mobile_375`).
   - **Live LLM-Based RAG (`Experiment E`):** Explicitly `BLOCKED / NOT_RUN` pending `D-19` and `D-20`; production AskJANVISHWAS (`APP_ENV=production`) remains HTTP `503` fail-closed.
