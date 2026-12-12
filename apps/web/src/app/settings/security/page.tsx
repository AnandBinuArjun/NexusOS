"use client";

import React, { useEffect, useState } from "react";
import { AppShell, MePayload } from "@/components/AppShell";
import { ApiError, apiFetch } from "@/lib/api";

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

export default function SecuritySettingsPage() {
  const [me, setMe] = useState<MePayload | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [roles, setRoles] = useState<RoleDef[]>([]);
  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<MePayload>("/auth/me").then(setMe).catch((err) => setError(err.message));
    Promise.all([
      apiFetch<Member[]>("/tenants/current/members"),
      apiFetch<RoleDef[]>("/roles"),
    ])
      .then(([m, r]) => {
        setMembers(m);
        setRoles(r);
      })
      .catch((err) => {
        if (err instanceof ApiError && err.status === 403) {
          setForbidden(true);
        } else {
          setError(err.message);
        }
      });
  }, []);

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Security &amp; Access</h1>
          <p className="page-subtitle">Active tenant context, memberships, and least-privilege RBAC matrix.</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}

      {me && (
        <div className="card" style={{ marginBottom: 20 }}>
          <h2 style={{ margin: "0 0 8px", fontSize: 15 }}>Active Session</h2>
          <p style={{ margin: "0 0 8px", color: "var(--muted)" }}>
            Signed in as <strong>{me.full_name}</strong> ({me.email}) in tenant <strong>{me.active_tenant.name}</strong>{" "}
            with role <span className="badge badge-info">{me.active_tenant.role_code}</span>.
          </p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            {me.permissions.map((p) => (
              <span key={p} className="badge badge-success mono">{p}</span>
            ))}
          </div>
        </div>
      )}

      {forbidden ? (
        <div className="banner banner-warning">
          <strong>403 Forbidden:</strong> Your role does not have <span className="mono">identity:read</span> to inspect
          tenant members or the role matrix.
        </div>
      ) : (
        <>
          <h2 style={{ fontSize: 15, margin: "0 0 8px" }}>Tenant Members</h2>
          <div className="table-wrap" style={{ marginBottom: 20 }}>
            <table>
              <thead>
                <tr>
                  <th>User</th>
                  <th>Role</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {members.map((m) => (
                  <tr key={m.user_id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{m.full_name}</div>
                      <div className="mono" style={{ color: "var(--muted)" }}>{m.email}</div>
                    </td>
                    <td><span className="badge badge-info">{m.role_name}</span></td>
                    <td><span className="badge badge-success">{m.status}</span></td>
                  </tr>
                ))}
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
