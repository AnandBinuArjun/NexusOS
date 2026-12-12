"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface ReportsOverview {
  tenant_slug: string;
  generated_at: string;
  pipeline_value_by_currency: Record<string, string>;
  quotes_total: number;
  quotes_accepted: number;
  quote_conversion_rate: number;
  draft_invoices_count: number;
  draft_invoice_totals_by_currency: Record<string, string>;
  open_tickets_count: number;
  workflow_runs_by_status: Record<string, number>;
  ai_queries_total: number;
  ai_abstention_rate: number;
  data_freshness: string;
}

export default function ReportsPage() {
  const [data, setData] = useState<ReportsOverview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<ReportsOverview>("/reports/overview").then(setData).catch((err) => setError(err.message));
  }, []);

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Reports &amp; Metrics</h1>
          <p className="page-subtitle">Tenant-scoped live read-model metrics with explicit freshness.</p>
        </div>
        {data && <span className="badge badge-success">Freshness: {data.data_freshness}</span>}
      </div>
      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {!data ? (
        <div className="card empty-state">Loading live metrics…</div>
      ) : (
        <div className="kpi-grid">
          <div className="card"><div className="kpi-label">Quotes Total / Accepted</div><div className="kpi-value">{data.quotes_total} / {data.quotes_accepted}</div><div className="kpi-meta">Conversion: {(data.quote_conversion_rate * 100).toFixed(1)}%</div></div>
          <div className="card"><div className="kpi-label">Draft Invoices</div><div className="kpi-value">{data.draft_invoices_count}</div><div className="kpi-meta">Unposted drafts (Phase 2)</div></div>
          <div className="card"><div className="kpi-label">Open Support Tickets</div><div className="kpi-value">{data.open_tickets_count}</div></div>
          <div className="card"><div className="kpi-label">AI Queries</div><div className="kpi-value">{data.ai_queries_total}</div><div className="kpi-meta">Abstention rate: {(data.ai_abstention_rate * 100).toFixed(1)}%</div></div>
        </div>
      )}
    </AppShell>
  );
}
