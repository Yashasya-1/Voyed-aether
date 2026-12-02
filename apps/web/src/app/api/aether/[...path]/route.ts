import { NextResponse, type NextRequest } from "next/server";
import { getSessionContext } from "@/lib/session";
import { backendFetch } from "@/lib/backend";

/**
 * Same-origin bridge from browser components to the FastAPI backend.
 * The backend URL stays server-side; the user's access token is attached from
 * the verified session; only whitelisted read-only endpoints are forwarded.
 */
const ALLOWED = [/^v1\/orbital\/(positions|tracks)$/, /^v1\/space-weather\/kp$/, /^v1\/system\/(status|modules)$/];

export async function GET(request: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const { path } = await params;
  const joined = path.join("/");
  if (!ALLOWED.some((re) => re.test(joined))) {
    return NextResponse.json({ detail: { code: "not_found", message: "Unknown endpoint" } }, { status: 404 });
  }
  const ctx = await getSessionContext();
  if (!ctx) return NextResponse.json({ detail: { code: "unauthorized", message: "Authentication required." } }, { status: 401 });
  const qs = request.nextUrl.search;
  const r = await backendFetch<unknown>(`/${joined}${qs}`, ctx.accessToken);
  const body = r.body ?? { detail: { code: "backend_unavailable", message: r.ok ? "" : r.message } };
  return NextResponse.json(body, { status: r.status, headers: { "Cache-Control": "no-store" } });
}
