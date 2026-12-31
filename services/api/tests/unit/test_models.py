"""Unit tests verifying that all 23 P0 tables + Phase 10 reported_balances + Phase 15.2 ProofExtract + Phase 15.3 ExplainMyAlert + Phase 15.7 AI Registry & P1 Project Milestones (30 total) are defined in ORM metadata."""

# Import all models to populate Base.metadata
import trustsetu.models  # noqa: F401
from trustsetu.core.database import Base


def test_all_tables_registered():
    expected_tables = {
        "external_financial_adjustments",
        # Identity (5)
        "users",
        "platform_roles",
        "organizations",
        "organization_memberships",
        "reviewer_assignments",
        # Finance (8: 6 P0 + reported_balances RULE-05 + Phase 15.7 P1 project_milestones)
        "projects",
        "project_milestones",
        "grants",
        "funding_receipts",
        "budget_allocations",
        "import_batches",
        "expenditures",
        "reported_balances",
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
        # Phase 15.2 ProofExtract (2, gated off by default until D-17/D-18)
        "document_extractions",
        "document_extraction_corrections",
        # Phase 15.3 ExplainMyAlert (1, immutable explanation versions)
        "finding_explanations",
        # Phase 15.7 Transactional AI Model Registry (2)
        "ml_model_versions",
        "ml_model_events",
        # Phase 16 External Integrations, Provenance & Notification Outbox (6)
        "integration_providers",
        "organization_external_references",
        "integration_sync_runs",
        "external_source_observations",
        "integration_webhook_events",
        "notification_outbox",
        # Phase 17 Real-World Data Sources, Ingestion & Normalized Entities (9)
        "funding_agencies",
        "government_schemes",
        "donors",
        "organization_registrations",
        "organization_addresses",
        "grant_installments",
        "data_sources",
        "ingestion_batches",
        "raw_ingestion_records",
    }

    registered_tables = set(Base.metadata.tables.keys())
    assert registered_tables == expected_tables, f"Difference: {expected_tables ^ registered_tables}"
    assert len(registered_tables) == 46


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
