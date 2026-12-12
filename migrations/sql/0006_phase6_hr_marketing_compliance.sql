-- NexusOS Phase 6 PostgreSQL Schema & RLS Migration
-- Marketing Consent/Suppression & Privacy/Compliance Data Subject Requests (DSR).
-- Note: Readiness controls only — NOT legal/regulatory certification.

BEGIN;

CREATE TABLE IF NOT EXISTS marketing_consents (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  email varchar(320) NOT NULL,
  channel varchar(32) NOT NULL CHECK (channel IN ('email', 'whatsapp', 'sms', 'voice')),
  opted_in boolean NOT NULL DEFAULT false,
  suppressed boolean NOT NULL DEFAULT false,
  lawful_basis varchar(64) NOT NULL DEFAULT 'consent',
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, email, channel)
);

CREATE TABLE IF NOT EXISTS data_subject_requests (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  subject_email varchar(320) NOT NULL,
  request_type varchar(32) NOT NULL CHECK (request_type IN ('export', 'delete', 'rectify')),
  regime varchar(32) NOT NULL DEFAULT 'UK_GDPR' CHECK (regime IN ('UK_GDPR', 'EU_GDPR', 'INDIA_DPDP')),
  legal_hold boolean NOT NULL DEFAULT false,
  status varchar(32) NOT NULL DEFAULT 'received' CHECK (
    status IN ('received', 'in_review', 'completed', 'blocked_legal_hold', 'rejected')
  ),
  reviewer_notes text,
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id)
);

DO $$
DECLARE
  tbl text;
  p6_tables text[] := ARRAY['marketing_consents', 'data_subject_requests'];
BEGIN
  FOREACH tbl IN ARRAY p6_tables LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', tbl);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', tbl);
    EXECUTE format('DROP POLICY IF EXISTS tenant_isolation_policy ON %I', tbl);
    EXECUTE format(
      'CREATE POLICY tenant_isolation_policy ON %I USING (tenant_id = app_current_tenant_id()) WITH CHECK (tenant_id = app_current_tenant_id())',
      tbl
    );
  END LOOP;
END
$$;

COMMIT;
