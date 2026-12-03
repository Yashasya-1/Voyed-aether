import type { Metadata } from "next";
import Link from "next/link";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import type { AssetGeo, DataClass } from "@/lib/types";
import { GlobeClient } from "@/components/globe/globe-client";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { DataClassBadge } from "@/components/data/indicators";
import { Metric } from "@/components/system/science";
import { SpaceSummary } from "@/components/space/space-summary";
import { JobStateBadge } from "@/components/system/states";
import { ageLabel } from "@/lib/utils";

export const metadata: Metadata = { title: "Overview" };

const SEVERITY_RANK: Record<string, number> = { critical: 0, warning: 1, watch: 2, advisory: 3, info: 4 };
const isoDaysAgo = (days: number) => new Date(Date.now() - days * 864e5).toISOString();
const JOB_LABEL: Record<string, string> = { atmospheric_point: "Environmental anomaly analysis", space_weather_history: "Historical space weather", sentinel2_indices: "Sentinel-2 vegetation & water" };

/**
 * Overview answers four questions in order: what is happening, where, which of my assets are affected, what needs
 * attention. Everything here is read from the database under RLS, so the page renders even while the analysis
 * service is asleep; live space-weather conditions load client-side with the shared cold-start handling.
 */
export default async function Overview() {
  const item = findByHref("/overview");
  const ctx = await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const org = ctx.activeOrgId;
  const scope = org && !ctx.isSuperAdmin ? { organisation_id: org } : {};
  const weekAgo = isoDaysAgo(7);
  const nowIso = isoDaysAgo(0);

  const [assets, alerts, jobs, running, events, detections, hazards] = await Promise.all([
    supabase.from("infrastructure_assets_geo").select("id,name,category,domain,status,criticality,latitude,longitude,created_at").eq("status", "active").match(scope).limit(1000),
    supabase.from("alerts").select("id,severity,title,raised_at,data_class,asset_id,classification").is("acknowledged_at", null).order("raised_at", { ascending: false }).limit(200),
    supabase.from("analysis_jobs").select("id,job_type,title,status,queued_at,finished_at,error,attempts").order("queued_at", { ascending: false }).limit(6),
    supabase.from("analysis_jobs").select("id", { count: "exact", head: true }).in("status", ["queued", "processing"]),
    supabase.from("environmental_events").select("id,event_type,severity,starts_at,data_class,description").or(`ends_at.is.null,ends_at.gt.${nowIso}`).order("starts_at", { ascending: false }).limit(10),
    supabase.from("environmental_detections").select("id,event_type,level,period_start,engine,methodology").gte("created_at", weekAgo).order("created_at", { ascending: false }).limit(10),
    supabase.from("hazard_events").select("id", { count: "exact", head: true }).gte("created_at", weekAgo),
  ]);

  const assetRows = (assets.data ?? []) as AssetGeo[];
  const names = new Map(assetRows.map((a) => [a.id, a.name]));
  const alertRows = (alerts.data ?? []) as { id: string; severity: string; title: string; raised_at: string; data_class: DataClass; asset_id: string | null; classification: string | null }[];
  const byAsset = new Map<string, typeof alertRows>();
  for (const a of alertRows) if (a.asset_id) byAsset.set(a.asset_id, [...(byAsset.get(a.asset_id) ?? []), a]);
  const attention = [...byAsset.entries()].map(([id, list]) => ({ id, list, worst: Math.min(...list.map((a) => SEVERITY_RANK[a.severity] ?? 5)) }))
    .sort((a, b) => a.worst - b.worst || b.list.length - a.list.length).slice(0, 6);
  const priority = [
    ...(events.data ?? []).map((e) => ({ id: e.id as string, title: (e.event_type as string).replaceAll("_", " "), level: e.severity as string | null, at: e.starts_at as string,
      cls: e.data_class as DataClass, note: e.description as string | null, href: "/alerts/events" })),
    ...(detections.data ?? []).map((d) => ({ id: d.id as string, title: (d.event_type as string).replaceAll("_", " "), level: d.level as string | null, at: d.period_start as string,
      cls: "derived" as DataClass, note: `Detected by ${d.engine}`, href: "/alerts/events" })),
  ].sort((a, b) => b.at.localeCompare(a.at)).slice(0, 8);
  const located = assetRows.filter((a) => a.latitude != null).length;

  return (
    <div>
      <PageHeader item={item} title="Overview" showStatus={false} description="What is happening, where, which of your assets are affected, and what needs attention." />
      <div className="mx-auto max-w-[var(--content-max)] space-y-4 p-4 lg:p-6">
        <section aria-label="Key figures" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Metric label="Unacknowledged alerts" value={alertRows.length} tone={alertRows.length ? "warn" : undefined} sub="infrastructure thresholds" href="/alerts" />
          <Metric label="Assets needing attention" value={byAsset.size} tone={byAsset.size ? "warn" : undefined} sub={`of ${assetRows.length} active assets`} href="/infrastructure" />
          <Metric label="Environmental events" value={priority.length} sub="active or detected in the last 7 days" href="/alerts/events" />
          <Metric label="Analyses running" value={running.count ?? 0} sub={`${hazards.count ?? 0} hazard results this week`} href="/analysis" />
        </section>

        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
          <Panel className="overflow-hidden">
            <PanelHeader title="Where" meta={<span className="text-[11px] text-faint">{located} of {assetRows.length} assets mapped</span>}
              actions={<Link href="/earth" className="text-[11px] text-accent hover:underline">Open map workspace</Link>} />
            <div className="h-[52vh] min-h-[380px]"><GlobeClient assets={assetRows} mode="earth" /></div>
          </Panel>
          <div className="min-w-0 space-y-4">
            <Panel>
              <PanelHeader title="What needs attention" actions={<Link href="/alerts" className="text-[11px] text-accent hover:underline">All alerts</Link>} />
              <PanelBody>
                {attention.length === 0 ? (
                  <p className="text-sm text-muted">No asset has an unacknowledged alert. Alerts are raised only when monitoring runs (on demand or by an external scheduler), so this is not continuous coverage.</p>
                ) : (
                  <ul className="divide-y divide-line">{attention.map((a) => (
                    <li key={a.id} className="flex items-center gap-2 py-2 text-sm">
                      <Link href={`/infrastructure/assets/${a.id}`} className="min-w-0 flex-1 truncate text-fg hover:text-accent">{names.get(a.id) ?? "Asset"}</Link>
                      <Badge tone={a.worst <= 1 ? "alert" : "warn"}>{a.list[0].severity}</Badge>
                      <span className="num text-xs text-faint">{a.list.length}</span>
                    </li>))}</ul>
                )}
              </PanelBody>
            </Panel>
            <SpaceSummary compact />
          </div>
        </div>

        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-2">
          <Panel>
            <PanelHeader title="What is happening" meta={<span className="text-[11px] text-faint">environmental events, not infrastructure failures</span>} />
            <PanelBody>
              {priority.length === 0 ? <p className="text-sm text-muted">No environmental events are recorded or were detected in the last seven days for your organisation. Absence of a record is not evidence of absence of hazard.</p> : (
                <ul className="divide-y divide-line">{priority.map((e) => (
                  <li key={e.id} className="py-2 text-sm">
                    <div className="flex flex-wrap items-center gap-2"><span className="capitalize text-fg">{e.title}</span>{e.level && <Badge tone="warn">{e.level}</Badge>}<DataClassBadge value={e.cls} />
                      <span className="ml-auto text-xs text-faint">{ageLabel(e.at)}</span></div>
                    {e.note && <p className="mt-0.5 line-clamp-2 text-xs text-muted">{e.note}</p>}
                  </li>))}</ul>
              )}
            </PanelBody>
          </Panel>
          <Panel>
            <PanelHeader title="Recent activity" actions={<Link href="/analysis/history" className="text-[11px] text-accent hover:underline">History</Link>} />
            <PanelBody>
              {!(jobs.data ?? []).length ? <p className="text-sm text-muted">No analyses yet. <Link href="/analysis/new" className="text-accent hover:underline">Start one</Link>.</p> : (
                <ul className="divide-y divide-line">{(jobs.data ?? []).map((j) => (
                  <li key={j.id} className="flex items-center gap-2 py-2 text-sm">
                    <Link href={`/analysis/${j.id}`} className="min-w-0 flex-1 truncate text-fg hover:text-accent">{(j.title as string | null) || JOB_LABEL[j.job_type as string] || j.job_type}</Link>
                    <JobStateBadge job={j as { status: string; error: unknown; attempts: number | null }} />
                    <span className="w-16 text-right text-xs text-faint">{ageLabel(j.queued_at as string)}</span>
                  </li>))}</ul>
              )}
            </PanelBody>
          </Panel>
        </div>
      </div>
    </div>
  );
}
