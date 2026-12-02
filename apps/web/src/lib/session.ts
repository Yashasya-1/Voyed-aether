import "server-only";
import { cache } from "react";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { ACTIVE_ORG_COOKIE } from "@/lib/supabase/cookies";
import { effectiveRole, pickActiveOrg, type EffectiveRole, type Membership } from "@/lib/roles";
import { canAccess, type NavItem } from "@/lib/navigation";

export interface SessionContext {
  userId: string;
  email: string | null;
  fullName: string | null;
  isSuperAdmin: boolean;
  memberships: Membership[];
  activeOrgId: string | null;
  role: EffectiveRole | null;
  accessToken: string;
}

/**
 * Server-side identity. getClaims() verifies the JWT (signature via JWKS for
 * asymmetric keys, or via the Auth server for legacy HS256), so the identity
 * is never taken from unverified cookie contents. Profile and memberships are
 * read through RLS with the user's own session.
 */
export const getSessionContext = cache(async (): Promise<SessionContext | null> => {
  const supabase = await createSupabaseServerClient();
  if (!supabase) return null;
  const { data, error } = await supabase.auth.getClaims();
  if (error || !data?.claims?.sub) return null;
  const userId = data.claims.sub as string;
  const [{ data: session }, { data: profile }, { data: memberships }] = await Promise.all([
    supabase.auth.getSession(),
    supabase.from("profiles").select("email, full_name, is_super_admin").eq("id", userId).maybeSingle(),
    supabase.from("organisation_memberships").select("organisation_id, role, organisations(name, slug)").eq("user_id", userId),
  ]);
  const ms = (memberships ?? []) as unknown as Membership[];
  const store = await cookies();
  const activeOrgId = pickActiveOrg(ms, store.get(ACTIVE_ORG_COOKIE)?.value);
  const isSuperAdmin = !!profile?.is_super_admin;
  return {
    userId,
    email: (profile?.email as string | null) ?? (data.claims.email as string | undefined) ?? null,
    fullName: (profile?.full_name as string | null) ?? null,
    isSuperAdmin,
    memberships: ms,
    activeOrgId,
    role: effectiveRole(isSuperAdmin, ms, activeOrgId),
    accessToken: session.session?.access_token ?? "",
  };
});

export async function requireSession(): Promise<SessionContext> {
  const ctx = await getSessionContext();
  if (!ctx) redirect("/login");
  return ctx;
}

/** Server-side role enforcement for a navigation module. */
export async function requireModuleAccess(item: NavItem | undefined): Promise<SessionContext> {
  const ctx = await requireSession();
  if (!canAccess(ctx.role, item)) redirect("/forbidden");
  return ctx;
}
