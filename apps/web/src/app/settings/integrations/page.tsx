"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface IntegrationItem {
  id: string;
  provider: string;
  display_name: string;
  mode: string;
  status: string;
}

export default function IntegrationsPage() {
  const [items, setItems] = useState<IntegrationItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<IntegrationItem[]>("/integrations").then(setItems).catch((err) => setError(err.message));
  }, []);

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Integrations</h1>
          <p className="page-subtitle">Connector states strictly distinguish mock, configured, and verified_live adapters.</p>
        </div>
      </div>
      {error && <div className="banner banner-error" role="alert">{error}</div>}
      <div className="table-wrap">
        {items.length === 0 ? (
          <div className="empty-state">No integrations registered for this tenant.</div>
        ) : (
          <table>
            <thead><tr><th>Adapter</th><th>Provider Key</th><th>Mode</th><th>Status</th></tr></thead>
            <tbody>
              {items.map((i) => (
                <tr key={i.id}>
                  <td style={{ fontWeight: 600 }}>{i.display_name}</td>
                  <td className="mono">{i.provider}</td>
                  <td><span className="badge badge-warning">{i.mode}</span></td>
                  <td><span className="badge badge-success">{i.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
