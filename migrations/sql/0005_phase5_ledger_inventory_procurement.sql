-- NexusOS Phase 5 PostgreSQL Schema & RLS Migration
-- Double-entry Finance Ledger (journal_entries, journal_lines), Inventory & Procurement.
-- Note: Do not claim certified accounting/tax compliance without qualified review.

BEGIN;

CREATE TABLE IF NOT EXISTS journal_entries (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  entry_number varchar(64) NOT NULL,
  description text NOT NULL,
  status varchar(32) NOT NULL DEFAULT 'posted' CHECK (status IN ('draft', 'posted', 'reversed')),
  reversed_from_id uuid,
  posted_at timestamptz,
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, entry_number)
);

CREATE TABLE IF NOT EXISTS journal_lines (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  entry_id uuid NOT NULL,
  account_code varchar(64) NOT NULL,
  currency char(3) NOT NULL DEFAULT 'GBP',
  debit numeric(19, 4) NOT NULL DEFAULT 0.0000 CHECK (debit >= 0),
  credit numeric(19, 4) NOT NULL DEFAULT 0.0000 CHECK (credit >= 0),
  memo varchar(255) NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0)),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, entry_id) REFERENCES journal_entries(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS inventory_items (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  sku varchar(80) NOT NULL,
  name varchar(200) NOT NULL,
  on_hand numeric(19, 4) NOT NULL DEFAULT 0.0000 CHECK (on_hand >= 0),
  reserved numeric(19, 4) NOT NULL DEFAULT 0.0000 CHECK (reserved >= 0),
  CHECK (reserved <= on_hand),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, sku)
);

CREATE TABLE IF NOT EXISTS purchase_orders (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  po_number varchar(64) NOT NULL,
  supplier_name varchar(200) NOT NULL,
  status varchar(32) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'approved', 'received', 'cancelled')),
  total numeric(19, 4) NOT NULL CHECK (total >= 0),
  currency char(3) NOT NULL DEFAULT 'GBP',
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, po_number)
);

DO $$
DECLARE
  tbl text;
  p5_tables text[] := ARRAY[
    'journal_entries',
    'journal_lines',
    'inventory_items',
    'purchase_orders'
  ];
BEGIN
  FOREACH tbl IN ARRAY p5_tables LOOP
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

-- Prevent deletion of posted financial ledger rows at the DB privilege level.
REVOKE DELETE, TRUNCATE ON journal_entries, journal_lines FROM nexusos_app;
GRANT SELECT, INSERT, UPDATE ON journal_entries TO nexusos_app;
GRANT SELECT, INSERT ON journal_lines TO nexusos_app;

COMMIT;
