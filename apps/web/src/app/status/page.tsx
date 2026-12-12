"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { API_BASE } from "@/lib/api";

export default function StatusPage() {
  const [health, setHealth] = useState<{ status: string; environment?: string } | null>(null);
  const [ready, setReady] = useState<{ status: string; database_engine?: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    const rootUrl = API_BASE.replace(/\/api\/v1\/?$/, "");
    Promise.all([
      fetch(`${rootUrl}/healthz`).then((r) => r.json()),
      fetch(`${rootUrl}/readyz`).then((r) => r.json()),
    ])
      .then(([h, r]) => {
        setHealth(h);
        setReady(r);
      })
      .catch(() => setErr("Unable to reach backend health probes right now."));
  }, []);

  return (
    <main style={{ maxWidth: 820, margin: "0 auto", padding: "48px 24px" }}>
      <Link href="/" style={{ fontSize: 13 }}>← Back to NexusOS</Link>
      <h1 className="page-title" style={{ marginTop: 12 }}>Service Status</h1>
      <p className="page-subtitle">Live probe results from <code>/healthz</code> and <code>/readyz</code>.</p>
      {err && <div className="banner banner-error" style={{ marginTop: 16 }}>{err}</div>}
      <div className="kpi-grid" style={{ marginTop: 20 }}>
        <div className="card">
          <div className="kpi-label">API Health (/healthz)</div>
          <div style={{ marginTop: 8 }}>
            <span className={`badge ${health?.status === "ok" ? "badge-success" : "badge-neutral"}`}>
              {health?.status || "checking…"}
            </span>
          </div>
          {health?.environment && <div className="kpi-meta">Environment: {health.environment}</div>}
        </div>
        <div className="card">
          <div className="kpi-label">Database Readiness (/readyz)</div>
          <div style={{ marginTop: 8 }}>
            <span className={`badge ${ready?.status === "ready" ? "badge-success" : "badge-neutral"}`}>
              {ready?.status || "checking…"}
            </span>
          </div>
          {ready?.database_engine && <div className="kpi-meta">Engine: {ready.database_engine}</div>}
        </div>
      </div>
    </main>
  );
}
