import React from "react";
import Link from "next/link";

export default function SecurityTrustPage() {
  return (
    <main style={{ maxWidth: 820, margin: "0 auto", padding: "48px 24px" }}>
      <Link href="/" style={{ fontSize: 13 }}>← Back to NexusOS</Link>
      <h1 className="page-title" style={{ marginTop: 12 }}>Security &amp; Trust</h1>
      <p className="page-subtitle">Controls verified in CI and source code — no unverified certification claims.</p>
      <div className="card" style={{ marginTop: 20, display: "grid", gap: 12 }}>
        <ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 6 }}>
          <li><strong>Tenant Isolation:</strong> PostgreSQL 16 <code>FORCE ROW LEVEL SECURITY</code>, non-owner <code>NOBYPASSRLS</code> role, composite foreign keys.</li>
          <li><strong>Session Security:</strong> Revocable server-side sessions with <code>HttpOnly</code>, <code>SameSite=Lax</code> cookies and <code>X-CSRF-Token</code> verification.</li>
          <li><strong>AI Governance:</strong> Deterministic Policy &amp; Tool Executor banning SQL/shell tools, bound SHA-256 approvals, segregation of duties, ACL pre-filtered RAG.</li>
          <li><strong>Network &amp; Webhook Safety:</strong> Per-tenant HMAC-SHA256 webhooks with 300s replay guard, SSRF DNS/IP guard, sliding-window rate limiter.</li>
          <li><strong>Responsible Disclosure:</strong> Email <a href="mailto:ANANDBINUARJUN@ZOHOMAIL.EU">ANANDBINUARJUN@ZOHOMAIL.EU</a> privately rather than filing a public issue.</li>
        </ul>
      </div>
    </main>
  );
}
