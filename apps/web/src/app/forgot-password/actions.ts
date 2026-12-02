"use server";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { siteUrl } from "@/lib/server-env";
import { MISSING_SUPABASE_MESSAGE } from "@/lib/env";

export interface ForgotState { sent?: boolean; error?: string }

export async function requestReset(_: ForgotState, form: FormData): Promise<ForgotState> {
  const email = String(form.get("email") ?? "").trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return { error: "Enter a valid email address." };
  const supabase = await createSupabaseServerClient();
  if (!supabase) return { error: MISSING_SUPABASE_MESSAGE };
  // The email template must link to /auth/confirm with token_hash (see docs/supabase-setup.md).
  const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo: `${siteUrl()}/auth/confirm?next=/update-password` });
  if (error && (error.status === 429 || error.code === "over_email_send_rate_limit")) return { error: "Too many requests. Please wait before trying again." };
  // Always report success otherwise, so the form cannot be used to discover which emails have accounts.
  return { sent: true };
}
