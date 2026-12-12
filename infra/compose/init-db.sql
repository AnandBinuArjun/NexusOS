-- Runs once on fresh PostgreSQL initialization inside Docker Compose.
-- Creates pgvector extension and strictly separated roles:
--   1. nexusos_migrator: privileged schema owner (used only by migrations)
--   2. nexusos_app:      non-owner, NOBYPASSRLS runtime role (used by API/worker)
-- NOTE: Passwords below are LOCAL DEV ONLY. In staging/prod use Secrets Manager.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'nexusos_migrator') THEN
    CREATE ROLE nexusos_migrator WITH LOGIN PASSWORD 'change_me_local_mig_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE;
  END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'nexusos_app') THEN
    CREATE ROLE nexusos_app WITH LOGIN PASSWORD 'change_me_local_app_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
  END IF;
END
$$;

GRANT CONNECT ON DATABASE nexusos TO nexusos_migrator, nexusos_app;
GRANT CREATE, USAGE ON SCHEMA public TO nexusos_migrator;
GRANT USAGE ON SCHEMA public TO nexusos_app;
ALTER DEFAULT PRIVILEGES FOR ROLE nexusos_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO nexusos_app;
ALTER DEFAULT PRIVILEGES FOR ROLE nexusos_migrator IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO nexusos_app;
