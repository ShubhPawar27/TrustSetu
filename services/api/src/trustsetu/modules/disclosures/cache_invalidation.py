"""
Bounded Public Snapshot Cache & Cache-Control Strategy — TrustSetu360 × JANVISHWAS (Phase 12).

Security contract:
- Draft, returned, submitted, and moderation responses MUST set Cache-Control: private, no-store.
- Public JANVISHWAS endpoints cache ONLY already-projected public DTOs for a short TTL (30s)
  and invalidate synchronously upon any publish, supersession, or retraction commit.
- Never stores private ledgers, draft snapshots, or storage keys.
"""
from __future__ import annotations

import copy
import threading
import time
from typing import Any
from uuid import UUID

from fastapi import Response


class PublicSnapshotCache:
    def __init__(self, ttl_seconds: float = 30.0) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._profile_cache: dict[str, tuple[float, dict[str, Any], str]] = {}
        self._search_cache: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = {}
        self._generation: int = 1

    def get_profile(self, org_id: str) -> tuple[dict[str, Any], str] | None:
        now = time.monotonic()
        with self._lock:
            entry = self._profile_cache.get(org_id)
            if entry is None:
                return None
            exp, payload, etag = entry
            if now >= exp:
                self._profile_cache.pop(org_id, None)
                return None
            return copy.deepcopy(payload), etag

    def set_profile(self, org_id: str, payload: dict[str, Any], etag: str) -> None:
        with self._lock:
            self._profile_cache[org_id] = (
                time.monotonic() + self._ttl,
                copy.deepcopy(payload),
                etag,
            )

    def get_search(self, key: tuple[Any, ...]) -> dict[str, Any] | None:
        now = time.monotonic()
        with self._lock:
            entry = self._search_cache.get(key)
            if entry is None:
                return None
            exp, payload = entry
            if now >= exp:
                self._search_cache.pop(key, None)
                return None
            return copy.deepcopy(payload)

    def set_search(self, key: tuple[Any, ...], payload: dict[str, Any]) -> None:
        with self._lock:
            if len(self._search_cache) > 250:
                self._search_cache.clear()
            self._search_cache[key] = (
                time.monotonic() + self._ttl,
                copy.deepcopy(payload),
            )

    def invalidate_organization(self, organization_id: UUID | str) -> int:
        """Invalidate cached public profile & all search projections after commit."""
        org_str = str(organization_id)
        with self._lock:
            self._profile_cache.pop(org_str, None)
            self._search_cache.clear()
            self._generation += 1
            return self._generation

    def clear_all(self) -> int:
        with self._lock:
            self._profile_cache.clear()
            self._search_cache.clear()
            self._generation += 1
            return self._generation

    @property
    def generation(self) -> int:
        with self._lock:
            return self._generation


_PUBLIC_CACHE = PublicSnapshotCache(ttl_seconds=30.0)


def get_public_snapshot_cache() -> PublicSnapshotCache:
    return _PUBLIC_CACHE


def invalidate_public_profile_cache(organization_id: UUID | str) -> int:
    return _PUBLIC_CACHE.invalidate_organization(organization_id)


def reset_public_snapshot_cache() -> int:
    return _PUBLIC_CACHE.clear_all()


def set_private_no_store_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store, max-age=0"
    response.headers["Pragma"] = "no-cache"


def set_public_cache_headers(response: Response, *, etag: str | None = None) -> None:
    """Allow shared/conditional caching with mandatory revalidation so retractions apply immediately."""
    response.headers["Cache-Control"] = "public, max-age=0, must-revalidate"
    if etag:
        response.headers["ETag"] = etag
