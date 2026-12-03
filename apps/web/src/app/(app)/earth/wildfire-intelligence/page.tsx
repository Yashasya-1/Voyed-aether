import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { FiresPanel } from "@/components/earth/fires-panel";
import { writableOrganisations } from "@/lib/infrastructure-server";
import { EngineWorkspace } from "@/components/earth-ai/engine-workspace";

export const metadata: Metadata = { title: "Wildfire Intelligence" };

export default async function WildfirePage() {
  const item = findByHref("/earth/wildfire-intelligence");
  const ctx = await requireModuleAccess(item);
  const orgs = await writableOrganisations(ctx);
  return (<div><PageHeader item={item} /><div className="space-y-4 p-4 lg:p-6"><FiresPanel /><EngineWorkspace engines={["wildfire"]} organisations={orgs} /></div></div>);
}
