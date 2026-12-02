import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { formatUtc } from "@/lib/utils";
import { OrgForm } from "./org-form";

export const metadata: Metadata = { title: "Organisation Management" };

export default async function OrganisationManagement() {
  const item = findByHref("/administration/organisation-management");
  await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const { data } = await supabase.from("organisations").select("id,name,slug,created_at,organisation_memberships(count)").order("name");
  return (
    <div>
      <PageHeader item={item} />
      <div className="grid gap-3 p-4 lg:grid-cols-[minmax(0,1fr)_360px] lg:p-6">
        <Panel>
          <PanelHeader title={`Organisations (${data?.length ?? 0})`} />
          <table className="w-full text-left text-xs">
            <thead className="border-b border-line text-faint"><tr>{["Name", "Slug", "Members", "Created", "ID"].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
            <tbody>{(data ?? []).map((o) => (
              <tr key={o.id} className="border-b border-line/60"><td className="px-3 py-1.5 text-fg">{o.name}</td><td className="num px-3 text-muted">{o.slug}</td>
                <td className="num px-3">{(o.organisation_memberships as unknown as { count: number }[])?.[0]?.count ?? 0}</td>
                <td className="px-3 text-faint">{formatUtc(o.created_at)}</td><td className="num px-3 text-[10.5px] text-faint">{o.id}</td></tr>
            ))}</tbody>
          </table>
        </Panel>
        <Panel><PanelHeader title="New organisation" /><PanelBody><OrgForm /></PanelBody></Panel>
      </div>
    </div>
  );
}
