"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { apiFetch, setActiveTenant } from "@/lib/api";

function OnboardingContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialTab = searchParams.get("tab") === "invite" ? "invite" : "create";

  const [tab, setTab] = useState<"create" | "invite">(initialTab);
  const [step, setStep] = useState<1 | 2 | 3>(1);

  // Create workspace state
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [locale, setLocale] = useState("en-US");
  const [timezone, setTimezone] = useState("UTC");
  const [baseCurrency, setBaseCurrency] = useState("USD");
  const [createdSlug, setCreatedSlug] = useState<string | null>(null);

  // Optional teammate invite state (step 2)
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("salesperson");
  const [issuedToken, setIssuedToken] = useState<string | null>(null);

  // Accept invitation state
  const [acceptToken, setAcceptToken] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const pending = window.sessionStorage.getItem("nexusos_pending_invite");
      if (pending) {
        setAcceptToken(pending);
        setTab("invite");
      }
    }
  }, []);

  const handleCreateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const ws = await apiFetch<{ tenant_id: string; slug: string; name: string }>("/onboarding/workspaces", {
        method: "POST",
        body: JSON.stringify({
          name,
          slug,
          locale,
          timezone,
          base_currency: baseCurrency,
        }),
      });
      setActiveTenant(ws.slug);
      setCreatedSlug(ws.slug);
      setNotice(`Workspace "${ws.name}" provisioned with owner role and default workflow.`);
      setStep(2);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create workspace. Ensure you are signed in.");
    } finally {
      setSaving(false);
    }
  };

  const handleInviteTeammate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<{ invitation_token: string; email: string; role_code: string }>("/invitations", {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role_code: inviteRole, expires_days: 7 }),
      });
      setIssuedToken(res.invitation_token);
      setNotice(`Single-use invitation created for ${res.email} (${res.role_code}). Copy the token now.`);
      setInviteEmail("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create invitation.");
    } finally {
      setSaving(false);
    }
  };

  const handleAcceptInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<{ tenant_slug: string; role_code: string }>("/invitations/accept", {
        method: "POST",
        body: JSON.stringify({ invitation_token: acceptToken.trim() }),
      });
      if (typeof window !== "undefined") {
        window.sessionStorage.removeItem("nexusos_pending_invite");
      }
      setActiveTenant(res.tenant_slug);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invitation could not be accepted.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <main style={{ maxWidth: 640, margin: "0 auto", padding: "56px 24px" }}>
      <Link href="/" style={{ fontSize: 13 }}>← Back to NexusOS</Link>
      <div className="card" style={{ marginTop: 16 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <div>
            <h1 className="page-title" style={{ fontSize: 20 }}>Workspace Onboarding</h1>
            <p className="page-subtitle">Create a new isolated organisation or redeem a single-use invitation.</p>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              className={`btn${tab === "create" ? " btn-primary" : ""}`}
              onClick={() => { setTab("create"); setError(null); }}
            >
              Create Workspace
            </button>
            <button
              type="button"
              className={`btn${tab === "invite" ? " btn-primary" : ""}`}
              onClick={() => { setTab("invite"); setError(null); }}
            >
              Join via Invite
            </button>
          </div>
        </div>

        {error && <div className="banner banner-error" style={{ marginTop: 14 }} role="alert">{error}</div>}
        {notice && <div className="banner banner-success" style={{ marginTop: 14 }} role="status">{notice}</div>}

        {tab === "create" ? (
          <div style={{ marginTop: 18 }}>
            <div style={{ display: "flex", gap: 8, marginBottom: 16, fontSize: 12 }}>
              <span className={`badge ${step === 1 ? "badge-info" : "badge-success"}`}>1. Organisation</span>
              <span className={`badge ${step === 2 ? "badge-info" : step > 2 ? "badge-success" : "badge-neutral"}`}>2. Invite Team</span>
              <span className={`badge ${step === 3 ? "badge-info" : "badge-neutral"}`}>3. Launch</span>
            </div>

            {step === 1 && (
              <form onSubmit={handleCreateWorkspace} style={{ display: "grid", gap: 12 }}>
                <div className="field">
                  <label htmlFor="ws-name">Organisation Name</label>
                  <input
                    id="ws-name"
                    className="input"
                    required
                    placeholder="Acme Holdings Ltd"
                    value={name}
                    onChange={(e) => {
                      const val = e.target.value;
                      setName(val);
                      if (!slug) {
                        setSlug(val.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""));
                      }
                    }}
                  />
                </div>
                <div className="field">
                  <label htmlFor="ws-slug">Workspace Slug (lowercase, unique)</label>
                  <input
                    id="ws-slug"
                    className="input mono"
                    required
                    placeholder="acme-holdings"
                    value={slug}
                    onChange={(e) => setSlug(e.target.value)}
                  />
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10 }}>
                  <div className="field">
                    <label htmlFor="ws-locale">Locale</label>
                    <input id="ws-locale" className="input" value={locale} onChange={(e) => setLocale(e.target.value)} />
                  </div>
                  <div className="field">
                    <label htmlFor="ws-tz">Time Zone</label>
                    <input id="ws-tz" className="input" value={timezone} onChange={(e) => setTimezone(e.target.value)} />
                  </div>
                  <div className="field">
                    <label htmlFor="ws-curr">Currency</label>
                    <input
                      id="ws-curr"
                      className="input mono"
                      maxLength={3}
                      value={baseCurrency}
                      onChange={(e) => setBaseCurrency(e.target.value.toUpperCase())}
                    />
                  </div>
                </div>
                <p style={{ fontSize: 12, color: "var(--muted)", margin: 0 }}>
                  Not signed in yet? <Link href="/login">Sign in</Link> or <Link href="/signup">create an account</Link> first.
                </p>
                <button type="submit" className="btn btn-primary" disabled={saving}>
                  {saving ? "Provisioning workspace…" : "Create Workspace & Continue"}
                </button>
              </form>
            )}

            {step === 2 && (
              <div style={{ display: "grid", gap: 14 }}>
                <p style={{ margin: 0, fontSize: 13, color: "var(--muted)" }}>
                  Invite your first teammate to <strong>{createdSlug}</strong> (optional — you can also do this later under Security &amp; Access).
                </p>
                <form onSubmit={handleInviteTeammate} style={{ display: "grid", gap: 10 }}>
                  <div className="field">
                    <label htmlFor="inv-email">Teammate Email</label>
                    <input
                      id="inv-email"
                      type="email"
                      className="input"
                      required
                      placeholder="colleague@example.com"
                      value={inviteEmail}
                      onChange={(e) => setInviteEmail(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="inv-role">Role</label>
                    <select id="inv-role" className="select" value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
                      <option value="salesperson">Salesperson</option>
                      <option value="finance_controller">Finance Controller</option>
                      <option value="auditor">Auditor</option>
                      <option value="readonly_viewer">Read-Only Viewer</option>
                      <option value="tenant_admin">Tenant Administrator</option>
                    </select>
                  </div>
                  <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                    <button type="submit" className="btn btn-primary" disabled={saving}>
                      {saving ? "Creating invite…" : "Generate Invite Token"}
                    </button>
                    <button type="button" className="btn" onClick={() => setStep(3)}>
                      Continue to Launch →
                    </button>
                  </div>
                </form>

                {issuedToken && (
                  <div className="banner banner-warning" style={{ fontSize: 12 }}>
                    <strong>Copy this one-time invitation token (only its SHA-256 hash is stored):</strong>
                    <div className="mono" style={{ marginTop: 6, wordBreak: "break-all" }}>{issuedToken}</div>
                  </div>
                )}
              </div>
            )}

            {step === 3 && (
              <div style={{ display: "grid", gap: 12 }}>
                <p style={{ margin: 0, fontSize: 14 }}>
                  Your workspace <strong className="mono">{createdSlug}</strong> is ready with isolated PostgreSQL RLS boundaries,
                  your administrator role, and the default enquiry-to-invoice approval workflow.
                </p>
                <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                  <button type="button" className="btn btn-primary" onClick={() => router.push("/dashboard")}>
                    Open Dashboard
                  </button>
                  <Link href="/settings/security" className="btn">Manage Team &amp; Security</Link>
                </div>
              </div>
            )}
          </div>
        ) : (
          <form onSubmit={handleAcceptInvite} style={{ marginTop: 18, display: "grid", gap: 12 }}>
            <div className="field">
              <label htmlFor="accept-token">Invitation Token</label>
              <input
                id="accept-token"
                className="input mono"
                required
                placeholder="Paste your single-use invitation token"
                value={acceptToken}
                onChange={(e) => setAcceptToken(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Accepting invitation…" : "Accept Invitation & Open Workspace"}
            </button>
          </form>
        )}
      </div>
    </main>
  );
}

export default function OnboardingPage() {
  return (
    <Suspense fallback={<div style={{ padding: 48, textAlign: "center" }}>Loading onboarding…</div>}>
      <OnboardingContent />
    </Suspense>
  );
}
