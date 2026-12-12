"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

interface KnowledgeDoc {
  id: string;
  title: string;
  classification: string;
  status: string;
  acl_version: number;
  allowed_roles: string[];
  chunk_count: number;
  checksum: string;
}

export default function KnowledgePage() {
  const [docs, setDocs] = useState<KnowledgeDoc[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [contentText, setContentText] = useState("");
  const [classification, setClassification] = useState("internal");
  const [rolesText, setRolesText] = useState("tenant_admin,finance_controller");
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    apiFetch<KnowledgeDoc[]>("/documents")
      .then(setDocs)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const doc = await apiFetch<KnowledgeDoc>("/documents", {
        method: "POST",
        body: JSON.stringify({
          title,
          content_text: contentText,
          classification,
          allowed_roles: rolesText.split(",").map((r) => r.trim()).filter(Boolean),
        }),
      });
      setNotice(
        doc.status === "rejected"
          ? `Document "${doc.title}" was REJECTED in quarantine scan and NOT indexed.`
          : `Document "${doc.title}" passed quarantine scan and indexed ${doc.chunk_count} chunk(s).`
      );
      setTitle("");
      setContentText("");
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to ingest document.");
    } finally {
      setSaving(false);
    }
  };

  const handleRevoke = async (doc: KnowledgeDoc) => {
    setError(null);
    try {
      await apiFetch(`/documents/${doc.id}/revoke`, { method: "POST" });
      setNotice(`Revoked "${doc.title}" — ACL version incremented and blocked from future RAG retrieval.`);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to revoke document.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Knowledge &amp; RAG</h1>
          <p className="page-subtitle">Quarantine-scanned ingestion with role-based ACLs and instant revocation.</p>
        </div>
      </div>
      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-info" role="status">{notice}</div>}

      <form className="card" style={{ marginBottom: 20 }} onSubmit={handleIngest}>
        <h2 style={{ margin: "0 0 12px", fontSize: 15 }}>Ingest Document</h2>
        <div className="form-grid">
          <div className="field"><label htmlFor="d-title">Title</label><input id="d-title" className="input" required value={title} onChange={(e) => setTitle(e.target.value)} /></div>
          <div className="field">
            <label htmlFor="d-class">Classification</label>
            <select id="d-class" className="select" value={classification} onChange={(e) => setClassification(e.target.value)}>
              <option value="public">public</option><option value="internal">internal</option><option value="confidential">confidential</option><option value="restricted">restricted</option>
            </select>
          </div>
          <div className="field"><label htmlFor="d-roles">Allowed Roles (comma-separated)</label><input id="d-roles" className="input" value={rolesText} onChange={(e) => setRolesText(e.target.value)} /></div>
          <div className="field" style={{ gridColumn: "1 / -1" }}>
            <label htmlFor="d-text">Document Text</label>
            <textarea id="d-text" className="textarea" rows={4} required value={contentText} onChange={(e) => setContentText(e.target.value)} />
          </div>
        </div>
        <div style={{ marginTop: 12 }}>
          <button type="submit" className="btn btn-primary" disabled={saving}>{saving ? "Scanning & Indexing…" : "Quarantine Scan & Index"}</button>
        </div>
      </form>

      <div className="table-wrap">
        {loading ? <div className="empty-state">Loading documents…</div> : docs.length === 0 ? <div className="empty-state">No documents ingested yet.</div> : (
          <table>
            <thead><tr><th>Title</th><th>Classification</th><th>Status</th><th>ACL Roles</th><th>Chunks</th><th>Action</th></tr></thead>
            <tbody>
              {docs.map((d) => (
                <tr key={d.id}>
                  <td><div style={{ fontWeight: 600 }}>{d.title}</div><div className="mono" style={{ color: "var(--muted)" }}>sha256:{d.checksum.slice(0, 12)} · acl v{d.acl_version}</div></td>
                  <td><span className="badge badge-neutral">{d.classification}</span></td>
                  <td><span className={`badge ${d.status === "indexed" ? "badge-success" : "badge-danger"}`}>{d.status}</span></td>
                  <td><div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>{d.allowed_roles.map((r) => <span key={r} className="badge badge-info mono">{r}</span>)}</div></td>
                  <td className="mono">{d.chunk_count}</td>
                  <td>{d.status === "indexed" ? <button type="button" className="btn" onClick={() => handleRevoke(d)}>Revoke</button> : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}
