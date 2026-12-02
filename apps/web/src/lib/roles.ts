export type OrgRole = "org_admin" | "analyst" | "viewer";
export type EffectiveRole = "super_admin" | OrgRole;

export const ROLE_LABEL: Record<EffectiveRole, string> = {
  super_admin: "Super administrator",
  org_admin: "Organisation administrator",
  analyst: "Researcher / analyst",
  viewer: "Viewer",
};

export interface Membership {
  organisation_id: string;
  role: OrgRole;
  organisations?: { name: string; slug: string } | null;
}

/** Resolve the effective role for the active organisation. Super admin dominates. */
export function effectiveRole(isSuperAdmin: boolean, memberships: Membership[], activeOrgId: string | null): EffectiveRole | null {
  if (isSuperAdmin) return "super_admin";
  const m = memberships.find((x) => x.organisation_id === activeOrgId) ?? memberships[0];
  return m ? m.role : null;
}

export function pickActiveOrg(memberships: Membership[], requested: string | null | undefined): string | null {
  if (requested && memberships.some((m) => m.organisation_id === requested)) return requested;
  return memberships[0]?.organisation_id ?? null;
}
