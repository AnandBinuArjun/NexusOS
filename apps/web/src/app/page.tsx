import React from "react";
import Link from "next/link";

const FEATURES = [
  {
    title: "CRM & Sales Pipeline",
    desc: "Deduplicated leads, accounts, contacts, stage history, server-calculated Decimal quotes, and versioned order conversion.",
  },
  {
    title: "Finance & Double-Entry Ledger",
    desc: "Draft invoicing, balanced per-currency journal postings, immutable reversals, and inventory reservations preventing negative stock.",
  },
  {
    title: "Governed Approvals & Workflows",
    desc: "Bound SHA-256 action hashes, segregation of duties, versioned recipes, DAG validation, and per-workflow emergency kill switches.",
  },
  {
    title: "Permission-Aware Enterprise RAG",
    desc: "Quarantine-scanned document ingestion, role ACL pre-filtering before retrieval, instant revocation, citations, and honest abstention.",
  },
  {
    title: "Multi-Tenant Security",
    desc: "PostgreSQL FORCE RLS, non-owner runtime roles, HttpOnly cookie sessions, CSRF protection, per-tenant HMAC webhooks, and immutable audit logs.",
  },
  {
    title: "AI Gateway (Governed)",
    desc: "Provider registry (local fallback, Bedrock, OpenAI-compatible, Anthropic, Ollama) with circuit breakers and zero unrestricted SQL/shell tools.",
  },
];

export default function PublicLandingPage() {
  return (
    <div style={{ minHeight: "100vh", background: "var(--bg)", color: "var(--text)" }}>
      <header
        style={{
          background: "var(--surface)",
          borderBottom: "1px solid var(--border)",
          padding: "14px 24px",
        }}
      >
        <div
          style={{
            maxWidth: 1120,
            margin: "0 auto",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 16,
            flexWrap: "wrap",
          }}
        >
          <Link href="/" style={{ display: "flex", alignItems: "center", gap: 10, textDecoration: "none" }}>
            <div className="brand-mark" aria-hidden="true">N</div>
            <span style={{ fontWeight: 700, fontSize: 17, color: "var(--text)" }}>NexusOS</span>
            <span className="badge badge-info">Beta</span>
          </Link>
          <nav style={{ display: "flex", alignItems: "center", gap: 18, fontSize: 13 }}>
            <Link href="/security" style={{ color: "var(--muted)" }}>Security</Link>
            <Link href="/status" style={{ color: "var(--muted)" }}>Status</Link>
            <Link href="/privacy" style={{ color: "var(--muted)" }}>Privacy</Link>
            <Link href="/login" className="btn">Sign in</Link>
            <Link href="/onboarding" className="btn btn-primary">Create Workspace</Link>
          </nav>
        </div>
      </header>

      <main style={{ maxWidth: 1120, margin: "0 auto", padding: "56px 24px" }}>
        <section style={{ maxWidth: 760, marginBottom: 48 }}>
          <span className="badge badge-warning" style={{ marginBottom: 14 }}>
            Public Beta — Synthetic Demo &amp; Pre-Production Environment
          </span>
          <h1 style={{ fontSize: 40, lineHeight: 1.15, margin: "0 0 16px", fontWeight: 800, color: "var(--text)" }}>
            One Platform. Connected Intelligence. Governed Automation.
          </h1>
          <p style={{ fontSize: 16, color: "var(--muted)", margin: "0 0 28px" }}>
            NexusOS unites multi-tenant ERP, CRM, customer support, permission-aware RAG, and human-governed AI workflows
            inside a single auditable Business Operating System.
          </p>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <Link href="/onboarding" className="btn btn-primary">Create Workspace</Link>
            <Link href="/login" className="btn">Sign in (Demo Personas)</Link>
            <Link href="/security" className="btn">Security &amp; Trust</Link>
          </div>
        </section>

        <section style={{ marginBottom: 48 }}>
          <h2 style={{ fontSize: 20, margin: "0 0 16px" }}>Core Capabilities</h2>
          <div className="kpi-grid">
            {FEATURES.map((f) => (
              <div key={f.title} className="card">
                <h3 style={{ margin: "0 0 8px", fontSize: 15, fontWeight: 700 }}>{f.title}</h3>
                <p style={{ margin: 0, fontSize: 13, color: "var(--muted)" }}>{f.desc}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="card" style={{ background: "var(--surface)" }}>
          <h2 style={{ margin: "0 0 8px", fontSize: 16 }}>Beta Limitations &amp; Transparency</h2>
          <p style={{ margin: 0, fontSize: 13, color: "var(--muted)" }}>
            NexusOS is in active beta development. External OIDC/MFA IdP integration, live outbound messaging, live LLM
            provider calls, and regulated tax/payroll compliance require explicit configuration and independent review.
            No claim of ISO 27001, SOC 2, or statutory certification is made.
          </p>
        </section>
      </main>

      <footer
        style={{
          borderTop: "1px solid var(--border)",
          background: "var(--surface)",
          padding: "24px",
          marginTop: 48,
        }}
      >
        <div
          style={{
            maxWidth: 1120,
            margin: "0 auto",
            display: "flex",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 12,
            fontSize: 12,
            color: "var(--muted)",
          }}
        >
          <span>Designed and developed by <strong>Anand Binu Arjun (ABARJUN.ONLINE)</strong></span>
          <div style={{ display: "flex", gap: 16 }}>
            <Link href="/privacy">Privacy Policy</Link>
            <Link href="/terms">Terms of Service</Link>
            <Link href="/security">Security</Link>
            <Link href="/status">Status</Link>
            <a href="mailto:ANANDBINUARJUN@ZOHOMAIL.EU">Contact</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
