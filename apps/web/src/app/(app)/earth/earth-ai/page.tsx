import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { EarthAiOverview } from "@/components/earth-ai/catalogue-views";

export const metadata: Metadata = { title: "Earth AI Overview" };

export default async function Page() {
  const item = findByHref("/earth/earth-ai");
  await requireModuleAccess(item);
  return (<div><PageHeader item={item} /><div className="p-4 lg:p-6"><EarthAiOverview /></div></div>);
}
