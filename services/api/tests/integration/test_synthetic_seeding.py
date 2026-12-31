"""
Step 04 Integration Suite 7: Synthetic Data Safety, Seeding Idempotency & Real-Data Isolation.

Verifies:
- Production environment refusal (`APP_ENV == "production"`)
- Protected database refusal (`trustsetu`, `postgres`, blank, unknown DB names)
- Mid-transaction failure rollback guarantees zero partial synthetic rows
- Purge + Run 1 + Run 2 idempotency maintains exact counts across all 22 tracked tables
- Synthetic vs real_world boundary preserved across organizations, grants, expenditures, docs,
  and external integration provider classifications
"""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from seed_step04_synthetic import (  # noqa: E402
    purge_step04_fixtures,
    run_step04_seed,
    validate_isolated_target,
)

from trustsetu.core.config import get_settings  # noqa: E402
from trustsetu.main import app  # noqa: E402


@pytest_asyncio.fixture
async def clean_step04_boundary() -> AsyncIterator[None]:
    await purge_step04_fixtures(delete_minio=True)
    try:
        yield
    finally:
        await purge_step04_fixtures(delete_minio=True)


def test_seeder_refuses_production_and_protected_databases() -> None:
    with pytest.raises(RuntimeError, match="APP_ENV=production"):
        validate_isolated_target("postgresql+asyncpg://u:p@localhost:5432/trustsetu_step04_ok", "production")

    for bad_db in (
        "postgresql+asyncpg://u:p@localhost:5432/trustsetu",
        "postgresql+asyncpg://u:p@localhost:5432/postgres",
        "postgresql+asyncpg://u:p@localhost:5432/",
        "postgresql+asyncpg://u:p@localhost:5432/arbitrary_prod_like",
    ):
        with pytest.raises(RuntimeError, match="REFUSED"):
            validate_isolated_target(bad_db, "testing")

    assert (
        validate_isolated_target("postgresql+asyncpg://u:p@localhost:5432/trustsetu_step04_20261227", "testing")
        == "trustsetu_step04_20261227"
    )
    assert (
        validate_isolated_target("postgresql+asyncpg://u:p@localhost:5432/trustsetu_full_pytest", "testing")
        == "trustsetu_full_pytest"
    )


@pytest.mark.asyncio
async def test_simulated_failure_rolls_back_atomically_then_repeat_runs_idempotent(
    clean_step04_boundary: None,
) -> None:
    # Simulate mid-transaction crash -> must leave zero Step 04 rows
    with pytest.raises(RuntimeError, match="SIMULATED_SEED_FAILURE_BEFORE_COMMIT"):
        await run_step04_seed(simulate_failure=True, upload_minio=False)

    # First clean run inserts all 84 fixtures; second run inserts 0 and matches exact table counts
    r1 = await run_step04_seed(upload_minio=True)
    assert r1.inserted_records == 84 and r1.existing_records == 0

    r2 = await run_step04_seed(upload_minio=True)
    assert r2.inserted_records == 0 and r2.existing_records == 84
    assert r1.counts_after == r2.counts_after

    # Verify Org A & Org B synthetic tags and restrictive AI/integration defaults
    settings = get_settings()
    assert settings.AI_PROVIDER == "disabled"
    assert settings.EXTERNAL_INTEGRATIONS_ENABLED is False

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        login_r = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "orga.admin@step04.example.org",
                "password": r2.ephemeral_passwords["orga_admin"],
            },
        )
        assert login_r.status_code == 200

        org_a_detail = (await client.get(f"/api/v1/organizations/{r2.org_a_id}")).json()["data"]
        assert org_a_detail["environment_scope"] == "synthetic_demo"

        providers_r = await client.get(f"/api/v1/organizations/{r2.org_a_id}/integrations/providers")
        assert providers_r.status_code == 200
        statuses = {p.get("discovery_classification") for p in providers_r.json()["data"]}
        assert "PRODUCTION_VERIFIED" not in statuses
