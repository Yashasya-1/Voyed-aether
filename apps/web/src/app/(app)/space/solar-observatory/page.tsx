import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { SolarViewer } from "@/components/space/solar-viewer";
import { AlertsPanel, FlaresPanel, ImfPanel, SolarWindPanel, XrayPanel } from "@/components/space/space-weather-dashboard";

export const metadata: Metadata = { title: "Solar Observatory" };

export default async function SolarObservatoryPage() {
  const item = findByHref("/space/solar-observatory");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="space-y-3 p-4 lg:p-6">
        <SolarViewer />
        <div className="grid gap-3 xl:grid-cols-2">
          <div className="space-y-3"><XrayPanel days={7} /><FlaresPanel /></div>
          <div className="space-y-3"><SolarWindPanel /><ImfPanel /><AlertsPanel /></div>
        </div>
        <p className="text-[11px] text-faint">Flare and CME properties are not inferred from image appearance. Flare classes come from GOES X-ray flux and the official SWPC event list.</p>
      </div>
    </div>
  );
}
