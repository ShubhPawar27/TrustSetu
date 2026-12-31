"""
Isolated subprocess worker launcher for ProofExtract document inference (Step 28).

Security controls:
- Executes in a clean OS subprocess with stripped environment (zero DB URLs,
  session secrets, CSRF keys, or MinIO storage credentials passed to the worker).
- Writes immutable bytes to a secure per-invocation temp file and removes it in finally.
- Enforces wall-clock timeout and page limits.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from trustsetu.core.config import get_settings


class ProofExtractWorkerError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _resolve_repo_ml_root() -> Path:
    # services/api/src/trustsetu/modules/proofextract/worker_adapter.py -> repo root -> ml/
    return Path(__file__).resolve().parents[6] / "ml"


def _resolve_worker_python_and_env(ml_root: Path) -> tuple[str, dict[str, str]]:
    settings = get_settings()
    if settings.PROOFEXTRACT_WORKER_PYTHON:
        py_exe = settings.PROOFEXTRACT_WORKER_PYTHON
    else:
        # Avoid Windows venv launcher stub double-CreateProcess when base interpreter exists,
        # since PYTHONPATH below already mounts ml/src and ml/.venv/Lib/site-packages.
        base_exe = getattr(sys, "_base_executable", None)
        py_exe = base_exe if (base_exe and Path(base_exe).exists()) else sys.executable

    ml_src = str(ml_root / "src")
    ml_site = str(ml_root / ".venv" / "Lib" / "site-packages")
    if not Path(ml_site).exists():
        # Linux / macOS fallback inside .venv
        for cand in (ml_root / ".venv" / "lib").glob("python*/site-packages"):
            ml_site = str(cand)
            break

    pythonpath_parts = [p for p in (ml_src, ml_site) if Path(p).exists()]

    # Explicitly stripped environment — NEVER pass DATABASE_URL, SESSION_SECRET, STORAGE_* keys
    clean_env: dict[str, str] = {
        "PYTHONPATH": os.pathsep.join(pythonpath_parts),
        "OMP_NUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "2",
        "PYTHONIOENCODING": "utf-8",
    }
    for sys_key in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "LOCALAPPDATA", "HOME"):
        if sys_key in os.environ:
            clean_env[sys_key] = os.environ[sys_key]

    return py_exe, clean_env


def run_isolated_proofextract_worker(
    doc_bytes: bytes,
    filename: str,
    document_id: str,
    version_id: str,
    expected_sha256: str,
    preprocess_profile: str,
    timeout_seconds: float,
) -> dict[str, Any]:
    """Run ml.document_ai.worker inside an isolated subprocess and parse JSON output."""
    ml_root = _resolve_repo_ml_root()
    if not (ml_root / "src" / "ml" / "document_ai" / "worker.py").exists():
        raise ProofExtractWorkerError(
            "DEPENDENCY_UNAVAILABLE",
            "ProofExtract worker package is not installed on this host.",
        )

    py_exe, clean_env = _resolve_worker_python_and_env(ml_root)
    suffix = Path(filename).suffix.lower() or ".bin"

    with tempfile.TemporaryDirectory(prefix="ts_pe_") as tmp_dir:
        tmp_file = Path(tmp_dir) / f"payload{suffix}"
        tmp_file.write_bytes(doc_bytes)
        cmd = [
            py_exe,
            "-m",
            "ml.document_ai.worker",
            "--file-path",
            str(tmp_file),
            "--filename",
            filename,
            "--document-id",
            document_id,
            "--version-id",
            version_id,
            "--expected-sha256",
            expected_sha256,
            "--preprocess-profile",
            preprocess_profile,
            "--timeout-seconds",
            str(timeout_seconds),
        ]
        proc: subprocess.CompletedProcess[str] | None = None
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                proc = subprocess.run(
                    cmd,
                    cwd=str(ml_root),
                    env=clean_env,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds + 10.0,
                    check=False,
                )
                break
            except subprocess.TimeoutExpired as exc:
                raise ProofExtractWorkerError(
                    "EXTRACTION_TIMEOUT",
                    f"ProofExtract worker exceeded {timeout_seconds}s timeout.",
                ) from exc
            except PermissionError as exc:
                if attempt < max_attempts - 1:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise ProofExtractWorkerError(
                    "WORKER_LAUNCH_DENIED",
                    "ProofExtract isolated worker could not be started due to host/sandbox process restrictions; manual entry remains available.",
                ) from exc
            except OSError as exc:
                raise ProofExtractWorkerError(
                    "WORKER_LAUNCH_FAILED",
                    "ProofExtract isolated worker process failed to launch; manual entry remains available.",
                ) from exc
        assert proc is not None

        if proc.returncode != 0:
            raise ProofExtractWorkerError(
                "WORKER_FAILED",
                "ProofExtract worker exited with a non-zero status; manual entry remains available.",
            )

        try:
            parsed = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise ProofExtractWorkerError(
                "INVALID_WORKER_OUTPUT",
                "ProofExtract worker produced invalid JSON output.",
            ) from exc
        if not isinstance(parsed, dict):
            raise ProofExtractWorkerError(
                "INVALID_WORKER_OUTPUT",
                "ProofExtract worker produced non-object JSON output.",
            )
        return parsed
