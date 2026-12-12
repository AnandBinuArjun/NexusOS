"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, makeIdempotencyKey } from "@/lib/api";

interface QuoteLine {
  id: string;
  sku: string;
  description: string;
  quantity: string;
  unit_price: string;
  tax_rate: string;
  line_total: string;
}

interface Quote {
  id: string;
  quote_number: string;
  quote_version: number;
  status: string;
  subtotal: string;
  tax_total: string;
  total: string;
  currency: string;
  version: number;
  lines: QuoteLine[];
}

const BADGE_CLASS: Record<string, string> = {
  draft: "badge-neutral",
  pending_approval: "badge-warning",
  approved: "badge-success",
  accepted: "badge-success",
  rejected: "badge-danger",
};

export default function QuotesPage() {
  const [quotes, setQuotes] = useState<Quote[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [sku, setSku] = useState("NEX-ERP-SEAT");
  const [description, setDescription] = useState("Annual Enterprise Workspace Seat");
  const [quantity, setQuantity] = useState("10");
  const [unitPrice, setUnitPrice] = useState("120.00");
  const [taxRate, setTaxRate] = useState("0.20");
  const [currency, setCurrency] = useState("GBP");
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    apiFetch<Quote[]>("/quotes")
      .then(setQuotes)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const q = await apiFetch<Quote>("/quotes", {
        method: "POST",
        idempotencyKey: makeIdempotencyKey("quote"),
        body: JSON.stringify({
          currency,
          lines: [{ sku, description, quantity, unit_price: unitPrice, tax_rate: taxRate }],
        }),
      });
      setNotice(`Draft quote ${q.quote_number} created (server total: ${q.currency} ${Number(q.total).toFixed(2)}).`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create quote.");
    } finally {
      setSaving(false);
    }
  };

  const handleSubmit = async (q: Quote) => {
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<{ approval_id: string; action_hash: string }>(`/quotes/${q.id}/submit`, {
        method: "POST",
        body: JSON.stringify({ version: q.version, reason: "Submitted from Quotes workspace" }),
      });
      setNotice(`Submitted ${q.quote_number} for R2 approval (hash: ${res.action_hash.slice(0, 12)}…).`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit quote.");
    }
  };

  const handleAccept = async (q: Quote) => {
    setError(null);
    setNotice(null);
    try {
      const order = await apiFetch<{ order_number: string }>(`/quotes/${q.id}/accept`, {
        method: "POST",
        idempotencyKey: makeIdempotencyKey("accept"),
        body: JSON.stringify({
          version: q.version,
          acceptance_evidence: "PO confirmed via customer portal",
        }),
      });
      setNotice(`Quote ${q.quote_number} accepted → Order ${order.order_number} created.`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to accept quote.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Quotes</h1>
          <p className="page-subtitle">Server-calculated Decimal totals, R2 approval binding, and versioned order acceptance.</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-info" role="status">{notice}</div>}

      <form className="card" style={{ marginBottom: 20 }} onSubmit={handleCreate}>
        <h2 style={{ margin: "0 0 12px", fontSize: 15 }}>Create Draft Quote</h2>
        <div className="form-grid">
          <div className="field"><label htmlFor="q-sku">SKU</label><input id="q-sku" className="input" required value={sku} onChange={(e) => setSku(e.target.value)} /></div>
          <div className="field"><label htmlFor="q-desc">Description</label><input id="q-desc" className="input" required value={description} onChange={(e) => setDescription(e.target.value)} /></div>
          <div className="field"><label htmlFor="q-qty">Quantity</label><input id="q-qty" className="input" required value={quantity} onChange={(e) => setQuantity(e.target.value)} /></div>
          <div className="field"><label htmlFor="q-price">Unit Price</label><input id="q-price" className="input" required value={unitPrice} onChange={(e) => setUnitPrice(e.target.value)} /></div>
          <div className="field"><label htmlFor="q-tax">Tax Rate (0–1)</label><input id="q-tax" className="input" required value={taxRate} onChange={(e) => setTaxRate(e.target.value)} /></div>
          <div className="field">
            <label htmlFor="q-curr">Currency</label>
            <select id="q-curr" className="select" value={currency} onChange={(e) => setCurrency(e.target.value)}>
              <option value="GBP">GBP</option><option value="USD">USD</option><option value="EUR">EUR</option><option value="INR">INR</option>
            </select>
          </div>
        </div>
        <div style={{ marginTop: 12 }}>
          <button type="submit" className="btn btn-primary" disabled={saving}>{saving ? "Calculating…" : "Create Draft Quote"}</button>
        </div>
      </form>

      <div className="table-wrap">
        {loading ? <div className="empty-state">Loading quotes…</div> : quotes.length === 0 ? <div className="empty-state">No quotes created yet.</div> : (
          <table>
            <thead>
              <tr><th>Quote #</th><th>Status</th><th>Subtotal</th><th>Tax</th><th>Total</th><th>Ver</th><th>Actions</th></tr>
            </thead>
            <tbody>
              {quotes.map((q) => (
                <tr key={q.id}>
                  <td className="mono" style={{ fontWeight: 600 }}>{q.quote_number} v{q.quote_version}</td>
                  <td><span className={`badge ${BADGE_CLASS[q.status] || "badge-neutral"}`}>{q.status.replace("_", " ")}</span></td>
                  <td className="mono">{q.currency} {Number(q.subtotal).toFixed(2)}</td>
                  <td className="mono">{q.currency} {Number(q.tax_total).toFixed(2)}</td>
                  <td className="mono" style={{ fontWeight: 700 }}>{q.currency} {Number(q.total).toFixed(2)}</td>
                  <td className="mono">v{q.version}</td>
                  <td style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    {q.status === "draft" && <button type="button" className="btn" onClick={() => handleSubmit(q)}>Submit for Approval</button>}
                    {q.status === "approved" && <button type="button" className="btn btn-primary" onClick={() => handleAccept(q)}>Accept → Order</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
