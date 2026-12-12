"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface Invoice {
  id: string;
  invoice_number: string;
  order_id: string;
  status: string;
  subtotal: string;
  tax_total: string;
  total: string;
  currency: string;
  due_date: string | null;
}

export default function InvoicesPage() {
  const [items, setItems] = useState<Invoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<Invoice[]>("/invoices")
      .then(setItems)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Draft Invoices</h1>
          <p className="page-subtitle">Draft-only invoices in Phase 2. Ledger posting is scheduled for Phase 5 after accounting review.</p>
        </div>
      </div>
      {error && <div className="banner banner-error" role="alert">{error}</div>}
      <div className="table-wrap">
        {loading ? <div className="empty-state">Loading draft invoices…</div> : items.length === 0 ? <div className="empty-state">No draft invoices generated yet.</div> : (
          <table>
            <thead>
              <tr><th>Invoice #</th><th>Status</th><th>Subtotal</th><th>Tax</th><th>Total</th><th>Due Date</th></tr>
            </thead>
            <tbody>
              {items.map((inv) => (
                <tr key={inv.id}>
                  <td className="mono" style={{ fontWeight: 600 }}>{inv.invoice_number}</td>
                  <td><span className="badge badge-warning">{inv.status} (unposted)</span></td>
                  <td className="mono">{inv.currency} {Number(inv.subtotal).toFixed(2)}</td>
                  <td className="mono">{inv.currency} {Number(inv.tax_total).toFixed(2)}</td>
                  <td className="mono" style={{ fontWeight: 700 }}>{inv.currency} {Number(inv.total).toFixed(2)}</td>
                  <td className="mono">{inv.due_date || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
