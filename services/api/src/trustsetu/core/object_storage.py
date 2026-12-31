"""
Private object storage abstraction — TrustSetu360 × JANVISHWAS (Decision D-08).

Supports S3-compatible private object storage (MinIO in local dev, S3 in prod).
Security rules:
- Bucket is strictly private (no public read policy).
- Storage keys are server-generated opaque paths; user filenames are NEVER used in keys.
- Credentials and storage_key values are NEVER returned to clients or logged.
- Uses bounded timeouts and standard botocore retries.
- Supports atomic cleanup on DB failure via delete_object().
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from trustsetu.core.config import get_settings
from trustsetu.core.errors import AppError

logger = logging.getLogger(__name__)


class StorageUnavailableError(AppError):
    """Raised when the private object storage backend cannot complete an operation."""

    def __init__(self, message: str = "Private document storage is currently unavailable.") -> None:
        from trustsetu.core.observability import get_operational_metrics

        get_operational_metrics().increment_failure("storage_failures")
        super().__init__(status_code=503, code="DEPENDENCY_UNAVAILABLE", message=message)


def build_object_key(organization_id: UUID, document_id: UUID, version_number: int) -> str:
    """
    Generate an opaque, collision-free private storage key.
    User-supplied filenames are deliberately excluded to prevent path traversal or leaks.
    """
    return f"orgs/{organization_id}/docs/{document_id}/v{version_number}/{uuid4().hex}"


def build_import_object_key(organization_id: UUID, batch_id: UUID) -> str:
    """
    Generate an opaque, collision-free private storage key for uploaded CSV import files.
    """
    return f"orgs/{organization_id}/imports/{batch_id}/{uuid4().hex}.csv"


class PrivateObjectStorage:
    """S3-compatible private storage adapter (MinIO / AWS S3)."""

    def __init__(self) -> None:
        settings = get_settings()
        self.provider = settings.STORAGE_PROVIDER
        self.bucket = settings.STORAGE_BUCKET
        self.signed_url_ttl = settings.SIGNED_URL_TTL_SECONDS

        client_kwargs: dict[str, Any] = {
            "service_name": "s3",
            "region_name": settings.STORAGE_REGION,
            "aws_access_key_id": settings.STORAGE_ACCESS_KEY_ID,
            "aws_secret_access_key": settings.STORAGE_SECRET_ACCESS_KEY,
            "config": BotoConfig(
                signature_version="s3v4",
                connect_timeout=min(5, settings.STORAGE_TIMEOUT_SECONDS),
                read_timeout=settings.STORAGE_TIMEOUT_SECONDS,
                retries={"max_attempts": 3, "mode": "standard"},
                s3={"addressing_style": "path"} if self.provider == "minio" else {},
            ),
        }
        if settings.STORAGE_ENDPOINT:
            client_kwargs["endpoint_url"] = settings.STORAGE_ENDPOINT

        self._client = boto3.client(**client_kwargs)
        self._bucket_verified = False

    def ensure_private_bucket(self) -> None:
        """Verify private bucket exists; create privately if missing in local MinIO."""
        if self._bucket_verified:
            return
        try:
            self._client.head_bucket(Bucket=self.bucket)
            self._bucket_verified = True
        except ClientError as exc:
            err_code = str(exc.response.get("Error", {}).get("Code", ""))
            if err_code in ("404", "NoSuchBucket") and self.provider == "minio":
                try:
                    self._client.create_bucket(Bucket=self.bucket)
                    self._bucket_verified = True
                    logger.info("Initialized private object storage bucket")
                except (BotoCoreError, ClientError) as create_exc:
                    logger.error("Failed to create private storage bucket", extra={"error_type": type(create_exc).__name__})
                    raise StorageUnavailableError() from create_exc
            else:
                logger.error("Private storage bucket check failed", extra={"code": err_code})
                raise StorageUnavailableError() from exc
        except BotoCoreError as exc:
            logger.error("Private storage connection error", extra={"error_type": type(exc).__name__})
            raise StorageUnavailableError() from exc

    def health_check(self) -> bool:
        """Check whether the private object store is reachable and bucket is accessible."""
        try:
            self.ensure_private_bucket()
            return True
        except StorageUnavailableError:
            return False

    def put_bytes(
        self,
        *,
        storage_key: str,
        data: bytes,
        content_type: str,
        sha256_checksum: str,
    ) -> None:
        """
        Upload immutable object bytes to private storage with server-side metadata.
        Applies SSE-S3 encryption when STORAGE_PROVIDER == 's3'.
        """
        self.ensure_private_bucket()
        kwargs: dict[str, Any] = {
            "Bucket": self.bucket,
            "Key": storage_key,
            "Body": data,
            "ContentType": content_type,
            "Metadata": {"sha256": sha256_checksum},
        }
        if self.provider == "s3":
            kwargs["ServerSideEncryption"] = "AES256"

        try:
            self._client.put_object(**kwargs)
        except (BotoCoreError, ClientError) as exc:
            logger.error(
                "Object storage upload failed",
                extra={"error_type": type(exc).__name__},
            )
            raise StorageUnavailableError("Unable to store document in private storage. Please retry.") from exc

    def stream_object(self, storage_key: str, chunk_size: int = 65536) -> Iterator[bytes]:
        """Stream object bytes from private storage in bounded chunks."""
        self.ensure_private_bucket()
        try:
            resp = self._client.get_object(Bucket=self.bucket, Key=storage_key)
            body = resp["Body"]
        except ClientError as exc:
            err_code = str(exc.response.get("Error", {}).get("Code", ""))
            logger.error("Object storage retrieval failed", extra={"code": err_code})
            if err_code in ("NoSuchKey", "404"):
                raise StorageUnavailableError("Stored document binary could not be retrieved.") from exc
            raise StorageUnavailableError() from exc
        except BotoCoreError as exc:
            logger.error("Object storage stream error", extra={"error_type": type(exc).__name__})
            raise StorageUnavailableError() from exc

        def _iter() -> Iterator[bytes]:
            try:
                while True:
                    chunk = body.read(chunk_size)
                    if not chunk:
                        break
                    yield chunk
            finally:
                body.close()

        return _iter()

    def get_bytes(self, storage_key: str) -> bytes:
        """Read complete object bytes (for bounded files/checksum verification)."""
        return b"".join(self.stream_object(storage_key))

    def object_exists(self, storage_key: str) -> bool:
        """Verify whether an object key exists in private storage."""
        self.ensure_private_bucket()
        try:
            self._client.head_object(Bucket=self.bucket, Key=storage_key)
            return True
        except (BotoCoreError, ClientError):
            return False

    def delete_object_safe(self, storage_key: str) -> None:
        """
        Best-effort cleanup used ONLY to remove an unreferenced object if a
        database transaction fails right after upload (prevents orphan objects).
        """
        try:
            self._client.delete_object(Bucket=self.bucket, Key=storage_key)
        except (BotoCoreError, ClientError) as exc:
            logger.warning(
                "Failed to clean up orphaned storage object",
                extra={"error_type": type(exc).__name__},
            )

    def generate_short_lived_presigned_url(
        self,
        storage_key: str,
        *,
        download_filename: str,
        content_type: str,
        ttl_seconds: int | None = None,
    ) -> str:
        """
        Generate a short-lived presigned GET URL (max bounded by configuration).
        Never expose permanently; callers prefer authorized streaming when possible.
        """
        self.ensure_private_bucket()
        ttl = min(ttl_seconds or self.signed_url_ttl, 300)
        try:
            return str(
                self._client.generate_presigned_url(
                    "get_object",
                    Params={
                        "Bucket": self.bucket,
                        "Key": storage_key,
                        "ResponseContentType": content_type,
                        "ResponseContentDisposition": f'attachment; filename="{download_filename}"',
                    },
                    ExpiresIn=ttl,
                )
            )
        except (BotoCoreError, ClientError) as exc:
            raise StorageUnavailableError() from exc


@lru_cache
def get_object_storage() -> PrivateObjectStorage:
    """Return configured private object storage client singleton."""
    return PrivateObjectStorage()
