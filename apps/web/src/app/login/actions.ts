"use server";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { REMEMBER_COOKIE } from "@/lib/supabase/cookies";
import { authErrorMessage } from "@/lib/auth-errors";
import { MISSING_SUPABASE_MESSAGE } from "@/lib/env";
import { safeNextPath } from "@/lib/utils";

export interface LoginState { error?: string; email?: string }

export async function signIn(_: LoginState, form: FormData): Promise<LoginState> {
  const email = String(form.get("email") ?? "").trim().toLowerCase();
  const password = String(form.get("password") ?? "");
  const remember = form.get("remember") === "on";
  const next = safeNextPath(String(form.get("next") ?? ""));
  if (!email || !password) return { error: "Enter your email address and password.", email };
  if (email.length > 254 || password.length > 512) return { error: "Incorrect email address or password.", email };

  const store = await cookies();
  // Must be set BEFORE sign-in so the session cookies are written with the chosen persistence.
  store.set(REMEMBER_COOKIE, remember ? "1" : "0", { httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production", path: "/", ...(remember ? { maxAge: 60 * 60 * 24 * 400 } : {}) });

  const supabase = await createSupabaseServerClient();
  if (!supabase) return { error: MISSING_SUPABASE_MESSAGE, email };
  try {
    const { error } = await supabase.auth.signInWithPassword({ email, password });
    if (error) {
      // Server-side only: never shown to the browser, never includes the password.
      console.error("[auth] sign-in failed", { code: error.code, status: error.status, message: error.message });
      return { error: authErrorMessage(error), email };
    }
  } catch {
    return { error: "The authentication service could not be reached. Check your connection and try again.", email };
  }
  redirect(next);
}
