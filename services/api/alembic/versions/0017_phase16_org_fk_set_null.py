"""Phase 16 — Set ON DELETE SET NULL on nullable organization_id audit/outbox columns.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-02
"""
from __future__ import annotations

from alembic import op

revision: str = "0017"
down_revision: str = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for tbl in ("integration_sync_runs", "integration_webhook_events", "notification_outbox"):
        op.execute(
            f"UPDATE {tbl} SET organization_id = NULL "
            "WHERE organization_id IS NOT NULL "
            "AND NOT EXISTS (SELECT 1 FROM organizations o WHERE o.id = organization_id)"
        )
        op.drop_constraint(f"{tbl}_organization_id_fkey", tbl, type_="foreignkey")
        op.create_foreign_key(
            f"{tbl}_organization_id_fkey",
            tbl,
            "organizations",
            ["organization_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    for tbl in ("notification_outbox", "integration_webhook_events", "integration_sync_runs"):
        op.execute(
            f"UPDATE {tbl} SET organization_id = NULL "
            "WHERE organization_id IS NOT NULL "
            "AND NOT EXISTS (SELECT 1 FROM organizations o WHERE o.id = organization_id)"
        )
        op.drop_constraint(f"{tbl}_organization_id_fkey", tbl, type_="foreignkey")
        op.create_foreign_key(
            f"{tbl}_organization_id_fkey",
            tbl,
            "organizations",
            ["organization_id"],
            ["id"],
            ondelete="RESTRICT",
        )
