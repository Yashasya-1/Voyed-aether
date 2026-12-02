import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { DataClassBadge, NotImplemented } from "@/components/data/indicators";
import { formatUtc } from "@/lib/utils";
import type { DataClass } from "@/lib/types";

export const metadata: Metadata = { title: "Active Alerts" };

export default async function ActiveAlerts() {
  const item = findByHref("/overview/active-alerts");
  await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const { data } = await supabase.from("alerts").select("id,severity,title,body,source,data_class,raised_at").is("acknowledged_at", null).order("raised_at", { ascending: false }).limit(200);
  return (
    <div>
      <PageHeader item={item} />
      <div className="space-y-3 p-4 lg:p-6">
        <Panel>
          <PanelHeader title={`Open alerts (${data?.length ?? 0})`} />
          <PanelBody>
            {!data?.length ? <NotImplemented phase={6}>There are no open alerts. Automated alert generation is not running yet, so absence of alerts is not evidence of absence of hazard.</NotImplemented> : (
              <ul className="divide-y divide-line text-sm">{data.map((a) => (
                <li key={a.id} className="py-2"><div className="flex items-center justify-between gap-2"><span className="text-fg">{a.title}</span>
                  <span className="flex gap-1"><DataClassBadge value={a.data_class as DataClass} /><Badge tone="warn">{a.severity}</Badge></span></div>
                  <p className="text-xs text-muted">{a.body}</p><p className="text-[11px] text-faint">{a.source} · {formatUtc(a.raised_at)}</p></li>
              ))}</ul>
            )}
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
