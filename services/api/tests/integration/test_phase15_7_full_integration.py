"""
Phase 15.7 Full-Stack Integration Tests (Live PostgreSQL + MinIO + FastAPI + MLOps).

Verifies:
- AI Operations & Governance API (/admin/ai-ops/*) RBAC, capability policy matrix,
  SHA-256 verification, transactional rollback + PostgreSQL ml_model_events immutability trigger
- Live MinIOArtifactStore S3 upload, download, SHA-256 verification & tamper rejection
- Approved P1 Project Milestones (0014) CRUD, RLS, provenance, and reviewer read-only scope
- Approved P1 Reporting & CSV/JSON Exports (Grant, Project, Review Case) with formula-injection safety
- Full End-to-End Business + AI + Failure + Negative Authorization + Golden Financial Matrix
"""
from __future__ import annotations

import os
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.security import hash_password
from trustsetu.main import app
from trustsetu.models.ai_registry import MlModelVersion
from trustsetu.models.evidence import SourceRecord
from trustsetu.models.identity import Organization, OrganizationMembership, User
from trustsetu.models.review_publication import ReviewCase
from trustsetu.modules.ai_governance.policy import assert_capability_allowed
from trustsetu.modules.ai_governance.telemetry import get_ai_telemetry
from trustsetu.modules.askjanvishwas.index_manager import get_askjanvishwas_index_manager
from trustsetu.modules.askjanvishwas.service import reset_ask_rate_limiter
from trustsetu.modules.disclosures import router as disclosure_router
from trustsetu.modules.disclosures.cache_invalidation import reset_public_snapshot_cache
from trustsetu.modules.explainmyalert.service import reset_explain_rate_limiter
from trustsetu.modules.janvishwas.service import reset_public_rate_limiters
from trustsetu.modules.proofextract.service import reset_extraction_rate_limiter
from trustsetu.modules.reconciliation.router import reset_rate_limiter as reset_recon_limiter

ORG1_ID = "11111111-1111-1111-1111-111111111111"
ORG2_ID = "22222222-2222-2222-2222-222222222222"
GRANT1_ID = "aaaaaaaa-1111-aaaa-aaaa-aaaaaaaaaaaa"
PROJECT1_ID = "c1111111-1111-1111-1111-111111111111"

SEEDED_NGO_ADMIN_EMAIL = "admin@communitywater.org"
SEEDED_NGO_FINANCE_EMAIL = "finance@communitywater.org"
SEEDED_REVIEWER_EMAIL = "reviewer@audit.gov.in"
SEEDED_MODERATOR_EMAIL = "moderator@janvishwas.org"
SEEDED_PLATFORM_ADMIN_EMAIL = "platform@trustsetu.org"


async def _login(email: str, password: str = "DemoPassword123!") -> tuple[AsyncClient, str]:
    client = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.text}"
    cookie = resp.cookies.get("ts360_session")
    assert cookie
    client.cookies.set("ts360_session", cookie)
    csrf = resp.headers.get("X-CSRF-Token") or resp.headers.get("x-csrf-token") or ""
    return client, csrf


@pytest.mark.asyncio
async def test_phase15_7_ai_ops_governance_rbac_and_transactional_rollback() -> None:
    """Verify /admin/ai-ops/* authorization, SHA-256 verify, rollback, and ml_model_events trigger."""
    get_ai_telemetry().reset()
    anon = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    r_anon = await anon.get("/api/v1/admin/ai-ops/overview")
    await anon.aclose()
    assert r_anon.status_code == 401

    ngo_c, _ = await _login(SEEDED_NGO_ADMIN_EMAIL)
    r_ngo = await ngo_c.get("/api/v1/admin/ai-ops/overview")
    await ngo_c.aclose()
    assert r_ngo.status_code == 403

    rev_c, _ = await _login(SEEDED_REVIEWER_EMAIL)
    r_rev = await rev_c.get("/api/v1/admin/ai-ops/overview")
    await rev_c.aclose()
    assert r_rev.status_code == 403

    mod_c, _ = await _login(SEEDED_MODERATOR_EMAIL)
    r_mod = await mod_c.get("/api/v1/admin/ai-ops/overview")
    await mod_c.aclose()
    assert r_mod.status_code == 403

    admin_c, admin_csrf = await _login(SEEDED_PLATFORM_ADMIN_EMAIL)
    temp_ver = f"15.5.0-test-{uuid.uuid4().hex[:6]}"
    try:
        ov = await admin_c.get("/api/v1/admin/ai-ops/overview")
        assert ov.status_code == 200
        body = ov.json()["data"]
        assert body["production_ai_verdict"] == "NO-GO"
        assert body["registry_persistence"] == "postgresql"
        assert body["safety_posture"]["ai_provider"] == "disabled"
        assert body["safety_posture"]["auto_retrain_enabled"] is False
        assert body["safety_posture"]["auto_promote_enabled"] is False
        assert len(body["capabilities"]) == 10
        assert len(body["models"]) >= 4

        # Verify SHA-256 for seeded anomalylab_iforest 15.5.0
        vr = await admin_c.post(
            "/api/v1/admin/ai-ops/models/anomalylab_iforest/verify",
            json={"version": "15.5.0"},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert vr.status_code == 200
        assert vr.json()["data"]["valid"] is True

        # Insert a temporary test version to verify transactional rollback + trigger immutability
        async with AsyncSessionLocal() as db:
            now = datetime.now(UTC)
            db.add(
                MlModelVersion(
                    id=uuid.uuid4(),
                    model_id="anomalylab_iforest",
                    version=temp_ver,
                    metadata_json={
                        "model_id": "anomalylab_iforest",
                        "version": temp_ver,
                        "capability": "anomalylab",
                        "framework": "scikit-learn",
                        "manifest_path": "ml/artifacts/anomalylab/exp_15_5_001/manifest.json",
                        "feature_schema_version": "15.5.0",
                        "rollback_target": "15.5.0",
                        "lifecycle_state": "STAGING_APPROVED",
                        "production_deployment_allowed": False,
                    },
                )
            )
            await db.commit()

        rb = await admin_c.post(
            "/api/v1/admin/ai-ops/models/anomalylab_iforest/rollback",
            json={
                "from_version": temp_ver,
                "to_version": "15.5.0",
                "reason": "Phase 15.7 automated rollback drill",
                "revoke_from_version": True,
            },
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert rb.status_code == 200
        assert rb.json()["data"]["from_version_state"] == "REVOKED"

        # Rolling back to a REVOKED version must be denied (409)
        rb_revoked = await admin_c.post(
            "/api/v1/admin/ai-ops/models/anomalylab_iforest/rollback",
            json={
                "from_version": "15.5.0",
                "to_version": temp_ver,
                "reason": "Must fail",
            },
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert rb_revoked.status_code == 409

        # PostgreSQL append-only trigger check on ml_model_events
        async with AsyncSessionLocal() as db:
            with pytest.raises(DBAPIError):
                await db.execute(
                    text("DELETE FROM ml_model_events WHERE version = :v"),
                    {"v": temp_ver},
                )
                await db.commit()
            await db.rollback()

        # Export bounded-cardinality Prometheus metrics
        prom = await admin_c.get("/api/v1/admin/ai-ops/metrics")
        assert prom.status_code == 200
        assert "trustsetu_ai_" in prom.text or "prometheus_client" in prom.text
        assert ORG1_ID not in prom.text
    finally:
        # Clean up temporary model rows cleanly as migration owner for test hygiene
        async with AsyncSessionLocal() as db:
            await db.execute(
                text("ALTER TABLE ml_model_events DISABLE TRIGGER ml_events_immutable")
            )
            await db.execute(
                text("DELETE FROM ml_model_events WHERE version = :v"), {"v": temp_ver}
            )
            await db.execute(
                text("DELETE FROM ml_model_versions WHERE version = :v"), {"v": temp_ver}
            )
            await db.execute(
                text("ALTER TABLE ml_model_events ENABLE TRIGGER ml_events_immutable")
            )
            await db.commit()
        await admin_c.aclose()


@pytest.mark.asyncio
async def test_phase15_7_p1_milestones_and_csv_json_exports() -> None:
    """Verify P1 Project Milestones (0014), Reporting CSV/JSON Exports, golden INR values, and auth bounds."""
    fin_c, fin_csrf = await _login(SEEDED_NGO_FINANCE_EMAIL)
    rev_c, _ = await _login(SEEDED_REVIEWER_EMAIL)
    created_ms_id: str | None = None

    try:
        # 1. Create milestone with formula-injection payload in description to verify CSV escaping
        ms_resp = await fin_c.post(
            f"/api/v1/organizations/{ORG1_ID}/projects/{PROJECT1_ID}/milestones",
            json={
                "title": "Check-dam civil completion",
                "description": "=CMD|'/C calc'!A0",
                "planned_date": "2026-06-30",
                "status": "in_progress",
                "progress_percent": 65,
                "progress_source_status": "NGO_SUBMITTED",
            },
            headers={"X-CSRF-Token": fin_csrf},
        )
        assert ms_resp.status_code == 201, ms_resp.text
        created_ms = ms_resp.json()["data"]
        created_ms_id = created_ms["id"]
        assert created_ms["progress_source_status"] == "NGO_SUBMITTED"
        assert created_ms["progress_percent"] == 65

        # Scoped reviewer can read milestones, cannot mutate (403)
        ms_rev_get = await rev_c.get(
            f"/api/v1/organizations/{ORG1_ID}/projects/{PROJECT1_ID}/milestones"
        )
        assert ms_rev_get.status_code == 200
        assert any(m["id"] == created_ms_id for m in ms_rev_get.json()["data"])

        # Cross-org NGO B concealed (404/403)
        ms_cross = await fin_c.get(
            f"/api/v1/organizations/{ORG2_ID}/projects/{PROJECT1_ID}/milestones"
        )
        assert ms_cross.status_code in (403, 404)

        # 2. Export Grant Summary JSON & CSV -> Golden INR values exact + formula escaped
        g_json = await fin_c.get(
            f"/api/v1/organizations/{ORG1_ID}/grants/{GRANT1_ID}/export?format=json"
        )
        assert g_json.status_code == 200
        g_data = g_json.json()["data"]
        assert "not an official government-certified document" in g_data["disclaimer"]
        fs = g_data["financial_summary"]
        assert fs["award_amount"] == "1200000.00"
        assert fs["funds_received"] == "1000000.00"
        assert fs["recognized_expenditure"] == "760000.00"
        assert fs["remaining_award"] == "440000.00"
        assert fs["remaining_received_funds"] == "240000.00"
        assert fs["undisbursed_award"] == "200000.00"

        p_csv = await fin_c.get(
            f"/api/v1/organizations/{ORG1_ID}/projects/{PROJECT1_ID}/export?format=csv"
        )
        assert p_csv.status_code == 200
        assert "text/csv" in p_csv.headers["content-type"]
        csv_text = p_csv.text
        assert "'=CMD" in csv_text  # spreadsheet formula neutralized

        # Reviewer Case Export
        async with AsyncSessionLocal() as db:
            case_row = (
                await db.execute(select(ReviewCase).limit(1))
            ).scalar_one_or_none()
        if case_row is not None:
            rc_csv = await rev_c.get(f"/api/v1/review/cases/{case_row.id}/export?format=csv")
            assert rc_csv.status_code == 200
            assert "CASE_HEADER" in rc_csv.text
            # NGO Finance cannot access reviewer case export
            rc_ngo = await fin_c.get(f"/api/v1/review/cases/{case_row.id}/export?format=csv")
            assert rc_ngo.status_code == 403
    finally:
        if created_ms_id:
            async with AsyncSessionLocal() as db:
                await db.execute(
                    text("DELETE FROM project_milestones WHERE id = :mid"),
                    {"mid": uuid.UUID(created_ms_id)},
                )
                await db.commit()
        await fin_c.aclose()
        await rev_c.aclose()


def test_phase15_7_live_minio_artifact_store_roundtrip(tmp_path: Path) -> None:
    """Test MinIOArtifactStore directly against live MinIO container (`http://localhost:9000`)."""
    ml_src = Path(__file__).resolve().parents[4] / "ml" / "src"
    if str(ml_src) not in sys.path:
        sys.path.insert(0, str(ml_src))

    from ml.mlops.artifact_store import ArtifactIntegrityError, MinIOArtifactStore

    settings = get_settings()
    endpoint = settings.STORAGE_ENDPOINT.replace("http://minio:", "http://localhost:")
    store = MinIOArtifactStore(
        endpoint_url=endpoint,
        access_key=settings.STORAGE_ACCESS_KEY_ID,
        secret_key=settings.STORAGE_SECRET_ACCESS_KEY,
        bucket=settings.STORAGE_BUCKET,
        prefix="mlops_phase15_7_test",
    )
    sample = tmp_path / "live_test_model.onnx"
    payload = b"LIVE_MINIO_PHASE15_7_SYNTHETIC_ONNX_" + uuid.uuid4().hex.encode("utf-8")
    sample.write_bytes(payload)

    ver = uuid.uuid4().hex[:8]
    ref = store.put_file(model_id="phase15_7_live_test", version=ver, source_path=sample)
    assert ref.storage_backend == "minio_private"

    downloaded = store.get_verified_bytes(
        model_id="phase15_7_live_test",
        version=ver,
        filename=sample.name,
        expected_sha256=ref.sha256,
    )
    assert downloaded == payload

    with pytest.raises(ArtifactIntegrityError):
        store.get_verified_bytes(
            model_id="phase15_7_live_test",
            version=ver,
            filename=sample.name,
            expected_sha256="0" * 64,
        )

    # Clean up test object
    store._client.delete_object(
        Bucket=settings.STORAGE_BUCKET,
        Key=store._object_key("phase15_7_live_test", ver, sample.name),
    )


@pytest.mark.asyncio
async def test_phase15_7_core_finance_operational_when_ai_disabled() -> None:
    """Confirm core financial operations remain healthy even when every AI feature flag is disabled."""
    fin_c, _ = await _login(SEEDED_NGO_FINANCE_EMAIL)
    try:
        with patch.dict(
            os.environ,
            {
                "PROOFEXTRACT_ENABLED": "false",
                "EXPLAINMYALERT_ENABLED": "false",
                "ASKJANVISHWAS_ENABLED": "false",
                "AI_PROVIDER": "disabled",
            },
        ):
            get_settings.cache_clear()
            g = await fin_c.get(f"/api/v1/organizations/{ORG1_ID}/grants/{GRANT1_ID}")
            assert g.status_code == 200
            fs = g.json()["data"]["financial_summary"]
            assert fs["award_amount"] == "1200000.00"
            assert fs["recognized_expenditure"] == "760000.00"
    finally:
        get_settings.cache_clear()
        await fin_c.aclose()


@pytest.mark.asyncio
async def test_phase15_7_failure_handling_and_manual_fallback() -> None:
    """
    Verify Step 19 AI failure resilience:
    - ProofExtract disabled (503) still leaves manual expenditure draft entry functional
    - ExplainMyAlert disabled (503) still leaves GrantTrace reconciliations functional
    - AskJANVISHWAS missing org snapshot returns 404 & unsafe/private query abstains cleanly
    - AnomalyLab offline capability stays blocked (503) inside online API runtime
    """
    reset_extraction_rate_limiter()
    reset_explain_rate_limiter()
    reset_ask_rate_limiter()
    fin_c, fin_csrf = await _login(SEEDED_NGO_FINANCE_EMAIL)
    anon_c = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    created_draft_id: str | None = None

    try:
        # 1. ProofExtract unavailable (503) -> manual expenditure draft creation still succeeds cleanly
        with patch.dict(os.environ, {"PROOFEXTRACT_ENABLED": "false"}):
            get_settings.cache_clear()
            r_ext_off = await fin_c.post(
                f"/api/v1/organizations/{ORG1_ID}/documents/{uuid.uuid4()}/versions/{uuid.uuid4()}/extractions",
                json={},
                headers={"X-CSRF-Token": fin_csrf},
            )
            assert r_ext_off.status_code == 503
            assert r_ext_off.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"

            manual_draft = await fin_c.post(
                f"/api/v1/organizations/{ORG1_ID}/expenditures",
                json={
                    "grant_id": GRANT1_ID,
                    "project_id": PROJECT1_ID,
                    "transaction_reference": f"MAN-FALLBACK-{uuid.uuid4().hex[:6]}",
                    "expense_date": "2026-11-22",
                    "description": "Manual draft continues cleanly when ProofExtract is unavailable",
                    "category": "Field Operations",
                    "amount": "1500.00",
                    "currency": "INR",
                    "status": "draft",
                },
                headers={"X-CSRF-Token": fin_csrf},
            )
            assert manual_draft.status_code == 201, manual_draft.text
            created_draft_id = manual_draft.json()["data"]["id"]
            assert manual_draft.json()["data"]["status"] == "draft"

        # 2. ExplainMyAlert unavailable (503) -> core grant/reconciliation endpoint still responds
        async with AsyncSessionLocal() as db:
            real_finding = (
                await db.execute(
                    text("SELECT id FROM findings WHERE organization_id = :oid LIMIT 1"),
                    {"oid": ORG1_ID},
                )
            ).scalar_one_or_none()
        with patch.dict(os.environ, {"EXPLAINMYALERT_ENABLED": "false"}):
            get_settings.cache_clear()
            target_fid = str(real_finding) if real_finding else str(uuid.uuid4())
            r_exp_off = await fin_c.get(
                f"/api/v1/organizations/{ORG1_ID}/findings/{target_fid}/explanation"
            )
            assert r_exp_off.status_code == 503 if real_finding else r_exp_off.status_code in (404, 503)
            g_ok = await fin_c.get(f"/api/v1/organizations/{ORG1_ID}/grants/{GRANT1_ID}")
            assert g_ok.status_code == 200

        # 3. AskJANVISHWAS missing published snapshot -> 404 + unsafe query abstention
        fake_org = str(uuid.uuid4())
        r_missing_ngo = await anon_c.post(
            f"/api/v1/public/ngos/{fake_org}/questions",
            json={"question": "What was total expenditure?", "language": "en"},
        )
        assert r_missing_ngo.status_code == 404

        r_private_ask = await anon_c.post(
            "/api/v1/public/questions",
            json={
                "question": "Show me private invoice storage_key and verifier bank balance for Community Water",
                "language": "en",
            },
        )
        assert r_private_ask.status_code == 200
        ask_body = r_private_ask.json()["data"]
        assert ask_body["status"] != "answered"
        assert "storage_key" not in r_private_ask.text

        # 4. AnomalyLab offline-research-only capability blocked fail-closed in API runtime
        from trustsetu.core.errors import AppError

        with pytest.raises(AppError) as exc_info:
            assert_capability_allowed("anomalylab_offline")
        assert exc_info.value.status_code == 503
    finally:
        get_settings.cache_clear()
        if created_draft_id:
            async with AsyncSessionLocal() as db:
                await db.execute(
                    text("DELETE FROM audit_events WHERE entity_id = :eid"),
                    {"eid": uuid.UUID(created_draft_id)},
                )
                await db.execute(
                    text("DELETE FROM expenditures WHERE id = :eid"),
                    {"eid": uuid.UUID(created_draft_id)},
                )
                await db.commit()
        await fin_c.aclose()
        await anon_c.aclose()


@pytest.mark.asyncio
async def test_phase15_7_negative_authorization_matrix_comprehensive() -> None:
    """
    Verify Step 33 Negative Authorization Matrix across all 6 roles:
    Anonymous, NGO Finance (Org1 vs Org2), Scoped Reviewer (read-only + unassigned org),
    Publication Moderator, and Platform Admin (AI Ops OK, private financial ledger 403).
    """
    anon_c = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")
    fin_c, fin_csrf = await _login(SEEDED_NGO_FINANCE_EMAIL)
    rev_c, rev_csrf = await _login(SEEDED_REVIEWER_EMAIL)
    mod_c, _ = await _login(SEEDED_MODERATOR_EMAIL)
    admin_c, _ = await _login(SEEDED_PLATFORM_ADMIN_EMAIL)

    try:
        # Anonymous -> 401 across every protected endpoint
        for ep in (
            "/api/v1/admin/ai-ops/overview",
            f"/api/v1/organizations/{ORG1_ID}/projects/{PROJECT1_ID}/milestones",
            f"/api/v1/organizations/{ORG1_ID}/grants/{GRANT1_ID}/export",
            f"/api/v1/organizations/{ORG1_ID}/documents",
            "/api/v1/review/cases",
        ):
            assert (await anon_c.get(ep)).status_code == 401

        # NGO Finance -> cannot cross into Org2, reviewer cases, moderator queue, or AI Ops
        assert (await fin_c.get(f"/api/v1/organizations/{ORG2_ID}/grants")).status_code in (403, 404)
        assert (await fin_c.get(f"/api/v1/organizations/{ORG2_ID}/grants/{GRANT1_ID}/export")).status_code in (403, 404)
        assert (await fin_c.get("/api/v1/review/cases")).status_code == 403
        assert (await fin_c.get("/api/v1/moderation/disclosures")).status_code == 403
        assert (await fin_c.get("/api/v1/admin/ai-ops/overview")).status_code == 403

        # Scoped Reviewer -> cannot mutate milestones, access unassigned ORG2, moderate, or read AI Ops
        assert (
            await rev_c.post(
                f"/api/v1/organizations/{ORG1_ID}/projects/{PROJECT1_ID}/milestones",
                json={"title": "Unauthorized Rev Mutation", "planned_date": "2026-07-01"},
                headers={"X-CSRF-Token": rev_csrf},
            )
        ).status_code == 403
        assert (await rev_c.get(f"/api/v1/organizations/{ORG2_ID}/projects")).status_code in (403, 404)
        assert (await rev_c.get("/api/v1/moderation/disclosures")).status_code == 403
        assert (await rev_c.get("/api/v1/admin/ai-ops/overview")).status_code == 403

        # Publication Moderator -> cannot access private ledger, exports, reviewer cases, or AI Ops
        assert (await mod_c.get(f"/api/v1/organizations/{ORG1_ID}/grants")).status_code in (403, 404)
        assert (await mod_c.get(f"/api/v1/organizations/{ORG1_ID}/grants/{GRANT1_ID}/export")).status_code in (403, 404)
        assert (await mod_c.get("/api/v1/review/cases")).status_code == 403
        assert (await mod_c.get("/api/v1/admin/ai-ops/overview")).status_code == 403

        # Platform Admin -> AI Ops allowed (200), private NGO finances/documents/exports concealed/denied (403/404)!
        assert (await admin_c.get("/api/v1/admin/ai-ops/overview")).status_code == 200
        assert (await admin_c.get("/api/v1/admin/ai-ops/metrics")).status_code == 200
        assert (await admin_c.get(f"/api/v1/organizations/{ORG1_ID}/grants")).status_code in (403, 404)
        assert (await admin_c.get(f"/api/v1/organizations/{ORG1_ID}/grants/{GRANT1_ID}/export")).status_code in (403, 404)
        assert (await admin_c.get(f"/api/v1/organizations/{ORG1_ID}/documents")).status_code in (403, 404)
        assert (await admin_c.get(f"/api/v1/organizations/{ORG1_ID}/projects/{PROJECT1_ID}/milestones")).status_code in (403, 404)
    finally:
        await anon_c.aclose()
        await fin_c.aclose()
        await rev_c.aclose()
        await mod_c.aclose()
        await admin_c.aclose()


@pytest.mark.asyncio
async def test_phase15_7_end_to_end_golden_synthetic_lifecycle() -> None:
    """
    Step 31 & 32 Complete End-to-End Synthetic Lifecycle Verification (Golden INR dataset):
    Org -> Project -> Milestone -> Grant (12,00,000) -> Receipt (10,00,000) -> Allocation ->
    Private Invoice PDF Upload -> ProofExtract (bbox) -> Human Confirm -> Draft (45,000) ->
    Post + Remaining Expenditure (7,60,000 total) -> ReportedBalance (4,50,000) -> GrantTrace (RULE-05 diff 10,000) ->
    ExplainMyAlert -> Reviewer Clarification -> Grant CSV/JSON Export (exact 12L/10L/7.6L/4.4L/2.4L/2L) ->
    Disclosure v1 Submit & Moderator Approve -> AskJANVISHWAS Answer & HI fallback notice ->
    Replace v2 -> Retract -> AskJANVISHWAS Abstains (404).
    """
    reset_extraction_rate_limiter()
    reset_explain_rate_limiter()
    reset_ask_rate_limiter()
    reset_recon_limiter()
    disclosure_router.reset_disclosure_rate_limiter()
    reset_public_rate_limiters()
    reset_public_snapshot_cache()

    org_id = uuid.uuid4()
    admin_uid = uuid.uuid4()
    source_id = uuid.uuid4()
    test_tag = uuid.uuid4().hex[:8]
    ngo_email = f"p157_{test_tag}@example.org"
    org_name = f"Phase157 GoldenE2E Org {test_tag}"
    now = datetime.now(tz=UTC)

    async with AsyncSessionLocal() as db:
        db.add(
            User(
                id=admin_uid,
                email=ngo_email,
                display_name="Phase 15.7 E2E Admin",
                password_hash=hash_password("DemoPassword123!"),
                status="active",
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()
        db.add(
            Organization(
                id=org_id,
                name=org_name,
                organization_type="Society",
                registration_reference=f"REG-P157-{test_tag}",
                state="Maharashtra",
                district="Pune",
                sector="Water & Sanitation",
                description="Phase 15.7 E2E Synthetic Golden Water NGO",
                contact_email=ngo_email,
                profile_status="submitted",
                created_by=admin_uid,
                created_at=now,
                updated_at=now,
            )
        )
        await db.flush()
        db.add(
            OrganizationMembership(
                id=uuid.uuid4(),
                organization_id=org_id,
                user_id=admin_uid,
                role="NGO_ADMIN",
                invitation_status="active",
                created_at=now,
            )
        )
        await db.flush()
        db.add(
            SourceRecord(
                id=source_id,
                organization_id=org_id,
                source_name="Golden Ledger Summary",
                source_type="audited_report",
                source_status="NGO_SUBMITTED",
                observed_at=now,
                reporting_period_start=datetime(2026, 4, 1, tzinfo=UTC),
                reporting_period_end=datetime(2027, 3, 31, tzinfo=UTC),
                recorded_by=admin_uid,
                created_at=now,
            )
        )
        await db.commit()

    ngo_c, ngo_csrf = await _login(ngo_email)
    rev_c, rev_csrf = await _login(SEEDED_REVIEWER_EMAIL)
    mod_c, mod_csrf = await _login(SEEDED_MODERATOR_EMAIL)
    admin_c, admin_csrf = await _login(SEEDED_PLATFORM_ADMIN_EMAIL)
    anon_c = AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000")

    try:
        # 1. Project & Milestone
        pr = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/projects",
            json={
                "name": "Rural Safe Drinking Water Pilot",
                "sector": "Water & Sanitation",
                "operational_area": "Pune Rural",
                "start_date": "2026-04-01",
                "status": "active",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert pr.status_code == 201, pr.text
        proj_id = pr.json()["data"]["id"]

        ms = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/projects/{proj_id}/milestones",
            json={
                "title": "Pump Installation Phase 1",
                "planned_date": "2026-09-30",
                "status": "in_progress",
                "progress_percent": 75,
                "progress_source_status": "NGO_SUBMITTED",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert ms.status_code == 201, ms.text

        # 2. Grant (12,00,000), Receipt (10,00,000), Budget Allocation (9,00,000)
        gr = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/grants",
            json={
                "grant_name": "Golden Water Grant 2026",
                "funding_source": "Synthetic Civic Foundation",
                "sanction_reference": f"SANC-{test_tag}",
                "reporting_period": "FY 2026-27",
                "award_amount": "1200000.00",
                "currency": "INR",
                "start_date": "2026-04-01",
                "end_date": "2027-03-31",
                "status": "active",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert gr.status_code == 201, gr.text
        grant_id = gr.json()["data"]["id"]

        rc = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/grants/{grant_id}/receipts",
            json={
                "amount": "1000000.00",
                "received_date": "2026-04-15",
                "reference_number": f"RCPT-{test_tag}",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert rc.status_code == 201, rc.text

        al = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/grants/{grant_id}/allocations",
            json={
                "project_id": proj_id,
                "category": "Equipment",
                "allocated_amount": "900000.00",
                "effective_date": "2026-04-16",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert al.status_code == 201, al.text

        # 3. Upload Synthetic Golden Invoice PDF -> ProofExtract (bbox check) -> Human Confirm -> Draft (45k) -> Post
        golden_pdf = (
            Path(__file__).resolve().parents[4]
            / "ml"
            / "datasets"
            / "golden"
            / "golden_invoice_2026_001_native.pdf"
        ).read_bytes()
        up = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/documents",
            data={"title": "Pump Invoice SYN-2026-001", "document_type": "invoice"},
            files={"file": ("syn_inv_2026_001.pdf", golden_pdf, "application/pdf")},
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert up.status_code in (200, 201), up.text
        doc_id = up.json()["data"]["document"]["id"]
        ver_id = up.json()["data"]["version"]["id"]

        settings = get_settings()
        with patch.object(settings, "PROOFEXTRACT_ENABLED", True), patch.object(settings, "APP_ENV", "testing"):
            ext = await ngo_c.post(
                f"/api/v1/organizations/{org_id}/documents/{doc_id}/versions/{ver_id}/extractions",
                json={"preprocess_profile": "contrast_deskew"},
                headers={"X-CSRF-Token": ngo_csrf},
            )
            assert ext.status_code == 200, ext.text
            ext_data = ext.json()["data"]
            ext_id = ext_data["id"]
            assert any(f.get("bbox") is not None for f in ext_data["extracted_fields"])

            rev_ext = await ngo_c.post(
                f"/api/v1/organizations/{org_id}/extractions/{ext_id}/review",
                json={"decision": "confirm", "rationale": "Verified fields", "field_actions": []},
                headers={"X-CSRF-Token": ngo_csrf},
            )
            assert rev_ext.status_code == 200, rev_ext.text

            dr = await ngo_c.post(
                f"/api/v1/organizations/{org_id}/extractions/{ext_id}/create-expenditure-draft",
                json={
                    "grant_id": grant_id,
                    "project_id": proj_id,
                    "transaction_reference": "SYN-INV-2026-001",
                    "invoice_reference": "SYN-INV-2026-001",
                    "expense_date": "2026-11-20",
                    "category": "Equipment",
                    "amount": "45000.00",
                    "currency": "INR",
                    "description": "Pump procurement draft",
                },
                headers={"X-CSRF-Token": ngo_csrf},
            )
            assert dr.status_code == 200, dr.text
            draft_exp_id = dr.json()["data"]["expenditure_id"]

        # Post the 45k draft + 715k posted civil works = 7,60,000.00 recognized expenditure
        post1 = await ngo_c.patch(
            f"/api/v1/organizations/{org_id}/expenditures/{draft_exp_id}",
            json={"status": "posted"},
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert post1.status_code == 200, post1.text

        post2 = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/expenditures",
            json={
                "grant_id": grant_id,
                "project_id": proj_id,
                "transaction_reference": f"CIV-{test_tag}",
                "expense_date": "2026-11-21",
                "description": "Check-dam civil works",
                "category": "Civil Works",
                "amount": "715000.00",
                "currency": "INR",
                "status": "posted",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert post2.status_code == 201, post2.text

        # Verify exact Golden INR summary via Reporting Export before GrantTrace
        g_exp = await ngo_c.get(
            f"/api/v1/organizations/{org_id}/grants/{grant_id}/export?format=json"
        )
        assert g_exp.status_code == 200
        fs = g_exp.json()["data"]["financial_summary"]
        assert fs["award_amount"] == "1200000.00"
        assert fs["funds_received"] == "1000000.00"
        assert fs["recognized_expenditure"] == "760000.00"
        assert fs["remaining_award"] == "440000.00"
        assert fs["remaining_received_funds"] == "240000.00"
        assert fs["undisbursed_award"] == "200000.00"

        # 4. ReportedBalance (4,50,000 vs 4,40,000 -> RULE-05 diff 10,000) -> GrantTrace -> ExplainMyAlert -> Case
        rb = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/grants/{grant_id}/reported-balances",
            json={
                "balance_type": "remaining_award",
                "reported_amount": "450000.00",
                "reporting_period_start": "2026-04-01",
                "reporting_period_end": "2027-03-31",
                "source_description": "Golden E2E Quarterly Report",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert rb.status_code == 201, rb.text
        rb_id = rb.json()["data"]["id"]

        rec = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/grants/{grant_id}/reconciliations",
            json={},
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert rec.status_code in (200, 201), rec.text
        run_id = rec.json()["data"]["id"]

        fnd_list = (
            await ngo_c.get(f"/api/v1/organizations/{org_id}/reconciliations/{run_id}/findings")
        ).json()["data"]
        r05 = [
            f
            for f in fnd_list
            if f["rule_code"] == "RULE-05"
            and f.get("calculation_details", {}).get("reported_balance_id") == rb_id
        ]
        assert len(r05) == 1
        finding_id = r05[0]["id"]

        expl = await ngo_c.get(f"/api/v1/organizations/{org_id}/findings/{finding_id}/explanation")
        assert expl.status_code == 200
        assert expl.json()["data"]["financial_calculation"]["difference_amount"] == "10000.00"

        # Assign reviewer & open review case -> clarification_requested
        rev_me = (await rev_c.get("/api/v1/auth/me")).json()["data"]["id"]
        rcase = await admin_c.post(
            "/api/v1/admin/reviewer-assignments",
            json={
                "organization_id": str(org_id),
                "reviewer_user_id": rev_me,
                "scope_type": "organization",
            },
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert rcase.status_code in (200, 201), rcase.text

        c_open = await rev_c.post(
            f"/api/v1/organizations/{org_id}/findings/{finding_id}/review-case",
            headers={"X-CSRF-Token": rev_csrf},
        )
        assert c_open.status_code in (200, 201), c_open.text
        case_id = c_open.json()["data"]["id"]
        c_ver = c_open.json()["data"]["version"]

        if not c_open.json()["data"].get("assigned_reviewer_user_id"):
            c_assign = await admin_c.post(
                f"/api/v1/review/cases/{case_id}/assign",
                json={"reviewer_user_id": rev_me, "note": "Phase 15.7 E2E assignment"},
                headers={"X-CSRF-Token": admin_csrf},
            )
            assert c_assign.status_code == 200, c_assign.text
            c_ver = c_assign.json()["data"]["version"]

        c_start = await rev_c.post(
            f"/api/v1/review/cases/{case_id}/actions",
            json={"action": "start_review", "expected_version": c_ver},
            headers={"X-CSRF-Token": rev_csrf},
        )
        assert c_start.status_code == 200
        c_clar = await rev_c.post(
            f"/api/v1/review/cases/{case_id}/actions",
            json={
                "action": "request_clarification",
                "message": expl.json()["data"]["suggested_review_questions"][0],
                "expected_version": c_start.json()["data"]["version"],
            },
            headers={"X-CSRF-Token": rev_csrf},
        )
        assert c_clar.status_code == 200
        assert c_clar.json()["data"]["status"] == "clarification_requested"

        # 5. Disclosure v1 -> Submit -> Moderator Approve -> AskJANVISHWAS answers 760,000.00 + HI fallback -> Replace v2 -> Retract -> 404
        ef = (
            await ngo_c.get(f"/api/v1/organizations/{org_id}/disclosures/eligible-facts")
        ).json()["data"]
        exp_src_id = ef["source_records"][0]["id"]

        d1 = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/disclosures",
            json={
                "public_name": org_name,
                "public_state": "Maharashtra",
                "public_district": "Pune",
                "public_sector": "Water & Sanitation",
                "reporting_period_start": "2026-04-01",
                "reporting_period_end": "2027-03-31",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert d1.status_code == 201, d1.text
        snap1_id = d1.json()["data"]["id"]

        it1 = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/disclosures/{snap1_id}/items",
            json={
                "item_type": "expenditure_total",
                "label": "Total Disclosed Expenditure FY 2026-27",
                "amount_value": "760000.00",
                "currency": "INR",
                "source_record_id": exp_src_id,
                "public_source_name": "Golden Ledger Summary",
                "public_source_status": "NGO_SUBMITTED",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert it1.status_code == 201, it1.text

        sub1 = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/disclosures/{snap1_id}/submit",
            json={"confirm": True},
            headers={"X-CSRF-Token": ngo_csrf},
        )
        assert sub1.status_code == 200, sub1.text

        app1 = await mod_c.post(
            f"/api/v1/moderation/disclosures/{snap1_id}/approve",
            json={"confirm": True},
            headers={"X-CSRF-Token": mod_csrf},
        )
        assert app1.status_code == 200, app1.text

        # AskJANVISHWAS EN + HI check
        ask_en = await anon_c.post(
            f"/api/v1/public/ngos/{org_id}/questions",
            json={"question": "What was the total expenditure reported?", "language": "en"},
        )
        assert ask_en.status_code == 200, ask_en.text
        assert "760,000.00" in ask_en.json()["data"]["answer"]
        assert len(ask_en.json()["data"]["citations"]) >= 1

        ask_hi = await anon_c.post(
            f"/api/v1/public/ngos/{org_id}/questions",
            json={"question": "What was the total expenditure reported?", "language": "hi"},
        )
        assert ask_hi.status_code == 200, ask_hi.text
        assert ask_hi.json()["data"]["language"] == "hi"
        assert "760,000.00" in ask_hi.json()["data"]["answer"]

        # Create v2, approve (superseding v1), then Retract -> immediate 404
        d2 = await ngo_c.post(
            f"/api/v1/organizations/{org_id}/disclosures",
            json={
                "public_name": org_name,
                "public_state": "Maharashtra",
                "public_district": "Pune",
                "public_sector": "Water & Sanitation",
                "reporting_period_start": "2026-04-01",
                "reporting_period_end": "2027-03-31",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        snap2_id = d2.json()["data"]["id"]
        await ngo_c.post(
            f"/api/v1/organizations/{org_id}/disclosures/{snap2_id}/items",
            json={
                "item_type": "expenditure_total",
                "label": "Total Disclosed Expenditure FY 2026-27 (v2)",
                "amount_value": "760000.00",
                "currency": "INR",
                "source_record_id": exp_src_id,
                "public_source_name": "Golden Ledger Summary v2",
                "public_source_status": "NGO_SUBMITTED",
            },
            headers={"X-CSRF-Token": ngo_csrf},
        )
        await ngo_c.post(
            f"/api/v1/organizations/{org_id}/disclosures/{snap2_id}/submit",
            json={"confirm": True},
            headers={"X-CSRF-Token": ngo_csrf},
        )
        await mod_c.post(
            f"/api/v1/moderation/disclosures/{snap2_id}/approve",
            json={"confirm": True},
            headers={"X-CSRF-Token": mod_csrf},
        )
        ret2 = await mod_c.post(
            f"/api/v1/moderation/disclosures/{snap2_id}/retract",
            json={"reason": "E2E retraction privacy check", "confirm": True},
            headers={"X-CSRF-Token": mod_csrf},
        )
        assert ret2.status_code == 200, ret2.text

        ask_after = await anon_c.post(
            f"/api/v1/public/ngos/{org_id}/questions",
            json={"question": "What was the total expenditure reported?", "language": "en"},
        )
        assert ask_after.status_code == 404
    finally:
        get_askjanvishwas_index_manager().invalidate_organization(str(org_id))
        async with AsyncSessionLocal() as cleanup:
            await cleanup.execute(text("SET LOCAL session_replication_role = 'replica'"))
            dv_keys = (
                await cleanup.execute(
                    text("SELECT storage_key FROM document_versions WHERE organization_id = :oid"),
                    {"oid": org_id},
                )
            ).scalars().all()
            if dv_keys:
                try:
                    from trustsetu.core.object_storage import get_object_storage

                    s3_obj = get_object_storage()
                    for sk in dv_keys:
                        s3_obj.delete_object(sk)
                except Exception:
                    pass
            await cleanup.execute(
                text(
                    "DELETE FROM review_events WHERE review_case_id IN (SELECT id FROM review_cases WHERE organization_id = :oid)"
                ),
                {"oid": org_id},
            )
            await cleanup.execute(
                text(
                    "DELETE FROM document_extraction_corrections WHERE extraction_id IN (SELECT id FROM document_extractions WHERE organization_id = :oid)"
                ),
                {"oid": org_id},
            )
            await cleanup.execute(
                text(
                    "DELETE FROM finding_records WHERE finding_id IN (SELECT id FROM findings WHERE organization_id = :oid)"
                ),
                {"oid": org_id},
            )
            for tbl in (
                "public_snapshot_items",
                "public_snapshots",
                "review_cases",
                "finding_explanations",
                "findings",
                "rule_runs",
                "reported_balances",
                "document_extractions",
                "evidence_links",
                "document_versions",
                "documents",
                "expenditures",
                "budget_allocations",
                "funding_receipts",
                "grants",
                "project_milestones",
                "projects",
                "source_records",
                "reviewer_assignments",
                "organization_memberships",
                "audit_events",
            ):
                await cleanup.execute(
                    text(f"DELETE FROM {tbl} WHERE organization_id = :oid"),
                    {"oid": org_id},
                )
            await cleanup.execute(
                text("DELETE FROM audit_events WHERE actor_user_id = :uid OR entity_id = :uid"),
                {"uid": admin_uid},
            )
            await cleanup.execute(text("DELETE FROM organizations WHERE id = :oid"), {"oid": org_id})
            await cleanup.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": admin_uid})
            await cleanup.execute(text("SET LOCAL session_replication_role = 'origin'"))
            await cleanup.commit()
        await ngo_c.aclose()
        await rev_c.aclose()
        await mod_c.aclose()
        await admin_c.aclose()
        await anon_c.aclose()
