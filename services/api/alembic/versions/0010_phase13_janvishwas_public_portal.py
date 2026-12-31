"""Phase 13 — JANVISHWAS Public Portal indexes, restricted read views, and public DB role.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-26
"""
from __future__ import annotations

from alembic import op

revision: str = "0010"
down_revision: str = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # -------------------------------------------------------------------------
    # 1. Trigram extension + partial search/sort/detail indexes (published only)
    # -------------------------------------------------------------------------
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.execute("""
        CREATE INDEX IF NOT EXISTS public_snapshots_pub_published_at_idx
        ON public_snapshots (published_at DESC, public_name ASC, organization_id ASC)
        WHERE status = 'published'
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS public_snapshots_pub_geo_sector_idx
        ON public_snapshots (lower(public_state), lower(public_district), lower(public_sector))
        WHERE status = 'published'
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS public_snapshots_pub_name_trgm_idx
        ON public_snapshots USING gin (public_name gin_trgm_ops)
        WHERE status = 'published'
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS public_snapshot_items_snapshot_created_idx
        ON public_snapshot_items (snapshot_id, created_at ASC, id ASC)
    """)

    # -------------------------------------------------------------------------
    # 2. Restricted column-allowlisted public read views (security_invoker=true)
    # -------------------------------------------------------------------------
    op.execute("""
        CREATE OR REPLACE VIEW v_janvishwas_published_ngos
        WITH (security_invoker = true) AS
        SELECT
            ps.id AS snapshot_id,
            ps.organization_id,
            ps.version_number,
            ps.public_name,
            ps.public_state,
            ps.public_district,
            ps.public_sector,
            ps.public_description,
            ps.reporting_period_start,
            ps.reporting_period_end,
            ps.published_at
        FROM public_snapshots ps
        WHERE ps.status = 'published'
    """)

    op.execute("""
        CREATE OR REPLACE VIEW v_janvishwas_published_items
        WITH (security_invoker = true) AS
        SELECT
            psi.id,
            psi.organization_id,
            psi.snapshot_id,
            psi.item_type,
            psi.label,
            psi.amount_value,
            psi.text_value,
            psi.currency,
            psi.public_source_name,
            psi.public_source_status,
            psi.public_source_date,
            psi.public_source_url,
            psi.created_at
        FROM public_snapshot_items psi
        INNER JOIN public_snapshots ps
            ON ps.id = psi.snapshot_id
           AND ps.organization_id = psi.organization_id
        WHERE ps.status = 'published'
    """)

    # -------------------------------------------------------------------------
    # 3. Dedicated least-privilege anonymous read role (janvishwas_public)
    # -------------------------------------------------------------------------
    op.execute("""
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'janvishwas_public') THEN
            CREATE ROLE janvishwas_public NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
          ELSE
            ALTER ROLE janvishwas_public NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
          END IF;

          REVOKE ALL ON ALL TABLES IN SCHEMA public FROM janvishwas_public;
          REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM janvishwas_public;
          REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM janvishwas_public;
          GRANT USAGE ON SCHEMA public TO janvishwas_public;

          -- Only published-filtered RLS tables (underlying security_invoker views) and the views themselves
          GRANT SELECT ON public_snapshots TO janvishwas_public;
          GRANT SELECT ON public_snapshot_items TO janvishwas_public;
          GRANT SELECT ON v_janvishwas_published_ngos TO janvishwas_public;
          GRANT SELECT ON v_janvishwas_published_items TO janvishwas_public;

          -- Grant view SELECT to trustsetu_app as well
          GRANT SELECT ON v_janvishwas_published_ngos TO trustsetu_app;
          GRANT SELECT ON v_janvishwas_published_items TO trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
          REVOKE ALL ON v_janvishwas_published_items FROM trustsetu_app;
          REVOKE ALL ON v_janvishwas_published_ngos FROM trustsetu_app;
          REVOKE ALL ON ALL TABLES IN SCHEMA public FROM janvishwas_public;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)
    op.execute("DROP VIEW IF EXISTS v_janvishwas_published_items")
    op.execute("DROP VIEW IF EXISTS v_janvishwas_published_ngos")
    op.execute("DROP INDEX IF EXISTS public_snapshot_items_snapshot_created_idx")
    op.execute("DROP INDEX IF EXISTS public_snapshots_pub_name_trgm_idx")
    op.execute("DROP INDEX IF EXISTS public_snapshots_pub_geo_sector_idx")
    op.execute("DROP INDEX IF EXISTS public_snapshots_pub_published_at_idx")
