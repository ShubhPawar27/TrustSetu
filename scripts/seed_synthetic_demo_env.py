"""
Isolated Synthetic Demonstration Dataset Generator (Phase 17).

Strict Environment Separation:
- Refuses to run when APP_ENV=production.
- Inserts ONLY into `environment_scope='synthetic_demo'` (and `is_synthetic_demo=True` on documents).
- All names, PAN/DARPAN references, transactions, documents, and findings are clearly labeled
  fictional demonstration entities (`SYNTHETIC_DEMO`) and MUST NEVER be published on
  JANVISHWAS in production.
- Deterministic & idempotent (seeded RNG `3602026` + UUIDv5 keys).

Target scale:
- 100 fictional Indian NGOs
- 250 synthetic projects
- 300 synthetic grants across indian_gov_grant, csr, domestic_philanthropy, international_development
- 5,000 synthetic financial transactions (1,750 receipts + 1,750 installments + 1,500 expenditures)
- 1,500 detailed expenditure records
- 500 synthetic evidence documents + versions + evidence links + source records
- 150 reconciliation findings across RULE-01 through RULE-10
- 100 reviewer cases
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import random
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

REPO_ROOT = Path(__file__).resolve().parents[1]
API_DIR = REPO_ROOT / "services" / "api"
for p in (str(API_DIR / "src"), str(API_DIR / ".venv" / "Lib" / "site-packages")):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://trustsetu:change-me-local@localhost:5432/trustsetu")
os.environ.setdefault("SESSION_SECRET", "local-dev-session-secret-not-for-prod")
os.environ.setdefault("CSRF_SIGNING_KEY", "local-dev-csrf-secret-not-for-prod")
os.environ.setdefault("STORAGE_ACCESS_KEY_ID", "minioadmin")
os.environ.setdefault("STORAGE_SECRET_ACCESS_KEY", "minioadmin")

from sqlalchemy import func, select, text

from trustsetu.core.config import get_settings
from trustsetu.core.database import AsyncSessionLocal, engine
from trustsetu.models.evidence import Document, DocumentVersion, EvidenceLink, SourceRecord
from trustsetu.models.finance import (
    BudgetAllocation,
    Expenditure,
    FundingReceipt,
    Grant,
    Project,
)
from trustsetu.models.identity import Organization, User
from trustsetu.models.ingestion import (
    Donor,
    FundingAgency,
    GovernmentScheme,
    GrantInstallment,
    OrganizationAddress,
    OrganizationRegistration,
)
from trustsetu.models.review_publication import Finding, FindingRecord, ReviewCase, RuleRun

NS = uuid.UUID("a3602026-0000-4000-8000-000000000360")


def sid(kind: str, idx: int) -> uuid.UUID:
    return uuid.uuid5(NS, f"synthetic_demo:{kind}:{idx}")


STATES_AND_DISTRICTS = [
    ("Maharashtra", ["Pune", "Nagpur", "Nashik", "Thane", "Aurangabad"]),
    ("Karnataka", ["Bengaluru Rural", "Mysuru", "Belagavi", "Kalaburagi", "Dharwad"]),
    ("Tamil Nadu", ["Chennai", "Madurai", "Coimbatore", "Tirunelveli", "Salem"]),
    ("Rajasthan", ["Jaipur", "Udaipur", "Jodhpur", "Barmer", "Kota"]),
    ("Odisha", ["Cuttack", "Kalahandi", "Koraput", "Puri", "Sambalpur"]),
    ("Bihar", ["Patna", "Gaya", "Muzaffarpur", "Purnia", "Darbhanga"]),
    ("Assam", ["Kamrup", "Jorhat", "Dibrugarh", "Nagaon", "Cachar"]),
    ("Gujarat", ["Ahmedabad", "Kutch", "Vadodara", "Surat", "Rajkot"]),
    ("Uttar Pradesh", ["Lucknow", "Varanasi", "Prayagraj", "Gorakhpur", "Jhansi"]),
    ("West Bengal", ["Kolkata", "Bankura", "Purulia", "Murshidabad", "Darjeeling"]),
    ("Telangana", ["Hyderabad", "Warangal", "Nizamabad", "Khammam", "Adilabad"]),
    ("Kerala", ["Ernakulam", "Wayanad", "Kozhikode", "Thrissur", "Palakkad"]),
]

SECTORS = [
    "Water & Sanitation",
    "School Education",
    "Primary Healthcare",
    "Women Empowerment",
    "Rural Livelihoods",
    "Climate & Forestry",
    "Child Protection",
    "Financial Inclusion",
    "Disability Inclusion",
    "Community Nutrition",
    "Disaster Resilience",
    "Clean Energy Access",
]

PREFIXES = [
    "Gramin", "Jan", "Nav", "Seva", "Pragati", "Sahyog", "Uday", "Asha", "Sankalp", "Kalyani",
    "Vikas", "Lok", "Chetna", "Samta", "Swavalamban", "Nirman", "Shakti", "Sarvodaya", "Prayas", "Disha",
]
SUFFIXES = [
    "Welfare Foundation (Demo)",
    "Development Trust (Demo)",
    "Gram Seva Samiti (Demo)",
    "Charitable Society (Demo)",
    "Livelihoods Mission (Demo)",
]
AGENCIES = [
    ("Ministry of Rural Development (Demo Ref)", "indian_government", "IN"),
    ("Ministry of Social Justice & Empowerment (Demo Ref)", "indian_government", "IN"),
    ("National Jal Jeevan Mission (Demo Ref)", "indian_government", "IN"),
    ("Bharat CSR Infrastructure Pool (Demo)", "csr_corporate", "IN"),
    ("Sahyadri Tech CSR Foundation (Demo)", "csr_corporate", "IN"),
    ("Indus Domestic Philanthropy Trust (Demo)", "domestic_foundation", "IN"),
    ("Global Child Health Partnership (Demo)", "international_ngo", "US"),
]
RULES = [f"RULE-{i:02d}" for i in range(1, 11)]
PAYMENT_METHODS = ["NEFT", "RTGS", "UPI", "PFMS_DBT", "Cheque", "Bank Transfer"]
CATEGORIES = ["Field Operations", "Infrastructure & Materials", "Community Training", "Staff Stipends", "Equipment Procurement", "Monitoring & Audit"]
FY_LIST = ["FY 2023-24", "FY 2024-25", "FY 2025-26"]
DOC_TYPES = ["invoice", "voucher", "receipt", "sanction_letter", "utilization_certificate", "audited_financials", "bank_statement", "progress_report"]


async def main() -> None:
    if get_settings().APP_ENV == "production":
        raise RuntimeError("REFUSING to seed synthetic_demo dataset when APP_ENV=production.")

    engine.echo = False
    rng = random.Random(3602026)
    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as db:
        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        await db.execute(text("SELECT set_config('app.public_read_mode', 'true', true)"))

        admin_user = (await db.execute(select(User).order_by(User.created_at.asc()).limit(1))).scalar_one()
        reviewer_user = (
            await db.execute(select(User).where(User.email == "reviewer@audit.gov.in"))
        ).scalar_one_or_none() or admin_user
        actor_id = admin_user.id

        # Clear / check idempotency cleanly: if synthetic org 0 already exists with 100 orgs, inspect & ensure counts
        existing_cnt = int(
            (await db.execute(select(func.count(Organization.id)).where(Organization.environment_scope == "synthetic_demo"))).scalar_one()
        )
        if existing_cnt >= 100:
            print(f"Synthetic demo environment already populated ({existing_cnt} synthetic NGOs). Verifying summary...")
        else:
            print("Generating isolated synthetic_demo dataset (100 NGOs, 250 projects, 300 grants, 5,000 transactions)...")

            # 1. Funding Agencies, Schemes, Donors
            agency_ids: list[uuid.UUID] = []
            for idx, (aname, atype, cc) in enumerate(AGENCIES):
                aid = sid("agency", idx)
                agency_ids.append(aid)
                if await db.get(FundingAgency, aid) is None:
                    db.add(FundingAgency(
                        id=aid,
                        name=aname,
                        agency_type=atype,
                        country_code=cc,
                        license_info="Synthetic Demonstration Fixture",
                        environment_scope="synthetic_demo",
                        created_at=now,
                        updated_at=now,
                    ))

            scheme_ids: list[uuid.UUID] = []
            for idx in range(12):
                scid = sid("scheme", idx)
                scheme_ids.append(scid)
                if await db.get(GovernmentScheme, scid) is None:
                    db.add(GovernmentScheme(
                        id=scid,
                        scheme_code=f"DEMO-SCH-{idx+1:03d}",
                        scheme_name=f"Demo National {SECTORS[idx]} Scheme",
                        ministry_or_department=AGENCIES[idx % 3][0],
                        agency_id=agency_ids[idx % 3],
                        sector=SECTORS[idx],
                        financial_year="FY 2025-26",
                        environment_scope="synthetic_demo",
                        created_at=now,
                        updated_at=now,
                    ))

            for idx, (aname, atype, cc) in enumerate(AGENCIES):
                did = sid("donor", idx)
                dtype = "government" if atype == "indian_government" else ("corporate_csr" if atype == "csr_corporate" else ("international_donor" if cc != "IN" else "foundation"))
                if await db.get(Donor, did) is None:
                    db.add(Donor(
                        id=did,
                        name=aname,
                        donor_type=dtype,
                        country_code=cc,
                        environment_scope="synthetic_demo",
                        created_at=now,
                    ))
            await db.flush()

            # 2. 100 Fictional Indian NGOs
            org_ids: list[uuid.UUID] = []
            for idx in range(100):
                oid = sid("org", idx)
                org_ids.append(oid)
                state, dists = STATES_AND_DISTRICTS[idx % len(STATES_AND_DISTRICTS)]
                district = dists[(idx // len(STATES_AND_DISTRICTS)) % len(dists)]
                sector = SECTORS[idx % len(SECTORS)]
                name = f"{PREFIXES[idx % len(PREFIXES)]} {district.split()[0]} {SUFFIXES[idx % len(SUFFIXES)]} #{idx+1:03d}"
                darpan = f"SIM/{state[:2].upper()}/2026/{1001 + idx}"
                reg_no = f"DEMO-TR-{state[:2].upper()}-{2015 + (idx % 10)}-{500 + idx}"

                if await db.get(Organization, oid) is None:
                    db.add(Organization(
                        id=oid,
                        name=name,
                        organization_type="Registered Society" if idx % 2 == 0 else "Public Charitable Trust",
                        registration_reference=reg_no,
                        darpan_id=darpan,
                        registration_number=reg_no,
                        registration_type="12A/80G + NGO Darpan (Synthetic)",
                        registration_date=date(2016 + (idx % 8), (idx % 12) + 1, 15),
                        fcra_status="active" if idx % 10 == 0 else "not_applicable",
                        fcra_registration_number=f"DEMO-FCRA-{100000 + idx}" if idx % 10 == 0 else None,
                        address_line=f"Plot {10 + idx}, Vikas Nagar, {district}",
                        pincode=f"{400001 + idx * 17}",
                        environment_scope="synthetic_demo",
                        state=state,
                        district=district,
                        sector=sector,
                        description=f"[SYNTHETIC DEMO ORGANIZATION] Simulated {sector} NGO in {district}, {state}. Not a real legal entity.",
                        contact_email=f"contact.demo{idx+1:03d}@synthetic-example.invalid",
                        profile_status="submitted",
                        created_by=actor_id,
                        created_at=now,
                        updated_at=now,
                    ))
            await db.flush()
            for idx, oid in enumerate(org_ids):
                state, dists = STATES_AND_DISTRICTS[idx % len(STATES_AND_DISTRICTS)]
                district = dists[(idx // len(STATES_AND_DISTRICTS)) % len(dists)]
                darpan = f"SIM/{state[:2].upper()}/2026/{1001 + idx}"
                if await db.get(OrganizationRegistration, sid("orgreg", idx)) is None:
                    db.add(OrganizationRegistration(
                        id=sid("orgreg", idx),
                        organization_id=oid,
                        registration_authority="Synthetic Demo Registry",
                        registration_type="DARPAN_ID_DEMO",
                        registration_number=darpan,
                        status="active",
                        created_at=now,
                        updated_at=now,
                    ))
                    db.add(OrganizationAddress(
                        id=sid("orgaddr", idx),
                        organization_id=oid,
                        address_type="registered",
                        address_line=f"Plot {10 + idx}, Vikas Nagar",
                        city=district,
                        district=district,
                        state=state,
                        pincode=f"{400001 + idx * 17}",
                        country_code="IN",
                        is_primary=True,
                        created_at=now,
                    ))
            await db.flush()

            # 3. 250 Projects across the 100 NGOs
            proj_ids: list[tuple[uuid.UUID, uuid.UUID]] = []  # (proj_id, org_id)
            for idx in range(250):
                pid = sid("project", idx)
                oid = org_ids[idx % 100]
                proj_ids.append((pid, oid))
                state = STATES_AND_DISTRICTS[(idx % 100) % len(STATES_AND_DISTRICTS)][0]
                sector = SECTORS[idx % len(SECTORS)]
                if await db.get(Project, pid) is None:
                    db.add(Project(
                        id=pid,
                        organization_id=oid,
                        name=f"[Demo] {sector} Field Programme Phase {(idx // 100) + 1} (#{idx+1:03d})",
                        sector=sector,
                        operational_area=f"{state} Rural Clusters",
                        description="Synthetic project fixture for demonstration and reconciliation testing.",
                        start_date=date(2024, (idx % 12) + 1, 1),
                        end_date=date(2026, 3, 31),
                        status="active" if idx % 6 != 0 else "completed",
                        created_by=actor_id,
                        created_at=now,
                        updated_at=now,
                    ))
            await db.flush()

            # 4. 300 Grants across categories
            grant_meta: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID, str, Decimal]] = []
            # (grant_id, org_id, proj_id, currency, award)
            cat_cycle = (
                ["indian_gov_grant"] * 4
                + ["csr"] * 3
                + ["domestic_philanthropy"] * 2
                + ["international_development"]
            )
            for idx in range(300):
                gid = sid("grant", idx)
                oid = org_ids[idx % 100]
                pid = proj_ids[idx % 250][0] if proj_ids[idx % 250][1] == oid else sid("project", idx % 100)
                fcat = cat_cycle[idx % len(cat_cycle)]
                is_intl = fcat == "international_development"
                curr = "USD" if is_intl else "INR"
                fy = FY_LIST[idx % len(FY_LIST)]
                award = Decimal(str(rng.randint(15, 250) * 100000)) if not is_intl else Decimal(str(rng.randint(20, 200) * 1000))
                sanctioned = award
                released = (award * Decimal("0.80")).quantize(Decimal("0.01"))
                ag_idx = 0 if fcat == "indian_gov_grant" else (3 if fcat == "csr" else (5 if fcat == "domestic_philanthropy" else 6))
                grant_meta.append((gid, oid, pid, curr, award))
                if await db.get(Grant, gid) is None:
                    db.add(Grant(
                        id=gid,
                        organization_id=oid,
                        grant_name=f"[Demo] {fcat.replace('_', ' ').title()} Grant #{idx+1:03d}",
                        funding_source=AGENCIES[ag_idx][0],
                        sanction_reference=f"DEMO-SANC-2026-{idx+1:04d}",
                        reporting_period=fy,
                        financial_year=fy,
                        funding_category=fcat,
                        funding_agency_id=agency_ids[ag_idx],
                        scheme_id=scheme_ids[idx % 12] if fcat == "indian_gov_grant" else None,
                        project_id=pid,
                        description="Synthetic grant record in isolated synthetic_demo scope.",
                        award_amount=award,
                        sanctioned_amount=sanctioned,
                        released_amount=released,
                        opening_balance=Decimal("0.00"),
                        refunds_amount=Decimal("0.00"),
                        other_inflows=Decimal("0.00"),
                        other_outflows=Decimal("0.00"),
                        inr_conversion_rate=Decimal("84.500000") if is_intl else None,
                        grant_conditions="Standard quarterly UC & voucher submission (Synthetic Demo).",
                        environment_scope="synthetic_demo",
                        currency=curr,
                        start_date=date(2024, 4, 1),
                        end_date=date(2026, 3, 31),
                        status="completed" if idx % 6 == 0 else "active",
                        created_by=actor_id,
                        created_at=now,
                        updated_at=now,
                    ))
            await db.flush()

            for idx, (gid, oid, pid, _curr, award) in enumerate(grant_meta):
                if await db.get(BudgetAllocation, sid("alloc", idx)) is None:
                    db.add(BudgetAllocation(
                        id=sid("alloc", idx),
                        organization_id=oid,
                        grant_id=gid,
                        project_id=pid,
                        category=CATEGORIES[idx % len(CATEGORIES)],
                        allocated_amount=(award * Decimal("0.90")).quantize(Decimal("0.01")),
                        effective_date=date(2024, 4, 1),
                        revision_number=1,
                        is_current=True,
                        created_by=actor_id,
                        created_at=now,
                    ))
            await db.flush()

            # 5. 5,000 Financial Transactions = 1,750 FundingReceipts + 1,750 GrantInstallments + 1,500 Expenditures
            inst_num_tracker: dict[uuid.UUID, int] = {}
            tranche_sum_tracker: dict[uuid.UUID, Decimal] = {}
            for idx in range(1750):
                gid, oid, _pid, curr, award = grant_meta[idx % 300]
                inst_n = inst_num_tracker.get(gid, 0) + 1
                inst_num_tracker[gid] = inst_n
                planned = (award / Decimal("6")).quantize(Decimal("0.01"))
                already_disbursed = tranche_sum_tracker.get(gid, Decimal("0.00"))
                remaining_ceiling = max(Decimal("0.00"), award - already_disbursed)
                tranche_amt = min(planned, remaining_ceiling) if remaining_ceiling > Decimal("0.00") else Decimal("0.01")
                tranche_sum_tracker[gid] = already_disbursed + tranche_amt
                dt = date(2024, 4, 10) + timedelta(days=(idx * 3) % 600)
                iid = sid("inst", idx)
                if await db.get(GrantInstallment, iid) is None:
                    db.add(GrantInstallment(
                        id=iid,
                        organization_id=oid,
                        grant_id=gid,
                        installment_number=inst_n,
                        tranche_reference=f"DEMO-TRANCHE-{idx+1:05d}",
                        financial_year=FY_LIST[idx % len(FY_LIST)],
                        sanctioned_amount=tranche_amt,
                        released_amount=tranche_amt,
                        release_date=dt,
                        currency=curr,
                        status="received" if idx % 5 != 0 else "released",
                        created_at=now,
                    ))
                rid = sid("rec", idx)
                if await db.get(FundingReceipt, rid) is None:
                    db.add(FundingReceipt(
                        id=rid,
                        organization_id=oid,
                        grant_id=gid,
                        amount=tranche_amt,
                        currency=curr,
                        financial_year=FY_LIST[idx % len(FY_LIST)],
                        data_origin="SYNTHETIC_DEMO",
                        environment_scope="synthetic_demo",
                        received_date=dt + timedelta(days=2),
                        reference_number=f"DEMO-REC-{idx+1:05d}",
                        funding_source_reference=f"PFMS-DEMO-{10000+idx}",
                        idempotency_key=f"demo-rec-{idx}",
                        description="Synthetic tranche receipt",
                        created_by=actor_id,
                        created_at=now,
                    ))
            await db.flush()

            exp_ids: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID, Decimal]] = []
            for idx in range(1500):
                gid, oid, pid, curr, award = grant_meta[idx % 300]
                eid = sid("exp", idx)
                # Currency-aware scaling: bound per-tx spend to <= 1/6 of award so synthetic USD/INR grants stay solvent
                per_tx_cap = max(Decimal("10.00"), (award / Decimal("6")).quantize(Decimal("0.01")))
                if curr == "USD":
                    raw_amt = Decimal(str(rng.randint(50, max(50, min(25000, int(per_tx_cap))))))
                else:
                    raw_amt = Decimal(str(rng.randint(1500, max(1500, min(95000, int(per_tx_cap))))))
                amt = min(raw_amt, per_tx_cap).quantize(Decimal("0.01"))
                exp_ids.append((eid, oid, gid, amt))
                dt = date(2024, 5, 1) + timedelta(days=(idx * 2) % 580)
                cat = CATEGORIES[idx % len(CATEGORIES)]
                if await db.get(Expenditure, eid) is None:
                    db.add(Expenditure(
                        id=eid,
                        organization_id=oid,
                        grant_id=gid,
                        project_id=pid,
                        transaction_reference=f"DEMO-TXN-{idx+1:05d}",
                        invoice_reference=f"DEMO-INV-{idx+1:05d}",
                        expense_date=dt,
                        description=f"[Demo] {cat} disbursement voucher #{idx+1:04d}",
                        category=cat,
                        budget_category=cat,
                        payment_method=PAYMENT_METHODS[idx % len(PAYMENT_METHODS)],
                        financial_year=FY_LIST[idx % len(FY_LIST)],
                        amount=amt,
                        currency=curr,
                        data_origin="SYNTHETIC_DEMO",
                        environment_scope="synthetic_demo",
                        status="posted" if idx % 10 != 0 else "draft",
                        idempotency_key=f"demo-exp-{idx}",
                        created_by=actor_id,
                        created_at=now,
                        updated_at=now,
                    ))
            await db.flush()

            # 6. 500 Synthetic Documents + DocumentVersions + EvidenceLinks + SourceRecords
            doc_records: list[tuple[int, uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID]] = []
            for idx in range(500):
                eid, oid, _gid, _amt = exp_ids[idx]
                did = sid("doc", idx)
                vid = sid("docver", idx)
                elid = sid("evlink", idx)
                srid = sid("srcrec", idx)
                doc_records.append((idx, eid, oid, did, vid, elid, srid))
                dtype = DOC_TYPES[idx % len(DOC_TYPES)]
                if await db.get(Document, did) is None:
                    db.add(Document(
                        id=did,
                        organization_id=oid,
                        title=f"[SYNTHETIC DEMO] {dtype.replace('_', ' ').title()} #{idx+1:04d}",
                        document_type=dtype,
                        is_synthetic_demo=True,
                        environment_scope="synthetic_demo",
                        created_by=actor_id,
                        created_at=now,
                    ))
            await db.flush()
            for idx, eid, oid, did, vid, elid, srid in doc_records:
                sha = hashlib.sha256(f"synthetic-demo-doc-{idx}".encode()).hexdigest()
                dtype = DOC_TYPES[idx % len(DOC_TYPES)]
                if await db.get(DocumentVersion, vid) is None:
                    db.add(DocumentVersion(
                        id=vid,
                        organization_id=oid,
                        document_id=did,
                        version_number=1,
                        original_filename=f"synthetic_demo_{dtype}_{idx+1:04d}.pdf",
                        mime_type="application/pdf",
                        size_bytes=24576 + idx * 13,
                        storage_key=f"synthetic-demo/{oid}/{vid}.pdf",
                        sha256_checksum=sha,
                        processing_status="ready",
                        scan_status="clean",
                        scanned_at=now,
                        uploaded_by=actor_id,
                        uploaded_at=now,
                    ))
            await db.flush()
            for idx, eid, oid, _did, vid, elid, srid in doc_records:
                if await db.get(EvidenceLink, elid) is None:
                    db.add(EvidenceLink(
                        id=elid,
                        organization_id=oid,
                        document_version_id=vid,
                        expenditure_id=eid,
                        linked_by=actor_id,
                        created_at=now,
                    ))
                if await db.get(SourceRecord, srid) is None:
                    db.add(SourceRecord(
                        id=srid,
                        organization_id=oid,
                        source_type="SYNTHETIC_DEMO_EVIDENCE",
                        source_name=f"Synthetic Demo Evidence Registry #{idx+1:04d}",
                        document_version_id=vid,
                        source_status="NGO_SUBMITTED",
                        observed_at=now,
                        data_origin="SYNTHETIC_DEMO",
                        human_review_status="unreviewed",
                        environment_scope="synthetic_demo",
                        notes="Fictional demonstration evidence record.",
                        recorded_by=actor_id,
                        created_at=now,
                    ))
            await db.flush()

            # 7. 150 Reconciliation Findings across RULE-01..RULE-10 + 100 ReviewCases
            sev_list = ["low", "medium", "high", "critical"]
            case_statuses = ["new", "under_review", "clarification_requested", "response_received", "resolved", "unsubstantiated"]
            finding_rows: list[tuple[uuid.UUID, uuid.UUID]] = []
            for idx in range(150):
                gid, oid, _pid, _curr, _award = grant_meta[idx]
                rrid = sid("rulerun", idx)
                inp_fp = hashlib.sha256(f"demo-run-{idx}".encode()).hexdigest()
                if await db.get(RuleRun, rrid) is None:
                    db.add(RuleRun(
                        id=rrid,
                        organization_id=oid,
                        grant_id=gid,
                        ruleset_version="GrantTrace-2.0-SyntheticDemo",
                        input_fingerprint=inp_fp,
                        status="completed",
                        initiated_by=actor_id,
                        started_at=now,
                        completed_at=now,
                    ))
            await db.flush()
            for idx in range(150):
                gid, oid, _pid, _curr, _award = grant_meta[idx]
                rrid = sid("rulerun", idx)
                fid = sid("finding", idx)
                rule_code = RULES[idx % len(RULES)]
                f_fp = hashlib.sha256(f"demo-finding-{rule_code}-{idx}".encode()).hexdigest()
                if await db.get(Finding, fid) is None:
                    obs = Decimal(str(rng.randint(10000, 120000)))
                    exp_v = Decimal("80000.00")
                    diff = abs(obs - exp_v).quantize(Decimal("0.01"))
                    db.add(Finding(
                        id=fid,
                        organization_id=oid,
                        rule_run_id=rrid,
                        finding_fingerprint=f_fp,
                        rule_code=rule_code,
                        rule_version="1.0.0",
                        summary=f"[Synthetic Demo {rule_code}] Variance / completeness review indicator observed during automated check on grant #{idx+1:03d}.",
                        observed_amount=obs,
                        expected_amount=exp_v,
                        difference_amount=diff,
                        severity=sev_list[idx % len(sev_list)],
                        data_completeness="complete" if idx % 3 != 0 else "partial",
                        calculation_details={"rule_code": rule_code, "environment_scope": "synthetic_demo"},
                        created_at=now,
                    ))
                finding_rows.append((fid, oid))
            await db.flush()
            for idx, (fid, oid) in enumerate(finding_rows):
                if await db.get(FindingRecord, sid("findrec", idx)) is None:
                    db.add(FindingRecord(
                        id=sid("findrec", idx),
                        organization_id=oid,
                        finding_id=fid,
                        record_role="subject",
                        expenditure_id=exp_ids[idx][0],
                    ))
            await db.flush()

            for idx in range(100):
                fid, oid = finding_rows[idx]
                rcid = sid("revcase", idx)
                st = case_statuses[idx % len(case_statuses)]
                if await db.get(ReviewCase, rcid) is None:
                    db.add(ReviewCase(
                        id=rcid,
                        organization_id=oid,
                        finding_id=fid,
                        assigned_reviewer_user_id=reviewer_user.id,
                        status=st,
                        version=1,
                        review_deadline=date.today() + timedelta(days=(idx % 21) + 1),
                        reviewer_decision="verified_consistent" if st == "resolved" else "pending",
                        created_at=now,
                        updated_at=now,
                        closed_at=now if st in ("resolved", "unsubstantiated") else None,
                    ))

            await db.commit()

        # Verify clean separation counts
        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        await db.execute(text("SELECT set_config('app.public_read_mode', 'true', true)"))
        for scope in ("real_world", "synthetic_demo"):
            orgs = (await db.execute(select(func.count(Organization.id)).where(Organization.environment_scope == scope))).scalar_one()
            projs = (await db.execute(select(func.count(Project.id)).join(Organization, Organization.id == Project.organization_id).where(Organization.environment_scope == scope))).scalar_one()
            grants = (await db.execute(select(func.count(Grant.id)).where(Grant.environment_scope == scope))).scalar_one()
            recs = (await db.execute(select(func.count(FundingReceipt.id)).where(FundingReceipt.environment_scope == scope))).scalar_one()
            insts = (await db.execute(select(func.count(GrantInstallment.id)).join(Organization, Organization.id == GrantInstallment.organization_id).where(Organization.environment_scope == scope))).scalar_one()
            exps = (await db.execute(select(func.count(Expenditure.id)).where(Expenditure.environment_scope == scope))).scalar_one()
            docs = (await db.execute(select(func.count(Document.id)).where(Document.environment_scope == scope))).scalar_one()
            finds = (await db.execute(select(func.count(Finding.id)).join(Organization, Organization.id == Finding.organization_id).where(Organization.environment_scope == scope))).scalar_one()
            cases = (await db.execute(select(func.count(ReviewCase.id)).join(Organization, Organization.id == ReviewCase.organization_id).where(Organization.environment_scope == scope))).scalar_one()
            print(
                f"[{scope}] orgs={orgs} projects={projs} grants={grants} "
                f"txns={recs + insts + exps} (receipts={recs}, installments={insts}, expenditures={exps}) "
                f"docs={docs} findings={finds} review_cases={cases}"
            )


if __name__ == "__main__":
    asyncio.run(main())
