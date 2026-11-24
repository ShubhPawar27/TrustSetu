"""Unit tests verifying that all 23 P0 tables are defined in ORM metadata."""

from trustsetu.core.database import Base
# Import all models to populate Base.metadata
import trustsetu.models  # noqa: F401


def test_all_23_tables_registered():
    expected_tables = {
        # Identity (5)
        "users",
        "platform_roles",
        "organizations",
        "organization_memberships",
        "reviewer_assignments",
        # Finance (6)
        "projects",
        "grants",
        "funding_receipts",
        "budget_allocations",
        "import_batches",
        "expenditures",
        # Evidence (4)
        "documents",
        "document_versions",
        "evidence_links",
        "source_records",
        # Reconciliation (3)
        "rule_runs",
        "findings",
        "finding_records",
        # Review (2)
        "review_cases",
        "review_events",
        # Publication (2)
        "public_snapshots",
        "public_snapshot_items",
        # Audit (1)
        "audit_events",
    }

    registered_tables = set(Base.metadata.tables.keys())
    assert registered_tables == expected_tables, f"Difference: {expected_tables ^ registered_tables}"
    assert len(registered_tables) == 23


def test_table_primary_keys_and_columns():
    users_table = Base.metadata.tables["users"]
    assert "id" in users_table.c
    assert users_table.c.id.primary_key

    exp_table = Base.metadata.tables["expenditures"]
    assert "amount" in exp_table.c
    assert "currency" in exp_table.c
    assert "organization_id" in exp_table.c

    snaps_table = Base.metadata.tables["public_snapshots"]
    assert "version_number" in snaps_table.c
    assert "status" in snaps_table.c
