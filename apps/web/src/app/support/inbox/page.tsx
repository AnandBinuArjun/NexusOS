"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, makeIdempotencyKey } from "@/lib/api";

interface Ticket {
  id: string;
  subject: string;
  body: string;
  status: string;
  priority: string;
  version: number;
  created_at: string;
}

export default function SupportInboxPage() {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [priority, setPriority] = useState("medium");
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    apiFetch<Ticket[]>("/tickets")
      .then(setTickets)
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
      await apiFetch<Ticket>("/tickets", {
        method: "POST",
        idempotencyKey: makeIdempotencyKey("tkt"),
        body: JSON.stringify({ subject, body, priority }),
      });
      setNotice("Support ticket created and audited.");
      setSubject("");
      setBody("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create ticket.");
    } finally {
      setSaving(false);
    }
  };

  const updateStatus = async (t: Ticket, status: string) => {
    setError(null);
    try {
      await apiFetch(`/tickets/${t.id}`, {
        method: "PATCH",
        ifMatch: t.version,
        body: JSON.stringify({ status, reason: `Status moved to ${status}` }),
      });
      setNotice(`Ticket updated to ${status}.`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update ticket.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Support Inbox</h1>
          <p className="page-subtitle">Tenant-isolated customer support tickets with priority, status, and audit trail.</p>
        </div>
      </div>
      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-info" role="status">{notice}</div>}

      <form className="card" style={{ marginBottom: 20 }} onSubmit={handleCreate}>
        <h2 style={{ margin: "0 0 12px", fontSize: 15 }}>Open Ticket</h2>
        <div className="form-grid">
          <div className="field"><label htmlFor="t-subj">Subject</label><input id="t-subj" className="input" required value={subject} onChange={(e) => setSubject(e.target.value)} /></div>
          <div className="field">
            <label htmlFor="t-prio">Priority</label>
            <select id="t-prio" className="select" value={priority} onChange={(e) => setPriority(e.target.value)}>
              <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option><option value="urgent">Urgent</option>
            </select>
          </div>
          <div className="field" style={{ gridColumn: "1 / -1" }}>
            <label htmlFor="t-body">Details</label>
            <textarea id="t-body" className="textarea" rows={3} required value={body} onChange={(e) => setBody(e.target.value)} />
          </div>
        </div>
        <div style={{ marginTop: 12 }}>
          <button type="submit" className="btn btn-primary" disabled={saving}>{saving ? "Creating…" : "Create Ticket"}</button>
        </div>
      </form>

      <div className="table-wrap">
        {loading ? <div className="empty-state">Loading tickets…</div> : tickets.length === 0 ? <div className="empty-state">No tickets yet.</div> : (
          <table>
            <thead><tr><th>Subject</th><th>Priority</th><th>Status</th><th>Ver</th><th>Update</th></tr></thead>
            <tbody>
              {tickets.map((t) => (
                <tr key={t.id}>
                  <td><div style={{ fontWeight: 600 }}>{t.subject}</div><div style={{ fontSize: 12, color: "var(--muted)" }}>{t.body}</div></td>
                  <td><span className={`badge ${t.priority === "urgent" || t.priority === "high" ? "badge-danger" : "badge-info"}`}>{t.priority}</span></td>
                  <td><span className="badge badge-neutral">{t.status}</span></td>
                  <td className="mono">v{t.version}</td>
                  <td>
                    <select className="select" style={{ width: "auto", padding: "4px 8px" }} value={t.status} onChange={(e) => updateStatus(t, e.target.value)}>
                      <option value="open">open</option><option value="pending">pending</option><option value="escalated">escalated</option><option value="resolved">resolved</option><option value="closed">closed</option>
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
