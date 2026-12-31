"""
Unit tests for ProofExtract worker_adapter Windows/host error translation & transient PermissionError retry.
"""
from __future__ import annotations

import subprocess
from unittest.mock import patch

import pytest

from trustsetu.modules.proofextract.worker_adapter import (
    ProofExtractWorkerError,
    run_isolated_proofextract_worker,
)


def test_worker_adapter_retries_once_on_transient_permission_error() -> None:
    calls = {"n": 0}

    def _flaky_run(*_args, **_kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise PermissionError(5, "Access is denied")
        return subprocess.CompletedProcess(
            args=["python"],
            returncode=0,
            stdout='{"status": "needs_manual_review", "fields": []}',
            stderr="",
        )

    with patch("trustsetu.modules.proofextract.worker_adapter.subprocess.run", side_effect=_flaky_run):
        res = run_isolated_proofextract_worker(
            b"%PDF-1.4\n",
            "test.pdf",
            "doc-1",
            "ver-1",
            "a" * 64,
            "contrast_deskew",
            10.0,
        )
    assert calls["n"] == 2
    assert res["status"] == "needs_manual_review"


def test_worker_adapter_fails_closed_when_permission_error_persists() -> None:
    with patch(
        "trustsetu.modules.proofextract.worker_adapter.subprocess.run",
        side_effect=PermissionError(5, "Access is denied"),
    ), pytest.raises(ProofExtractWorkerError) as exc_info:
        run_isolated_proofextract_worker(
            b"%PDF-1.4\n",
            "test.pdf",
            "doc-1",
            "ver-1",
            "a" * 64,
            "contrast_deskew",
            10.0,
        )
    assert exc_info.value.code == "WORKER_LAUNCH_DENIED"
