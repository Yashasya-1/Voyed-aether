import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { writableOrganisations } from "@/lib/infrastructure-server";
import { EngineWorkspace } from "@/components/earth-ai/engine-workspace";
import type { EngineKey } from "@/lib/earth-ai";

export const metadata: Metadata = { title: "Forecast Workspace" };

export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const item = findByHref("/earth/forecast-workspace");
  const ctx = await requireModuleAccess(item);
  const orgs = await writableOrganisations(ctx);
  const sp = await searchParams;
  const s = (k: string) => (typeof sp[k] === "string" ? (sp[k] as string) : undefined);
  const bbox = s("bbox")?.split(",").map(Number).filter((x) => Number.isFinite(x));
  const values: Record<string, string> = {};
  for (const k of ["event_date", "season", "name"]) { const v = s(k); if (v && /^[\w\- ]{1,40}$/.test(v)) values[k] = v; }
  const engines: EngineKey[] = ["atmospheric_forecast", "flood_detection", "flood_susceptibility", "river_discharge", "heatwave", "wildfire", "drought", "cyclone", "change_detection", "data_fusion"];
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        <EngineWorkspace engines={engines} organisations={orgs} initial={{ engine: s("engine") as EngineKey | undefined, bbox: bbox?.length === 4 ? bbox : undefined, values }} />
      </div>
    </div>
  );
}
