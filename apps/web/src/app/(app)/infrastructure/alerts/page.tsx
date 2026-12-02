import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { AlertsList } from "@/components/infrastructure/asset-detail";
import { canAckAlerts } from "@/lib/infrastructure-server";

export const metadata: Metadata = { title: "Infrastructure Alerts" };

export default async function Page() {
  const item = findByHref("/infrastructure/alerts");
  const ctx = await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        <AlertsList canAck={canAckAlerts(ctx)} />
      </div>
    </div>
  );
}
