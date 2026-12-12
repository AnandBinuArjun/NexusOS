import React from "react";
import Link from "next/link";

export default function PrivacyPage() {
  return (
    <main style={{ maxWidth: 820, margin: "0 auto", padding: "48px 24px" }}>
      <Link href="/" style={{ fontSize: 13 }}>← Back to NexusOS</Link>
      <h1 className="page-title" style={{ marginTop: 12 }}>Privacy &amp; Data Lifecycle Notice (Beta)</h1>
      <p className="page-subtitle">Last updated: 2026-12-12 · Developer: Anand Binu Arjun (ABARJUN.ONLINE)</p>
      <div className="card" style={{ marginTop: 20, display: "grid", gap: 12 }}>
        <p style={{ margin: 0 }}>
          NexusOS processes only tenant-scoped operational data required to provide ERP, CRM, support, knowledge
          retrieval, and audit capabilities. Local and beta environments use synthetic demonstration data only.
        </p>
        <p style={{ margin: 0 }}>
          <strong>Data Subject Requests (UK/EU GDPR &amp; India DPDP readiness):</strong> Tenants may submit export,
          rectification, and deletion requests through the compliance API. Records under legal hold or immutable
          posted financial ledger entries are preserved in accordance with retention obligations.
        </p>
        <p style={{ margin: 0 }}>
          <strong>Contact &amp; Deletion Requests:</strong>{" "}
          <a href="mailto:ANANDBINUARJUN@ZOHOMAIL.EU">ANANDBINUARJUN@ZOHOMAIL.EU</a>
        </p>
      </div>
    </main>
  );
}
