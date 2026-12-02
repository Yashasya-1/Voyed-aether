import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { Panel } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { SourceMonitor } from "@/components/admin/source-monitor";

export const metadata: Metadata = { title: "Data Sources" };

export default async function DataSources() {
  const item = findByHref("/administration/data-sources");
  const ctx = await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const { data, error } = await supabase.from("data_sources").select("*").order("integration_status").order("name");
  return (
    <div>
      <PageHeader item={item} />
      <div className="space-y-3 p-4 lg:p-6">
        <SourceMonitor canRefresh={ctx.isSuperAdmin} />
        <h2 className="label-caps pt-2">Reference catalogue (database)</h2>
        <Panel>
          {error ? <p className="p-3 text-xs text-alert">{error.message}</p> : (
            <div className="overflow-x-auto"><table className="w-full min-w-[900px] text-left text-xs">
              <thead className="border-b border-line text-faint"><tr>{["Source", "Status", "Verified", "Auth", "Licence", "Update frequency", "Notes"].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
              <tbody>{(data ?? []).map((s) => (
                <tr key={s.id} className="border-b border-line/60 align-top">
                  <td className="px-3 py-2"><div className="text-fg">{s.name}</div><div className="text-faint">{s.provider}</div>
                    {s.endpoint && <div className="num mt-0.5 break-all text-[10.5px] text-muted">{s.endpoint}</div>}</td>
                  <td className="px-3 py-2"><Badge tone={s.integration_status === "planned" ? "neutral" : "warn"}>{s.integration_status}</Badge></td>
                  <td className="px-3 py-2 text-muted">{s.verified_on ?? "not yet"}</td><td className="px-3 py-2 text-muted">{s.authentication}</td>
                  <td className="px-3 py-2 text-muted">{s.licence}</td><td className="px-3 py-2 text-muted">{s.update_frequency}</td><td className="max-w-xs px-3 py-2 text-faint">{s.notes}</td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </Panel>
      </div>
    </div>
  );
}
