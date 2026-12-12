-- NexusOS Migration 0010: Onboarding Sessions & Workspace Settings
-- 1. Allow authenticated sessions before a first-time user creates/joins a tenant.
-- 2. Add tenant-level locale, timezone, and base currency configuration columns.
-- 3. Allow 'deleted' status on users for GDPR/DPDP anonymised account deletion.

BEGIN;

ALTER TABLE sessions
  ALTER COLUMN active_tenant_id DROP NOT NULL;

ALTER TABLE tenants
  ADD COLUMN IF NOT EXISTS locale varchar(16) NOT NULL DEFAULT 'en-US',
  ADD COLUMN IF NOT EXISTS timezone varchar(64) NOT NULL DEFAULT 'UTC',
  ADD COLUMN IF NOT EXISTS base_currency varchar(3) NOT NULL DEFAULT 'USD';

ALTER TABLE users DROP CONSTRAINT IF EXISTS users_status_check;
ALTER TABLE users ADD CONSTRAINT users_status_check
  CHECK (status IN ('active', 'disabled', 'deleted'));

COMMIT;
