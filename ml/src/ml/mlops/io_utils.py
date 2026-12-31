"""
ml/mlops/io_utils.py — Cross-process atomic file persistence & tamper-evident hash chaining.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

try:
    from filelock import FileLock
except ImportError:  # pragma: no cover - fallback when imported outside ml/.venv
    FileLock = None  # type: ignore[misc, assignment]


class _LockState:
    def __init__(self, lock_file: str, timeout: float) -> None:
        self.rlock = threading.RLock()
        self.flock = FileLock(lock_file, timeout=timeout) if FileLock is not None else None
        self.depth = 0


_IN_PROCESS_LOCKS: dict[str, _LockState] = {}
_LOCKS_GUARD = threading.Lock()


def atomic_write_text(target: Path, content: str, encoding: str = "utf-8") -> None:
    """Write atomically via same-directory temp file + fsync + os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=f".{target.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding) as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def append_chained_jsonl(jsonl_path: Path, payload: dict[str, Any]) -> dict[str, Any]:
    """
    Append a JSONL event linked to the previous line's SHA-256 digest.
    Note: While local JSONL files are not WORM-enforced by OS root, hash chaining
    exposes silent line deletion or mid-file mutation on verification.
    """
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    prev_hash = "0" * 64
    if jsonl_path.exists():
        lines = [ln for ln in jsonl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if lines:
            last = json.loads(lines[-1])
            prev_hash = str(last.get("event_sha256") or ("0" * 64))

    enriched = dict(payload)
    enriched["prev_event_sha256"] = prev_hash
    canonical = json.dumps(enriched, sort_keys=True, default=str).encode("utf-8")
    enriched["event_sha256"] = hashlib.sha256(canonical).hexdigest()

    line = json.dumps(enriched, sort_keys=True, default=str) + "\n"
    with jsonl_path.open("a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())
    return enriched


def verify_chained_jsonl(jsonl_path: Path) -> dict[str, Any]:
    """Verify hash-chain integrity across an append-only JSONL file."""
    if not jsonl_path.exists():
        return {"valid": True, "event_count": 0, "broken_index": None}
    lines = [ln for ln in jsonl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    expected_prev = "0" * 64
    for idx, line in enumerate(lines):
        row = json.loads(line)
        recorded_hash = row.pop("event_sha256", None)
        if recorded_hash is None:
            # Legacy pre-chain entry; reset expectation if present
            expected_prev = "0" * 64
            continue
        if row.get("prev_event_sha256") != expected_prev:
            return {"valid": False, "event_count": len(lines), "broken_index": idx}
        canonical = json.dumps(row, sort_keys=True, default=str).encode("utf-8")
        actual_hash = hashlib.sha256(canonical).hexdigest()
        if actual_hash != recorded_hash:
            return {"valid": False, "event_count": len(lines), "broken_index": idx}
        expected_prev = recorded_hash
    return {"valid": True, "event_count": len(lines), "broken_index": None}


@contextmanager
def lock_for(path: Path, timeout: float = 15.0) -> Iterator[None]:
    """Acquire an in-process reentrant + cross-process OS file lock for a registry path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_file = path.with_suffix(path.suffix + ".lock")
    key = str(lock_file.resolve())
    with _LOCKS_GUARD:
        state = _IN_PROCESS_LOCKS.get(key)
        if state is None:
            state = _LockState(str(lock_file), timeout=timeout)
            _IN_PROCESS_LOCKS[key] = state

    state.rlock.acquire()
    try:
        if state.depth == 0 and state.flock is not None:
            state.flock.acquire()
        state.depth += 1
        try:
            yield
        finally:
            state.depth -= 1
            if state.depth == 0 and state.flock is not None and state.flock.is_locked:
                state.flock.release()
    finally:
        state.rlock.release()
