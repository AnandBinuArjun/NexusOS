"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { API_BASE, setActiveTenant } from "@/lib/api";

function CallbackContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState("Verifying identity with NexusOS…");

  useEffect(() => {
    const providerError = searchParams.get("error");
    const providerErrorDesc = searchParams.get("error_description");
    if (providerError) {
      setError(providerErrorDesc || `Identity provider returned error: ${providerError}`);
      return;
    }
    const code = searchParams.get("code");
    const state = searchParams.get("state");
    if (!code || !state) {
      setError("Missing authorization code or state parameter in callback URL.");
      return;
    }

    const qs = new URLSearchParams({ code, state }).toString();
    fetch(`${API_BASE}/auth/oidc/callback?${qs}`, {
      method: "GET",
      credentials: "include",
    })
      .then(async (res) => {
        const body = await res.json().catch(() => ({}));
        if (!res.ok) {
          throw new Error(body.detail || "Authentication callback failed.");
        }
        return body as { tenant_slug?: string | null; onboarding_required?: boolean };
      })
      .then((data) => {
        const pendingInvite =
          typeof window !== "undefined" ? window.sessionStorage.getItem("nexusos_pending_invite") : null;
        if (pendingInvite) {
          setStatus("Invitation detected — redirecting to accept…");
          router.replace("/onboarding?tab=invite");
          return;
        }
        if (data.onboarding_required || !data.tenant_slug) {
          setStatus("Welcome! Redirecting to workspace setup…");
          router.replace("/onboarding");
          return;
        }
        setActiveTenant(data.tenant_slug);
        setStatus("Signed in — opening dashboard…");
        router.replace("/dashboard");
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not complete sign-in."));
  }, [router, searchParams]);

  return (
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24, background: "var(--bg)" }}>
      <div className="card" style={{ maxWidth: 480, width: "100%", textAlign: "center" }}>
        <div className="brand-mark" style={{ margin: "0 auto 12px" }} aria-hidden="true">N</div>
        <h1 className="page-title" style={{ fontSize: 18 }}>
          {error ? "Authentication Failed" : "Completing Sign In"}
        </h1>
        {error ? (
          <>
            <div className="banner banner-error" role="alert" style={{ marginTop: 14, textAlign: "left" }}>
              {error}
            </div>
            <div style={{ marginTop: 16, display: "flex", gap: 10, justifyContent: "center" }}>
              <Link href="/login" className="btn btn-primary">Back to Sign In</Link>
              <Link href="/" className="btn">Home</Link>
            </div>
          </>
        ) : (
          <p className="page-subtitle" style={{ marginTop: 8 }}>{status}</p>
        )}
      </div>
    </div>
  );
}

export default function AuthCallbackPage() {
  return (
    <Suspense fallback={<div style={{ padding: 48, textAlign: "center" }}>Completing authentication…</div>}>
      <CallbackContent />
    </Suspense>
  );
}
