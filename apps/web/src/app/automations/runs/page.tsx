"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface WorkflowDef {
  id: string;
  slug: string;
  name: string;
  description: string;
  enabled: boolean;
  active_version: number;
}

interface WorkflowRun {
  id: string;
  workflow_version: number;
  status: string;
  correlation_id: string;
  created_at: string;
  steps: { id: string; step_key: string; status: string }[];
}

export default function WorkflowRunsPage() {
  const [workflows, setWorkflows] = useState<WorkflowDef[]>([]);
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    Promise.all([
      apiFetch<WorkflowDef[]>("/workflows"),
      apiFetch<WorkflowRun[]>("/runs"),
    ])
      .then(([w, r]) => {
        setWorkflows(w);
        setRuns(r);
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const toggle = async (wf: WorkflowDef) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/workflows/${wf.id}/toggle`, {
        method: "POST",
        body: JSON.stringify({ enabled: !wf.enabled, reason: `Toggled from UI (${!wf.enabled ? "enable" : "disable"})` }),
      });
      setNotice(`Workflow ${wf.slug} ${!wf.enabled ? "enabled" : "disabled"}.`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to toggle workflow.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Workflow Runs</h1>
          <p className="page-subtitle">Versioned automation recipes with per-workflow kill switches and durable step history.</p>
        </div>
      </div>
      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-info" role="status">{notice}</div>}

      <h2 style={{ fontSize: 15, margin: "0 0 8px" }}>Configured Workflows</h2>
      <div className="table-wrap" style={{ marginBottom: 20 }}>
        <table>
          <thead><tr><th>Workflow</th><th>Description</th><th>Version</th><th>State</th><th>Kill Switch</th></tr></thead>
          <tbody>
            {workflows.map((wf) => (
              <tr key={wf.id}>
                <td style={{ fontWeight: 600 }}>{wf.name}<div className="mono" style={{ color: "var(--muted)" }}>{wf.slug}</div></td>
                <td>{wf.description}</td>
                <td className="mono">v{wf.active_version}</td>
                <td><span className={`badge ${wf.enabled ? "badge-success" : "badge-danger"}`}>{wf.enabled ? "enabled" : "disabled"}</span></td>
                <td><button type="button" className="btn" onClick={() => toggle(wf)}>{wf.enabled ? "Disable" : "Enable"}</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2 style={{ fontSize: 15, margin: "0 0 8px" }}>Execution History</h2>
      <div className="table-wrap">
        {runs.length === 0 ? <div className="empty-state">No workflow runs recorded yet.</div> : (
          <table>
            <thead><tr><th>Run ID</th><th>Version</th><th>Status</th><th>Steps</th><th>Correlation ID</th></tr></thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}>
                  <td className="mono">{r.id.slice(0, 8)}</td>
                  <td className="mono">v{r.workflow_version}</td>
                  <td><span className={`badge ${r.status === "succeeded" ? "badge-success" : r.status === "waiting_approval" ? "badge-warning" : "badge-danger"}`}>{r.status}</span></td>
                  <td>
                    <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                      {r.steps.map((s) => (
                        <span key={s.id} className="badge badge-neutral mono">{s.step_key}: {s.status}</span>
                      ))}
                    </div>
                  </td>
                  <td className="mono" style={{ color: "var(--muted)" }}>{r.correlation_id.slice(0, 14)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
