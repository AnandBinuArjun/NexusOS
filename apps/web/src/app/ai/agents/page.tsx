"use client";

import React, { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface Citation {
  document_id: string;
  title: string;
  version_number: number;
  page_number: number;
  snippet: string;
  score: number;
  classification: string;
}

interface AIQueryResult {
  run_id: string;
  answer: string;
  citations: Citation[];
  abstained: boolean;
  model_adapter: string;
  policy_decision: string;
  policy_warnings: string[];
}

export default function AIGatewayPage() {
  const [question, setQuestion] = useState("What is our 30-day refund policy?");
  const [result, setResult] = useState<AIQueryResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<AIQueryResult>("/ai/query", {
        method: "POST",
        body: JSON.stringify({ question, agent_code: "knowledge" }),
      });
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Query failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">AI Gateway &amp; Grounded Q&amp;A</h1>
          <p className="page-subtitle">ACL-filtered retrieval with mandatory citations, abstention, and prompt-injection protection.</p>
        </div>
        <span className="badge badge-info mono">local-extractive-grounded-v1</span>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}

      <form className="card" style={{ marginBottom: 20 }} onSubmit={handleAsk}>
        <div className="field">
          <label htmlFor="ai-q">Ask a question against authorized tenant knowledge</label>
          <input id="ai-q" className="input" required value={question} onChange={(e) => setQuestion(e.target.value)} />
        </div>
        <div style={{ marginTop: 12 }}>
          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? "Retrieving…" : "Run Grounded Query"}
          </button>
        </div>
      </form>

      {result && (
        <div className="card">
          <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 12, flexWrap: "wrap" }}>
            <span className={`badge ${result.abstained ? "badge-warning" : "badge-success"}`}>
              {result.abstained ? "ABSTAINED (insufficient safe evidence)" : "GROUNDED"}
            </span>
            <span className="badge badge-neutral mono">{result.policy_decision}</span>
            <span className="mono" style={{ color: "var(--muted)", fontSize: 12 }}>run_id: {result.run_id.slice(0, 8)}</span>
          </div>

          {result.policy_warnings.length > 0 && (
            <div className="banner banner-warning" role="alert">
              <strong>Untrusted Content / Prompt-Injection Warning:</strong>
              <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
                {result.policy_warnings.map((w, i) => <li key={i} className="mono">{w}</li>)}
              </ul>
            </div>
          )}

          <pre style={{ whiteSpace: "pre-wrap", fontFamily: "inherit", margin: "0 0 16px", background: "var(--bg)", padding: 12, borderRadius: 6, border: "1px solid var(--border-subtle)" }}>
            {result.answer}
          </pre>

          <h3 style={{ margin: "0 0 8px", fontSize: 14 }}>Citations ({result.citations.length})</h3>
          {result.citations.length === 0 ? (
            <p style={{ color: "var(--muted)", margin: 0 }}>No authorized matching document chunks found.</p>
          ) : (
            <div style={{ display: "grid", gap: 10 }}>
              {result.citations.map((c, idx) => (
                <div key={idx} style={{ padding: 12, border: "1px solid var(--border)", borderRadius: 6 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <strong>{c.title} (v{c.version_number}, p.{c.page_number})</strong>
                    <span className="badge badge-neutral mono">score {c.score} · {c.classification}</span>
                  </div>
                  <p style={{ margin: "6px 0 0", color: "var(--muted)", fontSize: 13 }}>{c.snippet}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
