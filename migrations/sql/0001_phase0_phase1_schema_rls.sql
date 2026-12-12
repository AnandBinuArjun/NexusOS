-- NexusOS Phase 0 & Phase 1 Authoritative PostgreSQL Schema & RLS Migration
-- Executed by privileged schema owner role: nexusos_migrator
-- Runtime role nexusos_app is non-owner and NOBYPASSRLS.

BEGIN;

-- Helper: returns current transaction-local tenant UUID or NULL (never leaks across pool reuse).
CREATE OR REPLACE FUNCTION app_current_tenant_id() RETURNS uuid AS $$
  SELECT NULLIF(current_setting('app.current_tenant_id', true), '')::uuid;
$$ LANGUAGE sql STABLE;

-- ============================================================================
-- Global / Identity Catalog Tables
-- ============================================================================
CREATE TABLE IF NOT EXISTS tenants (
  id uuid PRIMARY KEY,
  slug varchar(100) NOT NULL UNIQUE,
  name varchar(200) NOT NULL,
  status varchar(32) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'archived')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS users (
  id uuid PRIMARY KEY,
  oidc_subject varchar(255) NOT NULL UNIQUE,
  email varchar(320) NOT NULL,
  full_name varchar(200) NOT NULL,
  status varchar(32) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'disabled')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS roles (
  id uuid PRIMARY KEY,
  code varchar(64) NOT NULL UNIQUE,
  name varchar(120) NOT NULL,
  description text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS permissions (
  id uuid PRIMARY KEY,
  code varchar(120) NOT NULL UNIQUE,
  description text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS role_permissions (
  role_id uuid NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
  permission_id uuid NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
  PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE IF NOT EXISTS memberships (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  user_id uuid NOT NULL REFERENCES users(id),
  role_id uuid NOT NULL REFERENCES roles(id),
  status varchar(32) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'invited', 'suspended', 'revoked')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, user_id),
  UNIQUE (tenant_id, id)
);

-- ============================================================================
-- Phase 1 CRM Domain Tables (Tenant-owned, Composite Unique + Composite FKs)
-- ============================================================================
CREATE TABLE IF NOT EXISTS accounts (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  name varchar(255) NOT NULL,
  industry varchar(120),
  website varchar(255),
  status varchar(32) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'prospect', 'inactive')),
  owner_id uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_accounts_tenant_status ON accounts(tenant_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS contacts (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  account_id uuid,
  email varchar(320) NOT NULL,
  full_name varchar(200) NOT NULL,
  phone varchar(64),
  job_title varchar(120),
  status varchar(32) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'unsubscribed', 'archived')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, email),
  FOREIGN KEY (tenant_id, account_id) REFERENCES accounts(tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_contacts_tenant_account ON contacts(tenant_id, account_id);

CREATE TABLE IF NOT EXISTS leads (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  source varchar(64) NOT NULL,
  contact_email varchar(320) NOT NULL,
  contact_name varchar(200) NOT NULL,
  company_name varchar(255),
  intent text NOT NULL DEFAULT '',
  dedupe_key varchar(320) NOT NULL,
  status varchar(32) NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'qualified', 'converted', 'disqualified')),
  owner_id uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, dedupe_key)
);
CREATE INDEX IF NOT EXISTS ix_leads_tenant_status ON leads(tenant_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS opportunities (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  account_id uuid,
  title varchar(255) NOT NULL,
  stage varchar(64) NOT NULL DEFAULT 'qualification' CHECK (stage IN ('qualification', 'discovery', 'proposal', 'negotiation', 'closed_won', 'closed_lost')),
  amount numeric(19, 4) NOT NULL DEFAULT 0.0000 CHECK (amount >= 0),
  currency char(3) NOT NULL DEFAULT 'USD',
  expected_close_date date,
  owner_id uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, account_id) REFERENCES accounts(tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_opportunities_tenant_stage ON opportunities(tenant_id, stage, created_at DESC);

CREATE TABLE IF NOT EXISTS opportunity_stage_history (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  opportunity_id uuid NOT NULL,
  from_stage varchar(64),
  to_stage varchar(64) NOT NULL,
  changed_by uuid NOT NULL REFERENCES users(id),
  reason text NOT NULL DEFAULT '',
  correlation_id varchar(128) NOT NULL,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, opportunity_id) REFERENCES opportunities(tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_opp_history_tenant_opp ON opportunity_stage_history(tenant_id, opportunity_id, occurred_at DESC);

CREATE TABLE IF NOT EXISTS activities (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  entity_type varchar(64) NOT NULL CHECK (entity_type IN ('account', 'contact', 'lead', 'opportunity')),
  entity_id uuid NOT NULL,
  activity_type varchar(64) NOT NULL CHECK (activity_type IN ('note', 'call', 'email', 'meeting', 'task')),
  summary text NOT NULL,
  actor_id uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_activities_tenant_entity ON activities(tenant_id, entity_type, entity_id, created_at DESC);

-- ============================================================================
-- Cross-Cutting Platform Tables: Audit, Outbox, Inbox Dedupe, Idempotency
-- ============================================================================
CREATE TABLE IF NOT EXISTS audit_events (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  actor_id uuid NOT NULL,
  action varchar(120) NOT NULL,
  resource_type varchar(64) NOT NULL,
  resource_id varchar(128) NOT NULL,
  reason text NOT NULL DEFAULT '',
  correlation_id varchar(128) NOT NULL,
  before_snapshot jsonb,
  after_snapshot jsonb,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_audit_tenant_occurred ON audit_events(tenant_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS ix_audit_tenant_resource ON audit_events(tenant_id, resource_type, resource_id);

CREATE TABLE IF NOT EXISTS outbox (
  id uuid PRIMARY KEY,
  event_id uuid NOT NULL UNIQUE,
  event_type varchar(120) NOT NULL,
  schema_version integer NOT NULL DEFAULT 1,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  aggregate_id varchar(128) NOT NULL,
  aggregate_version integer NOT NULL DEFAULT 1,
  actor_id uuid NOT NULL,
  correlation_id varchar(128) NOT NULL,
  causation_id varchar(128),
  payload jsonb NOT NULL,
  status varchar(32) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'published', 'failed')),
  attempts integer NOT NULL DEFAULT 0,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz
);
CREATE INDEX IF NOT EXISTS ix_outbox_status_occurred ON outbox(status, occurred_at);

CREATE TABLE IF NOT EXISTS inbox_dedup (
  consumer_name varchar(120) NOT NULL,
  event_id uuid NOT NULL,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  processed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS idempotency_keys (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  actor_id uuid NOT NULL,
  route_key varchar(200) NOT NULL,
  idempotency_key varchar(200) NOT NULL,
  request_hash char(64) NOT NULL,
  response_status integer NOT NULL,
  response_body jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, actor_id, route_key, idempotency_key)
);

-- ============================================================================
-- Row-Level Security (Default Deny + FORCE RLS)
-- ============================================================================
DO $$
DECLARE
  tbl text;
  tenant_tables text[] := ARRAY[
    'accounts',
    'contacts',
    'leads',
    'opportunities',
    'opportunity_stage_history',
    'activities',
    'audit_events',
    'outbox',
    'inbox_dedup',
    'idempotency_keys'
  ];
BEGIN
  FOREACH tbl IN ARRAY tenant_tables LOOP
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

-- Append-only enforcement for audit_events at the DB privilege level.
REVOKE UPDATE, DELETE, TRUNCATE ON audit_events FROM nexusos_app;
GRANT SELECT, INSERT ON audit_events TO nexusos_app;

-- Keep memberships readable/writable only by migrator or scoped auth lookup.
ALTER TABLE memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE memberships FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS memberships_tenant_policy ON memberships;
CREATE POLICY memberships_tenant_policy ON memberships
  USING (
    tenant_id = app_current_tenant_id()
    OR user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid
  )
  WITH CHECK (tenant_id = app_current_tenant_id());

COMMIT;
