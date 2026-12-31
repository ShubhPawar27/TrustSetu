"""Public connector synchronization must stop at source observation staging."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from trustsetu.modules.ingestion import service


@pytest.mark.asyncio
async def test_public_sync_preserves_missing_amount_and_stages_only(monkeypatch):
    source = SimpleNamespace(status="PUBLIC_DATA_AVAILABLE", data_origin="INTERNATIONAL_PUBLIC", official_url="https://projects.worldbank.org")
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = source
    db.execute.return_value = result
    rows = [{"external_record_id": "TEST", "ibrdcommamt": "250", "grantamt": None}]
    monkeypatch.setattr(service, "ensure_default_data_sources", AsyncMock())
    monkeypatch.setattr(service, "fetch_world_bank_india_projects", AsyncMock(return_value=rows))
    stage = AsyncMock(return_value={"id": str(uuid4()), "status": "staged"})
    monkeypatch.setattr(service, "stage_ingestion_batch", stage)
    commit = AsyncMock()
    monkeypatch.setattr(service, "commit_ingestion_batch", commit)
    await service.sync_real_public_source(db, source_key="world_bank_india", actor_user_id=uuid4())
    kwargs = stage.await_args.kwargs
    assert kwargs["target_entity"] == "source_observation"
    assert service._normalize_record(kwargs["raw_records"][0], target_entity=kwargs["target_entity"]) == (rows[0], None)
    commit.assert_not_awaited()
