import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { FiresPanel } from "@/components/earth/fires-panel";

export const metadata: Metadata = { title: "Wildfire Intelligence" };

export default async function WildfirePage() {
  const item = findByHref("/earth/wildfire-intelligence");
  await requireModuleAccess(item);
  return (<div><PageHeader item={item} /><div className="p-4 lg:p-6"><FiresPanel /></div></div>);
}
