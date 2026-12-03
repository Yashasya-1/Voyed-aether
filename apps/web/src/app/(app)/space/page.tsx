import type { Metadata } from "next";
import Link from "next/link";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { SpaceSummary } from "@/components/space/space-summary";
import { XrayPanel } from "@/components/space/space-weather-dashboard";

export const metadata: Metadata = { title: "Space Intelligence" };

export default async function SpaceLanding() {
  const item = findByHref("/space");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} title="Space Intelligence" />
      <div className="mx-auto grid max-w-[var(--content-max)] grid-cols-[minmax(0,1fr)] gap-4 p-4 lg:grid-cols-2 lg:p-6">
        <SpaceSummary />
        <div className="min-w-0 space-y-4">
          <XrayPanel />
          <Panel>
            <PanelHeader title="Go deeper" />
            <PanelBody>
              <ul className="space-y-2 text-sm">
                {[["/space/space-weather", "Space weather", "Kp, Dst, solar wind, IMF, protons, NOAA alerts and the AETHER-SW-001 assessment."],
                  ["/space/solar-observatory", "Solar activity", "Latest SDO imagery, X-ray flux and flare list."],
                  ["/space/orbital-monitoring", "Orbital monitoring", "Search satellites and see estimated positions from public element sets."],
                  ["/infrastructure/orbital", "Your spacecraft", "Registered orbital assets with propagation and atmospheric density."]].map(([href, label, note]) => (
                  <li key={href}><Link href={href} className="font-medium text-accent hover:underline">{label}</Link><p className="text-xs text-muted">{note}</p></li>
                ))}
              </ul>
            </PanelBody>
          </Panel>
        </div>
      </div>
    </div>
  );
}
