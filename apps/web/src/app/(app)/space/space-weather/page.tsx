import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { backendEnvelope } from "@/lib/backend";
import type { KpData } from "@/lib/types";
import { PageHeader } from "@/components/shell/page-header";
import { KpPanel } from "@/components/dashboard/kp-panel";
import { AlertsPanel, AssessmentPanel, ImfPanel, ProtonPanel, ScalesPanel, SolarWindPanel, XrayPanel } from "@/components/space/space-weather-dashboard";

export const metadata: Metadata = { title: "Space Weather" };

export default async function SpaceWeatherPage() {
  const ctx = await requireModuleAccess(findByHref("/space/space-weather"));
  const kp = await backendEnvelope<KpData>("/v1/space-weather/kp", ctx.accessToken);
  return (
    <div>
      <PageHeader item={findByHref("/space/space-weather")} />
      <div className="grid gap-3 p-4 lg:p-6 xl:grid-cols-2">
        <div className="space-y-3">
          <ScalesPanel />
          <KpPanel env={kp.envelope} message={kp.message} detailed />
          <XrayPanel />
          <ProtonPanel />
        </div>
        <div className="space-y-3">
          <AssessmentPanel />
          <SolarWindPanel />
          <ImfPanel />
          <AlertsPanel />
        </div>
      </div>
    </div>
  );
}
