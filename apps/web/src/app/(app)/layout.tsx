import { AppShell, type ShellUser } from "@/components/shell/app-shell";
import { setActiveOrganisation } from "@/components/shell/actions";
import { navigationFor } from "@/lib/navigation";
import { ROLE_LABEL } from "@/lib/roles";
import { requireSession } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function AuthenticatedLayout({ children }: { children: React.ReactNode }) {
  const ctx = await requireSession();
  if (!ctx.role) {
    return (
      <main id="main" className="flex min-h-dvh items-center justify-center p-6">
        <div className="max-w-md rounded-lg border border-line bg-panel p-6 text-sm">
          <h1 className="text-base font-semibold">No organisation access</h1>
          <p className="mt-2 text-muted">Your account ({ctx.email}) is not a member of any organisation yet. Ask your organisation administrator to add you.</p>
          <form action="/auth/signout" method="post" className="mt-4"><button className="text-accent hover:underline">Sign out</button></form>
        </div>
      </main>
    );
  }
  // Unacknowledged alerts for the bell (RLS-scoped head count; failure → no badge rather than a wrong number)
  let openAlerts: number | null = null;
  try {
    const supabase = await createSupabaseServerClient();
    const r = await supabase?.from("alerts").select("id", { count: "exact", head: true }).is("acknowledged_at", null);
    openAlerts = r && !r.error ? (r.count ?? 0) : null;
  } catch { openAlerts = null; }
  const analyst = ctx.role === "super_admin" || ctx.role === "org_admin" || ctx.role === "analyst";
  const user: ShellUser = {
    name: ctx.fullName ?? ctx.email ?? "Account", email: ctx.email, roleLabel: ROLE_LABEL[ctx.role],
    canAnalyse: analyst, canRegister: analyst, activeOrgId: ctx.activeOrgId, openAlerts,
    orgs: ctx.memberships.map((m) => ({ id: m.organisation_id, name: m.organisations?.name ?? m.organisation_id })),
  };
  return <AppShell sections={navigationFor(ctx.role)} user={user} orgSwitchAction={setActiveOrganisation}>{children}</AppShell>;
}
