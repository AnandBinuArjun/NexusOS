"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { API_BASE, setActiveTenant } from "@/lib/api";

interface AuthConfig {
  environment: string;
  oidc_configured: boolean;
  dev_auth_enabled: boolean;
  mfa_required: boolean;
  jit_provisioning_enabled: boolean;
}

interface Persona {
  email: string;
  full_name: string;
  tenant_slug: string;
  tenant_name: string;
  role_code: string;
}

export default function LoginPage() {
  const router = useRouter();
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [notice, setNotice] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState<string | null>(null);
  const [showDevPersonas, setShowDevPersonas] = useState(false);

  useEffect(() => {
    fetch(`${API_BASE}/auth/config`, { credentials: "include" })
      .then(async (res) => {
        if (!res.ok) {
          throw new Error("Could not reach the authentication service. Verify the API is running.");
        }
        return (await res.json()) as AuthConfig;
      })
      .then(async (cfg) => {
        setConfig(cfg);
        if (cfg.dev_auth_enabled) {
          const pRes = await fetch(`${API_BASE}/auth/dev-personas`);
          if (pRes.ok) {
            const pData = await pRes.json();
            setPersonas(pData.personas || []);
            setNotice(pData.environment_notice || "LOCAL DEV / TEST ONLY");
          }
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load auth config."))
      .finally(() => setLoading(false));
  }, []);

  const startOidcLogin = async () => {
    setError(null);
    setSubmitting("oidc");
    try {
      const res = await fetch(`${API_BASE}/auth/oidc/login?prompt=login`, {
        credentials: "include",
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || "Single Sign-On is not configured in this environment.");
      }
      const data = (await res.json()) as { authorization_url: string };
      window.location.assign(data.authorization_url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not initiate OIDC sign-in.");
      setSubmitting(null);
    }
  };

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
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24, background: "var(--bg)" }}>
      <div className="card" style={{ maxWidth: 680, width: "100%" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, marginBottom: 16 }}>
          <Link href="/" style={{ display: "flex", alignItems: "center", gap: 12, textDecoration: "none", color: "inherit" }}>
            <div className="brand-mark" aria-hidden="true">N</div>
            <div>
              <h1 className="page-title" style={{ fontSize: 20 }}>NexusOS Sign In</h1>
              <p className="page-subtitle">AI-Native Enterprise ERP, CRM &amp; Business Automation</p>
            </div>
          </Link>
          <Link href="/signup" style={{ fontSize: 13 }}>Create account</Link>
        </div>

        {error && (
          <div className="banner banner-error" role="alert" style={{ marginBottom: 14 }}>
            {error}
          </div>
        )}

        <div style={{ padding: "18px 0", borderBottom: config?.dev_auth_enabled ? "1px solid var(--border)" : "none" }}>
          <button
            type="button"
            className="btn btn-primary"
            style={{ width: "100%", justifyContent: "center", padding: "11px 16px" }}
            disabled={loading || submitting !== null || !config?.oidc_configured}
            onClick={startOidcLogin}
          >
            {submitting === "oidc" ? "Redirecting to identity provider…" : "Continue with Enterprise SSO (OIDC + PKCE)"}
          </button>
          {!loading && config && !config.oidc_configured && (
            <p style={{ marginTop: 10, fontSize: 12, color: "var(--muted)" }}>
              No external OIDC identity provider is configured on this server yet. Configure{" "}
              <span className="mono">OIDC_AUTHORIZATION_ENDPOINT</span>, <span className="mono">OIDC_TOKEN_ENDPOINT</span>,{" "}
              <span className="mono">OIDC_ISSUER</span>, <span className="mono">OIDC_JWKS_URL</span>, and{" "}
              <span className="mono">OIDC_CLIENT_ID</span> for production authentication.
            </p>
          )}
          {config?.mfa_required && (
            <p style={{ marginTop: 8, fontSize: 12, color: "var(--muted)" }}>
              Multi-factor authentication (MFA) is enforced by your identity provider.
            </p>
          )}
        </div>

        {!loading && config?.dev_auth_enabled && (
          <section style={{ marginTop: 16 }}>
            <div className="banner banner-warning" role="note" style={{ marginBottom: 12 }}>
              <strong>{notice || "LOCAL DEV / TEST ONLY — NOT PRODUCTION OIDC"}</strong>
              <div style={{ marginTop: 4, fontSize: 12 }}>
                Synthetic developer personas are strictly disabled in staging and production builds.
              </div>
              <button
                type="button"
                className="btn"
                style={{ marginTop: 10 }}
                onClick={() => setShowDevPersonas((v) => !v)}
              >
                {showDevPersonas ? "Hide local demo personas" : "Show local demo personas"}
              </button>
            </div>

            {showDevPersonas && (
              personas.length === 0 ? (
                <div className="empty-state">
                  No demo personas found. Run <span className="mono">python scripts/seed_demo.py</span> to seed synthetic tenants.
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
              )
            )}
          </section>
        )}

        <div style={{ marginTop: 18, fontSize: 12, color: "var(--muted)", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
          <span>Protected by HttpOnly sessions, CSRF tokens &amp; PostgreSQL FORCE RLS.</span>
          <span>
            <Link href="/privacy">Privacy</Link> · <Link href="/terms">Terms</Link>
          </span>
        </div>
      </div>
    </div>
  );
}
