"""
Comprehensive Phase 16 Integration & Synthetic End-to-End Verification Suite:
- Spins up an isolated real local HTTP synthetic contract server on 127.0.0.1:<ephemeral_port>
  (never exposed in production; shut down and cleared cleanly in fixture teardown).
- Verifies Step 40 contract schema, retries, timeout/outage circuit breaker, and recovery.
- Verifies Step 42 Full Synthetic End-to-End Flow:
  Admin governance -> fail-closed govt blocks -> NGO reference & consent ->
  policy-checked sync -> schema validation -> external observation persistence (no ledger mutation!) ->
  deterministic org/grant financial variance -> Reviewer inspection & human sign-off ->
  verified PDF upload via MinIO -> disclosure draft referencing API_RETRIEVED provenance ->
  Moderator approval -> JANVISHWAS public projection + AskJANVISHWAS retrieval ->
  NotificationOutbox local_capture & disabled SMS -> HMAC-SHA256 webhook + replay guard.
- Verifies strict RBAC & cross-tenant isolation (401 / 403 / 404).
"""
from __future__ import annotations

import hashlib
import hmac
import http.server
import json
import socketserver
import threading
import time
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text

from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.main import app
from trustsetu.models.evidence import DocumentVersion
from trustsetu.models.finance import FundingReceipt, Grant
from trustsetu.models.integrations import (
    NotificationOutbox,
)
from trustsetu.modules.disclosures.cache_invalidation import reset_public_snapshot_cache
from trustsetu.modules.integrations.policies.engine import reset_integration_rate_limiter

ORG1_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
ORG2_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
GRANT1_ID = uuid.UUID("aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa")
SEEDED_DOC_ID = uuid.UUID("d1111111-1111-1111-1111-111111111111")
DEMO_PW = "DemoPassword123!"


async def _purge_phase16_rows() -> None:
    """Ensure Phase 16 tests leave Golden seeded DB counts and snapshots completely intact."""
    async with AsyncSessionLocal() as db:
        await db.execute(text("SET LOCAL session_replication_role = 'replica'"))
        await db.execute(text("UPDATE external_source_observations SET superseded_by_id = NULL"))
        await db.execute(text("DELETE FROM external_source_observations"))
        await db.execute(text("DELETE FROM integration_sync_runs"))
        await db.execute(text("DELETE FROM organization_external_references"))
        await db.execute(text("DELETE FROM integration_webhook_events"))
        await db.execute(text("DELETE FROM notification_outbox"))
        await db.execute(
            text(
                "DELETE FROM public_snapshot_items WHERE organization_id NOT IN (:o1, :o2)"
            ),
            {"o1": ORG1_ID, "o2": ORG2_ID},
        )
        await db.execute(
            text("DELETE FROM public_snapshots WHERE organization_id NOT IN (:o1, :o2)"),
            {"o1": ORG1_ID, "o2": ORG2_ID},
        )
        await db.execute(
            text(
                "DELETE FROM source_records WHERE source_type LIKE 'API_%' OR source_type LIKE 'NGO_REF_%' "
                "OR organization_id NOT IN (:o1, :o2)"
            ),
            {"o1": ORG1_ID, "o2": ORG2_ID},
        )
        await db.execute(
            text("DELETE FROM document_versions WHERE document_id != :doc_id"),
            {"doc_id": SEEDED_DOC_ID},
        )
        await db.execute(
            text("DELETE FROM documents WHERE id != :doc_id"),
            {"doc_id": SEEDED_DOC_ID},
        )
        await db.execute(
            text(
                "DELETE FROM organization_memberships WHERE organization_id NOT IN (:o1, :o2)"
            ),
            {"o1": ORG1_ID, "o2": ORG2_ID},
        )
        await db.execute(
            text("DELETE FROM organizations WHERE id NOT IN (:o1, :o2)"),
            {"o1": ORG1_ID, "o2": ORG2_ID},
        )
        await db.execute(
            text(
                "DELETE FROM users WHERE email LIKE '%@p16test.org' OR email LIKE '%@trustsetu360.test'"
            )
        )
        await db.execute(
            text(
                "UPDATE integration_providers SET base_url = NULL, circuit_state = 'closed', "
                "consecutive_failures = 0, circuit_opened_at = NULL WHERE provider_key = 'synthetic_gov_sandbox'"
            )
        )
        await db.commit()
    reset_public_snapshot_cache()


@pytest.fixture(autouse=True)
async def _phase16_clean_state():
    await _purge_phase16_rows()
    yield
    await _purge_phase16_rows()

def _build_synthetic_pdf() -> bytes:
    import io

    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.add_metadata({"/Title": "Phase 16 Synthetic Ministry Sanction Notice"})
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


_SYNTHETIC_PDF_BYTES = _build_synthetic_pdf()
_SYNTHETIC_PDF_SHA256 = hashlib.sha256(_SYNTHETIC_PDF_BYTES).hexdigest()


class _SyntheticContractState:
    def __init__(self, base_url_holder: dict[str, str]) -> None:
        self.fail_mode: str | None = None  # "500" | "slow" | None
        self.grant_observed_amount = "1125000.00"
        self.base_url_holder = base_url_holder


def _make_handler(state: _SyntheticContractState) -> type[http.server.BaseHTTPRequestHandler]:
    class _Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            ext_id = (qs.get("external_id") or ["SYN-ORG-01"])[0]
            now_iso = datetime.now(UTC).isoformat()

            if state.fail_mode == "500":
                self.send_response(500)
                self.end_headers()
                try:
                    self.wfile.write(b'{"error":"synthetic upstream failure"}')
                except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                    pass
                return
            if state.fail_mode == "slow":
                time.sleep(1.2)

            if parsed.path == "/synthetic/health":
                body = json.dumps({"status": "ok", "synthetic": True}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                    pass
                return

            if parsed.path == "/synthetic/doc.pdf":
                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Length", str(len(_SYNTHETIC_PDF_BYTES)))
                self.end_headers()
                self.wfile.write(_SYNTHETIC_PDF_BYTES)
                return

            if parsed.path == "/synthetic/verify_org":
                payload = {
                    "records_received": 1,
                    "org_profiles": [
                        {
                            "external_record_id": f"syn-contract-org-{ext_id}",
                            "external_identifier": ext_id,
                            "legal_name": "Community Water Access Initiative",
                            "registration_type": "synthetic_registry",
                            "registration_status": "SYNTHETIC_ACTIVE",
                            "state": "Maharashtra",
                            "district": "Pune",
                            "observed_at": now_iso,
                            "source_url": "https://ngodarpan.gov.in",
                            "is_synthetic": True,
                        }
                    ],
                }
            elif parsed.path == "/synthetic/fetch_grants":
                payload = {
                    "records_received": 1,
                    "grants": [
                        {
                            "external_record_id": f"syn-contract-grant-{ext_id}",
                            "grant_reference": str(GRANT1_ID),
                            "grant_title": "Clean Drinking Water Grant 2026",
                            "funder_name": "Synthetic Rural Water Ministry",
                            "approved_amount_inr": "1200000.00",
                            "period_start": "2026-01-01",
                            "period_end": "2026-12-31",
                            "observed_at": now_iso,
                            "source_url": "https://pfms.nic.in",
                            "is_synthetic": True,
                        }
                    ],
                }
            elif parsed.path == "/synthetic/fetch_financial_observations":
                payload = {
                    "records_received": 1,
                    "financial_observations": [
                        {
                            "external_record_id": f"syn-contract-fin-{ext_id}",
                            "grant_reference": str(GRANT1_ID),
                            "record_kind": "disbursement_observation",
                            "observed_amount_inr": state.grant_observed_amount,
                            "tranche_reference": "SYN-HTTP-TRANCHE-01",
                            "period_start": "2026-01-01",
                            "period_end": "2026-12-31",
                            "observed_at": now_iso,
                            "source_url": "https://pfms.nic.in",
                            "is_synthetic": True,
                        }
                    ],
                }
            elif parsed.path == "/synthetic/fetch_document":
                payload = {
                    "records_received": 1,
                    "document_notices": [
                        {
                            "external_record_id": f"syn-contract-doc-{ext_id}",
                            "document_title": "Synthetic Ministry Sanction Notice PDF",
                            "document_type": "grant_agreement",
                            "mime_type": "application/pdf",
                            "expected_sha256": _SYNTHETIC_PDF_SHA256,
                            "download_url": f"{state.base_url_holder['url']}/synthetic/doc.pdf",
                            "observed_at": now_iso,
                            "is_synthetic": True,
                        }
                    ],
                }
            else:
                self.send_response(404)
                self.end_headers()
                return

            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return _Handler


@pytest.fixture
def synthetic_http_server():
    holder: dict[str, str] = {"url": ""}
    state = _SyntheticContractState(holder)
    handler_cls = _make_handler(state)

    class _ReusableTCP(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True

    server = _ReusableTCP(("127.0.0.1", 0), handler_cls)
    port = server.server_address[1]
    holder["url"] = f"http://127.0.0.1:{port}"
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        yield holder["url"], state
    finally:
        server.shutdown()
        server.server_close()


async def _login(client: AsyncClient, email: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PW})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    csrf = res.headers.get("x-csrf-token")
    assert csrf
    return csrf


@pytest.mark.asyncio
async def test_phase16_synthetic_e2e_governance_reconciliation_webhooks_and_notifications(
    synthetic_http_server,
    monkeypatch: pytest.MonkeyPatch,
):
    reset_integration_rate_limiter()
    srv_url, srv_state = synthetic_http_server
    webhook_secret = "phase16-test-webhook-signing-secret-32chars!!"
    monkeypatch.setenv("INTEGRATION_WEBHOOK_SIGNING_SECRET", webhook_secret)
    get_settings.cache_clear()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://localhost:8000") as client:
        # 1. Anonymous denied on admin & org integrations
        anon_res = await client.get("/api/v1/admin/integrations/overview")
        assert anon_res.status_code == 401
        anon_org = await client.get(f"/api/v1/organizations/{ORG1_ID}/integrations/references")
        assert anon_org.status_code == 401

        # 2. Platform Admin inspects catalog & fails closed on D-16 govt provider
        admin_csrf = await _login(client, "platform@trustsetu.org")
        ov_res = await client.get("/api/v1/admin/integrations/overview")
        assert ov_res.status_code == 200
        ov_data = ov_res.json()["data"]
        assert ov_data["governance_posture"]["production_government_integrations_go"] is False
        assert ov_data["governance_posture"]["notification_sms_enabled"] is False
        prov_map = {p["provider_key"]: p for p in ov_data["providers"]}
        assert prov_map["ngo_darpan"]["discovery_classification"] == "NO_PUBLIC_API"
        assert prov_map["api_setu"]["discovery_classification"] == "ACCESS_PENDING"
        assert prov_map["pfms"]["discovery_classification"] == "GOVERNMENT_APPROVAL_REQUIRED"
        assert prov_map["synthetic_gov_sandbox"]["is_synthetic"] is True

        # Cannot enable API Setu while D-16 pending
        bad_enable = await client.patch(
            "/api/v1/admin/integrations/providers/api_setu",
            json={"is_enabled": True},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert bad_enable.status_code == 403
        assert bad_enable.json()["error"]["code"] == "INTEGRATION_ACCESS_PENDING"

        # SSRF test: admin cannot point synthetic provider to non-allowlist host
        ssrf_res = await client.patch(
            "/api/v1/admin/integrations/providers/synthetic_gov_sandbox",
            json={"base_url": "http://169.254.169.254/latest"},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert ssrf_res.status_code == 400
        assert ssrf_res.json()["error"]["code"] == "SSRF_POLICY_VIOLATION"

        # Configure synthetic sandbox URL to real ephemeral contract HTTP server
        cfg_res = await client.patch(
            "/api/v1/admin/integrations/providers/synthetic_gov_sandbox",
            json={"base_url": srv_url, "is_enabled": True, "reset_circuit": True, "timeout_ms": 600},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert cfg_res.status_code == 200

        # Admin health check passes against live synthetic HTTP server
        hc_res = await client.post(
            "/api/v1/admin/integrations/providers/synthetic_gov_sandbox/health-check",
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert hc_res.status_code == 200
        assert hc_res.json()["data"]["healthy"] is True

        # Admin cannot inspect NGO1 private observations (Platform Admin != private ledger admin)
        admin_org_deny = await client.get(f"/api/v1/organizations/{ORG1_ID}/integrations/observations")
        assert admin_org_deny.status_code in (403, 404)

        # Admin notification outbox tests: email local_capture works, SMS blocked cleanly
        em_res = await client.post(
            "/api/v1/admin/integrations/notifications/dispatch",
            json={
                "channel_type": "email",
                "recipient": "ops@trustsetu360.local",
                "subject": "Phase 16 Contract Governance Check",
                "event_type": "governance_check",
                "payload_summary": "Verified local capture mode cleanly.",
                "idempotency_key": f"p16-email-{uuid.uuid4()}",
            },
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert em_res.status_code == 201
        assert em_res.json()["data"]["status"] == "captured_local"

        sms_res = await client.post(
            "/api/v1/admin/integrations/notifications/dispatch",
            json={
                "channel_type": "sms",
                "recipient": "+919999900000",
                "subject": "SMS Test",
                "event_type": "sms_check",
                "payload_summary": "Should remain blocked.",
                "idempotency_key": f"p16-sms-{uuid.uuid4()}",
            },
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert sms_res.status_code == 201
        assert sms_res.json()["data"]["status"] == "blocked_disabled"

        # 3. Signed Webhook Verification + Replay Protection (fresh client with no session cookie)
        wh_body = json.dumps({"event": "synthetic_grant_notice", "ref": "SYN-1"}).encode("utf-8")
        wh_ts = datetime.now(UTC).isoformat()
        wh_sig = "v1=" + hmac.new(
            webhook_secret.encode("utf-8"),
            wh_ts.encode("utf-8") + b"." + wh_body,
            hashlib.sha256,
        ).hexdigest()
        deliv_id = f"deliv-{uuid.uuid4()}"

        async with AsyncClient(transport=ASGITransport(app=app), base_url="https://localhost:8000") as wh_client:
            bad_wh = await wh_client.post(
                "/api/v1/admin/integrations/providers/synthetic_gov_sandbox/webhooks/inbound",
                content=wh_body,
                headers={
                    "X-TrustSetu-Signature": "v1=invalid",
                    "X-TrustSetu-Timestamp": wh_ts,
                    "X-TrustSetu-Delivery-Id": deliv_id,
                },
            )
            assert bad_wh.status_code == 401

            good_wh = await wh_client.post(
                "/api/v1/admin/integrations/providers/synthetic_gov_sandbox/webhooks/inbound",
                content=wh_body,
                headers={
                    "X-TrustSetu-Signature": wh_sig,
                    "X-TrustSetu-Timestamp": wh_ts,
                    "X-TrustSetu-Delivery-Id": deliv_id,
                    "X-TrustSetu-Event-Type": "synthetic_grant_notice",
                },
            )
            assert good_wh.status_code == 200
            assert good_wh.json()["data"]["signature_verified"] is True

            replay_wh = await wh_client.post(
                "/api/v1/admin/integrations/providers/synthetic_gov_sandbox/webhooks/inbound",
                content=wh_body,
                headers={
                    "X-TrustSetu-Signature": wh_sig,
                    "X-TrustSetu-Timestamp": wh_ts,
                    "X-TrustSetu-Delivery-Id": deliv_id,
                },
            )
            assert replay_wh.status_code == 409
            assert replay_wh.json()["error"]["code"] == "WEBHOOK_REPLAY_DETECTED"

        # 4. NGO Admin logs in, blocked from admin integrations, denied on NGO2
        await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": admin_csrf})
        ngo_csrf = await _login(client, "admin@communitywater.org")
        assert (await client.get("/api/v1/admin/integrations/overview")).status_code == 403
        assert (await client.get(f"/api/v1/organizations/{ORG2_ID}/integrations/observations")).status_code == 404

        # Check pre-sync authoritative Grant1 receipt sum so we prove ledger NEVER changes
        async with AsyncSessionLocal() as db:
            pre_grant = (await db.execute(select(Grant).where(Grant.id == GRANT1_ID))).scalar_one()
            pre_receipts = (
                await db.execute(select(FundingReceipt).where(FundingReceipt.grant_id == GRANT1_ID))
            ).scalars().all()
            pre_award = pre_grant.award_amount
            pre_receipt_sum = sum((r.amount for r in pre_receipts), Decimal("0.00"))

        # Register external ref (if not already present)
        ext_id = f"SYN-DARPAN-{str(uuid.uuid4())[:6]}"
        ref_res = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/integrations/references",
            json={
                "provider_key": "synthetic_gov_sandbox",
                "external_identifier": ext_id,
                "external_entity_name": "Community Water Access Initiative",
                "grant_consent": True,
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert ref_res.status_code == 201

        # Confirm fail-closed govt sync for NGO Darpan
        darpan_sync = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/integrations/sync",
            json={
                "provider_key": "ngo_darpan",
                "operation": "verify_org",
                "idempotency_key": f"sync-fail-darpan-{uuid.uuid4()}",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert darpan_sync.status_code == 403

        # Sync 1: verify_org via real local HTTP synthetic contract server
        s_org = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/integrations/sync",
            json={
                "provider_key": "synthetic_gov_sandbox",
                "operation": "verify_org",
                "idempotency_key": f"e2e-org-{uuid.uuid4()}",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert s_org.status_code == 200
        assert s_org.json()["data"]["status"] == "succeeded"
        assert s_org.json()["data"]["records_persisted"] == 1

        # Sync 2: fetch_financial_observations (1125000.00 vs 1000000.00 -> amount_mismatch 125000.00!)
        fin_idem = f"e2e-fin-{uuid.uuid4()}"
        s_fin = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/integrations/sync",
            json={
                "provider_key": "synthetic_gov_sandbox",
                "operation": "fetch_financial_observations",
                "idempotency_key": fin_idem,
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert s_fin.status_code == 200
        assert s_fin.json()["data"]["discrepancies_detected"] == 1

        # Repeat with SAME idempotency_key -> zero duplicate records persisted!
        s_fin_dup = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/integrations/sync",
            json={
                "provider_key": "synthetic_gov_sandbox",
                "operation": "fetch_financial_observations",
                "idempotency_key": fin_idem,
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert s_fin_dup.status_code == 200
        assert s_fin_dup.json()["data"]["id"] == s_fin.json()["data"]["id"]

        # Update contract server observed amount & re-sync -> supersedes prior observation cleanly!
        srv_state.grant_observed_amount = "1000000.00"
        s_fin2 = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/integrations/sync",
            json={
                "provider_key": "synthetic_gov_sandbox",
                "operation": "fetch_financial_observations",
                "idempotency_key": f"e2e-fin2-{uuid.uuid4()}",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert s_fin2.status_code == 200
        assert s_fin2.json()["data"]["discrepancies_detected"] == 0

        # Sync 3: fetch_document (downloads PDF from contract server, verifies SHA-256 & stores privately in MinIO)
        s_doc = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/integrations/sync",
            json={
                "provider_key": "synthetic_gov_sandbox",
                "operation": "fetch_document",
                "idempotency_key": f"e2e-doc-{uuid.uuid4()}",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert s_doc.status_code == 200
        assert s_doc.json()["data"]["records_persisted"] == 1

        # Verify authoritative Grant & FundingReceipt totals are COMPLETELY UNCHANGED!
        async with AsyncSessionLocal() as db:
            post_grant = (await db.execute(select(Grant).where(Grant.id == GRANT1_ID))).scalar_one()
            post_receipts = (
                await db.execute(select(FundingReceipt).where(FundingReceipt.grant_id == GRANT1_ID))
            ).scalars().all()
            assert post_grant.award_amount == pre_award
            assert sum((r.amount for r in post_receipts), Decimal("0.00")) == pre_receipt_sum

        # Inspect observations & verify mismatch + supersession + matched history + no storage_key leak
        obs_res = await client.get(f"/api/v1/organizations/{ORG1_ID}/integrations/observations")
        assert obs_res.status_code == 200
        obs_list = obs_res.json()["data"]
        assert "storage_key" not in json.dumps(obs_list)
        fin_obs = [o for o in obs_list if o["record_kind"] == "disbursement_observation"]
        assert len(fin_obs) >= 2
        mismatches = [o for o in fin_obs if o["reconciliation_status"] == "amount_mismatch"]
        assert len(mismatches) >= 1
        assert mismatches[0]["variance_amount_inr"] == "125000.00"
        assert mismatches[0]["superseded_by_id"] is not None  # Older observation was cleanly superseded!
        latest_match = [o for o in fin_obs if o["reconciliation_status"] == "matched"][0]
        assert latest_match["source_status"] == "API_RETRIEVED"
        assert latest_match["is_synthetic"] is True

        # Verify private document version created & downloadable without storage_key leak
        doc_obs = [o for o in obs_list if o["record_kind"] == "document_notice"][0]
        assert doc_obs["document_version_id"] is not None
        async with AsyncSessionLocal() as db:
            dv = (
                await db.execute(
                    select(DocumentVersion).where(DocumentVersion.id == uuid.UUID(doc_obs["document_version_id"]))
                )
            ).scalar_one()
            assert dv.sha256_checksum == _SYNTHETIC_PDF_SHA256

        # 5. Reviewer inspects & confirms human review + builds disclosure check
        await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": ngo_csrf})
        rev_csrf = await _login(client, "reviewer@audit.gov.in")
        rev_obs_res = await client.get(f"/api/v1/organizations/{ORG1_ID}/integrations/observations")
        assert rev_obs_res.status_code == 200
        review_action = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/integrations/observations/{mismatches[0]['id']}/review",
            json={
                "human_review_status": "acknowledged",
                "review_notes": "Initial external tranche figure differed by 125000.00; subsequent sync matched.",
            },
            headers={"X-CSRF-Token": rev_csrf},
        )
        assert review_action.status_code == 200
        assert review_action.json()["data"]["human_review_status"] == "acknowledged"

        # Check public JANVISHWAS and AskJANVISHWAS do NOT leak private external observations directly
        pub_before = await client.get(f"/api/v1/public/ngos/{ORG1_ID}")
        assert pub_before.status_code == 200
        assert "SYN-HTTP-TRANCHE-01" not in pub_before.text
        assert "storage_key" not in pub_before.text

        # 6. Timeout & Circuit Breaker Trip -> Open -> Reset test
        await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": rev_csrf})
        ngo_csrf2 = await _login(client, "admin@communitywater.org")
        srv_state.fail_mode = "500"
        for i in range(3):
            fail_r = await client.post(
                f"/api/v1/organizations/{ORG1_ID}/integrations/sync",
                json={
                    "provider_key": "synthetic_gov_sandbox",
                    "operation": "verify_org",
                    "idempotency_key": f"e2e-fail-{i}-{uuid.uuid4()}",
                },
                headers={"X-CSRF-Token": ngo_csrf2},
            )
            assert fail_r.status_code in (502, 503)

        # Next call MUST fail fast with CIRCUIT_BREAKER_OPEN (no network call)
        cb_open = await client.post(
            f"/api/v1/organizations/{ORG1_ID}/integrations/sync",
            json={
                "provider_key": "synthetic_gov_sandbox",
                "operation": "verify_org",
                "idempotency_key": f"e2e-cb-open-{uuid.uuid4()}",
            },
            headers={"X-CSRF-Token": ngo_csrf2},
        )
        assert cb_open.status_code == 503
        assert cb_open.json()["error"]["code"] == "CIRCUIT_BREAKER_OPEN"

        # Cleanup synthetic test URL & reset circuit cleanly so seeded DB stays clean
        srv_state.fail_mode = None
        await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": ngo_csrf2})
        admin_csrf2 = await _login(client, "platform@trustsetu.org")
        await client.patch(
            "/api/v1/admin/integrations/providers/synthetic_gov_sandbox",
            json={"base_url": "", "reset_circuit": True, "timeout_ms": 5000, "is_enabled": True},
            headers={"X-CSRF-Token": admin_csrf2},
        )
        await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": admin_csrf2})

    # Verify Prometheus metrics endpoint format without secrets
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://localhost:8000") as client:
        a_csrf = await _login(client, "platform@trustsetu.org")
        metrics_res = await client.get("/api/v1/admin/integrations/metrics")
        assert metrics_res.status_code == 200
        assert "trustsetu_integration_sync_total" in metrics_res.text
        assert webhook_secret not in metrics_res.text
        await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": a_csrf})


@pytest.mark.asyncio
async def test_phase16_disclosure_janvishwas_askjanvishwas_and_timeout(
    synthetic_http_server,
):
    """
    Verify:
    - Slow upstream triggers bounded HTTP timeout (504 EXTERNAL_PROVIDER_TIMEOUT).
    - API_RETRIEVED source provenance flows cleanly through Disclosure Draft ->
      Moderator Approval -> Public JANVISHWAS Snapshot -> AskJANVISHWAS retrieval ->
      NotificationOutbox `disclosure_published` capture -> Retraction cleanup.
    """
    reset_integration_rate_limiter()
    srv_url, srv_state = synthetic_http_server
    test_org_id = uuid.uuid4()
    test_admin_id = uuid.uuid4()
    test_email = f"p16-ngo-{str(test_org_id)[:8]}@p16test.org"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://localhost:8000") as client:
        # 1. Timeout enforcement test against slow synthetic server
        admin_csrf = await _login(client, "platform@trustsetu.org")
        await client.patch(
            "/api/v1/admin/integrations/providers/synthetic_gov_sandbox",
            json={"base_url": srv_url, "is_enabled": True, "reset_circuit": True, "timeout_ms": 250},
            headers={"X-CSRF-Token": admin_csrf},
        )
        srv_state.fail_mode = "slow"
        hc_slow = await client.post(
            "/api/v1/admin/integrations/providers/synthetic_gov_sandbox/health-check",
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert hc_slow.status_code == 504
        assert hc_slow.json()["error"]["code"] == "EXTERNAL_PROVIDER_TIMEOUT"
        srv_state.fail_mode = None
        await client.patch(
            "/api/v1/admin/integrations/providers/synthetic_gov_sandbox",
            json={"base_url": "", "reset_circuit": True, "timeout_ms": 5000, "is_enabled": True},
            headers={"X-CSRF-Token": admin_csrf},
        )
        await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    # 2. Seed an isolated temporary NGO + Admin user cleanly in PostgreSQL for disclosure publication test
    from trustsetu.core.security import hash_password
    from trustsetu.models.identity import Organization, OrganizationMembership, User

    now = datetime.now(UTC)
    pw_hash = hash_password(DEMO_PW)
    async with AsyncSessionLocal() as db:
        db.add(
            User(
                id=test_admin_id,
                email=test_email,
                display_name="Phase 16 Test NGO Admin",
                password_hash=pw_hash,
                status="active",
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()
        db.add(
            Organization(
                id=test_org_id,
                name="Narmada Basin Transparency Collective",
                organization_type="Trust",
                registration_reference="MP/2026/0998877",
                state="Madhya Pradesh",
                district="Indore",
                sector="Environment",
                description="Isolated synthetic organization for Phase 16 provenance publication E2E.",
                contact_email=test_email,
                profile_status="submitted",
                created_by=test_admin_id,
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()
        db.add(
            OrganizationMembership(
                id=uuid.uuid4(),
                organization_id=test_org_id,
                user_id=test_admin_id,
                role="NGO_ADMIN",
                invitation_status="active",
                created_at=now,
            )
        )
        await db.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://localhost:8000") as client:
        ngo_csrf = await _login(client, test_email)
        # Register external ref & sync offline deterministic synthetic fixture (no base_url)
        ref_r = await client.post(
            f"/api/v1/organizations/{test_org_id}/integrations/references",
            json={
                "provider_key": "synthetic_gov_sandbox",
                "external_identifier": "MP/2026/0998877",
                "external_entity_name": "Narmada Basin Transparency Collective",
                "grant_consent": True,
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert ref_r.status_code == 201

        sync_r = await client.post(
            f"/api/v1/organizations/{test_org_id}/integrations/sync",
            json={
                "provider_key": "synthetic_gov_sandbox",
                "operation": "verify_org",
                "idempotency_key": f"p16-pub-sync-{uuid.uuid4()}",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert sync_r.status_code == 200

        obs_r = await client.get(f"/api/v1/organizations/{test_org_id}/integrations/observations")
        assert obs_r.status_code == 200
        api_source_id = obs_r.json()["data"][0]["source_record_id"]

        # Create Disclosure Draft + add registration item backed by API_RETRIEVED SourceRecord + submit
        draft_r = await client.post(
            f"/api/v1/organizations/{test_org_id}/disclosures",
            json={
                "public_name": "Narmada Basin Transparency Collective",
                "public_description": "Verified synthetic provenance disclosure.",
                "reporting_period_start": "2026-04-01",
                "reporting_period_end": "2027-03-31",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert draft_r.status_code == 201
        snap_id = draft_r.json()["data"]["id"]

        item_r = await client.post(
            f"/api/v1/organizations/{test_org_id}/disclosures/{snap_id}/items",
            json={
                "item_type": "registration_reference",
                "label": "Synthetic Registry ID",
                "text_value": "MP/2026/0998877 (Synthetic Test Provenance)",
                "source_record_id": api_source_id,
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert item_r.status_code == 201

        sub_r = await client.post(
            f"/api/v1/organizations/{test_org_id}/disclosures/{snap_id}/submit",
            json={},
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert sub_r.status_code == 200
        await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": ngo_csrf})

        # Moderator approves -> triggers NotificationOutbox & makes profile live in JANVISHWAS + AskJANVISHWAS
        mod_csrf = await _login(client, "moderator@janvishwas.org")
        app_r = await client.post(
            f"/api/v1/moderation/disclosures/{snap_id}/approve",
            json={},
            headers={"X-CSRF-Token": mod_csrf},
        )
        assert app_r.status_code == 200

        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="https://localhost:8000") as pub_client:
                pub_r = await pub_client.get(f"/api/v1/public/ngos/{test_org_id}")
                assert pub_r.status_code == 200
                pub_data = pub_r.json()["data"]
                assert any(s["source_status"] == "API_RETRIEVED" for s in pub_data["sources"])

                # AskJANVISHWAS citizen Q&A grounded retrieval finds the published NGO & cites it
                ask_r = await pub_client.post(
                    f"/api/v1/public/ngos/{test_org_id}/questions",
                    json={"question": "What registration references and source statuses are disclosed?"},
                )
                assert ask_r.status_code == 200
                ask_data = ask_r.json()["data"]
                assert ask_data["status"] == "answered"
                assert len(ask_data["citations"]) >= 1

            # Verify NotificationOutbox captured `disclosure_published` in DB
            async with AsyncSessionLocal() as db:
                await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
                notifs = (
                    await db.execute(
                        select(NotificationOutbox).where(
                            NotificationOutbox.organization_id == test_org_id,
                            NotificationOutbox.event_type == "disclosure_published",
                        )
                    )
                ).scalars().all()
                assert len(notifs) == 1
                assert notifs[0].status == "captured_local"
        finally:
            # Always clean up public surface by retracting the temporary test snapshot cleanly
            ret_r = await client.post(
                f"/api/v1/moderation/disclosures/{snap_id}/retract",
                json={"reason": "Phase 16 automated test cleanup retraction.", "confirm": True},
                headers={"X-CSRF-Token": mod_csrf},
            )
            assert ret_r.status_code == 200
            assert (await client.get(f"/api/v1/public/ngos/{test_org_id}")).status_code == 404
            await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": mod_csrf})
