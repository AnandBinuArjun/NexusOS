import React from "react";
import Link from "next/link";

export default function TermsPage() {
  return (
    <main style={{ maxWidth: 820, margin: "0 auto", padding: "48px 24px" }}>
      <Link href="/" style={{ fontSize: 13 }}>← Back to NexusOS</Link>
      <h1 className="page-title" style={{ marginTop: 12 }}>Terms of Service (Beta Notice)</h1>
      <p className="page-subtitle">Effective: 2026-12-12 · Designed and developed by Anand Binu Arjun (ABARJUN.ONLINE)</p>
      <div className="card" style={{ marginTop: 20, display: "grid", gap: 12 }}>
        <p style={{ margin: 0 }}>
          NexusOS is provided during beta evaluation without warranty of uninterrupted availability or regulatory
          certification. Do not enter live production customer, financial, or regulated payroll data without formal
          deployment approval, security review, and owner authorisation.
        </p>
        <p style={{ margin: 0 }}>
          No open-source or commercial reuse licence is currently assigned to this repository; all rights remain
          reserved until a licence file is explicitly published by the repository owner.
        </p>
      </div>
    </main>
  );
}
