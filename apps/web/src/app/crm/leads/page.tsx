"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, makeIdempotencyKey } from "@/lib/api";

interface Lead {
  id: string;
  source: string;
  contact_email: string;
  contact_name: string;
  company_name: string | null;
  intent: string;
  status: string;
  version: number;
  created_at: string;
  deduplicated?: boolean;
}

const STATUS_BADGE: Record<string, string> = {
  new: "badge-info",
  qualified: "badge-success",
  converted: "badge-success",
  disqualified: "badge-danger",
};

export default function LeadsPage() {
  const [items, setItems] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [source, setSource] = useState("web_form");
  const [contactEmail, setContactEmail] = useState("");
  const [contactName, setContactName] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [intent, setIntent] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (statusFilter) params.set("status", statusFilter);
    apiFetch<{ items: Lead[] }>(`/leads?${params.toString()}`)
      .then((res) => setItems(res.items))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [q, statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const created = await apiFetch<Lead>("/leads", {
        method: "POST",
        idempotencyKey: makeIdempotencyKey("lead"),
        body: JSON.stringify({
          source,
          contact_email: contactEmail,
          contact_name: contactName,
          company_name: companyName || null,
          intent,
        }),
      });
      setNotice(
        created.deduplicated
          ? `Lead deduplicated: matched existing record for ${created.contact_email}.`
          : `Lead created for ${created.contact_email} (audit + outbox recorded).`
      );
      setContactEmail("");
      setContactName("");
      setCompanyName("");
      setIntent("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create lead.");
    } finally {
      setSaving(false);
    }
  };

  const advanceStatus = async (lead: Lead, nextStatus: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch<Lead>(`/leads/${lead.id}`, {
        method: "PATCH",
        ifMatch: lead.version,
        body: JSON.stringify({ status: nextStatus, reason: `Status updated to ${nextStatus}` }),
      });
      setNotice(`Updated lead ${lead.contact_email} to ${nextStatus}.`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update lead.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Leads</h1>
          <p className="page-subtitle">Tenant-scoped enquiry capture with email deduplication and idempotency.</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-info" role="status">{notice}</div>}

      <form className="card" style={{ marginBottom: 20 }} onSubmit={handleCreate}>
        <h2 style={{ margin: "0 0 12px", fontSize: 15 }}>Capture New Lead</h2>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="lead-source">Source</label>
            <select id="lead-source" className="select" value={source} onChange={(e) => setSource(e.target.value)}>
              <option value="web_form">Web Form</option>
              <option value="email">Email</option>
              <option value="referral">Referral</option>
              <option value="manual">Manual</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="lead-name">Contact Name</label>
            <input id="lead-name" className="input" required value={contactName} onChange={(e) => setContactName(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="lead-email">Contact Email</label>
            <input id="lead-email" type="email" className="input" required value={contactEmail} onChange={(e) => setContactEmail(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="lead-company">Company</label>
            <input id="lead-company" className="input" value={companyName} onChange={(e) => setCompanyName(e.target.value)} />
          </div>
          <div className="field" style={{ gridColumn: "1 / -1" }}>
            <label htmlFor="lead-intent">Enquiry / Intent</label>
            <input id="lead-intent" className="input" value={intent} onChange={(e) => setIntent(e.target.value)} placeholder="Brief summary of customer request" />
          </div>
        </div>
        <div style={{ marginTop: 12 }}>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving…" : "Create Lead"}
          </button>
        </div>
      </form>

      <div className="toolbar">
        <input
          className="input input-inline"
          aria-label="Search leads"
          placeholder="Search name, email, company…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <select
          className="select input-inline"
          aria-label="Filter leads by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">All statuses</option>
          <option value="new">New</option>
          <option value="qualified">Qualified</option>
          <option value="converted">Converted</option>
          <option value="disqualified">Disqualified</option>
        </select>
        <button type="button" className="btn" onClick={load}>Refresh</button>
      </div>

      <div className="table-wrap">
        {loading ? (
          <div className="empty-state">Loading leads…</div>
        ) : items.length === 0 ? (
          <div className="empty-state">No leads found for this tenant.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Contact</th>
                <th>Company</th>
                <th>Source</th>
                <th>Status</th>
                <th>Ver</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((lead) => (
                <tr key={lead.id}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{lead.contact_name}</div>
                    <div className="mono" style={{ color: "var(--muted)" }}>{lead.contact_email}</div>
                  </td>
                  <td>{lead.company_name || "—"}</td>
                  <td>{lead.source}</td>
                  <td><span className={`badge ${STATUS_BADGE[lead.status] || "badge-neutral"}`}>{lead.status}</span></td>
                  <td className="mono">v{lead.version}</td>
                  <td style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    {lead.status === "new" && (
                      <button type="button" className="btn" onClick={() => advanceStatus(lead, "qualified")}>
                        Qualify
                      </button>
                    )}
                    {lead.status !== "disqualified" && lead.status !== "converted" && (
                      <button type="button" className="btn" onClick={() => advanceStatus(lead, "disqualified")}>
                        Disqualify
                      </button>
                    )}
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
