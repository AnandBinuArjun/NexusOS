"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, makeIdempotencyKey } from "@/lib/api";

interface Order {
  id: string;
  order_number: string;
  quote_id: string;
  quote_version: number;
  status: string;
  total: string;
  currency: string;
  accepted_evidence: string;
  created_at: string;
}

export default function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    apiFetch<Order[]>("/orders")
      .then(setOrders)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const draftInvoice = async (order: Order) => {
    setError(null);
    setNotice(null);
    try {
      const inv = await apiFetch<{ invoice_number: string; deduplicated?: boolean }>("/invoices", {
        method: "POST",
        idempotencyKey: makeIdempotencyKey("inv"),
        body: JSON.stringify({ order_id: order.id }),
      });
      setNotice(
        inv.deduplicated
          ? `Draft invoice ${inv.invoice_number} already exists for ${order.order_number} (deduplicated).`
          : `Created draft invoice ${inv.invoice_number} for ${order.order_number}.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create draft invoice.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Orders</h1>
          <p className="page-subtitle">Accepted orders bound to exact approved quote versions.</p>
        </div>
      </div>
      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-info" role="status">{notice}</div>}
      <div className="table-wrap">
        {loading ? <div className="empty-state">Loading orders…</div> : orders.length === 0 ? <div className="empty-state">No accepted orders yet.</div> : (
          <table>
            <thead>
              <tr><th>Order #</th><th>Status</th><th>Total</th><th>Acceptance Evidence</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.id}>
                  <td className="mono" style={{ fontWeight: 600 }}>{o.order_number}</td>
                  <td><span className="badge badge-success">{o.status}</span></td>
                  <td className="mono">{o.currency} {Number(o.total).toFixed(2)}</td>
                  <td>{o.accepted_evidence}</td>
                  <td><button type="button" className="btn" onClick={() => draftInvoice(o)}>Create Draft Invoice</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
