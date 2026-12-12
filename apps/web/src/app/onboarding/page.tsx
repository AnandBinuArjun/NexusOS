"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch, setActiveTenant } from "@/lib/api";

export default function OnboardingPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const ws = await apiFetch<{ tenant_id: string; slug: string }>("/onboarding/workspaces", {
        method: "POST",
        body: JSON.stringify({ name, slug }),
      });
      setActiveTenant(ws.slug);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create workspace. Ensure you are signed in.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <main style={{ maxWidth: 560, margin: "0 auto", padding: "64px 24px" }}>
      <Link href="/" style={{ fontSize: 13 }}>← Back to NexusOS</Link>
      <div className="card" style={{ marginTop: 16 }}>
        <h1 className="page-title" style={{ fontSize: 20 }}>Create Your Workspace</h1>
        <p className="page-subtitle">
          Provisions an isolated multi-tenant organisation with your owner membership and default workflow recipe.
          Sign in first at <Link href="/login">/login</Link> if you have not authenticated yet.
        </p>

        {error && <div className="banner banner-error" style={{ marginTop: 14 }} role="alert">{error}</div>}

        <form onSubmit={handleSubmit} style={{ marginTop: 16, display: "grid", gap: 12 }}>
          <div className="field">
            <label htmlFor="ws-name">Organisation Name</label>
            <input
              id="ws-name"
              className="input"
              required
              placeholder="Acme Holdings Ltd"
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                if (!slug) {
                  setSlug(e.target.value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""));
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
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Provisioning workspace…" : "Create Workspace"}
          </button>
        </form>
      </div>
    </main>
  );
}
