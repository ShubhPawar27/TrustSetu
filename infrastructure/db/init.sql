-- TrustSetu360 database initialization
-- Creates restricted application role (the main trustsetu user is the owner/admin)
-- RLS policies are added in Alembic migrations.

-- Create an application-level role with limited permissions
-- Explicitly enforce NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'trustsetu_app') THEN
    CREATE ROLE trustsetu_app LOGIN PASSWORD 'change-me-app-local' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
  ELSE
    ALTER ROLE trustsetu_app NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
  END IF;
END $$;

-- Grant connect and usage
GRANT CONNECT ON DATABASE trustsetu TO trustsetu_app;
GRANT USAGE ON SCHEMA public TO trustsetu_app;
-- Default table permissions: SELECT, INSERT, UPDATE, DELETE (cannot DROP tables or alter schema)
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO trustsetu_app;
