# STEP 02 — Docker Infrastructure, PostgreSQL & MinIO Stabilization Report

**Project:** TrustSetu360 × JANVISHWAS  
**Project Root:** `d:\Projects\TrustSetu360`  
**Compose Project:** `trustsetu360` ([docker-compose.yml](file:///d:/Projects/TrustSetu360/docker-compose.yml))  
**Date:** 2026-12-26

---

## 1. Docker Desktop & Compose Summary

| Component | Details / Version | Status |
|---|---|---|
| Docker CLI / Compose | `Docker version 29.9.3, build 5457199`, `Docker Compose version v5.7.1` | PASS |
| Docker Context / Engine | Active context `desktop-linux` (`npipe:////./pipe/dockerDesktopLinuxEngine`), Server `29.9.3`, `OSType: linux`, WSL2 `docker-desktop Running`, `8` CPUs, `3.701GiB` RAM | PASS |
| Compose Config Validation | `docker compose config --quiet` exit `0`; services `db`, `minio`, `api`, `web`; named volumes `pgdata`, `miniodata` | PASS |
| Container `trustsetu360-db-1` | `postgres:16-alpine` (`PostgreSQL 16.16`), `Up (healthy)`, `127.0.0.1:5432->5432/tcp`, volume `trustsetu360_pgdata` -> `/var/lib/postgresql/data`, `Restart=unless-stopped` | PASS (Healthy) |
| Container `trustsetu360-minio-1` | `cgr.dev/chainguard/minio:latest` (`RELEASE.2026-11-23T00-10-37Z`), `Up (healthy)`, `127.0.0.1:9000-9001->9000-9001/tcp`, volume `trustsetu360_miniodata` -> `/data`, `Restart=unless-stopped` | PASS (Healthy) |

---

## 2. PostgreSQL, Role Privilege & Alembic Status (Read-Only)

- **Readiness (`pg_isready -U trustsetu -d trustsetu`):** `/run/postgresql:5432 - accepting connections` (`exit 0`).
- **Database State (`trustsetu`):**
  - PostgreSQL server: `PostgreSQL 16.16 on x86_64-pc-linux-musl`
  - Extensions installed: `citext 1.6`, `pg_trgm 1.6`, `pgcrypto 1.3`, `plpgsql 1.0`
  - Existing databases: `trustsetu`, `trustsetu_full_pytest`, `postgres`, `phase157_registry_test`, `phase157_validation_20261130`
  - Public tables / views: **`47` base tables** (`46` domain tables + `alembic_version`), **`2` views**
  - Preserved organization counts: `real_world`: `243`, `synthetic_demo`: `100`
- **Backend Database Connectivity:**
  - `AsyncSessionLocal` connected via `psycopg` (`SELECT 1` -> `1`, `Pool size: 10`, pool reuse verified).
  - Configured runtime role in `.env` `DATABASE_URL` is `trustsetu` (`rolsuper=t`, `rolbypassrls=t`) for local admin/migration convenience. **Restricted role `trustsetu_app`** (`rolsuper=f`, `rolbypassrls=f`, `row_security=on`) was also verified functional (`('trustsetu_app', 'on')`); switching normal application runtime traffic to `trustsetu_app` is flagged as a Medium hardening item for Step 03/04 / pre-pilot hardening.
- **Alembic Read-Only Revision Check (No Migrations Executed):**
  - `alembic heads`: `0019 (head)`
  - `alembic current`: `0019 (head)`
  - `alembic history`: clean 19-revision linear chain `<base> -> 0001 -> ... -> 0019 (head)`.

---

## 3. MinIO Object Storage & Persistent Volume Verification

- **HTTP Health Endpoints:** `http://127.0.0.1:9000/minio/health/live` -> `200`, `http://127.0.0.1:9000/minio/health/ready` -> `200`, Console `http://127.0.0.1:9001/` -> `200`.
- **Bucket & Privacy Check (`PrivateObjectStorage`):**
  - Bucket `private-evidence` accessible (`health_check() == True`), contains `73` preserved objects.
  - `get_bucket_policy` returned `NoSuchBucketPolicy` (strictly private, no anonymous read policy).
- **Isolated Storage Smoke Test (`infrastructure-smoke-test/<uuid>/sample.txt`):**
  - Uploaded `65` synthetic bytes with SHA-256 metadata, retrieved `head_object`, downloaded and matched SHA-256 identically, verified anonymous HTTP GET returned **`403 Forbidden`**, and deleted only the temporary smoke object (`cleaned=True`).
- **Isolated Restart-Persistence Verification (Disposable Test Containers & Volumes):**
  - Provisioned separate temporary containers `step02_pg_persist_test` (`127.0.0.1:55498`, `step02_test_pgvol`) and `step02_minio_persist_test` (`127.0.0.1:59098`, `step02_test_miniovol`), inserted SQL marker + SHA-256 MinIO object, ran `docker restart`, reconnected, verified marker & SHA-256 checksum match, and removed ONLY the temporary test containers and `step02_test_*` volumes.

---

## 4. Configuration Repairs & Dev/Test Separation

1. **Restricted Host Port Exposure to Loopback:** Updated [docker-compose.yml](file:///d:/Projects/TrustSetu360/docker-compose.yml) `db` (`5432`) and `minio` (`9000`, `9001`) host bindings to `127.0.0.1:...`.
2. **Resolved Windows IPv6 `localhost` Async Hang (`psycopg` + `SelectorEventLoop`):** After binding containers strictly to `127.0.0.1`, Windows `localhost` resolution first attempted IPv6 `::1`, stalling `psycopg` async `AsyncSessionLocal`. Switched host-local `.env` (`DATABASE_URL`, `TEST_DATABASE_URL`, `STORAGE_ENDPOINT`), [services/api/alembic.ini](file:///d:/Projects/TrustSetu360/services/api/alembic.ini), and [services/api/tests/conftest.py](file:///d:/Projects/TrustSetu360/services/api/tests/conftest.py) fallback URL from `localhost` to explicit IPv4 `127.0.0.1`, cutting connection latency to `0.44s`.
3. **Dev/Test Database Isolation:** Added `TEST_DATABASE_URL` targeting `trustsetu_full_pytest` in local `.env`, added sanitized placeholder `TEST_DATABASE_URL` in [.env.example](file:///d:/Projects/TrustSetu360/.env.example), and updated [services/api/tests/conftest.py](file:///d:/Projects/TrustSetu360/services/api/tests/conftest.py) to honor `.env` `TEST_DATABASE_URL` when `os.environ` lacks it, preventing tests from targeting the populated `trustsetu` dev DB.
4. **Reusable Non-Destructive Verification Script:** Created [scripts/verify_infrastructure.py](file:///d:/Projects/TrustSetu360/scripts/verify_infrastructure.py) and [verify_infra.bat](file:///d:/Projects/TrustSetu360/verify_infra.bat) (`VERIFY_BAT_EXIT=0`, all checks `[PASS]`).

---

## 5. Operations Reference & Prerequisites for Step 03

- **Start Infrastructure:** `docker compose up -d db minio`
- **Verify Infrastructure:** `verify_infra.bat` (or `services\api\.venv\Scripts\python.exe -u scripts\verify_infrastructure.py`)
- **Non-Destructive Stop:** `docker compose stop db minio` *(NEVER run `docker compose down -v`)*
- **Step 03 Prerequisites:** Confirm `APP_ENV=testing` with `TEST_DATABASE_URL -> trustsetu_full_pytest`, run full backend PostgreSQL/MinIO integration suite and security/RLS verifications (`trustsetu_app`), and prepare runtime API + UI smoke checks without altering `real_world` or `synthetic_demo` integrity.
