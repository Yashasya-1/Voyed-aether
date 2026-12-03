import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { InfrastructureOverview } from "@/components/infrastructure/views";

export const metadata: Metadata = { title: "Infrastructure Intelligence" };

export default async function Page() {
  const item = findByHref("/infrastructure");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} title="Infrastructure" description="Your registered terrestrial and orbital assets, their exposure, thresholds and monitoring." />
      <div className="p-4 lg:p-6">
        <InfrastructureOverview />
      </div>
    </div>
  );
}
