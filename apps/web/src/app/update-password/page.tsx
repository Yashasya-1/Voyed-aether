import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { AuthFrame } from "@/components/auth/auth-frame";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { UpdatePasswordForm } from "./form";

export const metadata: Metadata = { title: "Set new password" };

export default async function UpdatePasswordPage() {
  const supabase = await createSupabaseServerClient();
  const { data } = supabase ? await supabase.auth.getClaims() : { data: null };
  if (!data?.claims?.sub) redirect("/login?notice=link-invalid");
  return (
    <AuthFrame title="Choose a new password" subtitle="All other sessions for your account will be signed out.">
      <UpdatePasswordForm />
    </AuthFrame>
  );
}
