import type { Metadata } from "next";
import Link from "next/link";
import { Globe2, Orbit } from "lucide-react";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { backendEnvelope, backendFetch } from "@/lib/backend";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import type { AssetGeo, KpData } from "@/lib/types";
import { GlobeClient } from "@/components/globe/globe-client";
import { KpPanel } from "@/components/dashboard/kp-panel";
import { XrayPanel } from "@/components/space/space-weather-dashboard";
import {
  DataAvailabilityPanel, EventsPanel, InfrastructurePanel, RecentAnalysesPanel, SystemStatusPanel,
  type AlertRow, type DataSourceRow, type EventRow, type JobRow, type SystemStatus,
} from "@/components/dashboard/panels";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Mission Control" };

export default async function MissionControl({ searchParams }: { searchParams: Promise<{ view?: string }> }) {
  const ctx = await requireModuleAccess(findByHref("/dashboard"));
  const view = (await searchParams).view === "earth" ? "earth" : "space";
  const supabase = (await createSupabaseServerClient())!;
  const org = ctx.activeOrgId;

  const [kp, sys, assets, alerts, jobs, sources, events, detections] = await Promise.all([
    backendEnvelope<KpData>("/v1/space-weather/kp", ctx.accessToken),
    backendFetch<SystemStatus>("/v1/system/status", ctx.accessToken),
    supabase.from("infrastructure_assets_geo").select("id,name,category,domain,status,criticality,latitude,longitude,created_at")
      .eq("status", "active").match(org && !ctx.isSuperAdmin ? { organisation_id: org } : {}).limit(1000),
    supabase.from("alerts").select("id,severity,title,raised_at,data_class").is("acknowledged_at", null).order("raised_at", { ascending: false }).limit(8),
    supabase.from("analysis_jobs").select("id,job_type,status,queued_at,finished_at").order("queued_at", { ascending: false }).limit(6),
    supabase.from("data_sources").select("id,name,provider,integration_status,verified_on,update_frequency").order("integration_status").order("name"),
    supabase.from("environmental_events").select("id,event_type,severity,starts_at,data_class,description")
      .or(`ends_at.is.null,ends_at.gt.${new Date().toISOString()}`).order("starts_at", { ascending: false }).limit(8),
    supabase.from("environmental_detections").select("id,event_type,level,period_start,period_end,engine,methodology").order("created_at", { ascending: false }).limit(8),
  ]);
  const assetRows = (assets.data ?? []) as AssetGeo[];

  const space = <KpPanel key="kp" env={kp.envelope} message={kp.message} />;
  const solar = <XrayPanel key="solar" />;
  const det = (detections.data ?? []).map((d) => ({ id: d.id as string, event_type: `${d.event_type} (${d.engine})`, severity: d.level as string | null,
    starts_at: d.period_start as string, data_class: "derived" as const, description: d.methodology as string }));
  const ev = <EventsPanel key="ev" rows={[...((events.data ?? []) as EventRow[]), ...det]} />;
  const infra = <InfrastructurePanel key="infra" assetCount={assetRows.length} located={assetRows.filter((a) => a.latitude != null).length} alerts={(alerts.data ?? []) as AlertRow[]} />;
  const right = view === "space" ? [space, solar, infra, ev] : [ev, infra, space, solar];

  return (
    <div className="flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-2.5 lg:px-5">
        <div className="flex items-center gap-3">
          <h1 className="text-sm font-semibold tracking-wide">Mission Control</h1>
          <span className="hidden text-xs text-faint sm:inline">Every value is labelled observed, forecast, historical, simulated or derived.</span>
        </div>
        <nav className="flex rounded-[3px] border border-line-strong p-0.5 text-xs" aria-label="Intelligence domain">
          {([["earth", "Earth Intelligence", Globe2], ["space", "Space Intelligence", Orbit]] as const).map(([v, label, Icon]) => (
            <Link key={v} href={`/dashboard?view=${v}`} aria-current={view === v ? "page" : undefined}
              className={cn("flex items-center gap-1.5 rounded-[2px] px-2.5 py-1", view === v ? "bg-panel-2 text-fg" : "text-muted hover:text-fg")}>
              <Icon className="size-3.5" />{label}
            </Link>
          ))}
        </nav>
      </div>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-3 p-3 lg:p-4 xl:grid-cols-[minmax(0,1fr)_400px]">
        <div className="min-w-0 space-y-3">
          <div className="h-[56vh] min-h-[420px] overflow-hidden rounded-[var(--radius-md)] border border-line">
            <GlobeClient assets={assetRows} mode={view} />
          </div>
          <div className="grid grid-cols-[minmax(0,1fr)] gap-3 lg:grid-cols-3 [&>*]:min-w-0">
            <DataAvailabilityPanel rows={(sources.data ?? []) as DataSourceRow[]} error={sources.error?.message} />
            <RecentAnalysesPanel rows={(jobs.data ?? []) as JobRow[]} />
            <SystemStatusPanel status={sys.ok ? sys.body : null} message={sys.ok ? undefined : sys.message} />
          </div>
        </div>
        <div className="min-w-0 space-y-3">{right}</div>
      </div>
    </div>
  );
}
