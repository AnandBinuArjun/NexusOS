-- NexusOS Phase 2 PostgreSQL Schema & RLS Migration
-- Sales (quotes, quote_lines, orders), Finance (draft invoices),
-- Governance (approvals), Durable Workflows (workflows, workflow_versions, workflow_runs, step_runs).
-- Executed by privileged schema owner role: nexusos_migrator.

BEGIN;

-- ============================================================================
-- Sales Domain: Quotes, Quote Lines, Orders
-- ============================================================================
CREATE TABLE IF NOT EXISTS quotes (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  opportunity_id uuid,
  account_id uuid,
  quote_number varchar(64) NOT NULL,
  quote_version integer NOT NULL DEFAULT 1,
  status varchar(32) NOT NULL DEFAULT 'draft' CHECK (
    status IN ('draft', 'pending_approval', 'approved', 'rejected', 'accepted', 'expired')
  ),
  subtotal numeric(19, 4) NOT NULL DEFAULT 0.0000 CHECK (subtotal >= 0),
  tax_total numeric(19, 4) NOT NULL DEFAULT 0.0000 CHECK (tax_total >= 0),
  total numeric(19, 4) NOT NULL DEFAULT 0.0000 CHECK (total >= 0),
  currency char(3) NOT NULL DEFAULT 'GBP',
  notes text NOT NULL DEFAULT '',
  accepted_evidence text,
  accepted_at timestamptz,
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, quote_number, quote_version),
  FOREIGN KEY (tenant_id, opportunity_id) REFERENCES opportunities(tenant_id, id),
  FOREIGN KEY (tenant_id, account_id) REFERENCES accounts(tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_quotes_tenant_status ON quotes(tenant_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS quote_lines (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  quote_id uuid NOT NULL,
  sku varchar(80) NOT NULL,
  description varchar(255) NOT NULL,
  quantity numeric(19, 4) NOT NULL CHECK (quantity > 0),
  unit_price numeric(19, 4) NOT NULL CHECK (unit_price >= 0),
  tax_rate numeric(7, 4) NOT NULL DEFAULT 0.0000 CHECK (tax_rate >= 0 AND tax_rate <= 1),
  line_subtotal numeric(19, 4) NOT NULL CHECK (line_subtotal >= 0),
  line_tax numeric(19, 4) NOT NULL CHECK (line_tax >= 0),
  line_total numeric(19, 4) NOT NULL CHECK (line_total >= 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, quote_id) REFERENCES quotes(tenant_id, id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_quote_lines_tenant_quote ON quote_lines(tenant_id, quote_id);

CREATE TABLE IF NOT EXISTS orders (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  quote_id uuid NOT NULL,
  quote_version integer NOT NULL,
  account_id uuid,
  order_number varchar(64) NOT NULL,
  status varchar(32) NOT NULL DEFAULT 'accepted' CHECK (
    status IN ('accepted', 'in_fulfilment', 'completed', 'cancelled')
  ),
  subtotal numeric(19, 4) NOT NULL CHECK (subtotal >= 0),
  tax_total numeric(19, 4) NOT NULL CHECK (tax_total >= 0),
  total numeric(19, 4) NOT NULL CHECK (total >= 0),
  currency char(3) NOT NULL DEFAULT 'GBP',
  accepted_evidence text NOT NULL DEFAULT '',
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, order_number),
  UNIQUE (tenant_id, quote_id, quote_version),
  FOREIGN KEY (tenant_id, quote_id) REFERENCES quotes(tenant_id, id),
  FOREIGN KEY (tenant_id, account_id) REFERENCES accounts(tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_orders_tenant_status ON orders(tenant_id, status, created_at DESC);

-- ============================================================================
-- Finance Domain: Draft Invoices (No autonomous posting in Phase 2)
-- ============================================================================
CREATE TABLE IF NOT EXISTS invoices (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  order_id uuid NOT NULL,
  account_id uuid,
  invoice_number varchar(64) NOT NULL,
  status varchar(32) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'void')),
  subtotal numeric(19, 4) NOT NULL CHECK (subtotal >= 0),
  tax_total numeric(19, 4) NOT NULL CHECK (tax_total >= 0),
  total numeric(19, 4) NOT NULL CHECK (total >= 0),
  currency char(3) NOT NULL DEFAULT 'GBP',
  due_date date,
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, invoice_number),
  UNIQUE (tenant_id, order_id),
  FOREIGN KEY (tenant_id, order_id) REFERENCES orders(tenant_id, id),
  FOREIGN KEY (tenant_id, account_id) REFERENCES accounts(tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_invoices_tenant_status ON invoices(tenant_id, status, created_at DESC);

-- ============================================================================
-- Governance: Bound Approvals (action_hash, resource_version, SoD, expiry)
-- ============================================================================
CREATE TABLE IF NOT EXISTS approvals (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  resource_type varchar(64) NOT NULL,
  resource_id uuid NOT NULL,
  resource_version integer NOT NULL,
  risk_tier varchar(8) NOT NULL CHECK (risk_tier IN ('R0', 'R1', 'R2', 'R3')),
  action_type varchar(120) NOT NULL,
  action_hash char(64) NOT NULL,
  requested_by uuid NOT NULL REFERENCES users(id),
  approver_id uuid REFERENCES users(id),
  status varchar(32) NOT NULL DEFAULT 'pending' CHECK (
    status IN ('pending', 'approved', 'rejected', 'expired', 'invalidated')
  ),
  decision_reason text,
  expires_at timestamptz NOT NULL,
  decided_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_approvals_tenant_status ON approvals(tenant_id, status, created_at DESC);

-- ============================================================================
-- Durable Workflow Engine: Versioned Recipes, Runs & Step Attempts
-- ============================================================================
CREATE TABLE IF NOT EXISTS workflows (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  slug varchar(120) NOT NULL,
  name varchar(200) NOT NULL,
  description text NOT NULL DEFAULT '',
  enabled boolean NOT NULL DEFAULT true,
  active_version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, slug)
);

CREATE TABLE IF NOT EXISTS workflow_versions (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  workflow_id uuid NOT NULL,
  version_number integer NOT NULL,
  definition jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, workflow_id, version_number),
  FOREIGN KEY (tenant_id, workflow_id) REFERENCES workflows(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS workflow_runs (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  workflow_id uuid NOT NULL,
  workflow_version integer NOT NULL,
  trigger_type varchar(64) NOT NULL DEFAULT 'manual',
  idempotency_key varchar(200),
  status varchar(32) NOT NULL DEFAULT 'queued' CHECK (
    status IN ('queued', 'running', 'waiting_approval', 'succeeded', 'failed', 'cancelled', 'compensating')
  ),
  input_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
  output_payload jsonb,
  error_message text,
  started_by uuid NOT NULL REFERENCES users(id),
  correlation_id varchar(128) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, workflow_id, idempotency_key),
  FOREIGN KEY (tenant_id, workflow_id) REFERENCES workflows(tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_workflow_runs_tenant_status ON workflow_runs(tenant_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS step_runs (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  workflow_run_id uuid NOT NULL,
  step_key varchar(120) NOT NULL,
  attempt integer NOT NULL DEFAULT 1,
  status varchar(32) NOT NULL CHECK (
    status IN ('queued', 'running', 'waiting_approval', 'succeeded', 'failed', 'skipped')
  ),
  output_ref jsonb,
  error_message text,
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, workflow_run_id) REFERENCES workflow_runs(tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_step_runs_tenant_run ON step_runs(tenant_id, workflow_run_id, started_at ASC);

-- ============================================================================
-- Row-Level Security (Default Deny + FORCE RLS)
-- ============================================================================
DO $$
DECLARE
  tbl text;
  p2_tables text[] := ARRAY[
    'quotes',
    'quote_lines',
    'orders',
    'invoices',
    'approvals',
    'workflows',
    'workflow_versions',
    'workflow_runs',
    'step_runs'
  ];
BEGIN
  FOREACH tbl IN ARRAY p2_tables LOOP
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
