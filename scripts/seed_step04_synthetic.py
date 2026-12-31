"""
Step 04 Isolated Synthetic Seeder — TrustSetu360 × JANVISHWAS.

Creates two completely independent `synthetic_demo` NGO organizations,
14 synthetic role/edge-case test users (with ephemeral hashed passwords —
never hardcoded secrets or production credentials), projects, grants, receipts,
budget allocations, expenditures (posted/draft/superseded), private MinIO
documents under `step04-test/`, evidence links, source records, GrantTrace
findings, review cases/events, and disclosure snapshots.

Safety Guarantees:
- Refuses APP_ENV == "production".
- Refuses primary `trustsetu`, `postgres`, or blank database targets.
- Requires explicit non-production isolated database target (`trustsetu_step04_*`
  or `trustsetu_full_pytest` when explicitly targeted).
- Uses deterministic UUIDv5 keys for strict repeat-run idempotency without
  deleting or corrupting unrelated records.
- Supports simulated mid-transaction failure testing to verify atomic rollback.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import os
import secrets
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

REPO_ROOT = Path(__file__).resolve().parents[1]
API_SRC = str(REPO_ROOT / "services" / "api" / "src")
API_VENV_SITE = str(REPO_ROOT / "services" / "api" / ".venv" / "Lib" / "site-packages")
for p in (API_SRC, API_VENV_SITE):
    if p not in sys.path:
        sys.path.insert(0, p)

STEP04_NS = uuid.UUID("b4042026-0000-4000-8000-000000000404")


def s4_id(kind: str, key: str) -> uuid.UUID:
    return uuid.uuid5(STEP04_NS, f"step04:{kind}:{key}")


def _build_synthetic_pdf_bytes(title: str) -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=220, height=220)
    writer.add_metadata({"/Title": title, "/Producer": "TrustSetu360 Synthetic Test Generator"})
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@dataclass(frozen=True)
class Step04SeedResult:
    target_database: str
    counts_before: dict[str, int]
    counts_after: dict[str, int]
    inserted_records: int
    existing_records: int
    org_a_id: uuid.UUID
    org_b_id: uuid.UUID
    grant_a1_id: uuid.UUID
    grant_a2_id: uuid.UUID
    grant_b1_id: uuid.UUID
    proj_a1_id: uuid.UUID
    proj_a2_id: uuid.UUID
    proj_b1_id: uuid.UUID
    doc_a1_id: uuid.UUID
    doc_a1_ver_id: uuid.UUID
    doc_a2_id: uuid.UUID
    doc_a2_ver_id: uuid.UUID
    doc_b1_id: uuid.UUID
    doc_b1_ver_id: uuid.UUID
    case_a1_id: uuid.UUID
    case_a2_id: uuid.UUID
    case_b1_id: uuid.UUID
    finding_a1_id: uuid.UUID
    finding_a2_id: uuid.UUID
    snap_a1_published_id: uuid.UUID
    snap_a2_draft_id: uuid.UUID
    snap_b1_draft_id: uuid.UUID
    snap_b2_retracted_id: uuid.UUID
    users: dict[str, uuid.UUID]
    ephemeral_passwords: dict[str, str]


STEP04_USER_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("orga_admin", "orga.admin@step04.example.org", "Aarav Deshmukh (Org A Admin)", "active"),
    ("orga_finance", "orga.finance@step04.example.org", "Meera Joshi (Org A Finance)", "active"),
    ("orgb_admin", "orgb.admin@step04.example.org", "Vikram Kulkarni (Org B Admin)", "active"),
    ("orgb_finance", "orgb.finance@step04.example.org", "Kavita Patil (Org B Finance)", "active"),
    ("reviewer_orga", "rev.orga@step04.example.org", "Dr. S. Iyer (Reviewer Org A)", "active"),
    ("reviewer_orgb", "rev.orgb@step04.example.org", "R. Deshpande (Reviewer Org B)", "active"),
    ("reviewer_proj_a1", "rev.proja1@step04.example.org", "N. Kale (Project-Scoped Reviewer)", "active"),
    ("reviewer_grant_a1", "rev.granta1@step04.example.org", "P. Gokhale (Grant-Scoped Reviewer)", "active"),
    ("moderator", "mod.step04@step04.example.org", "Anjali Nair (Step 04 Moderator)", "active"),
    ("platform_admin", "admin.step04@step04.example.org", "Suresh Rao (Step 04 Platform Admin)", "active"),
    ("disabled_user", "disabled.step04@step04.example.org", "Suspended Account User", "disabled"),
    ("revoked_member", "revoked.step04@step04.example.org", "Revoked Org A Member", "active"),
    ("expired_member", "expired.step04@step04.example.org", "Expired Org A Invite Member", "active"),
    ("multiorg_user", "multiorg.step04@step04.example.org", "Multi-Org Compliance Lead", "active"),
)

_PROCESS_EPHEMERAL_CACHE: tuple[dict[str, str], dict[str, str]] | None = None


def _get_process_ephemeral_creds(hash_fn: Any) -> tuple[dict[str, str], dict[str, str]]:
    """
    Generate fresh test-only passwords via secrets.token_urlsafe per process once and
    cache bcrypt hashes for repeat fixture setups within the same test process.
    """
    global _PROCESS_EPHEMERAL_CACHE
    if _PROCESS_EPHEMERAL_CACHE is None:
        pws = {key: f"S4!{secrets.token_urlsafe(14)}" for key, _, _, _ in STEP04_USER_SPECS}
        hashes = {key: hash_fn(pw) for key, pw in pws.items()}
        _PROCESS_EPHEMERAL_CACHE = (pws, hashes)
    return _PROCESS_EPHEMERAL_CACHE


TRACKED_TABLES = (
    "users",
    "platform_roles",
    "organizations",
    "organization_memberships",
    "reviewer_assignments",
    "projects",
    "grants",
    "funding_receipts",
    "budget_allocations",
    "expenditures",
    "documents",
    "document_versions",
    "evidence_links",
    "source_records",
    "rule_runs",
    "findings",
    "finding_records",
    "review_cases",
    "review_events",
    "public_snapshots",
    "public_snapshot_items",
    "organization_registrations",
)


def validate_isolated_target(db_url: str, app_env: str) -> str:
    """Fail-closed guard refusing production or primary dev database `trustsetu`."""
    if app_env == "production":
        raise RuntimeError("REFUSED: Synthetic seeding is strictly prohibited when APP_ENV=production.")
    db_name = urlparse(db_url).path.lstrip("/")
    if db_name in ("trustsetu", "postgres", ""):
        raise RuntimeError(
            f"REFUSED: Synthetic seeder cannot target protected database '{db_name}'."
        )
    if not (db_name.startswith("trustsetu_step04_") or db_name == "trustsetu_full_pytest"):
        raise RuntimeError(
            f"REFUSED: Unapproved synthetic seeding target '{db_name}'. "
            "Use an isolated `trustsetu_step04_*` or `trustsetu_full_pytest` database."
        )
    return db_name


async def _collect_counts(session: Any) -> dict[str, int]:
    from sqlalchemy import text

    counts: dict[str, int] = {}
    for tbl in TRACKED_TABLES:
        val = (await session.execute(text(f'SELECT count(*) FROM public."{tbl}"'))).scalar_one()
        counts[tbl] = int(val)
    return counts


async def run_step04_seed(
    *,
    simulate_failure: bool = False,
    upload_minio: bool = True,
) -> Step04SeedResult:
    from sqlalchemy import select, text
    from trustsetu.core.config import get_settings
    from trustsetu.core.database import AsyncSessionLocal
    from trustsetu.core.object_storage import get_object_storage
    from trustsetu.core.security import hash_password
    from trustsetu.models.evidence import Document, DocumentVersion, EvidenceLink, SourceRecord
    from trustsetu.models.finance import (
        BudgetAllocation,
        Expenditure,
        FundingReceipt,
        Grant,
        Project,
    )
    from trustsetu.models.identity import (
        Organization,
        OrganizationMembership,
        PlatformRole,
        ReviewerAssignment,
        User,
    )
    from trustsetu.models.ingestion import OrganizationRegistration
    from trustsetu.models.review_publication import (
        Finding,
        FindingRecord,
        PublicSnapshot,
        PublicSnapshotItem,
        ReviewCase,
        ReviewEvent,
        RuleRun,
    )

    get_settings.cache_clear()
    settings = get_settings()
    target_db = validate_isolated_target(settings.DATABASE_URL, settings.APP_ENV)

    now = datetime.now(tz=timezone.utc)
    inserted = 0
    existing = 0

    user_specs = STEP04_USER_SPECS

    # Generate fresh test-only credentials per process — never store reusable plaintext passwords in source.
    ephemeral_passwords, ephemeral_hashes = _get_process_ephemeral_creds(hash_password)
    user_ids = {key: s4_id("user", key) for key, _, _, _ in user_specs}

    org_a_id = s4_id("org", "org_a_water")
    org_b_id = s4_id("org", "org_b_education")
    proj_a1_id = s4_id("proj", "a1_water")
    proj_a2_id = s4_id("proj", "a2_secondary")
    proj_b1_id = s4_id("proj", "b1_digital_ed")
    grant_a1_id = s4_id("grant", "a1_water")
    grant_a2_id = s4_id("grant", "a2_standby")
    grant_b1_id = s4_id("grant", "b1_digital_ed")
    doc_a1_id = s4_id("doc", "a1_invoice")
    doc_a1_ver_id = s4_id("docver", "a1_v1")
    doc_a2_id = s4_id("doc", "a2_out_of_scope")
    doc_a2_ver_id = s4_id("docver", "a2_v1")
    doc_b1_id = s4_id("doc", "b1_sanction")
    doc_b1_ver_id = s4_id("docver", "b1_v1")
    case_a1_id = s4_id("case", "a1")
    case_a2_id = s4_id("case", "a2")
    case_b1_id = s4_id("case", "b1")
    finding_a1_id = s4_id("finding", "a1")
    finding_a2_id = s4_id("finding", "a2")
    snap_a1_id = s4_id("snap", "a1_published")
    snap_a2_id = s4_id("snap", "a2_draft")
    snap_b1_id = s4_id("snap", "b1_draft")
    snap_b2_id = s4_id("snap", "b2_retracted")

    storage = get_object_storage() if upload_minio else None
    pdf_a1 = _build_synthetic_pdf_bytes("Step 04 Synthetic Evidence - Org A Water Grant A1")
    pdf_a2 = _build_synthetic_pdf_bytes("Step 04 Synthetic Evidence - Org A Standby Grant A2")
    pdf_b1 = _build_synthetic_pdf_bytes("Step 04 Synthetic Evidence - Org B Education Grant B1")

    key_a1 = f"step04-test/{target_db}/orgs/{org_a_id}/docs/{doc_a1_id}/v1/evidence_a1.pdf"
    key_a2 = f"step04-test/{target_db}/orgs/{org_a_id}/docs/{doc_a2_id}/v1/evidence_a2.pdf"
    key_b1 = f"step04-test/{target_db}/orgs/{org_b_id}/docs/{doc_b1_id}/v1/evidence_b1.pdf"

    async with AsyncSessionLocal() as db:
        actual_db = (await db.execute(text("SELECT current_database()"))).scalar_one()
        if actual_db != target_db:
            raise RuntimeError(f"Connected DB '{actual_db}' does not match expected '{target_db}'.")

        counts_before = await _collect_counts(db)

        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        await db.execute(text("SELECT set_config('app.public_read_mode', 'true', true)"))

        async def _add_if_missing(model_cls: Any, pk: uuid.UUID, factory: Any) -> bool:
            nonlocal inserted, existing
            found = await db.get(model_cls, pk)
            if found is not None:
                existing += 1
                return False
            db.add(factory())
            inserted += 1
            return True

        # 1. Users (refresh email & password hash for this process's ephemeral credentials on rerun safely)
        for key, email, display_name, status in user_specs:
            uid = user_ids[key]
            pwd_hash = ephemeral_hashes[key]
            u_obj = await db.get(User, uid)
            if u_obj is None:
                db.add(
                    User(
                        id=uid,
                        email=email,
                        display_name=display_name,
                        password_hash=pwd_hash,
                        status=status,
                        failed_login_attempts=0,
                        created_at=now,
                        updated_at=now,
                    )
                )
                inserted += 1
            else:
                u_obj.email = email
                u_obj.password_hash = pwd_hash
                u_obj.status = status
                u_obj.failed_login_attempts = 0
                u_obj.locked_until = None
                existing += 1
        await db.flush()

        # 2. Platform roles
        await _add_if_missing(
            PlatformRole,
            s4_id("prole", "moderator"),
            lambda: PlatformRole(
                id=s4_id("prole", "moderator"),
                user_id=user_ids["moderator"],
                role="PUBLICATION_MODERATOR",
                assigned_by=user_ids["platform_admin"],
                assigned_at=now,
            ),
        )
        await _add_if_missing(
            PlatformRole,
            s4_id("prole", "platform_admin"),
            lambda: PlatformRole(
                id=s4_id("prole", "platform_admin"),
                user_id=user_ids["platform_admin"],
                role="PLATFORM_ADMIN",
                assigned_by=user_ids["platform_admin"],
                assigned_at=now,
            ),
        )

        # 3. Two independent Synthetic Organizations
        await _add_if_missing(
            Organization,
            org_a_id,
            lambda: Organization(
                id=org_a_id,
                name="Community Water Access Initiative",
                organization_type="Society",
                registration_reference="SIM/MH/2026/STEP04-A",
                darpan_id="SIM/MH/2026/40001",
                registration_number="SIM-MH-PUNE-2026-001",
                registration_type="Synthetic Society Fixture (Unverified)",
                fcra_status="verification_pending",
                address_line="Baramati Block Cluster (10 Villages)",
                pincode="413102",
                environment_scope="synthetic_demo",
                state="Maharashtra",
                district="Pune",
                sector="Water and Sanitation",
                description=(
                    "[SYNTHETIC DEMO] Community Drinking Water Access and Infrastructure in Baramati, "
                    "Pune (10 villages, 2,000 planned beneficiaries, period 05 Dec 2026 to 05 Dec 2027). "
                    "Fictional test organization; not a verified government registration."
                ),
                contact_email="contact.orga@step04.synthetic.invalid",
                profile_status="submitted",
                created_by=user_ids["platform_admin"],
                created_at=now,
                updated_at=now,
            ),
        )
        await _add_if_missing(
            Organization,
            org_b_id,
            lambda: Organization(
                id=org_b_id,
                name="Rural Education Development Foundation",
                organization_type="Trust",
                registration_reference="SIM/MH/2026/STEP04-B",
                darpan_id="SIM/MH/2026/40002",
                registration_number="SIM-MH-NASHIK-2026-002",
                registration_type="Synthetic Trust Fixture (Unverified)",
                fcra_status="verification_pending",
                address_line="Nashik Rural Learning Hub",
                pincode="422001",
                environment_scope="synthetic_demo",
                state="Maharashtra",
                district="Nashik",
                sector="Education",
                description=(
                    "[SYNTHETIC DEMO] Digital Education and Rural Learning Infrastructure in Nashik "
                    "(1,500 planned beneficiaries). Fictional test organization; not a verified government registration."
                ),
                contact_email="contact.orgb@step04.synthetic.invalid",
                profile_status="submitted",
                created_by=user_ids["platform_admin"],
                created_at=now,
                updated_at=now,
            ),
        )
        await db.flush()

        # Synthetic registration entries explicitly marked unverified/pending under RLS
        for oid, key_sfx, reg_num in (
            (org_a_id, "reg_a", "SIM-MH-PUNE-2026-001"),
            (org_b_id, "reg_b", "SIM-MH-NASHIK-2026-002"),
        ):
            await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(oid)})
            await _add_if_missing(
                OrganizationRegistration,
                s4_id("orgreg", key_sfx),
                lambda oid=oid, key_sfx=key_sfx, reg_num=reg_num: OrganizationRegistration(
                    id=s4_id("orgreg", key_sfx),
                    organization_id=oid,
                    registration_authority="Synthetic Demo Placeholder (Not Government Verified)",
                    registration_type="SYNTHETIC_FIXTURE",
                    registration_number=reg_num,
                    status="verification_pending",
                    created_at=now,
                    updated_at=now,
                ),
            )

        # 4. Memberships (active, disabled-user's active, revoked, expired, multi-org)
        past_dt = now - timedelta(days=30)
        mems = [
            ("orga_admin", org_a_id, "orga_admin", "NGO_ADMIN", "active", None, None),
            ("orga_finance", org_a_id, "orga_finance", "NGO_FINANCE", "active", None, None),
            ("orgb_admin", org_b_id, "orgb_admin", "NGO_ADMIN", "active", None, None),
            ("orgb_finance", org_b_id, "orgb_finance", "NGO_FINANCE", "active", None, None),
            ("disabled_orga", org_a_id, "disabled_user", "NGO_FINANCE", "active", None, None),
            ("revoked_orga", org_a_id, "revoked_member", "NGO_ADMIN", "revoked", past_dt, None),
            ("expired_orga", org_a_id, "expired_member", "NGO_ADMIN", "expired", None, past_dt),
            ("multi_orga", org_a_id, "multiorg_user", "NGO_ADMIN", "active", None, None),
            ("multi_orgb", org_b_id, "multiorg_user", "NGO_FINANCE", "active", None, None),
        ]
        for mkey, oid, ukey, mrole, inv_status, revoked_at, expires_at in mems:
            await _add_if_missing(
                OrganizationMembership,
                s4_id("mem", mkey),
                lambda mkey=mkey, oid=oid, ukey=ukey, mrole=mrole, inv_status=inv_status, revoked_at=revoked_at, expires_at=expires_at: OrganizationMembership(
                    id=s4_id("mem", mkey),
                    organization_id=oid,
                    user_id=user_ids[ukey],
                    role=mrole,
                    assigned_by=user_ids["platform_admin"],
                    invitation_status=inv_status,
                    invitation_expires_at=expires_at,
                    created_at=now,
                    revoked_at=revoked_at,
                ),
            )

        # 5. Organization A Financial Entities (set Org A RLS context cleanly)
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_a_id)})
        await _add_if_missing(
            Project,
            proj_a1_id,
            lambda: Project(
                id=proj_a1_id,
                organization_id=org_a_id,
                name="Community Drinking Water Access and Infrastructure",
                sector="Water and Sanitation",
                operational_area="Baramati, Pune District (10 Villages; Planned Beneficiaries: 2,000)",
                objectives="Deliver reliable piped drinking water across 10 Baramati villages serving 2,000 beneficiaries.",
                description="[SYNTHETIC DEMO] Dec 2026 - Dec 2027 water supply project.",
                start_date=date(2026, 12, 5),
                end_date=date(2027, 12, 5),
                status="active",
                created_by=user_ids["orga_admin"],
                created_at=now,
                updated_at=now,
            ),
        )
        await _add_if_missing(
            Project,
            proj_a2_id,
            lambda: Project(
                id=proj_a2_id,
                organization_id=org_a_id,
                name="Baramati Secondary Catchment Conservation Pilot",
                sector="Water and Sanitation",
                operational_area="Baramati East Cluster",
                objectives="Secondary water filtration project for scoping isolation verification.",
                start_date=date(2026, 12, 5),
                end_date=date(2027, 12, 5),
                status="planned",
                created_by=user_ids["orga_admin"],
                created_at=now,
                updated_at=now,
            ),
        )
        await _add_if_missing(
            Grant,
            grant_a1_id,
            lambda: Grant(
                id=grant_a1_id,
                organization_id=org_a_id,
                project_id=proj_a1_id,
                grant_name="Baramati Community Drinking Water Grant 2026-27",
                funding_source="Sahyadri Water Access Pool (Synthetic)",
                sanction_reference="SYN-S4-A1-2026",
                reporting_period="2026-12-05 to 2027-12-05",
                financial_year="FY 2026-27",
                funding_category="domestic_philanthropy",
                award_amount=Decimal("1200000.00"),
                sanctioned_amount=Decimal("1200000.00"),
                released_amount=Decimal("1000000.00"),
                currency="INR",
                environment_scope="synthetic_demo",
                start_date=date(2026, 12, 5),
                end_date=date(2027, 12, 5),
                status="active",
                created_by=user_ids["orga_finance"],
                created_at=now,
                updated_at=now,
            ),
        )
        await _add_if_missing(
            Grant,
            grant_a2_id,
            lambda: Grant(
                id=grant_a2_id,
                organization_id=org_a_id,
                project_id=proj_a2_id,
                grant_name="Baramati Standby Scoping Reserve Grant",
                funding_source="Sahyadri Water Access Pool (Synthetic)",
                sanction_reference="SYN-S4-A2-2026",
                reporting_period="2026-12-05 to 2027-12-05",
                financial_year="FY 2026-27",
                funding_category="domestic_philanthropy",
                award_amount=Decimal("0.00"),
                sanctioned_amount=Decimal("0.00"),
                currency="INR",
                environment_scope="synthetic_demo",
                start_date=date(2026, 12, 5),
                end_date=date(2027, 12, 5),
                status="draft",
                created_by=user_ids["orga_finance"],
                created_at=now,
                updated_at=now,
            ),
        )
        await db.flush()

        for rkey, amt, rdt, ref in (
            ("a1_r1", Decimal("600000.00"), date(2026, 12, 6), "S4-REC-A1-01"),
            ("a1_r2", Decimal("400000.00"), date(2026, 12, 20), "S4-REC-A1-02"),
        ):
            await _add_if_missing(
                FundingReceipt,
                s4_id("rec", rkey),
                lambda rkey=rkey, amt=amt, rdt=rdt, ref=ref: FundingReceipt(
                    id=s4_id("rec", rkey),
                    organization_id=org_a_id,
                    grant_id=grant_a1_id,
                    amount=amt,
                    currency="INR",
                    financial_year="FY 2026-27",
                    data_origin="SYNTHETIC_DEMO",
                    environment_scope="synthetic_demo",
                    received_date=rdt,
                    reference_number=ref,
                    description=f"[SYNTHETIC DEMO] Tranche {ref}",
                    idempotency_key=f"step04:{rkey}",
                    created_by=user_ids["orga_finance"],
                    created_at=now,
                ),
            )

        await _add_if_missing(
            BudgetAllocation,
            s4_id("alloc", "a1"),
            lambda: BudgetAllocation(
                id=s4_id("alloc", "a1"),
                organization_id=org_a_id,
                grant_id=grant_a1_id,
                project_id=proj_a1_id,
                category="Water Pipeline Infrastructure",
                allocated_amount=Decimal("900000.00"),
                effective_date=date(2026, 12, 5),
                revision_number=1,
                is_current=True,
                created_by=user_ids["orga_finance"],
                created_at=now,
            ),
        )

        # Org A Expenditures: 3 posted = 760,000.00, 1 draft = 50,000.00, 1 superseded = 100,000.00
        exp_a1_super_id = s4_id("exp", "a1_superseded")
        await _add_if_missing(
            Expenditure,
            exp_a1_super_id,
            lambda: Expenditure(
                id=exp_a1_super_id,
                organization_id=org_a_id,
                grant_id=grant_a1_id,
                project_id=proj_a1_id,
                transaction_reference="S4-A1-TX-001-ORIG",
                invoice_reference="S4-INV-A-001",
                expense_date=date(2026, 12, 10),
                description="Initial borehole piping amount before revision (superseded)",
                category="Water Pipeline Infrastructure",
                amount=Decimal("100000.00"),
                currency="INR",
                financial_year="FY 2026-27",
                data_origin="SYNTHETIC_DEMO",
                environment_scope="synthetic_demo",
                status="superseded",
                correction_reason="Superseded by revised verified invoice entry",
                created_by=user_ids["orga_finance"],
                created_at=now,
                updated_at=now,
            ),
        )
        await db.flush()
        exp_a_specs = [
            ("a1_p1", "S4-A1-TX-001", "S4-INV-A-001", Decimal("300000.00"), "posted", None, proj_a1_id),
            ("a1_p2", "S4-A1-TX-002", "S4-INV-A-002", Decimal("260000.00"), "posted", None, proj_a1_id),
            ("a1_p3", "S4-A1-TX-003", "S4-INV-A-003", Decimal("200000.00"), "posted", exp_a1_super_id, proj_a1_id),
            ("a1_d1", "S4-A1-TX-DRAFT", "S4-INV-A-DRAFT", Decimal("50000.00"), "draft", None, proj_a1_id),
        ]
        for ekey, tref, iref, amt, est, sup_id, pid in exp_a_specs:
            await _add_if_missing(
                Expenditure,
                s4_id("exp", ekey),
                lambda ekey=ekey, tref=tref, iref=iref, amt=amt, est=est, sup_id=sup_id, pid=pid: Expenditure(
                    id=s4_id("exp", ekey),
                    organization_id=org_a_id,
                    grant_id=grant_a1_id,
                    project_id=pid,
                    transaction_reference=tref,
                    invoice_reference=iref,
                    expense_date=date(2026, 12, 15),
                    description=f"[SYNTHETIC DEMO] Org A Water expenditure {tref}",
                    category="Water Pipeline Infrastructure",
                    amount=amt,
                    currency="INR",
                    financial_year="FY 2026-27",
                    data_origin="SYNTHETIC_DEMO",
                    environment_scope="synthetic_demo",
                    status=est,
                    supersedes_expenditure_id=sup_id,
                    correction_reason="Supersedes preliminary estimate" if sup_id else None,
                    created_by=user_ids["orga_finance"],
                    created_at=now,
                    updated_at=now,
                ),
            )
        await db.flush()

        # 6. Organization B Financial Entities (set Org B RLS context cleanly)
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_b_id)})
        await _add_if_missing(
            Project,
            proj_b1_id,
            lambda: Project(
                id=proj_b1_id,
                organization_id=org_b_id,
                name="Digital Education and Rural Learning Infrastructure",
                sector="Education",
                operational_area="Nashik District (Planned Beneficiaries: 1,500)",
                objectives="Establish rural digital learning labs for 1,500 students in Nashik district.",
                description="[SYNTHETIC DEMO] Dec 2026 - Dec 2027 digital literacy program.",
                start_date=date(2026, 12, 5),
                end_date=date(2027, 12, 5),
                status="active",
                created_by=user_ids["orgb_admin"],
                created_at=now,
                updated_at=now,
            ),
        )
        await _add_if_missing(
            Grant,
            grant_b1_id,
            lambda: Grant(
                id=grant_b1_id,
                organization_id=org_b_id,
                project_id=proj_b1_id,
                grant_name="Nashik Digital Education & Learning Infrastructure Grant",
                funding_source="Western India CSR Education Fund (Synthetic)",
                sanction_reference="SYN-S4-B1-2026",
                reporting_period="2026-12-05 to 2027-12-05",
                financial_year="FY 2026-27",
                funding_category="csr",
                award_amount=Decimal("1500000.00"),
                sanctioned_amount=Decimal("1500000.00"),
                released_amount=Decimal("1100000.00"),
                currency="INR",
                environment_scope="synthetic_demo",
                start_date=date(2026, 12, 5),
                end_date=date(2027, 12, 5),
                status="active",
                created_by=user_ids["orgb_finance"],
                created_at=now,
                updated_at=now,
            ),
        )
        await db.flush()

        for rkey, amt, rdt, ref in (
            ("b1_r1", Decimal("700000.00"), date(2026, 12, 8), "S4-REC-B1-01"),
            ("b1_r2", Decimal("400000.00"), date(2026, 12, 22), "S4-REC-B1-02"),
        ):
            await _add_if_missing(
                FundingReceipt,
                s4_id("rec", rkey),
                lambda rkey=rkey, amt=amt, rdt=rdt, ref=ref: FundingReceipt(
                    id=s4_id("rec", rkey),
                    organization_id=org_b_id,
                    grant_id=grant_b1_id,
                    amount=amt,
                    currency="INR",
                    financial_year="FY 2026-27",
                    data_origin="SYNTHETIC_DEMO",
                    environment_scope="synthetic_demo",
                    received_date=rdt,
                    reference_number=ref,
                    description=f"[SYNTHETIC DEMO] Tranche {ref}",
                    idempotency_key=f"step04:{rkey}",
                    created_by=user_ids["orgb_finance"],
                    created_at=now,
                ),
            )

        await _add_if_missing(
            BudgetAllocation,
            s4_id("alloc", "b1"),
            lambda: BudgetAllocation(
                id=s4_id("alloc", "b1"),
                organization_id=org_b_id,
                grant_id=grant_b1_id,
                project_id=proj_b1_id,
                category="Smart Classroom Hardware & Connectivity",
                allocated_amount=Decimal("1200000.00"),
                effective_date=date(2026, 12, 5),
                revision_number=1,
                is_current=True,
                created_by=user_ids["orgb_finance"],
                created_at=now,
            ),
        )

        # Org B Expenditures: 2 posted = 650,000.00, 1 draft = 35,000.00
        for ekey, tref, iref, amt, est in (
            ("b1_p1", "S4-B1-TX-001", "S4-INV-B-001", Decimal("400000.00"), "posted"),
            ("b1_p2", "S4-B1-TX-002", "S4-INV-B-002", Decimal("250000.00"), "posted"),
            ("b1_d1", "S4-B1-TX-DRAFT", "S4-INV-B-DRAFT", Decimal("35000.00"), "draft"),
        ):
            await _add_if_missing(
                Expenditure,
                s4_id("exp", ekey),
                lambda ekey=ekey, tref=tref, iref=iref, amt=amt, est=est: Expenditure(
                    id=s4_id("exp", ekey),
                    organization_id=org_b_id,
                    grant_id=grant_b1_id,
                    project_id=proj_b1_id,
                    transaction_reference=tref,
                    invoice_reference=iref,
                    expense_date=date(2026, 12, 16),
                    description=f"[SYNTHETIC DEMO] Org B Education expenditure {tref}",
                    category="Smart Classroom Hardware & Connectivity",
                    amount=amt,
                    currency="INR",
                    financial_year="FY 2026-27",
                    data_origin="SYNTHETIC_DEMO",
                    environment_scope="synthetic_demo",
                    status=est,
                    created_by=user_ids["orgb_finance"],
                    created_at=now,
                    updated_at=now,
                ),
            )
        await db.flush()

        # 7. Reviewer Assignments (Org A, Org B, Project-A1 only, Grant-A1 only)
        rev_specs = [
            ("rev_orga", "reviewer_orga", org_a_id, "organization", None, None),
            ("rev_orgb", "reviewer_orgb", org_b_id, "organization", None, None),
            ("rev_proja1", "reviewer_proj_a1", org_a_id, "project", None, proj_a1_id),
            ("rev_granta1", "reviewer_grant_a1", org_a_id, "grant", grant_a1_id, None),
        ]
        for rkey, ukey, oid, stype, gid, pid in rev_specs:
            await _add_if_missing(
                ReviewerAssignment,
                s4_id("revassign", rkey),
                lambda rkey=rkey, ukey=ukey, oid=oid, stype=stype, gid=gid, pid=pid: ReviewerAssignment(
                    id=s4_id("revassign", rkey),
                    reviewer_user_id=user_ids[ukey],
                    organization_id=oid,
                    scope_type=stype,
                    grant_id=gid,
                    project_id=pid,
                    assigned_by=user_ids["platform_admin"],
                    created_at=now,
                ),
            )

        # 8. Private Documents (MinIO `step04-test/` prefix) + Evidence Links + Source Records
        doc_specs = [
            (org_a_id, doc_a1_id, doc_a1_ver_id, "Org A Baramati Water Vendor Invoice", "invoice", user_ids["orga_finance"], key_a1, "evidence_a1.pdf", pdf_a1, "a1_link", "a1_src", grant_a1_id, None),
            (org_a_id, doc_a2_id, doc_a2_ver_id, "Org A Standby Grant Sanction Record", "sanction_letter", user_ids["orga_admin"], key_a2, "evidence_a2.pdf", pdf_a2, "a2_link", "a2_src", grant_a2_id, None),
            (org_b_id, doc_b1_id, doc_b1_ver_id, "Org B Nashik Education Grant Agreement", "grant_agreement", user_ids["orgb_finance"], key_b1, "evidence_b1.pdf", pdf_b1, "b1_link", "b1_src", grant_b1_id, None),
        ]
        for oid, did, vid, title, dtype, uby, skey, fname, pbytes, lkey, skey_lbl, gid, _ in doc_specs:
            await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(oid)})
            sha = hashlib.sha256(pbytes).hexdigest()
            if storage is not None and not simulate_failure and (
                await db.get(DocumentVersion, vid) is None or not storage.object_exists(skey)
            ):
                storage.put_bytes(
                    storage_key=skey,
                    data=pbytes,
                    content_type="application/pdf",
                    sha256_checksum=sha,
                )
            await _add_if_missing(
                Document,
                did,
                lambda oid=oid, did=did, title=title, dtype=dtype, uby=uby: Document(
                    id=did,
                    organization_id=oid,
                    title=title,
                    document_type=dtype,
                    is_synthetic_demo=True,
                    environment_scope="synthetic_demo",
                    created_by=uby,
                    created_at=now,
                ),
            )
            await _add_if_missing(
                DocumentVersion,
                vid,
                lambda oid=oid, did=did, vid=vid, fname=fname, pbytes=pbytes, skey=skey, sha=sha, uby=uby: DocumentVersion(
                    id=vid,
                    organization_id=oid,
                    document_id=did,
                    version_number=1,
                    original_filename=fname,
                    mime_type="application/pdf",
                    size_bytes=len(pbytes),
                    storage_key=skey,
                    sha256_checksum=sha,
                    processing_status="ready",
                    scan_status="not_scanned",
                    uploaded_by=uby,
                    uploaded_at=now,
                ),
            )
            await db.flush()
            await _add_if_missing(
                EvidenceLink,
                s4_id("evlink", lkey),
                lambda oid=oid, lkey=lkey, vid=vid, gid=gid, uby=uby: EvidenceLink(
                    id=s4_id("evlink", lkey),
                    organization_id=oid,
                    document_version_id=vid,
                    grant_id=gid,
                    linked_by=uby,
                    created_at=now,
                ),
            )
            await _add_if_missing(
                SourceRecord,
                s4_id("srcrec", skey_lbl),
                lambda oid=oid, skey_lbl=skey_lbl, title=title, vid=vid, uby=uby: SourceRecord(
                    id=s4_id("srcrec", skey_lbl),
                    organization_id=oid,
                    source_type="NGO_DISCLOSURE",
                    source_name=f"{title} (Synthetic)",
                    document_version_id=vid,
                    source_status="NGO_SUBMITTED",
                    observed_at=now,
                    data_origin="SYNTHETIC_DEMO",
                    human_review_status="unreviewed",
                    environment_scope="synthetic_demo",
                    notes="Synthetic provenance fixture (not government verified).",
                    recorded_by=uby,
                    created_at=now,
                ),
            )

        # Simulated mid-transaction failure check AFTER staged writes & BEFORE commit
        if simulate_failure:
            raise RuntimeError("SIMULATED_SEED_FAILURE_BEFORE_COMMIT")

        # 9. Findings, ReviewCases & ReviewEvents (incl. internal reviewer note for privacy proof!)
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_a_id)})
        rr_a1_id = s4_id("rulerun", "a1")
        rr_a2_id = s4_id("rulerun", "a2")
        for rrid, gid, fp_key in ((rr_a1_id, grant_a1_id, "s4-rr-a1"), (rr_a2_id, grant_a2_id, "s4-rr-a2")):
            await _add_if_missing(
                RuleRun,
                rrid,
                lambda rrid=rrid, gid=gid, fp_key=fp_key: RuleRun(
                    id=rrid,
                    organization_id=org_a_id,
                    grant_id=gid,
                    ruleset_version="1.0.0",
                    input_fingerprint=hashlib.sha256(fp_key.encode()).hexdigest(),
                    status="completed",
                    initiated_by=user_ids["orga_admin"],
                    started_at=now,
                    completed_at=now,
                ),
            )
        await db.flush()

        await _add_if_missing(
            Finding,
            finding_a1_id,
            lambda: Finding(
                id=finding_a1_id,
                organization_id=org_a_id,
                rule_run_id=rr_a1_id,
                finding_fingerprint=hashlib.sha256(b"s4-find-a1").hexdigest(),
                rule_code="RULE-01",
                rule_version="1.0.0",
                summary="[SYNTHETIC DEMO] Duplicate-looking invoice pattern on Water Grant A1 requiring clarification.",
                observed_amount=Decimal("200000.00"),
                expected_amount=Decimal("200000.00"),
                difference_amount=Decimal("0.00"),
                severity="medium",
                data_completeness="complete",
                calculation_details={"synthetic": True, "grant": "a1"},
                created_at=now,
            ),
        )
        await _add_if_missing(
            Finding,
            finding_a2_id,
            lambda: Finding(
                id=finding_a2_id,
                organization_id=org_a_id,
                rule_run_id=rr_a2_id,
                finding_fingerprint=hashlib.sha256(b"s4-find-a2").hexdigest(),
                rule_code="RULE-05",
                rule_version="1.0.0",
                summary="[SYNTHETIC DEMO] Standby Grant A2 grant-level balance review item (out of project-a1/grant-a1 scope).",
                severity="low",
                data_completeness="partial",
                calculation_details={"synthetic": True, "grant": "a2"},
                created_at=now,
            ),
        )
        await db.flush()

        await _add_if_missing(
            FindingRecord,
            s4_id("findrec", "a1"),
            lambda: FindingRecord(
                id=s4_id("findrec", "a1"),
                organization_id=org_a_id,
                finding_id=finding_a1_id,
                record_role="subject",
                expenditure_id=s4_id("exp", "a1_p3"),
            ),
        )
        await _add_if_missing(
            ReviewCase,
            case_a1_id,
            lambda: ReviewCase(
                id=case_a1_id,
                organization_id=org_a_id,
                finding_id=finding_a1_id,
                assigned_reviewer_user_id=user_ids["reviewer_orga"],
                status="clarification_requested",
                version=1,
                created_at=now,
                updated_at=now,
            ),
        )
        await _add_if_missing(
            ReviewCase,
            case_a2_id,
            lambda: ReviewCase(
                id=case_a2_id,
                organization_id=org_a_id,
                finding_id=finding_a2_id,
                assigned_reviewer_user_id=user_ids["reviewer_orga"],
                status="under_review",
                version=1,
                created_at=now,
                updated_at=now,
            ),
        )
        await db.flush()
        await _add_if_missing(
            ReviewEvent,
            s4_id("revevt", "a1_clarif"),
            lambda: ReviewEvent(
                id=s4_id("revevt", "a1_clarif"),
                organization_id=org_a_id,
                review_case_id=case_a1_id,
                actor_user_id=user_ids["reviewer_orga"],
                event_type="clarification_requested",
                previous_status="under_review",
                new_status="clarification_requested",
                message="Please upload signed village water committee delivery confirmation for TX-003.",
                created_at=now,
            ),
        )
        await _add_if_missing(
            ReviewEvent,
            s4_id("revevt", "a1_internal_note"),
            lambda: ReviewEvent(
                id=s4_id("revevt", "a1_internal_note"),
                organization_id=org_a_id,
                review_case_id=case_a1_id,
                actor_user_id=user_ids["reviewer_orga"],
                event_type="note",
                previous_status="clarification_requested",
                new_status="clarification_requested",
                message="INTERNAL_REVIEWER_NOTE_CONFIDENTIAL_DO_NOT_EXPOSE_TO_NGO",
                created_at=now,
            ),
        )

        # Org B rule run, finding, review case
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_b_id)})
        rr_b1_id = s4_id("rulerun", "b1")
        finding_b1_id = s4_id("finding", "b1")
        await _add_if_missing(
            RuleRun,
            rr_b1_id,
            lambda: RuleRun(
                id=rr_b1_id,
                organization_id=org_b_id,
                grant_id=grant_b1_id,
                ruleset_version="1.0.0",
                input_fingerprint=hashlib.sha256(b"s4-rr-b1").hexdigest(),
                status="completed",
                initiated_by=user_ids["orgb_admin"],
                started_at=now,
                completed_at=now,
            ),
        )
        await db.flush()
        await _add_if_missing(
            Finding,
            finding_b1_id,
            lambda: Finding(
                id=finding_b1_id,
                organization_id=org_b_id,
                rule_run_id=rr_b1_id,
                finding_fingerprint=hashlib.sha256(b"s4-find-b1").hexdigest(),
                rule_code="RULE-04",
                rule_version="1.0.0",
                summary="[SYNTHETIC DEMO] Supporting hardware delivery receipt pending link on Education Grant B1.",
                severity="low",
                data_completeness="partial",
                calculation_details={"synthetic": True, "grant": "b1"},
                created_at=now,
            ),
        )
        await db.flush()
        await _add_if_missing(
            FindingRecord,
            s4_id("findrec", "b1"),
            lambda: FindingRecord(
                id=s4_id("findrec", "b1"),
                organization_id=org_b_id,
                finding_id=finding_b1_id,
                record_role="subject",
                expenditure_id=s4_id("exp", "b1_p1"),
            ),
        )
        await _add_if_missing(
            ReviewCase,
            case_b1_id,
            lambda: ReviewCase(
                id=case_b1_id,
                organization_id=org_b_id,
                finding_id=finding_b1_id,
                assigned_reviewer_user_id=user_ids["reviewer_orgb"],
                status="under_review",
                version=1,
                created_at=now,
                updated_at=now,
            ),
        )
        await db.flush()
        await _add_if_missing(
            ReviewEvent,
            s4_id("revevt", "b1_start"),
            lambda: ReviewEvent(
                id=s4_id("revevt", "b1_start"),
                organization_id=org_b_id,
                review_case_id=case_b1_id,
                actor_user_id=user_ids["reviewer_orgb"],
                event_type="review_started",
                previous_status="new",
                new_status="under_review",
                message="Initial review opened for Org B Education finding.",
                created_at=now,
            ),
        )

        # 10. Disclosure Snapshots (insert items while draft -> publish/retract to honor 0009 triggers!)
        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_a_id)})
        if await db.get(PublicSnapshot, snap_a1_id) is None:
            snap_a1 = PublicSnapshot(
                id=snap_a1_id,
                organization_id=org_a_id,
                version_number=1,
                version=1,
                status="draft",
                public_name="Community Water Access Initiative (Step 04 Synthetic)",
                public_state="Maharashtra",
                public_district="Pune",
                public_sector="Water and Sanitation",
                public_description="Baramati drinking water access pilot across 10 villages.",
                reporting_period_start=date(2026, 12, 5),
                reporting_period_end=date(2027, 12, 5),
                environment_scope="synthetic_demo",
                data_origin="SYNTHETIC_DEMO",
                created_at=now,
                updated_at=now,
            )
            db.add(snap_a1)
            await db.flush()
            db.add(
                PublicSnapshotItem(
                    id=s4_id("snapitem", "a1_award"),
                    organization_id=org_a_id,
                    snapshot_id=snap_a1_id,
                    item_type="funding_award",
                    label="Sanctioned Drinking Water Grant",
                    amount_value=Decimal("1200000.00"),
                    currency="INR",
                    source_record_id=s4_id("srcrec", "a1_src"),
                    public_source_name="Org A Disclosure Submission (Synthetic)",
                    public_source_status="NGO_SUBMITTED",
                    public_source_date=now,
                    created_at=now,
                )
            )
            await db.flush()
            snap_a1.submitted_by = user_ids["orga_admin"]
            snap_a1.submitted_at = now
            snap_a1.approved_by = user_ids["moderator"]
            snap_a1.approved_at = now
            snap_a1.published_at = now
            snap_a1.status = "published"
            inserted += 2
        else:
            existing += 2

        await _add_if_missing(
            PublicSnapshot,
            snap_a2_id,
            lambda: PublicSnapshot(
                id=snap_a2_id,
                organization_id=org_a_id,
                version_number=2,
                version=1,
                status="draft",
                public_name="UNPUBLISHED_SYNTHETIC_DRAFT_WATER_SECRET_99",
                public_state="Maharashtra",
                public_district="Pune",
                public_sector="Water and Sanitation",
                environment_scope="synthetic_demo",
                data_origin="SYNTHETIC_DEMO",
                created_at=now,
                updated_at=now,
            ),
        )

        await db.execute(text("SELECT set_config('app.current_org_id', :oid, true)"), {"oid": str(org_b_id)})
        await _add_if_missing(
            PublicSnapshot,
            snap_b1_id,
            lambda: PublicSnapshot(
                id=snap_b1_id,
                organization_id=org_b_id,
                version_number=1,
                version=1,
                status="draft",
                public_name="UNPUBLISHED_SYNTHETIC_ORGB_DRAFT_88",
                public_state="Maharashtra",
                public_district="Nashik",
                public_sector="Education",
                environment_scope="synthetic_demo",
                data_origin="SYNTHETIC_DEMO",
                created_at=now,
                updated_at=now,
            ),
        )
        await _add_if_missing(
            PublicSnapshot,
            snap_b2_id,
            lambda: PublicSnapshot(
                id=snap_b2_id,
                organization_id=org_b_id,
                version_number=2,
                version=1,
                status="retracted",
                public_name="RETRACTED_SYNTHETIC_ORGB_SNAPSHOT_77",
                public_state="Maharashtra",
                public_district="Nashik",
                public_sector="Education",
                environment_scope="synthetic_demo",
                data_origin="SYNTHETIC_DEMO",
                submitted_by=user_ids["orgb_admin"],
                submitted_at=now,
                approved_by=user_ids["moderator"],
                approved_at=now,
                published_at=now,
                retracted_at=now,
                created_at=now,
                updated_at=now,
            ),
        )

        await db.commit()
        counts_after = await _collect_counts(db)

    return Step04SeedResult(
        target_database=target_db,
        counts_before=counts_before,
        counts_after=counts_after,
        inserted_records=inserted,
        existing_records=existing,
        org_a_id=org_a_id,
        org_b_id=org_b_id,
        grant_a1_id=grant_a1_id,
        grant_a2_id=grant_a2_id,
        grant_b1_id=grant_b1_id,
        proj_a1_id=proj_a1_id,
        proj_a2_id=proj_a2_id,
        proj_b1_id=proj_b1_id,
        doc_a1_id=doc_a1_id,
        doc_a1_ver_id=doc_a1_ver_id,
        doc_a2_id=doc_a2_id,
        doc_a2_ver_id=doc_a2_ver_id,
        doc_b1_id=doc_b1_id,
        doc_b1_ver_id=doc_b1_ver_id,
        case_a1_id=case_a1_id,
        case_a2_id=case_a2_id,
        case_b1_id=case_b1_id,
        finding_a1_id=finding_a1_id,
        finding_a2_id=finding_a2_id,
        snap_a1_published_id=snap_a1_id,
        snap_a2_draft_id=snap_a2_id,
        snap_b1_draft_id=snap_b1_id,
        snap_b2_retracted_id=snap_b2_id,
        users=user_ids,
        ephemeral_passwords=ephemeral_passwords,
    )


async def purge_step04_fixtures(*, delete_minio: bool = True) -> None:
    """Safely delete ONLY Step 04 deterministic synthetic records in isolated test DBs."""
    from sqlalchemy import text
    from trustsetu.core.config import get_settings
    from trustsetu.core.database import AsyncSessionLocal
    from trustsetu.core.object_storage import get_object_storage

    get_settings.cache_clear()
    settings = get_settings()
    target_db = validate_isolated_target(settings.DATABASE_URL, settings.APP_ENV)

    org_a_id = str(s4_id("org", "org_a_water"))
    org_b_id = str(s4_id("org", "org_b_education"))
    user_ids = [str(s4_id("user", key)) for key, _, _, _ in STEP04_USER_SPECS]

    org_scoped_tables = (
        "public_snapshot_items",
        "public_snapshots",
        "finding_explanations",
        "finding_records",
        "review_events",
        "review_cases",
        "findings",
        "rule_runs",
        "external_source_observations",
        "integration_sync_runs",
        "document_extraction_corrections",
        "document_extractions",
        "evidence_links",
        "source_records",
        "document_versions",
        "documents",
        "reported_balances",
        "external_financial_adjustments",
        "expenditures",
        "import_batches",
        "ingestion_batches",
        "budget_allocations",
        "funding_receipts",
        "grant_installments",
        "grants",
        "project_milestones",
        "projects",
        "organization_external_references",
        "organization_registrations",
        "organization_addresses",
        "reviewer_assignments",
        "organization_memberships",
        "notification_outbox",
    )

    minio_keys: list[str] = []
    async with AsyncSessionLocal() as db:
        actual_db = (await db.execute(text("SELECT current_database()"))).scalar_one()
        if actual_db != target_db:
            raise RuntimeError(f"Connected DB '{actual_db}' does not match expected '{target_db}'.")

        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        await db.execute(text("SELECT set_config('app.public_read_mode', 'true', true)"))

        if delete_minio:
            res = await db.execute(
                text(
                    "SELECT storage_key FROM public.document_versions "
                    "WHERE organization_id IN (:oa, :ob)"
                ),
                {"oa": org_a_id, "ob": org_b_id},
            )
            minio_keys = [row[0] for row in res.fetchall() if row[0]]

        # Local transaction replica mode allows removing Step 04 published snapshots / test audit rows in isolated DB.
        await db.execute(text("SET LOCAL session_replication_role = 'replica'"))
        for tbl in org_scoped_tables:
            await db.execute(
                text(f'DELETE FROM public."{tbl}" WHERE organization_id IN (:oa, :ob)'),
                {"oa": org_a_id, "ob": org_b_id},
            )
        await db.execute(
            text(
                "DELETE FROM public.audit_events "
                "WHERE organization_id IN (:oa, :ob) OR actor_user_id = ANY(CAST(:uids AS uuid[]))"
            ),
            {"oa": org_a_id, "ob": org_b_id, "uids": user_ids},
        )
        await db.execute(
            text("DELETE FROM public.platform_roles WHERE user_id = ANY(CAST(:uids AS uuid[]))"),
            {"uids": user_ids},
        )
        await db.execute(
            text("DELETE FROM public.reviewer_assignments WHERE reviewer_user_id = ANY(CAST(:uids AS uuid[]))"),
            {"uids": user_ids},
        )
        await db.execute(
            text("DELETE FROM public.organization_memberships WHERE user_id = ANY(CAST(:uids AS uuid[]))"),
            {"uids": user_ids},
        )
        await db.execute(
            text("DELETE FROM public.organizations WHERE id IN (:oa, :ob)"),
            {"oa": org_a_id, "ob": org_b_id},
        )
        await db.execute(
            text("DELETE FROM public.users WHERE id = ANY(CAST(:uids AS uuid[]))"),
            {"uids": user_ids},
        )
        await db.commit()

    if delete_minio and minio_keys:
        storage = get_object_storage()
        for key in minio_keys:
            if key.startswith("step04-test/") or org_a_id in key or org_b_id in key:
                storage.delete_object_safe(key)


async def _cli_main() -> int:
    # Load .env safely only for missing defaults, never overriding explicit isolated target
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            s = raw.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

    # Require explicit isolated Step 04 URL if DATABASE_URL still points to protected `trustsetu`
    if urlparse(os.environ.get("DATABASE_URL", "")).path.lstrip("/") in ("trustsetu", ""):
        p = urlparse(os.environ.get("DATABASE_URL", ""))
        if p.hostname:
            os.environ["DATABASE_URL"] = (
                f"{p.scheme}://{p.username}:{p.password}@{p.hostname}:{p.port}/trustsetu_step04_20261227"
            )
    os.environ.setdefault("APP_ENV", "testing")

    res1 = await run_step04_seed()
    print(f"RUN_1 db={res1.target_database} inserted={res1.inserted_records} existing={res1.existing_records}")
    print("BEFORE:", res1.counts_before)
    print("AFTER_1:", res1.counts_after)

    res2 = await run_step04_seed()
    print(f"RUN_2 db={res2.target_database} inserted={res2.inserted_records} existing={res2.existing_records}")
    print("AFTER_2:", res2.counts_after)
    assert res1.counts_after == res2.counts_after, "Idempotency check failed: row counts changed on second run!"
    print("SEEDER_IDEMPOTENCY_VERIFIED=True")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_cli_main()))
