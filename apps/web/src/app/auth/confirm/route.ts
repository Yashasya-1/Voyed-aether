import { NextResponse, type NextRequest } from "next/server";
import type { EmailOtpType } from "@supabase/supabase-js";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { safeNextPath } from "@/lib/utils";

const ALLOWED_TYPES: EmailOtpType[] = ["recovery", "invite", "email", "email_change"];

/** Verifies email links (password recovery, invitations) server-side using the PKCE-safe token_hash flow. */
export async function GET(request: NextRequest) {
  const url = request.nextUrl;
  const tokenHash = url.searchParams.get("token_hash");
  const type = url.searchParams.get("type") as EmailOtpType | null;
  const next = safeNextPath(url.searchParams.get("next"), type === "recovery" || type === "invite" ? "/update-password" : "/dashboard");
  const fail = NextResponse.redirect(new URL("/login?notice=link-invalid", request.url));
  if (!tokenHash || !type || !ALLOWED_TYPES.includes(type)) return fail;
  const supabase = await createSupabaseServerClient();
  if (!supabase) return fail;
  const { error } = await supabase.auth.verifyOtp({ type, token_hash: tokenHash });
  if (error) return fail;
  return NextResponse.redirect(new URL(next, request.url));
}
