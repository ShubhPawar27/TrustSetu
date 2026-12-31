"""Transactional persistence for the existing model registry service.

Requires Alembic revision 0013 and a dedicated privileged MLOps connection.
Ordinary application roles have no access to these operational metadata tables.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator

import psycopg
from psycopg.types.json import Jsonb

from ml.mlops.model_registry import ModelRegistry


class PostgresModelRegistry(ModelRegistry):
    def __init__(self, *args: Any, database_url: str, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._database_url = database_url
        self._connection: ContextVar[Any] = ContextVar("registry_connection", default=None)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._connection.get() is not None:
            yield
            return
        with psycopg.connect(self._database_url) as connection:
            # Serialize all registry mutations, including registration before artifacts
            # are written. The lock is released on commit, rollback or connection loss.
            connection.execute("SELECT pg_advisory_xact_lock(157360)")
            token = self._connection.set(connection)
            try:
                yield
            finally:
                self._connection.reset(token)

    def _load(self) -> dict[str, Any]:
        with self.transaction():
            rows = self._connection.get().execute(
                "SELECT metadata FROM ml_model_versions ORDER BY model_id, version"
            ).fetchall()
            models = [row[0] for row in rows]
            return {
                "models": models,
                "active_pointers": {
                    model["model_id"]: {"version": model["version"]}
                    for model in models if model["lifecycle_state"] == "ACTIVE"
                },
            }

    def _save(self, data: dict[str, Any]) -> None:
        connection = self._connection.get()
        if connection is None:
            raise RuntimeError("Registry mutation requires a transaction")
        # Demote old active rows before inserting the new active state.
        for model in sorted(data["models"], key=lambda row: row["lifecycle_state"] == "ACTIVE"):
            connection.execute(
                "INSERT INTO ml_model_versions (model_id, version, metadata) VALUES (%s, %s, %s) "
                "ON CONFLICT (model_id, version) DO UPDATE SET metadata = EXCLUDED.metadata",
                (model["model_id"], model["version"], Jsonb(model)),
            )

    def _record_event(self, **event: Any) -> None:
        connection = self._connection.get()
        if connection is None:
            raise RuntimeError("Registry event requires a transaction")
        connection.execute(
            "INSERT INTO ml_model_events (model_id, version, event) VALUES (%s, %s, %s)",
            (event["model_id"], event["version"], Jsonb(event)),
        )

    def register_model(self, **kwargs: Any) -> dict[str, Any]:
        with self.transaction():
            return super().register_model(**kwargs)

    def transition_state(self, **kwargs: Any) -> dict[str, Any]:
        with self.transaction():
            return super().transition_state(**kwargs)

    def list_events(self, model_id: str | None = None) -> list[dict[str, Any]]:
        with self.transaction():
            rows = self._connection.get().execute(
                "SELECT event, created_at FROM ml_model_events "
                "WHERE (%s::text IS NULL OR model_id = %s) ORDER BY sequence_number",
                (model_id, model_id),
            ).fetchall()
            return [dict(row[0], timestamp=row[1].isoformat()) for row in rows]
