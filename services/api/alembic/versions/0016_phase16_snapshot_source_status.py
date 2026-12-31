"""Phase 16 — Allow API_RETRIEVED provenance status in public_snapshot_items.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-02
"""
from __future__ import annotations

from alembic import op

revision: str = "0016"
down_revision: str = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("snapshot_item_source_status_check", "public_snapshot_items", type_="check")
    op.create_check_constraint(
        "snapshot_item_source_status_check",
        "public_snapshot_items",
        "public_source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
        "'EXTERNAL_SOURCE_OBSERVED', 'API_RETRIEVED', 'NOT_ASSESSED', 'NOT_APPLICABLE')",
    )


def downgrade() -> None:
    op.drop_constraint("snapshot_item_source_status_check", "public_snapshot_items", type_="check")
    op.create_check_constraint(
        "snapshot_item_source_status_check",
        "public_snapshot_items",
        "public_source_status IN ('NGO_SUBMITTED', 'REVIEWED_FOR_CONSISTENCY', "
        "'EXTERNAL_SOURCE_OBSERVED', 'NOT_ASSESSED', 'NOT_APPLICABLE')",
    )
