"use server";
import { revalidatePath } from "next/cache";
import { getSessionContext } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export async function createOrganisation(_: { error?: string; ok?: string }, form: FormData): Promise<{ error?: string; ok?: string }> {
  const ctx = await getSessionContext();
  if (!ctx?.isSuperAdmin) return { error: "Super administrator role required." };
  const name = String(form.get("name") ?? "").trim();
  const slug = String(form.get("slug") ?? "").trim().toLowerCase();
  if (name.length < 2) return { error: "Name must be at least 2 characters." };
  if (!/^[a-z0-9][a-z0-9-]{1,62}$/.test(slug)) return { error: "Slug: lower-case letters, digits and hyphens (2–63 chars)." };
  const supabase = (await createSupabaseServerClient())!;
  const { error } = await supabase.from("organisations").insert({ name, slug });
  if (error) return { error: error.code === "23505" ? "That slug is already in use." : error.message };
  revalidatePath("/administration/organisation-management");
  return { ok: `Created ${name}. Invite its first administrator from User Management.` };
}
