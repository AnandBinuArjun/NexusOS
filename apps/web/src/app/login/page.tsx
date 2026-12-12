"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { API_BASE, setActiveTenant } from "@/lib/api";

interface Persona {
  email: string;
  full_name: string;
  tenant_slug: string;
  tenant_name: string;
  role_code: string;
}

export default function LoginPage() {
  const router = useRouter();
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [notice, setNotice] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/auth/dev-personas`)
      .then(async (res) => {
        if (!res.ok) {
          throw new Error("Could not reach API dev personas endpoint. Ensure FastAPI is running on port 8000.");
        }
        return res.json();
      })
      .then((data) => {
        setPersonas(data.personas || []);
        setNotice(data.environment_notice || "LOCAL DEV / TEST ONLY");
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const signInAs = async (persona: Persona) => {
    setError(null);
    setSubmitting(`${persona.email}:${persona.tenant_slug}`);
    try {
      const res = await fetch(`${API_BASE}/auth/dev-token`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ email: persona.email }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || "Sign-in failed.");
      }
      await res.json();
      setActiveTenant(persona.tenant_slug);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setSubmitting(null);
    }
  };

  return (
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
      <div className="card" style={{ maxWidth: 680, width: "100%" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 16 }}>
          <div className="brand-mark" aria-hidden="true">N</div>
          <div>
            <h1 className="page-title" style={{ fontSize: 20 }}>NexusOS Sign In</h1>
            <p className="page-subtitle">AI-Native Enterprise ERP, CRM &amp; Business Automation</p>
          </div>
        </div>

        <div className="banner banner-warning" role="note">
          <strong>{notice || "LOCAL DEV / TEST ONLY — NOT PRODUCTION OIDC"}</strong>
          <div style={{ marginTop: 4, fontSize: 12 }}>
            Production deployments validate RS256/ES256 OIDC tokens against an external identity provider
            and disable this local persona switcher at startup.
          </div>
        </div>

        {error && (
          <div className="banner banner-error" role="alert">
            {error}
          </div>
        )}

        {loading ? (
          <div className="empty-state">Loading synthetic demo personas…</div>
        ) : personas.length === 0 ? (
          <div className="empty-state">
            No demo personas found. Run <span className="mono">python -m app.seed</span> to seed synthetic tenants.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>User</th>
                  <th>Tenant</th>
                  <th>Role</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {personas.map((p) => {
                  const key = `${p.email}:${p.tenant_slug}`;
                  return (
                    <tr key={key}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{p.full_name}</div>
                        <div className="mono" style={{ color: "var(--muted)" }}>{p.email}</div>
                      </td>
                      <td>{p.tenant_name}</td>
                      <td><span className="badge badge-info">{p.role_code}</span></td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-primary"
                          disabled={submitting !== null}
                          onClick={() => signInAs(p)}
                        >
                          {submitting === key ? "Signing in…" : "Sign in"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
