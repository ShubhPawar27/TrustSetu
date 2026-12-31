"""
ml/mlops/artifact_store.py — Private, Immutable, Checksum-Verified Artifact Storage (Phase 15.6).

Supports:
- LocalPrivateArtifactStore (default zero-dependency private filesystem store)
- MinIOArtifactStore (optional S3-compatible private bucket via boto3 when available)
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ml.mlops.config import MlopsConfig
from ml.mlops.security import (
    MlopsSecurityError,
    safe_join,
    sanitize_identifier,
    validate_safe_artifact_format,
)


class ArtifactIntegrityError(RuntimeError):
    """Raised when artifact checksum verification fails or artifact is missing/tampered."""


class ArtifactStorageUnavailableError(RuntimeError):
    """Raised when the configured artifact storage backend is unreachable."""


@dataclass(frozen=True)
class StoredArtifactRef:
    model_id: str
    version: str
    filename: str
    storage_backend: str
    storage_uri: str
    sha256: str
    bytes: int


def compute_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class LocalPrivateArtifactStore:
    """Private, immutable local artifact store with opaque versioned keys and SHA-256 checks."""

    def __init__(self, root_dir: Path, config: MlopsConfig | None = None) -> None:
        self.root_dir = root_dir.resolve()
        self.config = config or MlopsConfig()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _artifact_path(self, model_id: str, version: str, filename: str) -> Path:
        mid = sanitize_identifier(model_id, "model_id")
        ver = sanitize_identifier(version, "version")
        fname = sanitize_identifier(filename, "filename")
        return safe_join(self.root_dir, mid, f"v{ver}", fname)

    def put_file(self, *, model_id: str, version: str, source_path: Path) -> StoredArtifactRef:
        if not source_path.exists():
            raise FileNotFoundError(f"Source artifact not found: {source_path}")
        validate_safe_artifact_format(source_path, self.config)

        dest = self._artifact_path(model_id, version, source_path.name)
        data = source_path.read_bytes()
        sha = compute_sha256_bytes(data)

        if dest.exists():
            existing_sha = compute_sha256_bytes(dest.read_bytes())
            if existing_sha == sha:
                return StoredArtifactRef(
                    model_id=model_id,
                    version=version,
                    filename=source_path.name,
                    storage_backend="local_private",
                    storage_uri=f"local://{model_id}/v{version}/{source_path.name}",
                    sha256=sha,
                    bytes=len(data),
                )
            raise MlopsSecurityError(
                f"Immutable artifact conflict: '{model_id}/v{version}/{source_path.name}' already exists with a different checksum."
            )

        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        try:
            os.chmod(dest, 0o600)
        except OSError:
            pass

        return StoredArtifactRef(
            model_id=model_id,
            version=version,
            filename=source_path.name,
            storage_backend="local_private",
            storage_uri=f"local://{model_id}/v{version}/{source_path.name}",
            sha256=sha,
            bytes=len(data),
        )

    def get_verified_path(self, *, model_id: str, version: str, filename: str, expected_sha256: str) -> Path:
        dest = self._artifact_path(model_id, version, filename)
        if not dest.exists():
            raise ArtifactIntegrityError(f"Artifact missing from store: {model_id}/v{version}/{filename}")
        actual_sha = compute_sha256_bytes(dest.read_bytes())
        if actual_sha != expected_sha256:
            raise ArtifactIntegrityError(
                f"SHA-256 checksum mismatch for {model_id}/v{version}/{filename}: "
                f"expected {expected_sha256}, got {actual_sha}"
            )
        return dest

    def verify_artifact(self, *, model_id: str, version: str, filename: str, expected_sha256: str) -> bool:
        try:
            self.get_verified_path(
                model_id=model_id, version=version, filename=filename, expected_sha256=expected_sha256
            )
            return True
        except ArtifactIntegrityError:
            return False


class MinIOArtifactStore:
    """Optional S3-compatible private artifact store (MinIO / AWS S3)."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        bucket: str = "ml-artifacts-private",
        prefix: str = "models",
        region: str = "ap-south-1",
        config: MlopsConfig | None = None,
        client: Any = None,
    ) -> None:
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        self.config = config or MlopsConfig()
        if client is not None:
            self._client = client
        else:
            try:
                import boto3
                from botocore.client import Config as BotoConfig
            except ImportError as exc:
                raise ArtifactStorageUnavailableError("boto3 is required for MinIOArtifactStore") from exc
            self._client = boto3.client(
                "s3",
                endpoint_url=endpoint_url,
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                region_name=region,
                config=BotoConfig(signature_version="s3v4", connect_timeout=5, read_timeout=15),
            )

    def _object_key(self, model_id: str, version: str, filename: str) -> str:
        mid = sanitize_identifier(model_id, "model_id")
        ver = sanitize_identifier(version, "version")
        fname = sanitize_identifier(filename, "filename")
        return f"{self.prefix}/{mid}/v{ver}/{fname}"

    def ensure_private_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self.bucket)
        except Exception as exc:
            try:
                self._client.create_bucket(Bucket=self.bucket)
            except Exception as create_exc:
                raise ArtifactStorageUnavailableError("Private ML artifact bucket unavailable") from (create_exc or exc)

    def put_file(self, *, model_id: str, version: str, source_path: Path) -> StoredArtifactRef:
        if not source_path.exists():
            raise FileNotFoundError(f"Source artifact not found: {source_path}")
        validate_safe_artifact_format(source_path, self.config)
        self.ensure_private_bucket()
        key = self._object_key(model_id, version, source_path.name)
        data = source_path.read_bytes()
        sha = compute_sha256_bytes(data)
        try:
            self._client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                Metadata={"sha256": sha, "model_id": model_id, "version": version},
            )
        except Exception as exc:
            raise ArtifactStorageUnavailableError("Failed to store artifact in MinIO/S3") from exc
        return StoredArtifactRef(
            model_id=model_id,
            version=version,
            filename=source_path.name,
            storage_backend="minio_private",
            storage_uri=f"s3://{self.bucket}/{key}",
            sha256=sha,
            bytes=len(data),
        )

    def get_verified_bytes(self, *, model_id: str, version: str, filename: str, expected_sha256: str) -> bytes:
        key = self._object_key(model_id, version, filename)
        try:
            resp = self._client.get_object(Bucket=self.bucket, Key=key)
            data = resp["Body"].read()
        except Exception as exc:
            raise ArtifactStorageUnavailableError(f"Failed to retrieve artifact {key}") from exc
        actual = compute_sha256_bytes(data)
        if actual != expected_sha256:
            raise ArtifactIntegrityError(
                f"SHA-256 mismatch for s3://{self.bucket}/{key}: expected {expected_sha256}, got {actual}"
            )
        return bytes(data)


def get_artifact_store(config: MlopsConfig | None = None) -> LocalPrivateArtifactStore:
    cfg = config or MlopsConfig()
    return LocalPrivateArtifactStore(cfg.local_store_root, config=cfg)
