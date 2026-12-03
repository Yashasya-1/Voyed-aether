import type { Metadata } from "next";
import Link from "next/link";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";

export const metadata: Metadata = { title: "Notification settings" };

/** States how alerting actually works today. No delivery channel is implied that does not exist. */
export default async function AlertPreferences() {
  const item = findByHref("/alerts/preferences");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="grid max-w-[var(--content-max)] gap-4 p-4 lg:grid-cols-2 lg:p-6">
        <Panel>
          <PanelHeader title="How alerts are raised" />
          <PanelBody className="space-y-2 text-sm text-muted">
            <p>An alert is raised when a monitoring run finds that an asset&apos;s exposure crosses one of its <span className="text-fg">operational thresholds</span>. Thresholds are set per asset, with their source (manufacturer, standard, regulation or user-defined).</p>
            <p>Monitoring runs on demand, or when an external scheduler calls the monitoring endpoint. Voyed Aether does <span className="text-fg">not</span> monitor continuously on the current hosting.</p>
            <p>Repeated crossings of the same threshold increase the alert&apos;s occurrence count instead of creating duplicates.</p>
            <div className="flex flex-wrap gap-3 pt-1 text-xs"><Link className="text-accent hover:underline" href="/infrastructure/monitoring">Monitoring configurations</Link>
              <Link className="text-accent hover:underline" href="/infrastructure">Asset thresholds</Link></div>
          </PanelBody>
        </Panel>
        <Panel>
          <PanelHeader title="Delivery" />
          <PanelBody className="space-y-2 text-sm text-muted">
            <p>Alerts are shown in the application (this workspace and the bell in the top bar). Email, SMS and webhook delivery are <span className="text-fg">not implemented</span>; there is nothing to configure here yet.</p>
            <p>Alerts from Voyed Aether are decision support. They do not replace official warnings from the India Meteorological Department, NOAA or your national disaster-management authority.</p>
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
