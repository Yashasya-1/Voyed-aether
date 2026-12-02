import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { backendEnvelope } from "@/lib/backend";
import type { KpData } from "@/lib/types";
import { PageHeader } from "@/components/shell/page-header";
import { KpPanel } from "@/components/dashboard/kp-panel";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { NotImplemented } from "@/components/data/indicators";

export const metadata: Metadata = { title: "Space Weather" };

const CONSEQUENCES: [string, string][] = [
  ["Satellite communications", "Ionospheric scintillation during storms can degrade L-band and UHF links, especially at high and equatorial latitudes."],
  ["Navigation (GNSS)", "Storm-time ionospheric gradients increase single-frequency positioning error and can cause loss of lock."],
  ["Spacecraft charging", "Substorm injections of energetic electrons can cause surface charging, notably in GEO near local midnight to dawn."],
  ["Atmospheric drag", "Joule heating expands the thermosphere, increasing drag and along-track error for LEO objects."],
  ["Radiation exposure", "Solar energetic particle events raise single-event-effect rates and dose for spacecraft and high-latitude aviation."],
  ["Power grids", "Geomagnetically induced currents can stress transformers on long, high-latitude transmission lines."],
];

export default async function SpaceWeatherPage() {
  const ctx = await requireModuleAccess(findByHref("/space/space-weather"));
  const kp = await backendEnvelope<KpData>("/v1/space-weather/kp", ctx.accessToken);
  return (
    <div>
      <PageHeader item={findByHref("/space/space-weather")} />
      <div className="grid gap-3 p-4 lg:p-6 xl:grid-cols-[minmax(0,1fr)_420px]">
        <KpPanel env={kp.envelope} message={kp.message} detailed />
        <div className="space-y-3">
          <Panel>
            <PanelHeader title="Potential consequences (general, not asset-specific)" />
            <PanelBody>
              <dl className="space-y-2 text-xs">{CONSEQUENCES.map(([k, v]) => (<div key={k}><dt className="text-fg">{k}</dt><dd className="text-muted">{v}</dd></div>))}</dl>
              <p className="mt-3 text-[11px] text-faint">Qualitative scientific background only. Voyed Aether does not state failure probabilities for any spacecraft without a validated, spacecraft-specific vulnerability model.</p>
            </PanelBody>
          </Panel>
          <Panel><PanelHeader title="Solar wind · IMF · Dst · particles" /><PanelBody><NotImplemented phase={2}>DSCOVR/ACE plasma and magnetometer, Dst and GOES proton flux are planned.</NotImplemented></PanelBody></Panel>
        </div>
      </div>
    </div>
  );
}
