import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { ROLE_LABEL, type OrgRole } from "@/lib/roles";
import { InviteForm } from "./invite-form";
import { changeRole } from "./actions";

export const metadata: Metadata = { title: "User Management" };

export default async function UserManagement() {
  const item = findByHref("/administration/user-management");
  const ctx = await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const orgFilter = ctx.isSuperAdmin ? undefined : ctx.activeOrgId;
  let q = supabase.from("organisation_memberships").select("organisation_id,user_id,role,created_at,profiles!organisation_memberships_user_id_fkey(email,full_name),organisations(name)").order("created_at");
  if (orgFilter) q = q.eq("organisation_id", orgFilter);
  const [{ data: members, error }, { data: orgs }] = await Promise.all([q, supabase.from("organisations").select("id,name").order("name")]);
  const invitable = ctx.isSuperAdmin ? orgs ?? [] : (orgs ?? []).filter((o) => o.id === ctx.activeOrgId);
  type Row = { organisation_id: string; user_id: string; role: OrgRole; profiles: { email: string | null; full_name: string | null } | null; organisations: { name: string } | null };

  return (
    <div>
      <PageHeader item={item} />
      <div className="grid gap-3 p-4 lg:grid-cols-[minmax(0,1fr)_360px] lg:p-6">
        <Panel>
          <PanelHeader title={`Members (${members?.length ?? 0})`} />
          {error ? <PanelBody><p className="text-xs text-alert">{error.message}</p></PanelBody> : (
            <div className="overflow-x-auto"><table className="w-full min-w-[560px] text-left text-xs">
              <thead className="border-b border-line text-faint"><tr>{["User", "Organisation", "Role"].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
              <tbody>{((members ?? []) as unknown as Row[]).map((m) => (
                <tr key={m.organisation_id + m.user_id} className="border-b border-line/60">
                  <td className="px-3 py-1.5"><div className="text-fg">{m.profiles?.full_name ?? m.profiles?.email}</div><div className="text-faint">{m.profiles?.email}</div></td>
                  <td className="px-3 text-muted">{m.organisations?.name}</td>
                  <td className="px-3">
                    <form action={changeRole} className="flex items-center gap-1">
                      <input type="hidden" name="organisation_id" value={m.organisation_id} /><input type="hidden" name="user_id" value={m.user_id} />
                      <select name="role" defaultValue={m.role} aria-label="Role" className="h-7 rounded-[3px] border border-line-strong bg-surface px-1 text-xs">
                        {(["org_admin", "analyst", "viewer"] as const).map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
                      </select>
                      <button className="h-7 rounded-[3px] border border-line-strong px-2 text-[11px] text-muted hover:text-fg">Save</button>
                    </form>
                  </td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </Panel>
        <Panel>
          <PanelHeader title="Invite a member" />
          <PanelBody>
            {invitable.length ? <InviteForm orgs={invitable} defaultOrg={ctx.activeOrgId} /> : <p className="text-xs text-faint">No organisation available.</p>}
            <p className="mt-3 text-[11px] text-faint">Public registration is disabled. Invitees receive an email link to set their password.</p>
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
