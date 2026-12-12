"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LayoutDashboard,
  Users,
  Building2,
  TrendingUp,
  ShieldCheck,
  History,
  LogOut,
  Lock,
  FileText,
  ShoppingCart,
  Receipt,
  CheckSquare,
  Workflow,
  LifeBuoy,
  BookOpen,
  Bot,
  BarChart3,
  Plug,
  Package,
  FolderKanban,
  UserCheck,
  Scale,
} from "lucide-react";
import {
  apiFetch,
  ENV_LABEL,
  logoutSession,
  setActiveTenant,
} from "@/lib/api";

interface TenantSummary {
  id: string;
  slug: string;
  name: string;
  role_code: string;
  status: string;
}

export interface MePayload {
  user_id: string;
  email: string;
  full_name: string;
  active_tenant: TenantSummary;
  permissions: string[];
  available_tenants: TenantSummary[];
}

const ACTIVE_NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/crm/leads", label: "Leads", icon: Users },
  { href: "/crm/accounts", label: "Accounts", icon: Building2 },
  { href: "/crm/pipeline", label: "Pipeline", icon: TrendingUp },
  { href: "/sales/quotes", label: "Quotes", icon: FileText },
  { href: "/sales/orders", label: "Orders", icon: ShoppingCart },
  { href: "/finance/invoices", label: "Draft Invoices", icon: Receipt },
  { href: "/inventory", label: "Inventory & POs", icon: Package },
  { href: "/projects", label: "Projects", icon: FolderKanban },
  { href: "/hr", label: "HR & Leave", icon: UserCheck },
  { href: "/compliance", label: "Compliance & DSR", icon: Scale },
  { href: "/approvals", label: "Approvals", icon: CheckSquare },
  { href: "/automations/runs", label: "Workflow Runs", icon: Workflow },
  { href: "/support/inbox", label: "Support Inbox", icon: LifeBuoy },
  { href: "/knowledge", label: "Knowledge & RAG", icon: BookOpen },
  { href: "/ai/agents", label: "AI Gateway", icon: Bot },
  { href: "/reports", label: "Reports", icon: BarChart3 },
  { href: "/settings/integrations", label: "Integrations", icon: Plug },
  { href: "/audit", label: "Audit Log", icon: History },
  { href: "/settings/security", label: "Security & Access", icon: ShieldCheck },
];

const FUTURE_NAV: Array<{ label: string; phase: string }> = [];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [me, setMe] = useState<MePayload | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<MePayload>("/auth/me")
      .then(setMe)
      .catch((err) => {
        if (err?.status === 401) {
          router.replace("/login");
          return;
        }
        setAuthError(err?.message || "Session expired or unauthorized.");
      });
  }, [router]);

  const handleTenantChange = async (slug: string) => {
    try {
      await apiFetch("/auth/switch-tenant", {
        method: "POST",
        body: JSON.stringify({ tenant_slug: slug }),
      });
    } catch {
      // Fall back to header switch only if backend rejects or is unreachable; /auth/me will enforce membership.
    }
    setActiveTenant(slug);
    window.location.reload();
  };

  const handleSignOut = async () => {
    await logoutSession();
    router.push("/login");
  };

  return (
    <div className="shell">
      <aside className="sidebar" aria-label="Module Navigation">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">N</div>
          <div>
            <div className="brand-title">NexusOS</div>
            <div style={{ fontSize: 11, color: "var(--muted)" }}>Enterprise Workspace</div>
          </div>
        </div>

        <nav className="nav-group" aria-label="Available modules">
          <div className="nav-section-label">Core &amp; CRM</div>
          {ACTIVE_NAV.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`nav-link${active ? " active" : ""}`}
              >
                <Icon size={16} aria-hidden="true" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="nav-group" aria-label="Scheduled future modules">
          <div className="nav-section-label">Planned Modules</div>
          {FUTURE_NAV.map((item) => (
            <div
              key={item.label}
              className="nav-link disabled"
              aria-disabled="true"
              title={`Scheduled for Phase ${item.phase.slice(1)} — not implemented yet`}
            >
              <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Lock size={14} aria-hidden="true" />
                {item.label}
              </span>
              <span className="phase-tag">{item.phase}</span>
            </div>
          ))}
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <span className="env-pill">{ENV_LABEL} — SYNTHETIC DATA</span>
            {me && (
              <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12, color: "var(--muted)" }}>
                <span>Tenant:</span>
                <select
                  aria-label="Switch active tenant"
                  className="select"
                  style={{ width: "auto", padding: "4px 8px" }}
                  value={me.active_tenant.slug}
                  onChange={(e) => handleTenantChange(e.target.value)}
                >
                  {me.available_tenants.map((t) => (
                    <option key={t.id} value={t.slug}>
                      {t.name} ({t.role_code})
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>

          <div className="topbar-right">
            {me && (
              <span style={{ fontSize: 12, color: "var(--muted)" }}>
                <strong style={{ color: "var(--text)" }}>{me.full_name}</strong> · {me.active_tenant.role_code}
              </span>
            )}
            <button type="button" className="btn" onClick={handleSignOut}>
              <LogOut size={14} aria-hidden="true" />
              Sign out
            </button>
          </div>
        </header>

        <main className="content">
          {authError && (
            <div className="banner banner-error" role="alert">
              {authError}{" "}
              <button type="button" className="btn" style={{ marginLeft: 8 }} onClick={handleSignOut}>
                Return to Sign In
              </button>
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}
