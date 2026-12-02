import "server-only";
import { backendUrl } from "@/lib/server-env";
import type { Envelope } from "@/lib/types";

export type BackendResult<T> =
  | { ok: true; status: number; body: T }
  | { ok: false; status: number; body: T | null; message: string };

/** Server-side call to the FastAPI backend, forwarding the user's access token. */
export async function backendFetch<T>(path: string, token: string, init?: RequestInit & { timeoutMs?: number }): Promise<BackendResult<T>> {
  const base = backendUrl();
  if (!base) return { ok: false, status: 503, body: null, message: "Backend is not configured: set AETHER_API_URL on the web server." };
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), init?.timeoutMs ?? 20000);
  try {
    const res = await fetch(`${base}${path}`, {
      ...init,
      signal: controller.signal,
      cache: "no-store",
      headers: { Accept: "application/json", Authorization: `Bearer ${token}`, ...(init?.headers ?? {}) },
    });
    let body: unknown = null;
    try { body = await res.json(); } catch { body = null; }
    if (!res.ok) {
      const b = body as { detail?: { message?: string }; error?: string } | null;
      return { ok: false, status: res.status, body: body as T, message: b?.detail?.message || b?.error || `Backend responded ${res.status}` };
    }
    return { ok: true, status: res.status, body: body as T };
  } catch (e) {
    const msg = e instanceof Error && e.name === "AbortError" ? "Backend request timed out." : "Backend is unreachable.";
    return { ok: false, status: 503, body: null, message: msg };
  } finally {
    clearTimeout(timer);
  }
}

export async function backendEnvelope<T>(path: string, token: string): Promise<{ envelope: Envelope<T> | null; message?: string }> {
  const r = await backendFetch<Envelope<T>>(path, token);
  if (r.ok) return { envelope: r.body };
  // Science endpoints return an envelope even on failure (status: unavailable).
  if (r.body && typeof r.body === "object" && "status" in (r.body as object)) return { envelope: r.body as Envelope<T>, message: r.message };
  return { envelope: null, message: r.message };
}
