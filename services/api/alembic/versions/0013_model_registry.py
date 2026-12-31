"""Phase 15.7 transactional model registry metadata and protected events."""
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE ml_model_versions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            model_id VARCHAR(128) NOT NULL,
            version VARCHAR(128) NOT NULL,
            metadata JSONB NOT NULL,
            UNIQUE (model_id, version),
            CHECK (metadata->>'model_id' = model_id),
            CHECK (metadata->>'version' = version),
            CHECK (metadata->>'lifecycle_state' IN (
                'EXPERIMENTAL', 'REGISTERED', 'VALIDATED', 'STAGING_APPROVED',
                'PRODUCTION_APPROVED', 'ACTIVE', 'DEPRECATED', 'RETIRED', 'REVOKED'))
        )
    """)
    op.execute("CREATE UNIQUE INDEX ml_model_one_active ON ml_model_versions (model_id) WHERE metadata->>'lifecycle_state' = 'ACTIVE'")
    op.execute("""
        CREATE TABLE ml_model_events (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            sequence_number BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE,
            model_id VARCHAR(128) NOT NULL,
            version VARCHAR(128) NOT NULL,
            event JSONB NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
            FOREIGN KEY (model_id, version) REFERENCES ml_model_versions (model_id, version)
        )
    """)
    op.execute("""
        CREATE FUNCTION reject_ml_event_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'Model registry events are append-only'; END; $$
    """)
    op.execute("CREATE TRIGGER ml_events_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON ml_model_events FOR EACH STATEMENT EXECUTE FUNCTION reject_ml_event_mutation()")
    op.execute("""
        DO $$
        BEGIN
          REVOKE ALL ON ml_model_versions, ml_model_events FROM PUBLIC;
          GRANT SELECT, INSERT, UPDATE ON ml_model_versions TO trustsetu_app;
          REVOKE DELETE, TRUNCATE ON ml_model_versions FROM trustsetu_app;
          GRANT SELECT, INSERT ON ml_model_events TO trustsetu_app;
          REVOKE UPDATE, DELETE, TRUNCATE ON ml_model_events FROM trustsetu_app;
        EXCEPTION
          WHEN undefined_object THEN
            NULL;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE ml_model_events")
    op.execute("DROP FUNCTION reject_ml_event_mutation()")
    op.execute("DROP TABLE ml_model_versions")
