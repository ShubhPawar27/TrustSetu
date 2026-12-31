"""Pending governance decisions require evidence beyond deployment configuration."""
from pathlib import Path

import pytest

from ml.mlops.config import PENDING_GOVERNANCE_DECISIONS, load_mlops_config


def test_configuration_cannot_approve_pending_decisions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRUSTSETU_DECISIONS_APPROVED", ",".join(PENDING_GOVERNANCE_DECISIONS))
    path = tmp_path / "config.yaml"
    path.write_text(
        "allow_real_ngo_data: true\ngovernance:\n"
        "  pending_decisions: []\n  production_rollout_enabled: true\n",
        encoding="utf-8",
    )
    config = load_mlops_config(config_path=path, base_dir=tmp_path)
    assert config.pending_decisions == PENDING_GOVERNANCE_DECISIONS
    assert config.allow_real_ngo_data is False
    assert config.production_rollout_enabled is False


def test_missing_configuration_preserves_restricted_defaults(tmp_path: Path) -> None:
    config = load_mlops_config(config_path=tmp_path / "missing.yaml", base_dir=tmp_path)
    assert config.pending_decisions == PENDING_GOVERNANCE_DECISIONS
    assert config.production_rollout_enabled is False
    assert config.auto_retrain_enabled is False
    assert config.auto_promote_enabled is False
