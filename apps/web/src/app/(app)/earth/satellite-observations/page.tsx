import type { Metadata } from "next";
import Link from "next/link";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { Sentinel2Search } from "@/components/earth/s2-search";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";

export const metadata: Metadata = { title: "Satellite Observations" };

export default async function SatelliteObservationsPage() {
  const item = findByHref("/earth/satellite-observations");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="space-y-3 p-4 lg:p-6">
        <Sentinel2Search />
        <Panel><PanelHeader title="Other satellite sources" /><PanelBody className="text-xs text-muted">
          <p>MODIS/VIIRS land products and GPM IMERG precipitation need a NASA Earthdata Login and are not integrated yet. Geostationary imagery (GOES, Meteosat, Himawari, INSAT) is catalogued but deferred. See <Link href="/administration/data-sources" className="text-accent hover:underline">Data Sources</Link> for each source&apos;s status.</p>
        </PanelBody></Panel>
      </div>
    </div>
  );
}
