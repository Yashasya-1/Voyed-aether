import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import Link from "next/link";
import { JobStateBadge } from "@/components/system/states";
import { formatUtc } from "@/lib/utils";

export const metadata: Metadata = { title: "Analysis History" };

export default async function AnalysisHistory() {
  const item = findByHref("/analysis/history");
  await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const { data: jobs } = await supabase.from("analysis_jobs").select("id,job_type,title,status,queued_at,started_at,finished_at,error,attempts").order("queued_at", { ascending: false }).limit(200);
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        <Panel>
          <PanelHeader title={`Jobs (${jobs?.length ?? 0})`} />
          {!jobs?.length ? <PanelBody><p className="text-xs text-faint">No analyses yet. Start one from New analysis.</p></PanelBody> : (
            <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-left text-xs">
              <thead className="border-b border-line text-faint"><tr>{["Job", "Type", "Status", "Queued", "Finished", "Error"].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
              <tbody>{jobs.map((j) => (
                <tr key={j.id} className="border-b border-line/60"><td className="px-3 py-1.5"><Link href={`/analysis/${j.id}`} className="text-fg hover:text-accent">{(j.title as string | null) || j.id.slice(0, 8)}</Link></td><td className="num px-3">{j.job_type}</td>
                  <td className="px-3"><JobStateBadge job={j} /></td><td className="px-3 text-muted">{formatUtc(j.queued_at)}</td>
                  <td className="px-3 text-muted">{formatUtc(j.finished_at)}</td><td className="px-3 text-alert">{(j.error as { message?: string } | null)?.message ?? ""}</td></tr>
              ))}</tbody>
            </table></div>
          )}
        </Panel>
      </div>
    </div>
  );
}
