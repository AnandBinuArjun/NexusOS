"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ApiError, apiFetch } from "@/lib/api";

interface Consent {
  id: string;
  email: string;
  channel: string;
  opted_in: boolean;
  suppressed: boolean;
  lawful_basis: string;
}

interface DSR {
  id: string;
  subject_email: string;
  request_type: string;
  regime: string;
  legal_hold: boolean;
  status: string;
  reviewer_notes: string | null;
  created_at: string;
}

export default function CompliancePage() {
  const [consents, setConsents] = useState<Consent[]>([]);
  const [dsrs, setDsrs] = useState<DSR[]>([]);
  const [email, setEmail] = useState("");
  const [channel, setChannel] = useState<"email" | "whatsapp" | "sms" | "voice">("email");
  const [optedIn, setOptedIn] = useState(true);
  const [suppressed, setSuppressed] = useState(false);

  const [dsrEmail, setDsrEmail] = useState("");
  const [dsrType, setDsrType] = useState<"export" | "delete" | "rectify">("export");
  const [regime, setRegime] = useState<"UK_GDPR" | "EU_GDPR" | "INDIA_DPDP">("UK_GDPR");
  const [legalHold, setLegalHold] = useState(false);

  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [c, d] = await Promise.all([
        apiFetch<Consent[]>("/marketing/consents"),
        apiFetch<DSR[]>("/compliance/dsr"),
      ]);
      setConsents(c);
      setDsrs(d);
      setForbidden(false);
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setForbidden(true);
      } else {
        setError(err instanceof Error ? err.message : "Failed to load compliance records.");
      }
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSaveConsent = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/marketing/consents", {
        method: "POST",
        body: JSON.stringify({ email, channel, opted_in: optedIn, suppressed, lawful_basis: "consent" }),
      });
      setEmail("");
      setNotice("Consent record updated.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update consent.");
    }
  };

  const handleCreateDsr = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/compliance/dsr", {
        method: "POST",
        body: JSON.stringify({ subject_email: dsrEmail, request_type: dsrType, regime, legal_hold: legalHold }),
      });
      setDsrEmail("");
      setNotice("Data subject request logged.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create DSR.");
    }
  };

  const handleReviewDsr = async (id: string, decision: "completed" | "rejected") => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/compliance/dsr/${id}/review`, {
        method: "POST",
        body: JSON.stringify({ decision, notes: `Marked ${decision} via Compliance workspace` }),
      });
      setNotice(`DSR marked ${decision}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not review DSR.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Compliance &amp; DSR</h1>
          <p className="page-subtitle">Marketing consent/suppression records and UK GDPR / EU GDPR / India DPDP data subject requests.</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-success" role="status">{notice}</div>}

      {forbidden ? (
        <div className="banner banner-warning">
          <strong>403 Forbidden:</strong> Your role does not have <span className="mono">compliance:write</span> access.
        </div>
      ) : (
        <div style={{ display: "grid", gap: 20 }}>
          <div className="card">
            <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>Record Marketing Consent</h2>
            <form onSubmit={handleSaveConsent} style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
              <input className="input" type="email" required placeholder="contact@example.com" value={email} onChange={(e) => setEmail(e.target.value)} />
              <select className="select" style={{ width: "auto" }} value={channel} onChange={(e) => setChannel(e.target.value as typeof channel)}>
                <option value="email">email</option>
                <option value="whatsapp">whatsapp</option>
                <option value="sms">sms</option>
                <option value="voice">voice</option>
              </select>
              <label style={{ fontSize: 13, display: "flex", gap: 6, alignItems: "center" }}>
                <input type="checkbox" checked={optedIn} onChange={(e) => setOptedIn(e.target.checked)} /> Opted in
              </label>
              <label style={{ fontSize: 13, display: "flex", gap: 6, alignItems: "center" }}>
                <input type="checkbox" checked={suppressed} onChange={(e) => setSuppressed(e.target.checked)} /> Suppressed
              </label>
              <button type="submit" className="btn btn-primary">Save Consent</button>
            </form>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Email</th>
                  <th>Channel</th>
                  <th>Opted In</th>
                  <th>Suppressed</th>
                  <th>Basis</th>
                </tr>
              </thead>
              <tbody>
                {consents.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="empty-state">No consent records yet.</td>
                  </tr>
                ) : (
                  consents.map((c) => (
                    <tr key={c.id}>
                      <td className="mono">{c.email}</td>
                      <td>{c.channel}</td>
                      <td><span className={`badge ${c.opted_in ? "badge-success" : "badge-neutral"}`}>{c.opted_in ? "yes" : "no"}</span></td>
                      <td><span className={`badge ${c.suppressed ? "badge-danger" : "badge-neutral"}`}>{c.suppressed ? "yes" : "no"}</span></td>
                      <td>{c.lawful_basis}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="card">
            <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>Log Data Subject Request (DSR)</h2>
            <form onSubmit={handleCreateDsr} style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
              <input className="input" type="email" required placeholder="subject@example.com" value={dsrEmail} onChange={(e) => setDsrEmail(e.target.value)} />
              <select className="select" style={{ width: "auto" }} value={dsrType} onChange={(e) => setDsrType(e.target.value as typeof dsrType)}>
                <option value="export">export</option>
                <option value="delete">delete</option>
                <option value="rectify">rectify</option>
              </select>
              <select className="select" style={{ width: "auto" }} value={regime} onChange={(e) => setRegime(e.target.value as typeof regime)}>
                <option value="UK_GDPR">UK_GDPR</option>
                <option value="EU_GDPR">EU_GDPR</option>
                <option value="INDIA_DPDP">INDIA_DPDP</option>
              </select>
              <label style={{ fontSize: 13, display: "flex", gap: 6, alignItems: "center" }}>
                <input type="checkbox" checked={legalHold} onChange={(e) => setLegalHold(e.target.checked)} /> Legal hold
              </label>
              <button type="submit" className="btn btn-primary">Create DSR</button>
            </form>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Subject</th>
                  <th>Type</th>
                  <th>Regime</th>
                  <th>Hold</th>
                  <th>Status</th>
                  <th>Review</th>
                </tr>
              </thead>
              <tbody>
                {dsrs.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="empty-state">No data subject requests yet.</td>
                  </tr>
                ) : (
                  dsrs.map((d) => (
                    <tr key={d.id}>
                      <td className="mono">{d.subject_email}</td>
                      <td>{d.request_type}</td>
                      <td>{d.regime}</td>
                      <td>{d.legal_hold ? <span className="badge badge-danger">HOLD</span> : "—"}</td>
                      <td><span className="badge badge-info">{d.status}</span></td>
                      <td>
                        {d.status === "received" && (
                          <div style={{ display: "flex", gap: 6 }}>
                            <button type="button" className="btn btn-primary" onClick={() => handleReviewDsr(d.id, "completed")}>Complete</button>
                            <button type="button" className="btn" onClick={() => handleReviewDsr(d.id, "rejected")}>Reject</button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AppShell>
  );
}
