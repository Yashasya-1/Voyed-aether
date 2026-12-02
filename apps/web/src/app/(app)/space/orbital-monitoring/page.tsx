import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { backendEnvelope } from "@/lib/backend";
import type { OrbitalPositions } from "@/lib/types";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { DataClassBadge, FreshnessBadge, ProvenanceLine, Unavailable, Warnings } from "@/components/data/indicators";
import { formatUtc } from "@/lib/utils";
import { CatalogueSearch } from "@/components/space/catalogue-search";

export const metadata: Metadata = { title: "Orbital Monitoring" };
const GROUPS = ["stations", "weather", "noaa", "goes", "gps-ops", "galileo", "science", "resource", "visual"] as const;

export default async function OrbitalPage({ searchParams }: { searchParams: Promise<{ group?: string }> }) {
  const ctx = await requireModuleAccess(findByHref("/space/orbital-monitoring"));
  const g = (await searchParams).group;
  const group = (GROUPS as readonly string[]).includes(g ?? "") ? g! : "stations";
  const { envelope: env, message } = await backendEnvelope<OrbitalPositions>(`/v1/orbital/positions?group=${group}`, ctx.accessToken);
  return (
    <div>
      <PageHeader item={findByHref("/space/orbital-monitoring")}>
        <form className="flex items-center gap-2 text-xs">
          <label htmlFor="group" className="text-muted">CelesTrak group</label>
          <select id="group" name="group" defaultValue={group} className="h-8 rounded-[3px] border border-line-strong bg-surface px-2">{GROUPS.map((x) => <option key={x}>{x}</option>)}</select>
          <button className="h-8 rounded-[3px] border border-line-strong px-3 text-muted hover:text-fg">Load</button>
        </form>
      </PageHeader>
      <div className="space-y-3 p-4 lg:p-6">
        <CatalogueSearch />
        <Panel>
          <PanelHeader title={`Propagated positions · ${group}`} meta={env && <><DataClassBadge value={env.data_class} /><FreshnessBadge value={env.status} /></>}
            actions={env?.data && <span className="text-[11px] text-faint">computed {formatUtc(env.data.computed_at)}</span>} />
          {!env?.data ? <PanelBody><Unavailable title="Orbital data unavailable" message={env?.error ?? message} /></PanelBody> : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-left text-xs">
                  <thead className="border-b border-line text-faint"><tr>{["Object", "NORAD", "Lat °", "Lon °", "Alt km", "Speed km/s", "Incl °", "Element epoch", "Age d"].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
                  <tbody className="num">{env.data.objects.map((o) => (
                    <tr key={o.norad_id} className="border-b border-line/60 hover:bg-panel-2">
                      <td className="px-3 py-1.5 font-sans text-fg">{o.name}</td><td className="px-3">{o.norad_id}</td><td className="px-3">{o.latitude_deg.toFixed(3)}</td>
                      <td className="px-3">{o.longitude_deg.toFixed(3)}</td><td className="px-3">{o.altitude_km.toFixed(1)}</td><td className="px-3">{o.speed_km_s.toFixed(3)}</td>
                      <td className="px-3">{o.inclination_deg.toFixed(2)}</td><td className="px-3">{formatUtc(o.element_epoch)}</td>
                      <td className={`px-3 ${o.element_age_days > 7 ? "text-warn" : ""}`}>{o.element_age_days.toFixed(2)}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
              <PanelBody className="space-y-2">
                <Warnings items={env.warnings} />
                <ProvenanceLine p={env.provenance} validTime={env.valid_time} />
                <p className="text-[11px] text-faint">{env.methodology}</p>
                <ul className="list-disc pl-4 text-[11px] text-faint">{env.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
              </PanelBody>
            </>
          )}
        </Panel>
      </div>
    </div>
  );
}
