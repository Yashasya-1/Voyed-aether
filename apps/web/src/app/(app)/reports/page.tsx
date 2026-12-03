import type { Metadata } from "next";
import Link from "next/link";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { EmptyState } from "@/components/system/states";
import { formatUtc } from "@/lib/utils";

export const metadata: Metadata = { title: "Reports" };
const LABEL: Record<string, string> = { atmospheric_point: "Environmental anomaly analysis", space_weather_history: "Historical space weather", sentinel2_indices: "Sentinel-2 vegetation & water" };

export default async function Reports() {
  const item = findByHref("/reports");
  await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const { data } = await supabase.from("analysis_jobs").select("id,title,job_type,finished_at,saved").eq("status", "completed").order("finished_at", { ascending: false }).limit(100);
  return (
    <div>
      <PageHeader item={item} title="Reports" />
      <div className="mx-auto max-w-[var(--content-max)] p-4 lg:p-6">
        <Panel>
          <PanelHeader title="Completed analyses" meta={<span className="text-[11px] text-faint">a report can be generated from each</span>} />
          <PanelBody>
            {!data?.length ? <EmptyState title="No completed analyses yet" action={<Link href="/analysis/new" className="text-sm text-accent hover:underline">Start an analysis</Link>}>
              Reports are generated from completed analyses. Hazard-engine results can be exported from their hazard workspaces.</EmptyState> : (
              <div className="overflow-x-auto"><table className="w-full min-w-[560px] text-left text-sm">
                <thead className="border-b border-line text-xs text-faint"><tr><th className="py-2 font-medium">Analysis</th><th className="font-medium">Type</th><th className="font-medium">Completed</th><th className="text-right font-medium">Report</th></tr></thead>
                <tbody>{data.map((j) => (
                  <tr key={j.id} className="border-b border-line/60">
                    <td className="py-2 pr-3"><Link href={`/analysis/${j.id}`} className="text-fg hover:text-accent">{(j.title as string | null) || LABEL[j.job_type as string]}</Link>{j.saved && <span className="ml-2 text-[11px] text-faint">saved</span>}</td>
                    <td className="pr-3 text-muted">{LABEL[j.job_type as string] ?? j.job_type}</td>
                    <td className="num pr-3 text-muted">{formatUtc(j.finished_at as string)}</td>
                    <td className="text-right"><Link href={`/reports/${j.id}`} className="text-accent hover:underline">Open</Link></td>
                  </tr>))}</tbody>
              </table></div>
            )}
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
