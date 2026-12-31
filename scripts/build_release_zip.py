"""
Clean Pre-Pilot Release Packager & Verifier for TrustSetu360 x JANVISHWAS (Step 12).

Produces:
  releases/trustsetu360-pre-pilot-v0.1.0.zip
  releases/trustsetu360-pre-pilot-v0.1.0.sha256

Strictly excludes secrets, .env files, virtual environments, node_modules,
caches, private backups, .git, local runtime PIDs/logs, and generated build dirs.
Verifies extraction and SHA-256 manifest integrity in a temporary isolated dir.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
import zipfile
from pathlib import Path

VERSION = "0.1.0"
REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "releases"
ZIP_NAME = f"trustsetu360-pre-pilot-v{VERSION}.zip"
ZIP_PATH = OUT_DIR / ZIP_NAME

EXCLUDED_DIRS = frozenset({
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".local-runtime",
    "dist",
    "releases",
    "models_cache",
    "backups",
    "test-results",
    "playwright-report",
    ".playwright-cli",
    ".tmp_cache",
    "pgdata",
    "miniodata",
    "uploads",
    "private-evidence",
    "logs",
    "pg_backups",
    "htmlcov",
})

EXCLUDED_FILE_NAMES = frozenset({
    ".env",
    ".env.local",
    ".env.production",
    ".env.staging",
    ".secrets",
    "cookies.txt",
    ".coverage",
    "coverage.xml",
    "junit.xml",
})

EXCLUDED_SUFFIXES = (
    ".pyc",
    ".pyo",
    ".log",
    ".pid",
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".dump",
    ".sql.gz",
    ".zip",
    ".tar.gz",
    ".joblib",
    ".onnx",
    ".parquet",
)


EXCLUDED_REL_PREFIXES = (
    "ml/datasets/proofextract_v2/documents/",
    "ml/datasets/raw/financial/large/",
    "ml/datasets/processed/financial/large/",
    "ml/datasets/processed/features/large/",
)


def _should_skip(rel_path: Path) -> bool:
    for part in rel_path.parts:
        if part in EXCLUDED_DIRS:
            return True
    posix = rel_path.as_posix()
    if any(posix.startswith(p) for p in EXCLUDED_REL_PREFIXES):
        return True
    name = rel_path.name
    lower = name.lower()
    if lower in EXCLUDED_FILE_NAMES:
        return True
    if lower.startswith(".env.") and lower not in {".env.example", ".env.staging.example"}:
        return True
    if lower.endswith(EXCLUDED_SUFFIXES):
        return True
    return False


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_files: list[dict[str, object]] = []
    skipped_count = 0

    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        candidates: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
            # Prune excluded directories in-place so os.walk never enters node_modules/.venv/.git
            rel_dir = Path(dirpath).relative_to(REPO_ROOT)
            kept: list[str] = []
            for d in sorted(dirnames):
                if d in EXCLUDED_DIRS:
                    continue
                sub_posix = (rel_dir / d).as_posix() + "/"
                if any(sub_posix == p or sub_posix.startswith(p) for p in EXCLUDED_REL_PREFIXES):
                    continue
                kept.append(d)
            dirnames[:] = kept
            dp = Path(dirpath)
            for fname in sorted(filenames):
                candidates.append(dp / fname)
        for path in candidates:
            rel = path.relative_to(REPO_ROOT)
            if _should_skip(rel):
                skipped_count += 1
                continue
            arcname = rel.as_posix()
            raw = path.read_bytes()
            sha = _sha256_bytes(raw)
            zf.writestr(arcname, raw)
            manifest_files.append({"path": arcname, "bytes": len(raw), "sha256": sha})

        manifest = {
            "package": "trustsetu360-janvishwas",
            "version": VERSION,
            "stage": "pre-pilot",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "production_verdict": "NO-GO (pending D-01..D-22, PRD-D-05, PRD-D-16, D-22 staging host, ClamAV)",
            "file_count": len(manifest_files),
            "exclusions_applied": sorted(EXCLUDED_DIRS),
            "bulk_generated_excluded": list(EXCLUDED_REL_PREFIXES),
            "files": manifest_files,
        }
        zf.writestr("RELEASE_MANIFEST.json", json.dumps(manifest, indent=2).encode("utf-8"))

    zip_bytes = ZIP_PATH.read_bytes()
    zip_sha = _sha256_bytes(zip_bytes)
    (OUT_DIR / f"trustsetu360-pre-pilot-v{VERSION}.sha256").write_text(f"{zip_sha}  {ZIP_NAME}\n", encoding="utf-8")

    # Isolated extraction + integrity verification
    with tempfile.TemporaryDirectory(prefix="ts360_rel_verify_") as tmp:
        tmp_root = Path(tmp)
        with zipfile.ZipFile(ZIP_PATH, "r") as zf:
            names = set(zf.namelist())
            assert ".env" not in names, "SECRET LEAK: .env present inside ZIP!"
            assert ".env.staging" not in names, "SECRET LEAK: .env.staging present inside ZIP!"
            zf.extractall(tmp_root)
        loaded_manifest = json.loads((tmp_root / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
        for entry in loaded_manifest["files"]:
            extracted = tmp_root / str(entry["path"])
            assert extracted.exists(), f"Missing extracted file: {entry['path']}"
            assert _sha256_bytes(extracted.read_bytes()) == entry["sha256"], f"SHA mismatch: {entry['path']}"

    result = {
        "zip_path": str(ZIP_PATH),
        "size_bytes": len(zip_bytes),
        "size_mb": round(len(zip_bytes) / (1024 * 1024), 2),
        "sha256": zip_sha,
        "packaged_files": len(manifest_files),
        "skipped_files": skipped_count,
        "extraction_verified": True,
        "secret_env_excluded": True,
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
