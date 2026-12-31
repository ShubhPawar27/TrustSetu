"""
Real-World Permitted Public Data Ingestion Script (Phase 17).

Connects exclusively to permitted, unauthenticated, open-licensed public sources:
1. World Bank Search API v2 (India development operations, CC BY 4.0)
2. UNICEF / IATI India Activity Registry XML feed (CC BY 4.0 / IATI Standard 2.03)
3. UN SDG API (India indicators, M49=356, Open Data)
4. IATI Registry CKAN API (`iatiregistry.org`, public publisher & India dataset catalog)

All committed records carry `environment_scope='real_world'` and authentic
`data_origin='INTERNATIONAL_PUBLIC'` / `'GOVERNMENT_PUBLIC_API'` source provenance.
NEVER scrapes CAPTCHA-gated portals, bypasses HTTP 403/auth, or fabricates Indian NGO filings.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timezone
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

from trustsetu.core.database import AsyncSessionLocal, engine
from trustsetu.models.evidence import SourceRecord
from trustsetu.models.finance import Expenditure, FundingReceipt, Grant, Project
from trustsetu.models.identity import Organization, User
from trustsetu.models.ingestion import FundingAgency, GrantInstallment
from trustsetu.modules.ingestion.service import sync_real_public_source
from trustsetu.modules.ingestion.sources_registry import ensure_default_data_sources


async def main() -> None:
    engine.echo = False
    async with AsyncSessionLocal() as db:
        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        await db.execute(text("SELECT set_config('app.public_read_mode', 'true', true)"))

        admin = (
            await db.execute(select(User).order_by(User.created_at.asc()).limit(1))
        ).scalar_one()
        actor_id = admin.id

        sources = await ensure_default_data_sources(db)
        print(f"Registered data sources: {len(sources)}")

        print("1) Syncing World Bank India projects (live API)...")
        wb_res = await sync_real_public_source(
            db, source_key="world_bank_india", actor_user_id=actor_id, limit=350
        )
        await db.commit()
        print(f"   world_bank_india -> status={wb_res.get('status')} committed={wb_res.get('committed_records')} valid={wb_res.get('valid_records')} dup={wb_res.get('duplicate_records')}")

        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        print("2) Syncing IATI / UNICEF India XML activities & financial transactions...")
        iati_res = await sync_real_public_source(
            db, source_key="iati_public_xml", actor_user_id=actor_id, limit=500
        )
        await db.commit()
        print(f"   iati_public_xml -> status={iati_res.get('status')} committed={iati_res.get('committed_records')} valid={iati_res.get('valid_records')} dup={iati_res.get('duplicate_records')}")

        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        print("3) Syncing UN SDG India indicators...")
        sdg_res = await sync_real_public_source(
            db, source_key="un_sdg_india", actor_user_id=actor_id, limit=100
        )
        await db.commit()
        print(f"   un_sdg_india -> status={sdg_res.get('status')} committed={sdg_res.get('committed_records')} valid={sdg_res.get('valid_records')} dup={sdg_res.get('duplicate_records')}")

        # Summary of real_world records in PostgreSQL
        await db.execute(text("SELECT set_config('app.integration_admin_mode', 'true', true)"))
        await db.execute(text("SELECT set_config('app.public_read_mode', 'true', true)"))
        orgs_real = (await db.execute(select(func.count(Organization.id)).where(Organization.environment_scope == "real_world"))).scalar_one()
        grants_real = (await db.execute(select(func.count(Grant.id)).where(Grant.environment_scope == "real_world"))).scalar_one()
        projs_real = (await db.execute(select(func.count(Project.id)).join(Organization, Organization.id == Project.organization_id).where(Organization.environment_scope == "real_world"))).scalar_one()
        rec_real = (await db.execute(select(func.count(FundingReceipt.id)).where(FundingReceipt.environment_scope == "real_world"))).scalar_one()
        inst_real = (await db.execute(select(func.count(GrantInstallment.id)).join(Organization, Organization.id == GrantInstallment.organization_id).where(Organization.environment_scope == "real_world"))).scalar_one()
        exp_real = (await db.execute(select(func.count(Expenditure.id)).where(Expenditure.environment_scope == "real_world"))).scalar_one()
        src_real = (await db.execute(select(func.count(SourceRecord.id)).where(SourceRecord.environment_scope == "real_world"))).scalar_one()
        ag_real = (await db.execute(select(func.count(FundingAgency.id)).where(FundingAgency.environment_scope == "real_world"))).scalar_one()

        print("\n=== REAL_WORLD DATABASE TOTALS ===")
        print(f"organizations (real_world): {orgs_real}")
        print(f"funding_agencies (real_world): {ag_real}")
        print(f"projects (real_world): {projs_real}")
        print(f"grants (real_world): {grants_real}")
        print(f"funding_receipts (real_world): {rec_real}")
        print(f"grant_installments (real_world): {inst_real}")
        print(f"expenditures (real_world): {exp_real}")
        print(f"total_real_transactions (receipts + installments + expenditures): {rec_real + inst_real + exp_real}")
        print(f"source_records (real_world): {src_real}")


if __name__ == "__main__":
    asyncio.run(main())
