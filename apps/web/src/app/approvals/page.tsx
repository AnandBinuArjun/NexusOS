"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface Approval {
  id: string;
  resource_type: string;
  resource_id: string;
  resource_version: number;
  risk_tier: string;
  action_type: string;
  action_hash: string;
  status: string;
  decision_reason: string | null;
  expires_at: string;
}

export default function ApprovalsPage() {
  const [items, setItems] = useState<Approval[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    apiFetch<Approval[]>("/approvals")
      .then(setItems)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const decide = async (a: Approval, decision: "approved" | "rejected") => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/approvals/${a.id}/decisions`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          reason: decision === "approved" ? "Reviewed and approved" : "Rejected during review",
          action_hash: a.action_hash,
        }),
      });
      setNotice(`Approval ${decision} for ${a.resource_type}:${a.resource_id.slice(0, 8)}.`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Decision failed.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Approvals</h1>
          <p className="page-subtitle">Deterministic R2/R3 approval queue bound to canonical SHA-256 action hashes and segregation of duties.</p>
        </div>
      </div>
      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-info" role="status">{notice}</div>}
      <div className="table-wrap">
        {loading ? <div className="empty-state">Loading approvals…</div> : items.length === 0 ? <div className="empty-state">No approval requests.</div> : (
          <table>
            <thead>
              <tr><th>Action</th><th>Tier</th><th>Resource</th><th>Action Hash</th><th>Status</th><th>Decision</th></tr>
            </thead>
            <tbody>
              {items.map((a) => (
                <tr key={a.id}>
                  <td className="mono">{a.action_type}</td>
                  <td><span className="badge badge-warning">{a.risk_tier}</span></td>
                  <td className="mono">{a.resource_type}:{a.resource_id.slice(0, 8)} v{a.resource_version}</td>
                  <td className="mono" title={a.action_hash}>{a.action_hash.slice(0, 12)}…</td>
                  <td>
                    <span className={`badge ${a.status === "approved" ? "badge-success" : a.status === "pending" ? "badge-info" : "badge-danger"}`}>
                      {a.status}
                    </span>
                  </td>
                  <td style={{ display: "flex", gap: 6 }}>
                    {a.status === "pending" ? (
                      <>
                        <button type="button" className="btn btn-primary" onClick={() => decide(a, "approved")}>Approve</button>
                        <button type="button" className="btn" onClick={() => decide(a, "rejected")}>Reject</button>
                      </>
                    ) : (
                      <span style={{ color: "var(--muted)", fontSize: 12 }}>{a.decision_reason || "—"}</span>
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
