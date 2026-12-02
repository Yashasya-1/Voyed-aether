"use server";
import { redirect } from "next/navigation";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { authErrorMessage, validateNewPassword } from "@/lib/auth-errors";

export interface UpdateState { error?: string }

export async function updatePassword(_: UpdateState, form: FormData): Promise<UpdateState> {
  const pw = String(form.get("password") ?? "");
  const confirm = String(form.get("confirm") ?? "");
  const invalid = validateNewPassword(pw, confirm);
  if (invalid) return { error: invalid };
  const supabase = await createSupabaseServerClient();
  if (!supabase) return { error: "Authentication is not configured." };
  const { data } = await supabase.auth.getClaims();
  if (!data?.claims?.sub) return { error: "Your reset link has expired. Request a new one." };
  const { error } = await supabase.auth.updateUser({ password: pw });
  if (error) return { error: authErrorMessage(error) };
  // Revoke every session for this user (including other devices), then require a fresh sign-in.
  await supabase.auth.signOut({ scope: "global" });
  redirect("/login?notice=password-updated");
}
