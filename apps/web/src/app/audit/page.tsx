"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ApiError, apiFetch } from "@/lib/api";

interface AuditEvent {
  id: string;
  actor_id: string;
  action: string;
  resource_type: string;
  resource_id: string;
  reason: string;
  correlation_id: string;
  occurred_at: string;
}

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);

  useEffect(() => {
    apiFetch<AuditEvent[]>("/audit?limit=100")
      .then(setEvents)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 403) {
          setForbidden(true);
        } else {
          setError(err.message);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Audit Log</h1>
          <p className="page-subtitle">
            Append-only mutation history recording actor, tenant, reason, and correlation ID.
          </p>
        </div>
      </div>

      {forbidden && (
        <div className="banner banner-warning" role="alert">
          <strong>403 Forbidden:</strong> Your current role does not have the <span className="mono">audit:read</span> permission.
          Switch to a Tenant Administrator or Auditor persona to inspect audit events.
        </div>
      )}
      {error && <div className="banner banner-error" role="alert">{error}</div>}

      {!forbidden && (
        <div className="table-wrap">
          {loading ? (
            <div className="empty-state">Loading audit trail…</div>
          ) : events.length === 0 ? (
            <div className="empty-state">No audit events recorded for this tenant.</div>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Time (UTC)</th>
                  <th>Action</th>
                  <th>Resource</th>
                  <th>Reason</th>
                  <th>Correlation ID</th>
                </tr>
              </thead>
              <tbody>
                {events.map((ev) => (
                  <tr key={ev.id}>
                    <td className="mono">{new Date(ev.occurred_at).toISOString().replace("T", " ").slice(0, 19)}</td>
                    <td><span className="badge badge-info">{ev.action}</span></td>
                    <td className="mono">{ev.resource_type}:{ev.resource_id.slice(0, 8)}</td>
                    <td>{ev.reason}</td>
                    <td className="mono" style={{ color: "var(--muted)" }}>{ev.correlation_id.slice(0, 16)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </AppShell>
  );
}
