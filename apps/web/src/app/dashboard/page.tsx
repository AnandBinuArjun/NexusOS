"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface DashboardSummary {
  tenant_slug: string;
  tenant_name: string;
  generated_at: string;
  accounts_count: number;
  contacts_count: number;
  leads_count: number;
  open_opportunities_count: number;
  pipeline_totals_by_currency: Record<string, string>;
  recent_audit_events_count: number;
  data_freshness: string;
}

export default function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<DashboardSummary>("/dashboard/summary")
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Dashboard</h1>
          <p className="page-subtitle">
            Live tenant-scoped metrics from the database. No fabricated or simulated KPIs.
          </p>
        </div>
        {data && (
          <span className="badge badge-success">
            Freshness: {data.data_freshness} · {new Date(data.generated_at).toLocaleTimeString()}
          </span>
        )}
      </div>

      {error && (
        <div className="banner banner-error" role="alert">
          {error}
        </div>
      )}

      {loading ? (
        <div className="card empty-state">Loading tenant summary…</div>
      ) : data ? (
        <>
          <div className="kpi-grid">
            <div className="card">
              <div className="kpi-label">Leads</div>
              <div className="kpi-value">{data.leads_count}</div>
              <div className="kpi-meta">
                <Link href="/crm/leads">View deduplicated leads →</Link>
              </div>
            </div>
            <div className="card">
              <div className="kpi-label">Accounts</div>
              <div className="kpi-value">{data.accounts_count}</div>
              <div className="kpi-meta">
                <Link href="/crm/accounts">View accounts →</Link>
              </div>
            </div>
            <div className="card">
              <div className="kpi-label">Open Opportunities</div>
              <div className="kpi-value">{data.open_opportunities_count}</div>
              <div className="kpi-meta">
                <Link href="/crm/pipeline">Open pipeline →</Link>
              </div>
            </div>
            <div className="card">
              <div className="kpi-label">Audit Events</div>
              <div className="kpi-value">{data.recent_audit_events_count}</div>
              <div className="kpi-meta">
                <Link href="/audit">Inspect audit trail →</Link>
              </div>
            </div>
          </div>

          <div className="card">
            <h2 style={{ margin: "0 0 12px", fontSize: 15 }}>Open Pipeline Value by Currency</h2>
            {Object.keys(data.pipeline_totals_by_currency).length === 0 ? (
              <p style={{ color: "var(--muted)", margin: 0 }}>No open opportunities recorded for this tenant yet.</p>
            ) : (
              <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
                {Object.entries(data.pipeline_totals_by_currency).map(([currency, total]) => (
                  <div key={currency} className="card" style={{ padding: "12px 16px", background: "var(--bg)" }}>
                    <div className="kpi-label">{currency}</div>
                    <div style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{total}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      ) : null}
    </AppShell>
  );
}
