import { NextResponse, type NextRequest } from "next/server";
import { createSupabaseServerClient } from "@/lib/supabase/server";

/**
 * POST-only sign-out (a GET would allow cross-site logout via <img> tags).
 * scope "local" revokes this device's refresh token and clears its cookies;
 * other devices remain signed in (password change revokes all sessions).
 */
export async function POST(request: NextRequest) {
  // CSRF defence: browsers always send Origin on cross-site POSTs; compare it with the Host we were addressed by.
  const origin = request.headers.get("origin");
  const hosts = [request.headers.get("host"), request.headers.get("x-forwarded-host")].filter(Boolean);
  if (origin && !hosts.includes(new URL(origin).host)) {
    return NextResponse.json({ detail: { code: "forbidden", message: "Cross-origin sign-out rejected." } }, { status: 403 });
  }
  const supabase = await createSupabaseServerClient();
  if (supabase) await supabase.auth.signOut({ scope: "local" });
  return NextResponse.redirect(new URL("/login?notice=signed-out", origin ?? request.url), { status: 303 });
}
