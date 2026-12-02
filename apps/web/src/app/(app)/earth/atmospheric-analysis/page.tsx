import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { AtmosphereExplorer } from "@/components/earth/atmosphere-explorer";

export const metadata: Metadata = { title: "Atmospheric Analysis" };

export default async function AtmosphericAnalysisPage() {
  const item = findByHref("/earth/atmospheric-analysis");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6"><AtmosphereExplorer /></div>
    </div>
  );
}
