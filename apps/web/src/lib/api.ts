"use client";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

export const ENV_LABEL = process.env.NEXT_PUBLIC_ENV_LABEL || "LOCAL DEV";

const TOKEN_KEY = "nexusos_token";
const TENANT_KEY = "nexusos_tenant_slug";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getStoredTenant(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TENANT_KEY);
}

export function setSession(token: string, tenantSlug: string): void {
  window.localStorage.setItem(TOKEN_KEY, token);
  window.localStorage.setItem(TENANT_KEY, tenantSlug);
}

export function setActiveTenant(tenantSlug: string): void {
  window.localStorage.setItem(TENANT_KEY, tenantSlug);
}

export function clearSession(): void {
  window.localStorage.removeItem(TOKEN_KEY);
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

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { idempotencyKey?: string; ifMatch?: number | string } = {}
): Promise<T> {
  const token = getStoredToken();
  const tenant = getStoredTenant();
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (tenant) {
    headers.set("X-Tenant-Id", tenant);
  }
  if (options.idempotencyKey) {
    headers.set("Idempotency-Key", options.idempotencyKey);
  }
  if (options.ifMatch !== undefined) {
    headers.set("If-Match", `"${options.ifMatch}"`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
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

export function makeIdempotencyKey(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}
