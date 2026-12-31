"""Regression tests for Windows subprocess tree shutdown and temp log file cleanup (`verify_backend.py`)."""

from __future__ import annotations

import errno
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS_DIR = str(Path(__file__).resolve().parents[4] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import verify_backend  # noqa: E402


def test_terminate_proc_releases_venv_child_handle_and_unlinks_log(tmp_path: Path) -> None:
    log_path = tmp_path / "subprocess_stdout.log"
    fh = log_path.open("w", encoding="utf-8")
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    proc = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import sys, time; sys.stdout.write('alive\\n'); sys.stdout.flush(); time.sleep(30)",
        ],
        stdout=fh,
        stderr=subprocess.STDOUT,
        creationflags=flags,
        text=True,
    )
    try:
        # Wait briefly so Windows venvlauncher has spawned its child interpreter holding stdout.
        time.sleep(0.4)
        verify_backend._terminate_proc(proc)
    finally:
        if not fh.closed:
            fh.close()

    assert proc.poll() is not None
    verify_backend.cleanup_temp_file(log_path)
    assert not log_path.exists()


def test_cleanup_temp_file_retries_transient_lock_and_raises_unexpected(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    target = tmp_path / "locked.log"
    target.write_text("probe", encoding="utf-8")

    # 1. Transient WinError 32 on first 2 attempts, succeeds on 3rd
    attempts = {"count": 0}
    real_unlink = Path.unlink

    def _flaky_unlink(self: Path, missing_ok: bool = False) -> None:
        attempts["count"] += 1
        if attempts["count"] <= 2:
            err = PermissionError(errno.EACCES, "Sharing violation")
            err.winerror = 32  # type: ignore[attr-defined]
            raise err
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", _flaky_unlink)
    verify_backend.cleanup_temp_file(target, retries=4, delay_s=0.005)
    assert attempts["count"] == 3
    assert not target.exists()

    # 2. Non-lock unexpected OSError must never be suppressed
    other = tmp_path / "unexpected.log"
    other.write_text("probe", encoding="utf-8")

    def _fatal_unlink(self: Path, missing_ok: bool = False) -> None:
        raise OSError(errno.EIO, "Simulated I/O error")

    monkeypatch.setattr(Path, "unlink", _fatal_unlink)
    with pytest.raises(OSError):
        verify_backend.cleanup_temp_file(other, retries=3, delay_s=0.001)
