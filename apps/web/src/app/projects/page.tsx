"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ApiError, apiFetch } from "@/lib/api";

interface Project {
  id: string;
  name: string;
  status: string;
  account_id: string | null;
  created_at: string;
}

interface Task {
  id: string;
  project_id: string;
  title: string;
  status: string;
}

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [tasks, setTasks] = useState<Task[]>([]);
  const [name, setName] = useState("");
  const [taskTitle, setTaskTitle] = useState("");
  const [forbidden, setForbidden] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadProjects = useCallback(async () => {
    try {
      const list = await apiFetch<Project[]>("/projects");
      setProjects(list);
      setForbidden(false);
      if (list.length > 0 && !selectedId) {
        setSelectedId(list[0].id);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setForbidden(true);
      } else {
        setError(err instanceof Error ? err.message : "Failed to load projects.");
      }
    }
  }, [selectedId]);

  const loadTasks = useCallback(async (projectId: string) => {
    if (!projectId) {
      setTasks([]);
      return;
    }
    try {
      setTasks(await apiFetch<Task[]>(`/projects/${projectId}/tasks`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load project tasks.");
    }
  }, []);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  useEffect(() => {
    loadTasks(selectedId);
  }, [selectedId, loadTasks]);

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const created = await apiFetch<Project>("/projects", {
        method: "POST",
        body: JSON.stringify({ name }),
      });
      setName("");
      setSelectedId(created.id);
      setNotice(`Project "${created.name}" created.`);
      await loadProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create project.");
    }
  };

  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    setError(null);
    setNotice(null);
    try {
      await apiFetch<Task>(`/projects/${selectedId}/tasks`, {
        method: "POST",
        body: JSON.stringify({ title: taskTitle }),
      });
      setTaskTitle("");
      setNotice("Task added.");
      await loadTasks(selectedId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add task.");
    }
  };

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <h1 className="page-title">Projects &amp; Tasks</h1>
          <p className="page-subtitle">Tenant-isolated project delivery tracking linked to CRM accounts.</p>
        </div>
      </div>

      {error && <div className="banner banner-error" role="alert">{error}</div>}
      {notice && <div className="banner banner-success" role="status">{notice}</div>}

      {forbidden ? (
        <div className="banner banner-warning">
          <strong>403 Forbidden:</strong> Your role does not have <span className="mono">projects:write</span> access.
        </div>
      ) : (
        <div style={{ display: "grid", gap: 20 }}>
          <div className="card">
            <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>Create Project</h2>
            <form onSubmit={handleCreateProject} style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <input
                className="input"
                style={{ flex: "1 1 260px" }}
                required
                placeholder="Project name (e.g. Q1 ERP Rollout)"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
              <button type="submit" className="btn btn-primary">Create Project</button>
            </form>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Project</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {projects.length === 0 ? (
                  <tr>
                    <td colSpan={4} className="empty-state">No projects yet.</td>
                  </tr>
                ) : (
                  projects.map((p) => (
                    <tr key={p.id}>
                      <td style={{ fontWeight: 600 }}>{p.name}</td>
                      <td><span className="badge badge-info">{p.status}</span></td>
                      <td style={{ fontSize: 12, color: "var(--muted)" }}>{new Date(p.created_at).toLocaleDateString()}</td>
                      <td>
                        <button
                          type="button"
                          className={`btn${selectedId === p.id ? " btn-primary" : ""}`}
                          onClick={() => setSelectedId(p.id)}
                        >
                          {selectedId === p.id ? "Viewing Tasks" : "View Tasks"}
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {selectedId && (
            <div className="card">
              <h2 style={{ margin: "0 0 10px", fontSize: 15 }}>Tasks</h2>
              <form onSubmit={handleCreateTask} style={{ display: "flex", gap: 10, marginBottom: 14, flexWrap: "wrap" }}>
                <input
                  className="input"
                  style={{ flex: "1 1 260px" }}
                  required
                  placeholder="New task title"
                  value={taskTitle}
                  onChange={(e) => setTaskTitle(e.target.value)}
                />
                <button type="submit" className="btn btn-primary">Add Task</button>
              </form>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Title</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tasks.length === 0 ? (
                      <tr>
                        <td colSpan={2} className="empty-state">No tasks in this project yet.</td>
                      </tr>
                    ) : (
                      tasks.map((t) => (
                        <tr key={t.id}>
                          <td>{t.title}</td>
                          <td><span className="badge badge-neutral">{t.status}</span></td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
