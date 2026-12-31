"""
Step 05 Automated Backend Runtime, Security, API Contract & Isolated E2E Verification Script.

Modes:
1. Default (read-only against running dev server `--url`, default http://127.0.0.1:8000):
   Verifies FastAPI imports cleanly, /health, /ready, /api/v1/docs, /redoc, /openapi.json
   (125 paths, 154 unique operations), public JANVISHWAS read endpoints, unauthorized 401
   rejection, security headers, and CORS preflight behavior WITHOUT touching or mutating
   the primary `trustsetu` development database.

2. `--isolated-e2e` (against isolated `trustsetu_step04_20261227` database):
   Starts dedicated isolated Uvicorn processes using `trustsetu.main:selector_loop_factory`
   on ephemeral ports 8015 (testing E2E across all roles/modules/MinIO/ingestion/GrantTrace)
   and 8016 (APP_ENV=production JSON logging + fail-closed dependency 503 + AI gate checks),
   never exposing credentials or cookies, then cleanly restores Step 04 fixtures.
"""

from __future__ import annotations

import argparse
import asyncio
import errno
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "services" / "api"
API_SRC = str(API_DIR / "src")
API_VENV_PYTHON = str(API_DIR / ".venv" / "Scripts" / "python.exe")
API_VENV_SITE = str(API_DIR / ".venv" / "Lib" / "site-packages")
SCRIPTS_DIR = str(REPO_ROOT / "scripts")
for _p in (API_SRC, API_VENV_SITE, SCRIPTS_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _load_env_defaults() -> dict[str, str]:
    env_map: dict[str, str] = {}
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env_map[k.strip()] = v.strip()
    return env_map


def _build_isolated_db_url(target_db: str) -> str:
    env_map = _load_env_defaults()
    for k, v in env_map.items():
        os.environ.setdefault(k, v)
    raw = os.environ.get("DATABASE_URL") or os.environ.get("TEST_DATABASE_URL") or ""
    parsed = urlparse(raw)
    clean_db = target_db.strip() or "trustsetu_step04_20261227"
    if clean_db in ("trustsetu", "postgres", ""):
        raise RuntimeError(f"REFUSED: Target database '{clean_db}' is protected.")
    if parsed.hostname and parsed.username and parsed.password is not None:
        return f"{parsed.scheme}://{parsed.username}:{parsed.password}@{parsed.hostname}:{parsed.port}/{clean_db}"
    raise RuntimeError("Cannot construct isolated DATABASE_URL: base PostgreSQL connection settings missing.")


def _check_readonly_http(base_url: str, results: list[tuple[str, bool, str]]) -> None:
    import httpx

    with httpx.Client(base_url=base_url, timeout=15.0) as client:
        r_h = client.get("/health")
        results.append(
            (
                "GET /health",
                r_h.status_code == 200 and r_h.json().get("status") == "ok",
                f"HTTP {r_h.status_code} {r_h.json()}",
            )
        )

        r_r = client.get("/ready")
        rj = r_r.json()
        results.append(
            (
                "GET /ready",
                r_r.status_code == 200
                and rj.get("status") == "ready"
                and rj.get("checks") == {"database": "ok", "object_storage": "ok"}
                and bool(r_r.headers.get("X-Request-ID")),
                f"HTTP {r_r.status_code} checks={rj.get('checks')} x_req={bool(r_r.headers.get('X-Request-ID'))}",
            )
        )

        r_docs = client.get("/api/v1/docs")
        r_redoc = client.get("/api/v1/redoc")
        results.append(
            (
                "Swagger /docs & ReDoc /redoc",
                r_docs.status_code == 200 and r_redoc.status_code == 200,
                f"/docs={r_docs.status_code} /redoc={r_redoc.status_code}",
            )
        )

        r_oa = client.get("/api/v1/openapi.json")
        oa = r_oa.json()
        paths = oa.get("paths", {})
        ops: list[str] = []
        for path_item in paths.values():
            for method, spec in path_item.items():
                if method in ("get", "post", "put", "patch", "delete") and isinstance(spec, dict):
                    ops.append(str(spec.get("operationId", "")))
        results.append(
            (
                "OpenAPI schema contract",
                r_oa.status_code == 200 and len(paths) >= 125 and len(ops) >= 154 and len(set(ops)) == len(ops),
                f"openapi={oa.get('openapi')} paths={len(paths)} ops={len(ops)} unique_op_ids={len(set(ops))}",
            )
        )

        r_pub = client.get("/api/v1/public/ngos")
        r_fac = client.get("/api/v1/public/ngos/facets")
        r_ana = client.get("/api/v1/public/analytics")
        pub_txt = r_pub.text
        no_private_leak = not any(k in pub_txt for k in ("transaction_reference", "invoice_reference", "storage_key"))
        results.append(
            (
                "Public JANVISHWAS directory/facets/analytics",
                r_pub.status_code == 200
                and r_fac.status_code == 200
                and r_ana.status_code == 200
                and no_private_leak,
                f"/public/ngos={r_pub.status_code} (data={len(r_pub.json().get('data', []))}) /facets={r_fac.status_code} /analytics={r_ana.status_code}",
            )
        )

        r_unauth_org = client.get("/api/v1/organizations/00000000-0000-0000-0000-000000000001/grants")
        r_unauth_adm = client.get("/api/v1/admin/ai-ops/overview")
        results.append(
            (
                "Protected route fails closed unauthenticated (401)",
                r_unauth_org.status_code == 401 and r_unauth_adm.status_code == 401,
                f"/grants={r_unauth_org.status_code} /admin/ai-ops={r_unauth_adm.status_code}",
            )
        )

        r_cors_ok = client.options(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
        )
        r_cors_bad = client.options(
            "/api/v1/auth/login",
            headers={"Origin": "https://untrusted.example.com", "Access-Control-Request-Method": "POST"},
        )
        results.append(
            (
                "CORS origin enforcement & security headers",
                r_cors_ok.status_code == 200
                and r_cors_ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
                and r_cors_ok.headers.get("access-control-allow-credentials") == "true"
                and r_cors_bad.status_code == 400
                and "access-control-allow-origin" not in r_cors_bad.headers
                and r_h.headers.get("x-content-type-options") == "nosniff"
                and r_h.headers.get("x-frame-options") == "DENY"
                and r_pub.headers.get("x-robots-tag") == "noindex, nofollow",
                f"allowed={r_cors_ok.status_code} disallowed={r_cors_bad.status_code}",
            )
        )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_ready(url: str, timeout_s: float = 45.0) -> None:
    import httpx

    deadline = time.monotonic() + timeout_s
    last_err = ""
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"{url}/health", timeout=5.0)
            if r.status_code == 200:
                return
            last_err = f"HTTP {r.status_code}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(0.4)
    raise RuntimeError(f"Server at {url} did not become ready within {timeout_s}s: {last_err}")


def cleanup_temp_file(path: Path, *, retries: int = 10, delay_s: float = 0.05) -> None:
    """Delete a temporary file with bounded retries on transient Windows file-lock (WinError 32)."""
    for attempt in range(retries + 1):
        try:
            path.unlink(missing_ok=True)
            return
        except OSError as exc:
            is_transient_lock = (
                getattr(exc, "winerror", None) == 32
                or exc.errno in (errno.EACCES, errno.EBUSY)
            )
            if is_transient_lock and attempt < retries:
                time.sleep(delay_s)
                continue
            raise


def _terminate_proc(proc: subprocess.Popen[str]) -> str:
    """Gracefully stop a spawned server process and reap its entire Windows/POSIX process tree."""
    pid = proc.pid
    if proc.poll() is None:
        if sys.platform == "win32":
            try:
                proc.send_signal(signal.CTRL_BREAK_EVENT)
                proc.wait(timeout=3.0)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                pass
            # Windows venvlauncher.exe spawns a child python.exe that inherits stdout handles;
            # kill only our spawned process tree (/T) so worker handles release cleanly.
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                text=True,
                check=False,
            )
        else:
            proc.terminate()
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.kill()
    try:
        out, _ = proc.communicate(timeout=5)
        return out or ""
    except subprocess.TimeoutExpired:
        proc.kill()
        out, _ = proc.communicate(timeout=5)
        return out or ""


def _execute_e2e_subprocesses(iso_db_url: str, s4: Any, results: list[tuple[str, bool, str]]) -> str:
    import httpx

    sub_env = os.environ.copy()
    sub_env["DATABASE_URL"] = iso_db_url
    # Use development for plain HTTP localhost TCP cookies (`secure=False`); Secure=True is tested under HTTPS ASGITransport + APP_ENV=production.
    sub_env["APP_ENV"] = "development"
    sub_env["CORS_ALLOWED_ORIGINS"] = '["http://localhost:5173"]'

    e2e_port = _free_port()
    e2e_url = f"http://127.0.0.1:{e2e_port}"
    popen_flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    proc = subprocess.Popen(
        [
            API_VENV_PYTHON,
            "-m",
            "uvicorn",
            "trustsetu.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(e2e_port),
            "--loop",
            "trustsetu.main:selector_loop_factory",
        ],
        cwd=str(API_DIR),
        env=sub_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=popen_flags,
        text=True,
    )

    try:
        _wait_ready(e2e_url)
        _check_readonly_http(e2e_url, results)

        # Auth & Session/CSRF/CORS live TCP verification
        with httpx.Client(base_url=e2e_url, timeout=15.0) as client:
            r_empty = client.post("/api/v1/auth/login", json={"email": "", "password": ""})
            r_bad_user = client.post(
                "/api/v1/auth/login",
                json={"email": "nobody.step05@step04.example.org", "password": "NotARealPassword!123"},
            )
            r_bad_pw = client.post(
                "/api/v1/auth/login",
                json={"email": "orga.finance@step04.example.org", "password": "WrongPassword!999"},
            )
            r_disabled = client.post(
                "/api/v1/auth/login",
                json={"email": "disabled.step04@step04.example.org", "password": s4.ephemeral_passwords["disabled_user"]},
            )
            results.append(
                (
                    "Live Auth Negative Matrix (empty/unknown/wrong/disabled)",
                    r_empty.status_code == 422
                    and r_bad_user.status_code == 401
                    and r_bad_pw.status_code == 401
                    and r_disabled.status_code == 401,
                    f"empty={r_empty.status_code} bad_user={r_bad_user.status_code} bad_pw={r_bad_pw.status_code} disabled={r_disabled.status_code}",
                )
            )

            # Valid NGO_FINANCE login with CORS Origin
            r_fin_login = client.post(
                "/api/v1/auth/login",
                headers={"Origin": "http://localhost:5173"},
                json={"email": "orga.finance@step04.example.org", "password": s4.ephemeral_passwords["orga_finance"]},
            )
            csrf_fin = r_fin_login.headers.get("X-CSRF-Token", "")
            cookie_hdr = r_fin_login.headers.get("set-cookie", "")
            r_me_reload = client.get("/api/v1/auth/me")
            csrf_reloaded = r_me_reload.headers.get("X-CSRF-Token", "")

            r_no_csrf = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/projects",
                json={"name": "No CSRF Live", "sector": "Water", "start_date": "2026-12-10"},
            )
            r_bad_csrf = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/projects",
                headers={"X-CSRF-Token": "forged.csrf.token"},
                json={"name": "Bad CSRF Live", "sector": "Water", "start_date": "2026-12-10"},
            )
            results.append(
                (
                    "Live Session Cookie, CSRF Protection & Reload Recovery",
                    r_fin_login.status_code == 200
                    and bool(csrf_fin)
                    and "HttpOnly" in cookie_hdr
                    and "SameSite=lax" in cookie_hdr
                    and r_fin_login.headers.get("access-control-allow-origin") == "http://localhost:5173"
                    and r_me_reload.status_code == 200
                    and bool(csrf_reloaded)
                    and r_no_csrf.status_code == 403
                    and r_bad_csrf.status_code == 403,
                    f"login={r_fin_login.status_code} reload_csrf={bool(csrf_reloaded)} no_csrf={r_no_csrf.status_code} bad_csrf={r_bad_csrf.status_code}",
                )
            )

            # Financial Summary + Cross-Tenant Denial
            r_sum_a = client.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")
            r_cross_b = client.get(f"/api/v1/organizations/{s4.org_b_id}/financial-summary")
            sum_a = r_sum_a.json().get("data", {})
            results.append(
                (
                    "Live Org A Financial Summary & Cross-Tenant Isolation",
                    r_sum_a.status_code == 200
                    and sum_a.get("total_awarded") == "1200000.00"
                    and sum_a.get("total_received") == "1000000.00"
                    and sum_a.get("recognized_expenditure") == "760000.00"
                    and sum_a.get("remaining_received_funds") == "240000.00"
                    and r_cross_b.status_code == 404,
                    f"awarded={sum_a.get('total_awarded')} received={sum_a.get('total_received')} spent={sum_a.get('recognized_expenditure')} org_b={r_cross_b.status_code}",
                )
            )

            # Financial Writes: Project -> Milestone -> Receipt (+ Idempotency) -> Expenditure -> Correction
            hdr_fin = {"X-CSRF-Token": csrf_reloaded}
            r_proj = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/projects",
                headers=hdr_fin,
                json={"name": "Step05 Live HTTP Project", "sector": "Water", "start_date": "2026-12-01"},
            )
            proj_id = r_proj.json()["data"]["id"]
            r_ms = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/projects/{proj_id}/milestones",
                headers=hdr_fin,
                json={"title": "Pump House Civil Foundation", "planned_date": "2026-12-20", "status": "completed", "progress_percent": 100},
            )
            idem_r = f"s5-rcpt-{uuid.uuid4().hex[:10]}"
            r_rcpt1 = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}/receipts",
                headers=hdr_fin,
                json={"amount": "1500.00", "received_date": "2026-12-21", "reference_number": f"UTR-{idem_r}", "idempotency_key": idem_r},
            )
            r_rcpt2 = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}/receipts",
                headers=hdr_fin,
                json={"amount": "1500.00", "received_date": "2026-12-21", "reference_number": f"UTR-{idem_r}", "idempotency_key": idem_r},
            )
            r_exp = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/expenditures",
                headers=hdr_fin,
                json={
                    "grant_id": str(s4.grant_a1_id),
                    "project_id": str(proj_id),
                    "transaction_reference": f"S5-LIVE-{uuid.uuid4().hex[:6]}",
                    "expense_date": "2026-12-22",
                    "description": "Live HTTP pump pipe fitting",
                    "category": "Water Pipeline Infrastructure",
                    "amount": "250.50",
                    "currency": "INR",
                    "status": "posted",
                },
            )
            exp_id = r_exp.json()["data"]["id"]
            r_corr = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/expenditures/{exp_id}/corrections",
                headers=hdr_fin,
                json={"amount": "240.50", "correction_reason": "Invoice credit adjustment verified in Step 05"},
            )
            results.append(
                (
                    "Live Project, Milestone, Receipt Idempotency, Expenditure & Correction",
                    r_proj.status_code == 201
                    and r_ms.status_code == 201
                    and r_rcpt1.status_code == 201
                    and r_rcpt2.status_code in (200, 201)
                    and r_rcpt1.json()["data"]["id"] == r_rcpt2.json()["data"]["id"]
                    and r_exp.status_code == 201
                    and r_corr.status_code == 201,
                    f"proj={r_proj.status_code} ms={r_ms.status_code} rcpt_replay_same={r_rcpt1.json()['data']['id'] == r_rcpt2.json()['data']['id']} exp={r_exp.status_code} corr={r_corr.status_code}",
                )
            )

            # MinIO Private Upload + Download
            import io as _io
            from pypdf import PdfWriter as _PdfWriter

            _pw = _PdfWriter()
            _pw.add_blank_page(width=200, height=200)
            _pbuf = _io.BytesIO()
            _pw.write(_pbuf)
            pdf_payload = _pbuf.getvalue()
            r_up = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/documents",
                headers=hdr_fin,
                data={"title": "Step05 Live Evidence Invoice", "document_type": "invoice"},
                files={"file": ("s5_invoice.pdf", pdf_payload, "application/pdf")},
            )
            if r_up.status_code != 201:
                raise RuntimeError(f"Document upload failed HTTP {r_up.status_code}: {r_up.text}")
            up_data = r_up.json().get("data", {})
            doc_id = up_data["document"]["id"]
            ver_id = up_data["version"]["id"]
            r_dl = client.get(f"/api/v1/organizations/{s4.org_a_id}/documents/{doc_id}/versions/{ver_id}/download")
            results.append(
                (
                    "Live MinIO Document Upload & Private Download Parity",
                    r_up.status_code == 201
                    and r_dl.status_code == 200
                    and r_dl.content == pdf_payload
                    and "no-store" in r_dl.headers.get("cache-control", ""),
                    f"upload={r_up.status_code} dl={r_dl.status_code} bytes={len(r_dl.content)}",
                )
            )

            # Ingestion CSV + Reconciliation + ExplainMyAlert + Audit Trail + Logout
            csv_body = (
                f"grant_id,project_id,transaction_reference,expense_date,description,category,amount,currency\n"
                f"{s4.grant_a1_id},{s4.proj_a1_id},S5-TCP-{uuid.uuid4().hex[:6]},2026-12-23,TCP CSV Line,Water,310.00,INR\n"
            ).encode("utf-8")
            r_ing = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/ingestion/upload",
                headers=hdr_fin,
                data={"ingest_format": "csv", "target_entity": "expenditure", "source_key": "ngo_darpan", "preview_only": "false"},
                files={"file": ("tcp_batch.csv", csv_body, "text/csv")},
            )
            batch_id = r_ing.json()["data"]["id"]
            r_com = client.post(f"/api/v1/organizations/{s4.org_a_id}/ingestion/batches/{batch_id}/commit", headers=hdr_fin)
            r_rec = client.post(f"/api/v1/organizations/{s4.org_a_id}/grants/{s4.grant_a1_id}/reconciliations", headers=hdr_fin, json={})
            r_exp_ai = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/findings/{s4.finding_a1_id}/explanation",
                headers=hdr_fin,
                json={"language": "en", "use_optional_llm": False},
            )
            r_pe = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/documents/{s4.doc_a1_id}/versions/{s4.doc_a1_ver_id}/extractions",
                headers=hdr_fin,
                json={},
            )
            r_aud = client.get(f"/api/v1/organizations/{s4.org_a_id}/audit-events")
            r_ngo_resp = client.post(
                f"/api/v1/organizations/{s4.org_a_id}/review-cases/{s4.case_a1_id}/responses",
                headers=hdr_fin,
                json={"message": "Step 05 E2E clarification evidence attached and verified."},
            )
            r_out = client.post("/api/v1/auth/logout", headers=hdr_fin)
            r_post_out = client.get("/api/v1/auth/me")
            results.append(
                (
                    "Live Ingestion Commit, GrantTrace, ExplainMyAlert, ProofExtract Gate & Logout",
                    r_ing.status_code == 201
                    and r_com.status_code == 200
                    and r_rec.status_code in (200, 201)
                    and r_exp_ai.status_code in (200, 201)
                    and r_pe.status_code == 503
                    and r_aud.status_code == 200
                    and len(r_aud.json().get("data", [])) >= 1
                    and r_ngo_resp.status_code in (200, 201)
                    and r_out.status_code == 204
                    and r_post_out.status_code == 401,
                    f"ing={r_ing.status_code} commit={r_com.status_code} rec={r_rec.status_code} exp={r_exp_ai.status_code} pe={r_pe.status_code} ngo_resp={r_ngo_resp.status_code} logout={r_out.status_code}->me={r_post_out.status_code}",
                )
            )

        # Reviewer Workflow & Separation of Duties + Moderator + Admin AI Ops
        with httpx.Client(base_url=e2e_url, timeout=15.0) as c_rev:
            lr = c_rev.post(
                "/api/v1/auth/login",
                json={"email": "rev.orga@step04.example.org", "password": s4.ephemeral_passwords["reviewer_orga"]},
            )
            hdr_r = {"X-CSRF-Token": lr.headers.get("X-CSRF-Token", "")}
            r_wl = c_rev.get("/api/v1/review/workload")
            r_cases = c_rev.get("/api/v1/review/cases")
            r_case_detail = c_rev.get(f"/api/v1/review/cases/{s4.case_a1_id}")
            r_case_act = c_rev.post(
                f"/api/v1/review/cases/{s4.case_a1_id}/actions",
                headers=hdr_r,
                json={"action": "add_note", "message": "Step 05 E2E reviewer note recorded"},
            )
            r_rev_write_org = c_rev.post(
                f"/api/v1/organizations/{s4.org_a_id}/projects",
                headers=hdr_r,
                json={"name": "Blocked Reviewer Project", "sector": "Water", "start_date": "2026-12-01"},
            )
            results.append(
                (
                    "Live Scoped Reviewer Workflow & Separation of Duties",
                    lr.status_code == 200
                    and r_wl.status_code == 200
                    and r_cases.status_code == 200
                    and r_case_detail.status_code == 200
                    and r_case_act.status_code == 200
                    and r_rev_write_org.status_code == 403,
                    f"workload={r_wl.status_code} action={r_case_act.status_code} rev_ngo_write={r_rev_write_org.status_code}",
                )
            )

        with httpx.Client(base_url=e2e_url, timeout=15.0) as c_mod:
            lm = c_mod.post(
                "/api/v1/auth/login",
                json={"email": "mod.step04@step04.example.org", "password": s4.ephemeral_passwords["moderator"]},
            )
            r_mod_list = c_mod.get("/api/v1/moderation/disclosures")
            r_mod_priv_fin = c_mod.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")
            results.append(
                (
                    "Live Publication Moderator Queue & Private Ledger Concealment",
                    lm.status_code == 200 and r_mod_list.status_code == 200 and r_mod_priv_fin.status_code == 404,
                    f"login={lm.status_code} moderation={r_mod_list.status_code} priv_fin={r_mod_priv_fin.status_code}",
                )
            )

        with httpx.Client(base_url=e2e_url, timeout=15.0) as c_adm:
            la = c_adm.post(
                "/api/v1/auth/login",
                json={"email": "admin.step04@step04.example.org", "password": s4.ephemeral_passwords["platform_admin"]},
            )
            r_ai_ov = c_adm.get("/api/v1/admin/ai-ops/overview")
            r_int_ov = c_adm.get("/api/v1/admin/integrations/overview")
            r_adm_org_fin = c_adm.get(f"/api/v1/organizations/{s4.org_a_id}/financial-summary")
            results.append(
                (
                    "Live Platform Admin AI Ops, Gov Integrations & Financial Boundary",
                    la.status_code == 200
                    and r_ai_ov.status_code == 200
                    and r_ai_ov.json()["data"]["production_ai_verdict"] == "NO-GO"
                    and r_int_ov.status_code == 200
                    and r_adm_org_fin.status_code == 404,
                    f"ai_ops={r_ai_ov.status_code} int_ops={r_int_ov.status_code} org_fin_denial={r_adm_org_fin.status_code}",
                )
            )

        with httpx.Client(base_url=e2e_url, timeout=15.0) as c_pub:
            r_pub_syn = c_pub.get(f"/api/v1/public/ngos/{s4.org_a_id}")
            r_ask_syn = c_pub.post(
                f"/api/v1/public/ngos/{s4.org_a_id}/questions",
                json={"question": "Total funds?", "language": "en", "use_optional_llm": False},
            )
            r_ask_cross = c_pub.post(
                "/api/v1/public/questions",
                json={"question": "Which verified NGOs exist?", "language": "en", "use_optional_llm": False},
            )
            results.append(
                (
                    "Live Synthetic Isolation on JANVISHWAS & AskJANVISHWAS",
                    r_pub_syn.status_code == 404 and r_ask_syn.status_code == 404 and r_ask_cross.status_code == 200,
                    f"pub_syn={r_pub_syn.status_code} ask_syn={r_ask_syn.status_code} ask_cross={r_ask_cross.status_code}",
                )
            )
    finally:
        _terminate_proc(proc)

    # Boot isolated production-mode probe on 8016 with unreachable DB -> /ready 503, JSON logs, AI 503
    prod_env = os.environ.copy()
    prod_env["APP_ENV"] = "production"
    prod_env["DATABASE_URL"] = "postgresql+psycopg://trustsetu:Step05SecretProbe@127.0.0.1:59999/nonexistent?connect_timeout=2"
    prod_env["SESSION_SECRET"] = "prod-probe-session-secret-0123456789abcdef0123456789"
    prod_env["CSRF_SIGNING_KEY"] = "prod-probe-csrf-secret-key-0123456789abcdef0123456789"
    prod_env["CORS_ALLOWED_ORIGINS"] = '["https://app.trustsetu.example.in"]'
    prod_port = _free_port()
    prod_url = f"http://127.0.0.1:{prod_port}"
    with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8", suffix=".log", delete=False) as tf:
        prod_log_path = Path(tf.name)
    prod_log_fh = prod_log_path.open("w", encoding="utf-8")
    prod_proc = subprocess.Popen(
        [
            API_VENV_PYTHON,
            "-m",
            "uvicorn",
            "trustsetu.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(prod_port),
            "--loop",
            "trustsetu.main:selector_loop_factory",
        ],
        cwd=str(API_DIR),
        env=prod_env,
        stdout=prod_log_fh,
        stderr=subprocess.STDOUT,
        creationflags=popen_flags,
        text=True,
    )
    prod_logs = ""
    try:
        _wait_ready(prod_url)
        with httpx.Client(base_url=prod_url, timeout=25.0) as c_prod:
            rp_h = c_prod.get("/health")
            rp_r = c_prod.get("/ready")
            rp_docs = c_prod.get("/api/v1/docs")
            rp_ask = c_prod.post(
                "/api/v1/public/questions",
                json={"question": "Any NGOs?", "language": "en", "use_optional_llm": False},
            )
            no_secret_leak = "Step05SecretProbe" not in rp_r.text and "59999" not in rp_r.text
            results.append(
                (
                    "Live Production-Mode Probe (fail-closed /ready 503, docs off, AskJANVISHWAS 503)",
                    rp_h.status_code == 200
                    and rp_r.status_code == 503
                    and rp_docs.status_code == 404
                    and rp_ask.status_code == 503
                    and no_secret_leak,
                    f"/health={rp_h.status_code} /ready={rp_r.status_code} /docs={rp_docs.status_code} /ask={rp_ask.status_code} safe={no_secret_leak}",
                )
            )
    finally:
        try:
            _terminate_proc(prod_proc)
        finally:
            try:
                if not prod_log_fh.closed:
                    prod_log_fh.close()
            finally:
                prod_logs = prod_log_path.read_text(encoding="utf-8", errors="replace") if prod_log_path.exists() else ""
                cleanup_temp_file(prod_log_path)
    return prod_logs


async def _run_isolated_e2e(target_db: str, results: list[tuple[str, bool, str]]) -> None:
    from seed_step04_synthetic import purge_step04_fixtures, run_step04_seed, validate_isolated_target
    from trustsetu.core.config import get_settings

    iso_db_url = _build_isolated_db_url(target_db)
    os.environ["DATABASE_URL"] = iso_db_url
    os.environ["APP_ENV"] = "testing"
    get_settings.cache_clear()
    settings = get_settings()
    validated_db = validate_isolated_target(settings.DATABASE_URL, settings.APP_ENV)

    await purge_step04_fixtures(delete_minio=True)
    s4 = await run_step04_seed(upload_minio=True)
    results.append(
        (
            f"Isolated DB '{validated_db}' Step 04 seed initialized",
            s4.target_database == validated_db,
            f"db={s4.target_database} rows={sum(s4.counts_after.values())}",
        )
    )

    prod_logs = ""
    restored = None
    try:
        prod_logs = _execute_e2e_subprocesses(iso_db_url, s4, results)
    finally:
        os.environ["DATABASE_URL"] = iso_db_url
        os.environ["APP_ENV"] = "testing"
        get_settings.cache_clear()
        await purge_step04_fixtures(delete_minio=True)
        restored = await run_step04_seed(upload_minio=True)

    json_log_lines = 0
    for line in prod_logs.splitlines():
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                parsed = json.loads(s)
                if "timestamp" in parsed and "level" in parsed and "request_id" in parsed:
                    json_log_lines += 1
            except json.JSONDecodeError:
                pass
    results.append(
        (
            "Production JSON Structured Log Formatter Active",
            json_log_lines >= 1,
            f"verified_json_log_records={json_log_lines}",
        )
    )
    results.append(
        (
            f"Isolated DB '{validated_db}' restored cleanly",
            restored is not None and sum(restored.counts_after.values()) >= 80,
            f"restored_rows={sum(restored.counts_after.values()) if restored else 0}",
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="TrustSetu360 Step 05 Backend Verification")
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="Running backend URL for read-only verification.")
    parser.add_argument("--isolated-e2e", action="store_true", help="Run full isolated E2E verification on isolated DB.")
    parser.add_argument("--target-db", default="trustsetu_step04_20261227", help="Isolated database name for --isolated-e2e.")
    args = parser.parse_args()

    results: list[tuple[str, bool, str]] = []
    if args.isolated_e2e:
        asyncio.run(_run_isolated_e2e(args.target_db, results))
    else:
        # Import check
        from trustsetu.main import app, selector_loop_factory

        results.append(
            (
                "FastAPI app import & SelectorEventLoop factory",
                app is not None and selector_loop_factory is not None,
                f"title={app.title}",
            )
        )
        _check_readonly_http(args.url, results)

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"=== STEP 05 BACKEND VERIFICATION ({'ISOLATED-E2E' if args.isolated_e2e else 'READ-ONLY'}) ===")
    for name, ok, detail in results:
        tag = "PASS" if ok else "FAIL"
        print(f"  [{tag}] {name}: {detail}")
    print(f"TOTAL: {passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
