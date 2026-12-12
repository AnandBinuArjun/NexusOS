"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AppShell, MePayload } from "@/components/AppShell";
import { ApiError, apiFetch, clearLocalTenantState } from "@/lib/api";

interface Member {
  user_id: string;
  email: string;
  full_name: string;
  role_code: string;
  role_name: string;
  status: string;
}

interface RoleDef {
  code: string;
  name: string;
  description: string;
  permissions: string[];
}

interface Invitation {
  id: string;
  email: string;
  role_code: string;
  status: string;
  expires_at: string;
  created_at: string;
}

interface SessionItem {
  id: string;
  auth_method: string;
  active_tenant_id: string | null;
  created_at: string;
  expires_at: string;
}

export default function SecuritySettingsPage() {
  const router = useRouter();
  const [me, setMe] = useState<MePayload | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [roles, setRoles] = useState<RoleDef[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("salesperson");
  const [oneTimeToken, setOneTimeToken] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [meData, sessData] = await Promise.all([
        apiFetch<MePayload>("/auth/me"),
        apiFetch<SessionItem[]>("/auth/sessions"),
      ]);
      setMe(meData);
      setSessions(sessData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load session info.");
    }

    try {
      const [m, r, inv] = await Promise.all([
        apiFetch<Member[]>("/tenants/current/members"),
        apiFetch<RoleDef[]>("/roles"),
        apiFetch<Invitation[]>("/invitations"),
      ]);
      setMembers(m);
      setRoles(r);
      setInvitations(inv);
      setForbidden(false);
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setForbidden(true);
      } else {
        setError(err instanceof Error ? err.message : "Failed to load tenant access settings.");
      }
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const canInvite = Boolean(me?.permissions.includes("identity:invite"));

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setOneTimeToken(null);
    try {
      const created = await apiFetch<{ invitation_token: string; email: string; role_code: string }>("/invitations", {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role_code: inviteRole, expires_days: 7 }),
      });
      setOneTimeToken(created.invitation_token);
      setInviteEmail("");
      setNotice(`Invitation created for ${created.email} (${created.role_code}).`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create invitation.");
    }
  };

  const handleRevokeInvite = async (id: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/invitations/${id}`, { method: "DELETE" });
      setNotice("Invitation revoked.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not revoke invitation.");
    }
  };

  const handleChangeRole = async (userId: string, roleCode: string) => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/tenants/current/members/${userId}/role`, {
        method: "PATCH",
        body: JSON.stringify({ role_code: roleCode }),
      });
      setNotice("Member role updated.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update member role.");
    }
  };

  const handleDeactivateMember = async (userId: string) => {
    if (!window.confirm("Deactivate this member and revoke their active sessions in this workspace?")) return;
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/tenants/current/members/${userId}`, { method: "DELETE" });
      setNotice("Member deactivated.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not deactivate member.");
    }
  };

  const handleRevokeAllSessions = async () => {
    if (!window.confirm("Sign out and revoke all active sessions for your account?")) return;
    try {
      await apiFetch("/auth/sessions/revoke-all", { method: "POST" });
      clearLocalTenantState();
      router.push("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not revoke sessions.");
    }
  };

  const handleDeactivateAccount = async () => {
    if (!window.confirm("Disable your account and revoke all sessions? You must transfer ownership first if you are the sole admin.")) return;
    try {
      await apiFetch("/auth/account/deactivate", { method: "POST" });
      clearLocalTenantState();
      router.push("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not deactivate account.");
    }
  };

  const handleDeleteAccount = async () => {
    if (!window.confirm("Permanently anonymise your PII and delete your account? Audit and financial history remain immutable.")) return;
    try {
      await apiFetch("/auth/account", { method: "DELETE" });
      clearLocalTenantState();
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete account.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Security &amp; Access</h1>
          <p className="page-subtitle">Active session controls, team invitations, memberships, and least-privilege RBAC matrix.</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-success" role="status">{notice}</div>}

      {me && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
            <div>
              <h2 style={{ margin: "0 0 8px", fontSize: 15 }}>Active Session</h2>
              <p style={{ margin: "0 0 8px", color: "var(--muted)" }}>
                Signed in as <strong>{me.full_name}</strong> ({me.email}) in tenant <strong>{me.active_tenant.name}</strong>{" "}
                with role <span className="badge badge-info">{me.active_tenant.role_code}</span>.
              </p>
            </div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button type="button" className="btn" onClick={handleRevokeAllSessions}>
                Revoke All Sessions ({sessions.length})
              </button>
              <button type="button" className="btn" onClick={handleDeactivateAccount}>
                Deactivate Account
              </button>
              <button type="button" className="btn btn-danger" onClick={handleDeleteAccount}>
                Delete Account
              </button>
            </div>
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 8 }}>
            {me.permissions.map((p) => (
              <span key={p} className="badge badge-success mono">{p}</span>
            ))}
          </div>
        </div>
      )}

      {forbidden ? (
        <div className="banner banner-warning">
          <strong>403 Forbidden:</strong> Your role does not have <span className="mono">identity:read</span> to inspect
          tenant members, invitations, or the role matrix.
        </div>
      ) : (
        <>
          {canInvite && (
            <div className="card" style={{ marginBottom: 20 }}>
              <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>Invite Team Member</h2>
              <form onSubmit={handleInvite} style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "flex-end" }}>
                <div className="field" style={{ flex: "1 1 240px" }}>
                  <label htmlFor="sec-inv-email">Email</label>
                  <input
                    id="sec-inv-email"
                    type="email"
                    className="input"
                    required
                    placeholder="teammate@example.com"
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                  />
                </div>
                <div className="field" style={{ width: 200 }}>
                  <label htmlFor="sec-inv-role">Role</label>
                  <select id="sec-inv-role" className="select" value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
                    {roles.map((r) => (
                      <option key={r.code} value={r.code}>{r.name}</option>
                    ))}
                  </select>
                </div>
                <button type="submit" className="btn btn-primary">Create Invite</button>
              </form>
              {oneTimeToken && (
                <div className="banner banner-warning" style={{ marginTop: 12, fontSize: 12 }}>
                  <strong>One-time invitation token (copy now — only its SHA-256 hash is stored):</strong>
                  <div className="mono" style={{ marginTop: 6, wordBreak: "break-all" }}>{oneTimeToken}</div>
                </div>
              )}
            </div>
          )}

          <h2 style={{ fontSize: 15, margin: "0 0 8px" }}>Tenant Members</h2>
          <div className="table-wrap" style={{ marginBottom: 20 }}>
            <table>
              <thead>
                <tr>
                  <th>User</th>
                  <th>Role</th>
                  <th>Status</th>
                  {canInvite && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {members.map((m) => (
                  <tr key={m.user_id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{m.full_name}</div>
                      <div className="mono" style={{ color: "var(--muted)" }}>{m.email}</div>
                    </td>
                    <td>
                      {canInvite && m.status === "active" ? (
                        <select
                          aria-label={`Role for ${m.email}`}
                          className="select"
                          style={{ width: "auto" }}
                          value={m.role_code}
                          onChange={(e) => handleChangeRole(m.user_id, e.target.value)}
                        >
                          {roles.map((r) => (
                            <option key={r.code} value={r.code}>{r.name}</option>
                          ))}
                        </select>
                      ) : (
                        <span className="badge badge-info">{m.role_name}</span>
                      )}
                    </td>
                    <td><span className={`badge ${m.status === "active" ? "badge-success" : "badge-neutral"}`}>{m.status}</span></td>
                    {canInvite && (
                      <td>
                        {m.status === "active" && (
                          <button type="button" className="btn" onClick={() => handleDeactivateMember(m.user_id)}>
                            Deactivate
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h2 style={{ fontSize: 15, margin: "0 0 8px" }}>Invitations</h2>
          <div className="table-wrap" style={{ marginBottom: 20 }}>
            <table>
              <thead>
                <tr>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Expires</th>
                  {canInvite && <th>Action</th>}
                </tr>
              </thead>
              <tbody>
                {invitations.length === 0 ? (
                  <tr>
                    <td colSpan={canInvite ? 5 : 4} className="empty-state">No invitations yet.</td>
                  </tr>
                ) : (
                  invitations.map((inv) => (
                    <tr key={inv.id}>
                      <td className="mono">{inv.email}</td>
                      <td><span className="badge badge-info">{inv.role_code}</span></td>
                      <td><span className={`badge ${inv.status === "pending" ? "badge-warning" : inv.status === "accepted" ? "badge-success" : "badge-neutral"}`}>{inv.status}</span></td>
                      <td style={{ fontSize: 12, color: "var(--muted)" }}>{new Date(inv.expires_at).toLocaleDateString()}</td>
                      {canInvite && (
                        <td>
                          {inv.status === "pending" && (
                            <button type="button" className="btn" onClick={() => handleRevokeInvite(inv.id)}>
                              Revoke
                            </button>
                          )}
                        </td>
                      )}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <h2 style={{ fontSize: 15, margin: "0 0 8px" }}>Role Permission Matrix</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Role</th>
                  <th>Description</th>
                  <th>Permissions</th>
                </tr>
              </thead>
              <tbody>
                {roles.map((r) => (
                  <tr key={r.code}>
                    <td style={{ fontWeight: 600 }}>{r.name} <span className="mono" style={{ color: "var(--muted)" }}>({r.code})</span></td>
                    <td>{r.description}</td>
                    <td>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                        {r.permissions.map((p) => (
                          <span key={p} className="badge badge-neutral mono">{p}</span>
                        ))}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </AppShell>
  );
}
