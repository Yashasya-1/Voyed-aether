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
  { method: "GET", re: /^health$/ },   // Phase 4.6: cold-start / availability indicator (public liveness endpoint, no data)
  { method: "GET", re: /^v1\/earth-ai\/deployments$/ },   // Phase 4.5: which model each engine runs (read-only; activation is not bridged)
  { method: "GET", re: /^v1\/(space-weather|solar|atmosphere|eo|orbital|system)(\/[\w.\-]+)*$/ },
  { method: "GET", re: /^v1\/geocode$/ },   // Phase 2 globe place search (was missing from the bridge allow-list — fixed in Phase 3)
  { method: "GET", re: /^v1\/sources(\/limits)?$/ },
  { method: "GET", re: /^v1\/analyses(\/[0-9a-fA-F-]{36}(\/(download|files\/[\w.\-]+))?)?$/ },
  { method: "POST", re: /^v1\/analyses$/ },
  { method: "POST", re: /^v1\/sources\/[\w-]+\/refresh$/ },
  { method: "PATCH", re: /^v1\/analyses\/[0-9a-fA-F-]{36}$/ },
  // Phase 3 infrastructure intelligence (the scheduler endpoint monitoring/run-due is deliberately NOT exposed)
  { method: "GET", re: /^v1\/infrastructure\/(categories|assets|assets\/map|groups|monitoring|alerts|spacecraft\/lookup\/\d{1,9}|exposure\/[0-9a-fA-F-]{36})$/ },
  { method: "GET", re: /^v1\/infrastructure\/assets\/[0-9a-fA-F-]{36}(\/(history|export|exposure|thresholds))?$/ },
  { method: "POST", re: /^v1\/infrastructure\/(assets|import|groups|compare)$/ },
  { method: "POST", re: /^v1\/infrastructure\/assets\/[0-9a-fA-F-]{36}\/(archive|exposure|thresholds|monitoring\/run|elements\/refresh)$/ },
  { method: "POST", re: /^v1\/infrastructure\/(groups\/[0-9a-fA-F-]{36}\/members|alerts\/[0-9a-fA-F-]{36}\/acknowledge)$/ },
  { method: "PATCH", re: /^v1\/infrastructure\/(assets|thresholds)\/[0-9a-fA-F-]{36}$/ },
  { method: "PUT", re: /^v1\/infrastructure\/assets\/[0-9a-fA-F-]{36}\/(parameters|monitoring)$/ },
  // Phase 4 Earth AI
  { method: "GET", re: /^v1\/earth-ai\/(engines|models|datasets|experiments|case-studies|configurations|hazard-events)$/ },
  { method: "GET", re: /^v1\/earth-ai\/models\/[a-z0-9-]{2,80}\/evaluations$/ },
  { method: "GET", re: /^v1\/earth-ai\/(hazard-events\/[0-9a-fA-F-]{36}(\/export)?|assets\/[0-9a-fA-F-]{36}\/hazards)$/ },
  { method: "POST", re: /^v1\/earth-ai\/(analyses|configurations|analyses\/[0-9a-fA-F-]{36}\/cancel)$/ },
  { method: "DELETE", re: /^v1\/earth-ai\/configurations\/[0-9a-fA-F-]{36}$/ },
  { method: "DELETE", re: /^v1\/infrastructure\/(assets\/[0-9a-fA-F-]{36}\/parameters\/[a-z0-9_]{1,64}|thresholds\/[0-9a-fA-F-]{36}|groups\/[0-9a-fA-F-]{36}\/members\/[0-9a-fA-F-]{36})$/ },
];
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024 + 64 * 1024;   // import file limit + multipart overhead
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
  const hasBody = request.method !== "GET" && request.method !== "DELETE";
  const contentType = request.headers.get("content-type") ?? "application/json";
  if (hasBody && Number(request.headers.get("content-length") ?? 0) > MAX_UPLOAD_BYTES) {
    return NextResponse.json({ detail: { code: "payload_too_large", message: "Upload exceeds the 5 MB limit." } }, { status: 413 });
  }
  const body = hasBody ? await request.arrayBuffer() : undefined;
  if (body && body.byteLength > MAX_UPLOAD_BYTES) {
    return NextResponse.json({ detail: { code: "payload_too_large", message: "Upload exceeds the 5 MB limit." } }, { status: 413 });
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 90000);
  try {
    const res = await fetch(`${base}/${joined}${request.nextUrl.search}`, {
      method: request.method,
      headers: { Authorization: `Bearer ${ctx.accessToken}`, Accept: request.headers.get("accept") ?? "application/json",
        // JSON or multipart (asset import); the multipart boundary is preserved from the browser's header
        ...(hasBody ? { "Content-Type": contentType.startsWith("multipart/form-data") ? contentType : "application/json" } : {}) },
      body,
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
export async function PUT(request: NextRequest, ctx: { params: Promise<{ path: string[] }> }) { return forward(request, ctx.params); }
export async function DELETE(request: NextRequest, ctx: { params: Promise<{ path: string[] }> }) { return forward(request, ctx.params); }
