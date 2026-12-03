import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { DataClassBadge } from "@/components/data/indicators";
import { EmptyState } from "@/components/system/states";
import { formatUtc } from "@/lib/utils";
import type { DataClass } from "@/lib/types";

export const metadata: Metadata = { title: "Environmental events" };

export default async function EnvironmentalEvents() {
  const item = findByHref("/alerts/events");
  await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const [events, detections, hazards] = await Promise.all([
    supabase.from("environmental_events").select("id,event_type,severity,starts_at,ends_at,data_class,description").order("starts_at", { ascending: false }).limit(100),
    supabase.from("environmental_detections").select("id,event_type,level,period_start,period_end,engine,methodology,created_at").order("created_at", { ascending: false }).limit(100),
    supabase.from("hazard_events").select("id,hazard_type,hazard_kind,engine,model_id,model_version,observed_at,valid_from,created_at").order("created_at", { ascending: false }).limit(100),
  ]);
  return (
    <div>
      <PageHeader item={item} />
      <div className="mx-auto grid max-w-[var(--content-max)] grid-cols-[minmax(0,1fr)] gap-4 p-4 lg:grid-cols-2 lg:p-6">
        <Panel>
          <PanelHeader title="Hazard results from Earth engines" meta={<span className="text-[11px] text-faint">{hazards.data?.length ?? 0}</span>} />
          <PanelBody>
            {!hazards.data?.length ? <EmptyState title="No stored hazard results">Run a hazard engine from Earth Intelligence or start an analysis.</EmptyState> : (
              <ul className="divide-y divide-line">{hazards.data.map((h) => (
                <li key={h.id} className="py-2 text-sm">
                  <div className="flex flex-wrap items-center gap-2"><span className="capitalize text-fg">{(h.hazard_type as string).replaceAll("_", " ")}</span>
                    <Badge tone={h.hazard_kind === "observed" ? "cyan" : h.hazard_kind === "forecast" ? "violet" : "neutral"}>{(h.hazard_kind as string).replaceAll("_", " ")}</Badge>
                    <span className="ml-auto text-xs text-faint">{formatUtc((h.observed_at ?? h.valid_from ?? h.created_at) as string)}</span></div>
                  <p className="text-xs text-muted">{h.engine}{h.model_id ? ` · model ${h.model_id} ${h.model_version ?? ""}` : " · baseline method"}</p>
                </li>))}</ul>
            )}
          </PanelBody>
        </Panel>
        <div className="space-y-4">
          <Panel>
            <PanelHeader title="Detected conditions (analyses)" />
            <PanelBody>
              {!detections.data?.length ? <EmptyState title="No detections recorded" /> : (
                <ul className="divide-y divide-line">{detections.data.map((d) => (
                  <li key={d.id} className="py-2 text-sm">
                    <div className="flex flex-wrap items-center gap-2"><span className="capitalize text-fg">{(d.event_type as string).replaceAll("_", " ")}</span>{d.level && <Badge tone="warn">{d.level as string}</Badge>}
                      <span className="ml-auto text-xs text-faint">{formatUtc(d.period_start as string)}</span></div>
                    <p className="line-clamp-2 text-xs text-muted">{d.engine} — {d.methodology}</p>
                  </li>))}</ul>
              )}
            </PanelBody>
          </Panel>
          <Panel>
            <PanelHeader title="Recorded environmental events" />
            <PanelBody>
              {!events.data?.length ? <EmptyState title="No events recorded" /> : (
                <ul className="divide-y divide-line">{events.data.map((e) => (
                  <li key={e.id} className="py-2 text-sm">
                    <div className="flex flex-wrap items-center gap-2"><span className="capitalize text-fg">{(e.event_type as string).replaceAll("_", " ")}</span>{e.severity && <Badge tone="warn">{e.severity as string}</Badge>}
                      <DataClassBadge value={e.data_class as DataClass} /><span className="ml-auto text-xs text-faint">{formatUtc(e.starts_at as string)}</span></div>
                    {e.description && <p className="line-clamp-2 text-xs text-muted">{e.description as string}</p>}
                  </li>))}</ul>
              )}
            </PanelBody>
          </Panel>
        </div>
      </div>
    </div>
  );
}
