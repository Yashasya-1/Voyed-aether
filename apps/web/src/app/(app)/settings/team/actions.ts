"use server";
import { revalidatePath } from "next/cache";
import { getSessionContext } from "@/lib/session";
import { backendFetch } from "@/lib/backend";

export async function inviteMember(_: { error?: string; ok?: string }, form: FormData): Promise<{ error?: string; ok?: string }> {
  const ctx = await getSessionContext();
  if (!ctx) return { error: "Session expired." };
  const body = {
    email: String(form.get("email") ?? "").trim().toLowerCase(),
    organisation_id: String(form.get("organisation_id") ?? ""),
    role: String(form.get("role") ?? "viewer"),
    full_name: String(form.get("full_name") ?? "").trim() || null,
  };
  // The backend re-checks authorisation and holds the service-role key; the browser never sees it.
  const r = await backendFetch<{ email: string }>("/v1/admin/invitations", ctx.accessToken, {
    method: "POST", body: JSON.stringify(body), headers: { "Content-Type": "application/json" },
  });
  if (!r.ok) return { error: r.status === 422 ? "Check the email address and role." : r.message };
  revalidatePath("/administration/user-management");
  return { ok: `Invitation sent to ${r.body.email}.` };
}

export async function changeRole(form: FormData) {
  const ctx = await getSessionContext();
  if (!ctx) return;
  const { createSupabaseServerClient } = await import("@/lib/supabase/server");
  const supabase = (await createSupabaseServerClient())!;
  const role = String(form.get("role"));
  if (!["org_admin", "analyst", "viewer"].includes(role)) return;
  // RLS (members.manage) decides whether this succeeds; the last-admin trigger prevents lock-out.
  await supabase.from("organisation_memberships").update({ role }).eq("organisation_id", String(form.get("organisation_id"))).eq("user_id", String(form.get("user_id")));
  revalidatePath("/administration/user-management");
}
