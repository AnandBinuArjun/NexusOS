"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { API_BASE } from "@/lib/api";

interface AuthConfig {
  environment: string;
  oidc_configured: boolean;
  dev_auth_enabled: boolean;
  mfa_required: boolean;
  jit_provisioning_enabled: boolean;
}

function SignupContent() {
  const searchParams = useSearchParams();
  const inviteToken = searchParams.get("invite") || "";
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    if (inviteToken && typeof window !== "undefined") {
      window.sessionStorage.setItem("nexusos_pending_invite", inviteToken);
    }
    fetch(`${API_BASE}/auth/config`, { credentials: "include" })
      .then(async (res) => (res.ok ? ((await res.json()) as AuthConfig) : null))
      .then(setConfig)
      .catch(() => setError("Could not reach authentication service."));
  }, [inviteToken]);

  const startSignup = async () => {
    setError(null);
    setStarting(true);
    try {
      const res = await fetch(`${API_BASE}/auth/oidc/login?prompt=create`, {
        credentials: "include",
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || "Registration via OIDC is not configured on this server.");
      }
      const data = (await res.json()) as { authorization_url: string };
      window.location.assign(data.authorization_url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start registration.");
      setStarting(false);
    }
  };

  return (
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24, background: "var(--bg)" }}>
      <div className="card" style={{ maxWidth: 520, width: "100%" }}>
        <Link href="/" style={{ fontSize: 13 }}>← Back to NexusOS</Link>
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 14, marginBottom: 14 }}>
          <div className="brand-mark" aria-hidden="true">N</div>
          <div>
            <h1 className="page-title" style={{ fontSize: 20 }}>Create your NexusOS account</h1>
            <p className="page-subtitle">Verified identity sign-up with OIDC PKCE &amp; MFA support</p>
          </div>
        </div>

        {inviteToken && (
          <div className="banner banner-info" style={{ marginBottom: 14 }}>
            You have a workspace invitation waiting. After verifying your identity, you will be routed to accept it.
          </div>
        )}

        {error && (
          <div className="banner banner-error" role="alert" style={{ marginBottom: 14 }}>
            {error}
          </div>
        )}

        <p style={{ fontSize: 13, color: "var(--muted)", marginBottom: 16 }}>
          NexusOS does not store local passwords. Registration verifies your email through a trusted OIDC identity
          provider, then creates an isolated workspace owned exclusively by you.
        </p>

        <button
          type="button"
          className="btn btn-primary"
          style={{ width: "100%", justifyContent: "center", padding: "11px 16px" }}
          disabled={starting || !config?.oidc_configured}
          onClick={startSignup}
        >
          {starting ? "Redirecting to identity provider…" : "Continue to Verified Sign Up"}
        </button>

        {config && !config.oidc_configured && (
          <div className="banner banner-warning" style={{ marginTop: 14, fontSize: 12 }}>
            <strong>External OIDC provider not configured.</strong> To test onboarding locally, sign in with a local
            demo persona at <Link href="/login">/login</Link> and open <Link href="/onboarding">/onboarding</Link>.
          </div>
        )}

        <div style={{ marginTop: 18, fontSize: 12, color: "var(--muted)", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
          <span>Already have an account? <Link href="/login">Sign in</Link></span>
          <span>
            By continuing you agree to our <Link href="/terms">Terms</Link> &amp; <Link href="/privacy">Privacy Policy</Link>.
          </span>
        </div>
      </div>
    </div>
  );
}

export default function SignupPage() {
  return (
    <Suspense fallback={<div style={{ padding: 48, textAlign: "center" }}>Loading…</div>}>
      <SignupContent />
    </Suspense>
  );
}
