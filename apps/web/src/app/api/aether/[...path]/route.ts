import { NextResponse, type NextRequest } from "next/server";
import { getSessionContext } from "@/lib/session";
import { backendUrl } from "@/lib/server-env";

/**
 * Same-origin bridge from browser components to the FastAPI backend.
 * The backend URL stays server-side; the user's verified access token is attached here;
 * only whitelisted endpoints and methods are forwarded. Binary responses (solar images,
 * GeoTIFF/PNG rasters, CSV downloads) are streamed through unchanged.
 */
const RULES: { method: string; re: RegExp }[] = [
  { method: "GET", re: /^v1\/(space-weather|solar|atmosphere|eo|orbital|system)(\/[\w.\-]+)*$/ },
  { method: "GET", re: /^v1\/sources(\/limits)?$/ },
  { method: "GET", re: /^v1\/analyses(\/[0-9a-fA-F-]{36}(\/(download|files\/[\w.\-]+))?)?$/ },
  { method: "POST", re: /^v1\/analyses$/ },
  { method: "POST", re: /^v1\/sources\/[\w-]+\/refresh$/ },
  { method: "PATCH", re: /^v1\/analyses\/[0-9a-fA-F-]{36}$/ },
];
const PASS_HEADERS = ["content-type", "content-disposition", "x-image-file-time", "x-attribution", "retry-after"];

async function forward(request: NextRequest, params: Promise<{ path: string[] }>) {
  const { path } = await params;
  const joined = path.join("/");
  if (!RULES.some((r) => r.method === request.method && r.re.test(joined))) {
    return NextResponse.json({ detail: { code: "not_found", message: "Unknown endpoint" } }, { status: 404 });
  }
  const ctx = await getSessionContext();
  if (!ctx) return NextResponse.json({ detail: { code: "unauthorized", message: "Authentication required." } }, { status: 401 });
  const base = backendUrl();
  if (!base) return NextResponse.json({ detail: { code: "backend_unavailable", message: "Backend is not configured: set AETHER_API_URL." } }, { status: 503 });
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 60000);
  try {
    const res = await fetch(`${base}/${joined}${request.nextUrl.search}`, {
      method: request.method,
      headers: { Authorization: `Bearer ${ctx.accessToken}`, Accept: request.headers.get("accept") ?? "application/json",
        ...(request.method !== "GET" ? { "Content-Type": "application/json" } : {}) },
      body: request.method === "GET" ? undefined : await request.text(),
      cache: "no-store",
      signal: controller.signal,
    });
    const headers = new Headers({ "Cache-Control": "no-store" });
    for (const h of PASS_HEADERS) { const v = res.headers.get(h); if (v) headers.set(h, v); }
    return new NextResponse(res.body, { status: res.status, headers });
  } catch (e) {
    const timeout = e instanceof Error && e.name === "AbortError";
    return NextResponse.json({ detail: { code: "backend_unavailable", message: timeout ? "Backend request timed out." : "Backend is unreachable." } }, { status: 503 });
  } finally {
    clearTimeout(timer);
  }
}

export async function GET(request: NextRequest, ctx: { params: Promise<{ path: string[] }> }) { return forward(request, ctx.params); }
export async function POST(request: NextRequest, ctx: { params: Promise<{ path: string[] }> }) { return forward(request, ctx.params); }
export async function PATCH(request: NextRequest, ctx: { params: Promise<{ path: string[] }> }) { return forward(request, ctx.params); }
