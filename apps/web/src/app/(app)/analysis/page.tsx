import type { Metadata } from "next";
import Link from "next/link";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { EmptyState, JobStateBadge } from "@/components/system/states";
import { ageLabel } from "@/lib/utils";

export const metadata: Metadata = { title: "Analysis" };
const LABEL: Record<string, string> = { atmospheric_point: "Environmental anomaly analysis", space_weather_history: "Historical space weather", sentinel2_indices: "Sentinel-2 vegetation & water" };
type Row = { id: string; title: string | null; job_type: string; status: string; queued_at: string; error: unknown; attempts: number | null; saved: boolean };

function JobList({ rows, empty }: { rows: Row[]; empty: React.ReactNode }) {
  if (!rows.length) return <>{empty}</>;
  return (
    <ul className="divide-y divide-line">{rows.map((j) => (
      <li key={j.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
        <Link href={`/analysis/${j.id}`} className="min-w-0 flex-1 truncate text-fg hover:text-accent">{j.title || LABEL[j.job_type] || j.job_type}</Link>
        <JobStateBadge job={j} /><span className="w-20 text-right text-xs text-faint">{ageLabel(j.queued_at)}</span>
      </li>))}</ul>
  );
}

export default async function AnalysisLanding() {
  const item = findByHref("/analysis");
  const ctx = await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const sel = "id,title,job_type,status,queued_at,error,attempts,saved";
  const [recent, saved] = await Promise.all([
    supabase.from("analysis_jobs").select(sel).order("queued_at", { ascending: false }).limit(12),
    supabase.from("analysis_jobs").select(sel).eq("saved", true).order("queued_at", { ascending: false }).limit(12),
  ]);
  const canRun = ctx.role !== "viewer";
  return (
    <div>
      <PageHeader item={item} title="Analysis" description="Start a scientific analysis, follow its progress and review results." />
      <div className="mx-auto grid max-w-[var(--content-max)] grid-cols-[minmax(0,1fr)] gap-4 p-4 lg:grid-cols-2 lg:p-6">
        <Panel>
          <PanelHeader title="Recent" actions={<Link href="/analysis/history" className="text-[11px] text-accent hover:underline">Full history</Link>} />
          <PanelBody><JobList rows={(recent.data ?? []) as Row[]} empty={<EmptyState title="No analyses yet" action={canRun && <Link href="/analysis/new" className="text-sm text-accent hover:underline">Start your first analysis</Link>}>
            Choose a question — for example whether the weather at a place was unusual — and the right datasets and methods are selected for you.</EmptyState>} /></PanelBody>
        </Panel>
        <Panel>
          <PanelHeader title="Saved" />
          <PanelBody><JobList rows={(saved.data ?? []) as Row[]} empty={<p className="text-sm text-muted">Analyses you save appear here.</p>} /></PanelBody>
        </Panel>
        <Panel className="lg:col-span-2">
          <PanelHeader title="Other tools" />
          <PanelBody className="grid gap-3 text-sm md:grid-cols-2">
            <div><Link href="/analysis/forecast" className="font-medium text-accent hover:underline">Forecast workspace</Link><p className="text-xs text-muted">Forecast exposure for a region or asset by hazard, model and horizon.</p></div>
            {canRun && <div><Link href="/analysis/advanced" className="font-medium text-accent hover:underline">Advanced workspace</Link><p className="text-xs text-muted">The same analyses with every parameter exposed, for research users.</p></div>}
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
