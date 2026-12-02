import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { publicSupabaseConfig } from "@/lib/env";
import { REMEMBER_COOKIE, applyRememberPreference } from "@/lib/supabase/cookies";
import { decide } from "@/lib/route-guard";

/**
 * Runs before every page request:
 *  1. refreshes the Supabase session cookies (token rotation);
 *  2. verifies the session (getClaims verifies the JWT signature / with Auth);
 *  3. redirects unauthenticated users away from protected routes.
 * Authorisation by ROLE is enforced again in server components and by
 * Postgres RLS — the proxy is a first line, not the only line.
 */
export async function proxy(request: NextRequest) {
  let response = NextResponse.next({ request });
  const cfg = publicSupabaseConfig();
  let authenticated = false;

  if (cfg) {
    const remember = request.cookies.get(REMEMBER_COOKIE)?.value !== "0";
    const supabase = createServerClient(cfg.url, cfg.anonKey, {
      cookies: {
        getAll: () => request.cookies.getAll(),
        setAll: (toSet, headers) => {
          toSet.forEach(({ name, value }) => request.cookies.set(name, value));
          response = NextResponse.next({ request });
          toSet.forEach(({ name, value, options }) => response.cookies.set(name, value, applyRememberPreference(options, remember)));
          Object.entries(headers ?? {}).forEach(([k, v]) => response.headers.set(k, v));
        },
      },
    });
    try {
      const { data } = await supabase.auth.getClaims();
      authenticated = !!data?.claims?.sub;
    } catch {
      authenticated = false; // Auth unreachable ⇒ treat as signed out (fail closed)
    }
  }

  const d = decide(request.nextUrl.pathname, request.nextUrl.search, authenticated);
  if (d.action === "redirect") {
    const redirect = NextResponse.redirect(new URL(d.to, request.url));
    response.cookies.getAll().forEach((c) => redirect.cookies.set(c));
    return redirect;
  }
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|cesium/|brand/|api/health|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico|css|js|json|wasm|glb)$).*)"],
};
