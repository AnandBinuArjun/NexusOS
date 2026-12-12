"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, makeIdempotencyKey } from "@/lib/api";

interface Opportunity {
  id: string;
  title: string;
  stage: string;
  amount: string;
  currency: string;
  version: number;
  updated_at: string;
}

const STAGES = [
  "qualification",
  "discovery",
  "proposal",
  "negotiation",
  "closed_won",
  "closed_lost",
];

export default function PipelinePage() {
  const [items, setItems] = useState<Opportunity[]>([]);
  const [stageFilter, setStageFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("10000.00");
  const [currency, setCurrency] = useState("GBP");
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    const params = stageFilter ? `?stage=${stageFilter}` : "";
    apiFetch<{ items: Opportunity[] }>(`/opportunities${params}`)
      .then((res) => setItems(res.items))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [stageFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await apiFetch<Opportunity>("/opportunities", {
        method: "POST",
        idempotencyKey: makeIdempotencyKey("opp"),
        body: JSON.stringify({ title, amount, currency, stage: "qualification" }),
      });
      setNotice(`Opportunity "${title}" created.`);
      setTitle("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create opportunity.");
    } finally {
      setSaving(false);
    }
  };

  const changeStage = async (opp: Opportunity, nextStage: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch<Opportunity>(`/opportunities/${opp.id}`, {
        method: "PATCH",
        ifMatch: opp.version,
        body: JSON.stringify({ stage: nextStage, reason: `Stage moved to ${nextStage}` }),
      });
      setNotice(`Moved "${opp.title}" to ${nextStage} (stage history & audit recorded).`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update opportunity stage.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Pipeline</h1>
          <p className="page-subtitle">Decimal-precision opportunities with optimistic concurrency (If-Match) and explicit stage history.</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-info" role="status">{notice}</div>}

      <form className="card" style={{ marginBottom: 20 }} onSubmit={handleCreate}>
        <h2 style={{ margin: "0 0 12px", fontSize: 15 }}>New Opportunity</h2>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="opp-title">Title</label>
            <input id="opp-title" className="input" required value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="opp-amount">Amount</label>
            <input id="opp-amount" className="input" required value={amount} onChange={(e) => setAmount(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="opp-currency">Currency</label>
            <select id="opp-currency" className="select" value={currency} onChange={(e) => setCurrency(e.target.value)}>
              <option value="GBP">GBP</option>
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
              <option value="INR">INR</option>
            </select>
          </div>
        </div>
        <div style={{ marginTop: 12 }}>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving…" : "Create Opportunity"}
          </button>
        </div>
      </form>

      <div className="toolbar">
        <select
          className="select input-inline"
          aria-label="Filter pipeline by stage"
          value={stageFilter}
          onChange={(e) => setStageFilter(e.target.value)}
        >
          <option value="">All stages</option>
          {STAGES.map((s) => (
            <option key={s} value={s}>{s.replace("_", " ")}</option>
          ))}
        </select>
        <button type="button" className="btn" onClick={load}>Refresh</button>
      </div>

      <div className="table-wrap">
        {loading ? (
          <div className="empty-state">Loading opportunities…</div>
        ) : items.length === 0 ? (
          <div className="empty-state">No opportunities found.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Title</th>
                <th>Amount</th>
                <th>Stage</th>
                <th>Ver</th>
                <th>Update Stage</th>
              </tr>
            </thead>
            <tbody>
              {items.map((opp) => (
                <tr key={opp.id}>
                  <td style={{ fontWeight: 600 }}>{opp.title}</td>
                  <td className="mono">{opp.currency} {Number(opp.amount).toFixed(2)}</td>
                  <td>
                    <span className={`badge ${opp.stage === "closed_won" ? "badge-success" : opp.stage === "closed_lost" ? "badge-danger" : "badge-info"}`}>
                      {opp.stage.replace("_", " ")}
                    </span>
                  </td>
                  <td className="mono">v{opp.version}</td>
                  <td>
                    <select
                      className="select"
                      style={{ width: "auto", padding: "4px 8px" }}
                      aria-label={`Change stage for ${opp.title}`}
                      value={opp.stage}
                      onChange={(e) => changeStage(opp, e.target.value)}
                    >
                      {STAGES.map((s) => (
                        <option key={s} value={s}>{s.replace("_", " ")}</option>
                      ))}
                    </select>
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
