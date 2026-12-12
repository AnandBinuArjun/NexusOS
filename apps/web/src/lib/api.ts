"use client";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

export const ENV_LABEL = process.env.NEXT_PUBLIC_ENV_LABEL || "LOCAL DEV";

const TENANT_KEY = "nexusos_tenant_slug";
const CSRF_COOKIE_NAME = "nexusos_csrf";

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null;
}

export function getStoredTenant(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TENANT_KEY);
}

export function hasSessionIndicator(): boolean {
  return Boolean(readCookie(CSRF_COOKIE_NAME));
}

export function setActiveTenant(tenantSlug: string): void {
  window.localStorage.setItem(TENANT_KEY, tenantSlug);
}

export function clearLocalTenantState(): void {
  window.localStorage.removeItem(TENANT_KEY);
}

export interface ApiProblem {
  status: number;
  title: string;
  detail: string;
  correlation_id?: string;
}

export class ApiError extends Error {
  status: number;
  problem?: ApiProblem;

  constructor(status: number, message: string, problem?: ApiProblem) {
    super(message);
    this.status = status;
    this.problem = problem;
  }
}

const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { idempotencyKey?: string; ifMatch?: number | string } = {}
): Promise<T> {
  const tenant = getStoredTenant();
  const headers = new Headers(options.headers || {});
  const method = (options.method || "GET").toUpperCase();

  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (tenant) {
    headers.set("X-Tenant-Id", tenant);
  }
  if (MUTATING_METHODS.has(method)) {
    const csrf = readCookie(CSRF_COOKIE_NAME);
    if (csrf) {
      headers.set("X-CSRF-Token", csrf);
    }
  }
  if (options.idempotencyKey) {
    headers.set("Idempotency-Key", options.idempotencyKey);
  }
  if (options.ifMatch !== undefined) {
    headers.set("If-Match", `"${options.ifMatch}"`);
  }

  // Credentials included so HttpOnly nexusos_session cookie is sent automatically (never stored in localStorage).
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let problem: ApiProblem | undefined;
    try {
      problem = (await res.json()) as ApiProblem;
    } catch {
      // non-JSON error body
    }
    throw new ApiError(
      res.status,
      problem?.detail || `Request failed with status ${res.status}`,
      problem
    );
  }

  return (await res.json()) as T;
}

export async function logoutSession(): Promise<void> {
  try {
    await apiFetch("/auth/logout", { method: "POST" });
  } finally {
    clearLocalTenantState();
  }
}

export function makeIdempotencyKey(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}
