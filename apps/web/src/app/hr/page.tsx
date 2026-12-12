"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ApiError, apiFetch } from "@/lib/api";

interface Employee {
  id: string;
  employee_number: string;
  full_name: string;
  department: string;
  job_title: string;
  status: string;
}

interface LeaveRequest {
  id: string;
  employee_id: string;
  start_date: string;
  end_date: string;
  status: string;
  decided_by: string | null;
}

export default function HRPage() {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [leaves, setLeaves] = useState<LeaveRequest[]>([]);
  const [fullName, setFullName] = useState("");
  const [department, setDepartment] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [leaveEmpId, setLeaveEmpId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [reason, setReason] = useState("");
  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [emps, lvs] = await Promise.all([
        apiFetch<Employee[]>("/hr/employees"),
        apiFetch<LeaveRequest[]>("/hr/leave"),
      ]);
      setEmployees(emps);
      setLeaves(lvs);
      setForbidden(false);
      if (emps.length > 0 && !leaveEmpId) setLeaveEmpId(emps[0].id);
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setForbidden(true);
      } else {
        setError(err instanceof Error ? err.message : "Failed to load HR records.");
      }
    }
  }, [leaveEmpId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAddEmployee = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/hr/employees", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName, department, job_title: jobTitle }),
      });
      setFullName("");
      setDepartment("");
      setJobTitle("");
      setNotice("Employee onboarding record created.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create employee record.");
    }
  };

  const handleRequestLeave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/hr/leave", {
        method: "POST",
        body: JSON.stringify({ employee_id: leaveEmpId, start_date: startDate, end_date: endDate, reason }),
      });
      setStartDate("");
      setEndDate("");
      setReason("");
      setNotice("Leave request submitted.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit leave request.");
    }
  };

  const handleDecideLeave = async (id: string, decision: "approved" | "rejected") => {
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/hr/leave/${id}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, reason: `Leave ${decision} via HR workspace` }),
      });
      setNotice(`Leave request ${decision}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not decide leave request.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">HR &amp; Leave</h1>
          <p className="page-subtitle">Segregated employee directory and leave approvals (payroll remains disabled until separately validated).</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-success" role="status">{notice}</div>}

      {forbidden ? (
        <div className="banner banner-warning">
          <strong>403 Forbidden:</strong> Your role does not have <span className="mono">hr:read</span> access to segregated HR data.
        </div>
      ) : (
        <div style={{ display: "grid", gap: 20 }}>
          <div className="card">
            <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>Onboard Employee</h2>
            <form onSubmit={handleAddEmployee} style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <input className="input" required placeholder="Full name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
              <input className="input" required placeholder="Department" value={department} onChange={(e) => setDepartment(e.target.value)} />
              <input className="input" required placeholder="Job title" value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} />
              <button type="submit" className="btn btn-primary">Add Employee</button>
            </form>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Number</th>
                  <th>Employee</th>
                  <th>Department</th>
                  <th>Role</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {employees.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="empty-state">No employees recorded yet.</td>
                  </tr>
                ) : (
                  employees.map((emp) => (
                    <tr key={emp.id}>
                      <td className="mono">{emp.employee_number}</td>
                      <td style={{ fontWeight: 600 }}>{emp.full_name}</td>
                      <td>{emp.department}</td>
                      <td>{emp.job_title}</td>
                      <td><span className="badge badge-info">{emp.status}</span></td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="card">
            <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>Submit Leave Request</h2>
            <form onSubmit={handleRequestLeave} style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "flex-end" }}>
              <select className="select" style={{ width: "auto" }} value={leaveEmpId} onChange={(e) => setLeaveEmpId(e.target.value)} required>
                <option value="">Select employee</option>
                {employees.map((emp) => (
                  <option key={emp.id} value={emp.id}>{emp.full_name}</option>
                ))}
              </select>
              <input type="date" className="input" required value={startDate} onChange={(e) => setStartDate(e.target.value)} />
              <input type="date" className="input" required value={endDate} onChange={(e) => setEndDate(e.target.value)} />
              <input className="input" placeholder="Reason" value={reason} onChange={(e) => setReason(e.target.value)} />
              <button type="submit" className="btn btn-primary" disabled={!leaveEmpId}>Submit Leave</button>
            </form>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Dates</th>
                  <th>Status</th>
                  <th>Decision</th>
                </tr>
              </thead>
              <tbody>
                {leaves.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="empty-state">No leave requests yet.</td>
                  </tr>
                ) : (
                  leaves.map((lv) => {
                    const emp = employees.find((e) => e.id === lv.employee_id);
                    return (
                      <tr key={lv.id}>
                        <td>{emp ? emp.full_name : lv.employee_id}</td>
                        <td className="mono">{lv.start_date} → {lv.end_date}</td>
                        <td><span className={`badge ${lv.status === "approved" ? "badge-success" : lv.status === "rejected" ? "badge-danger" : "badge-warning"}`}>{lv.status}</span></td>
                        <td>
                          {lv.status === "pending" && (
                            <div style={{ display: "flex", gap: 6 }}>
                              <button type="button" className="btn btn-primary" onClick={() => handleDecideLeave(lv.id, "approved")}>Approve</button>
                              <button type="button" className="btn" onClick={() => handleDecideLeave(lv.id, "rejected")}>Reject</button>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AppShell>
  );
}
