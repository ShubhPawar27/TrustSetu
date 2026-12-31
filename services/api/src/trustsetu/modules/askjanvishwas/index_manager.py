"""
Live AskJANVISHWAS Public Profile & Vector/BM25 Index Synchronizer.

Maintains an authoritative in-process `AskJanvishwasEngine` synchronized strictly
with PostgreSQL `public_snapshots WHERE status = 'published'` and hooks into
publication replacement (`approve_and_publish_snapshot`) and `retract_published_snapshot`
so retracted or superseded disclosures disappear immediately.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trustsetu.core.config import get_settings
from trustsetu.models.review_publication import PublicSnapshot, PublicSnapshotItem
from trustsetu.modules.askjanvishwas.ml_bridge import (
    get_explanation_providers_module,
    get_retrieval_ml_module,
)
from trustsetu.modules.disclosures.cache_invalidation import get_public_snapshot_cache
from trustsetu.modules.disclosures.repository import set_public_rls
from trustsetu.modules.janvishwas.public_projection import build_enhanced_public_profile


class AskJanvishwasIndexManager:
    """Thread/async-safe lifecycle coordinator for public Q&A corpus & conversation state."""

    def __init__(self) -> None:
        self._engine: Any = None
        self._last_cache_generation: int = -1

    def _build_provider(self) -> Any:
        settings = get_settings()
        providers_mod = get_explanation_providers_module()
        return providers_mod.resolve_provider(
            ai_provider=settings.AI_PROVIDER,
            llm_enabled=settings.ASKJANVISHWAS_LLM_ENABLED,
            app_env=settings.APP_ENV,
            allow_in_production=settings.ASKJANVISHWAS_ALLOW_LLM_IN_PRODUCTION,
            privacy_approved=settings.AI_PROVIDER_PRIVACY_APPROVED,
            api_key=settings.AI_API_KEY,
            base_url=settings.AI_PROVIDER_BASE_URL,
            model_id=settings.AI_MODEL_ID,
            timeout_seconds=settings.AI_TIMEOUT_SECONDS,
        )

    async def load_published_profiles_from_db(self, db: AsyncSession) -> list[dict[str, Any]]:
        """Query strictly `published` snapshots under public RLS and project them cleanly."""
        await set_public_rls(db)
        snapshots = list(
            (
                await db.execute(
                    select(PublicSnapshot)
                    .where(
                        PublicSnapshot.status == "published",
                        PublicSnapshot.environment_scope == "real_world",
                    )
                    .order_by(PublicSnapshot.published_at.desc(), PublicSnapshot.public_name.asc())
                )
            )
            .scalars()
            .all()
        )
        if not snapshots:
            return []

        snap_ids = [s.id for s in snapshots]
        all_items = list(
            (
                await db.execute(
                    select(PublicSnapshotItem)
                    .where(PublicSnapshotItem.snapshot_id.in_(snap_ids))
                    .order_by(
                        PublicSnapshotItem.created_at.asc(),
                        PublicSnapshotItem.item_type.asc(),
                        PublicSnapshotItem.id.asc(),
                    )
                )
            )
            .scalars()
            .all()
        )
        items_by_snap: dict[UUID, list[PublicSnapshotItem]] = {}
        for it in all_items:
            items_by_snap.setdefault(it.snapshot_id, []).append(it)

        profiles: list[dict[str, Any]] = []
        for snap in snapshots:
            prof = build_enhanced_public_profile(snap, items_by_snap.get(snap.id, []))
            prof["publication"]["status"] = snap.status
            profiles.append(prof)
        return profiles

    async def get_engine(self, db: AsyncSession) -> Any:
        """Return an engine guaranteed synchronized with the latest publication generation."""
        cache = get_public_snapshot_cache()
        current_gen = cache.generation
        if self._engine is None or self._last_cache_generation != current_gen:
            ml_mod = get_retrieval_ml_module()
            profiles = await self.load_published_profiles_from_db(db)
            conv_mgr = self._engine.conversations if self._engine is not None else None
            self._engine = ml_mod.AskJanvishwasEngine(
                profiles,
                provider=self._build_provider(),
                conversation_manager=conv_mgr,
            )
            self._last_cache_generation = current_gen
        return self._engine

    def invalidate_organization(self, organization_id: UUID | str) -> None:
        """Immediately remove stale organization vectors and conversation memory."""
        self._last_cache_generation = -1
        if self._engine is not None:
            self._engine.invalidate_organization(str(organization_id), None)

    def invalidate_all(self) -> None:
        """Reset cached retrieval engine cleanly (used on model rollback or artifact reload)."""
        self._last_cache_generation = -1
        self._engine = None

    def clear_conversation(self, conversation_id: str) -> bool:
        if self._engine is None:
            return False
        return bool(self._engine.conversations.clear_session(conversation_id))


_INDEX_MANAGER = AskJanvishwasIndexManager()


def get_askjanvishwas_index_manager() -> AskJanvishwasIndexManager:
    return _INDEX_MANAGER
