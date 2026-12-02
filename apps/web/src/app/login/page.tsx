import type { Metadata } from "next";
import { AuthFrame, FormMessage } from "@/components/auth/auth-frame";
import { publicSupabaseConfig, MISSING_SUPABASE_MESSAGE } from "@/lib/env";
import { safeNextPath } from "@/lib/utils";
import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: "Sign in" };

const NOTICES: Record<string, string> = {
  "signed-out": "You have been signed out.",
  "password-updated": "Your password has been updated. Sign in with your new password.",
  "link-invalid": "That link is invalid or has expired. Request a new one.",
};

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ next?: string; notice?: string }> }) {
  const sp = await searchParams;
  const configured = !!publicSupabaseConfig();
  return (
    <AuthFrame title="Sign in to Voyed Aether" subtitle="Scientific intelligence for Earth and space infrastructure.">
      {configured ? (
        <LoginForm next={safeNextPath(sp.next)} notice={sp.notice ? NOTICES[sp.notice] : null} />
      ) : (
        <FormMessage tone="error">{MISSING_SUPABASE_MESSAGE}</FormMessage>
      )}
    </AuthFrame>
  );
}
