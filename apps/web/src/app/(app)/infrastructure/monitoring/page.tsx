import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { MonitoringView } from "@/components/infrastructure/views";

export const metadata: Metadata = { title: "Infrastructure Monitoring" };

export default async function Page() {
  const item = findByHref("/infrastructure/monitoring");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        <MonitoringView />
      </div>
    </div>
  );
}
