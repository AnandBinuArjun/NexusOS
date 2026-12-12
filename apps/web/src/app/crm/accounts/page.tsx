"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, makeIdempotencyKey } from "@/lib/api";

interface Account {
  id: string;
  name: string;
  industry: string | null;
  website: string | null;
  status: string;
  version: number;
  created_at: string;
}

export default function AccountsPage() {
  const [items, setItems] = useState<Account[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [industry, setIndustry] = useState("");
  const [website, setWebsite] = useState("");
  const [status, setStatus] = useState("active");
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    apiFetch<{ items: Account[] }>("/accounts")
      .then((res) => setItems(res.items))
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
      await apiFetch<Account>("/accounts", {
        method: "POST",
        idempotencyKey: makeIdempotencyKey("acct"),
        body: JSON.stringify({ name, industry: industry || null, website: website || null, status }),
      });
      setNotice(`Account "${name}" created.`);
      setName("");
      setIndustry("");
      setWebsite("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create account.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Accounts</h1>
          <p className="page-subtitle">Customer and prospect organisations isolated by tenant boundary.</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-info" role="status">{notice}</div>}

      <form className="card" style={{ marginBottom: 20 }} onSubmit={handleCreate}>
        <h2 style={{ margin: "0 0 12px", fontSize: 15 }}>Create Account</h2>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="acct-name">Account Name</label>
            <input id="acct-name" className="input" required value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="acct-industry">Industry</label>
            <input id="acct-industry" className="input" value={industry} onChange={(e) => setIndustry(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="acct-website">Website</label>
            <input id="acct-website" className="input" value={website} onChange={(e) => setWebsite(e.target.value)} placeholder="https://..." />
          </div>
          <div className="field">
            <label htmlFor="acct-status">Status</label>
            <select id="acct-status" className="select" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="active">Active</option>
              <option value="prospect">Prospect</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>
        </div>
        <div style={{ marginTop: 12 }}>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving…" : "Create Account"}
          </button>
        </div>
      </form>

      <div className="table-wrap">
        {loading ? (
          <div className="empty-state">Loading accounts…</div>
        ) : items.length === 0 ? (
          <div className="empty-state">No accounts found for this tenant.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Industry</th>
                <th>Website</th>
                <th>Status</th>
                <th>Version</th>
              </tr>
            </thead>
            <tbody>
              {items.map((a) => (
                <tr key={a.id}>
                  <td style={{ fontWeight: 600 }}>{a.name}</td>
                  <td>{a.industry || "—"}</td>
                  <td className="mono">{a.website || "—"}</td>
                  <td>
                    <span className={`badge ${a.status === "active" ? "badge-success" : "badge-neutral"}`}>
                      {a.status}
                    </span>
                  </td>
                  <td className="mono">v{a.version}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
