import "server-only";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import type { SessionContext } from "@/lib/session";

/** Organisations the current user may register infrastructure in (RLS still decides on write). */
export async function writableOrganisations(ctx: SessionContext): Promise<{ id: string; name: string }[]> {
  if (ctx.isSuperAdmin) {
    const supabase = (await createSupabaseServerClient())!;
    const { data } = await supabase.from("organisations").select("id,name").order("name");
    return data ?? [];
  }
  return ctx.memberships.filter((m) => m.role === "org_admin" || m.role === "analyst")
    .map((m) => ({ id: m.organisation_id, name: m.organisations?.name ?? m.organisation_id }));
}

export const canWriteInfra = (ctx: SessionContext) => ctx.role === "super_admin" || ctx.role === "org_admin" || ctx.role === "analyst";
export const canAckAlerts = (ctx: SessionContext) => ctx.role === "super_admin" || ctx.role === "org_admin";
