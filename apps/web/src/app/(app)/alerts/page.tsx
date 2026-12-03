import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { AlertsList } from "@/components/infrastructure/asset-detail";

export const metadata: Metadata = { title: "Alerts" };

export default async function ActiveAlerts() {
  const item = findByHref("/alerts");
  const ctx = await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} title="Alerts" description="Threshold alerts for your infrastructure that have not been acknowledged. Official warnings from national agencies always take precedence." />
      <div className="mx-auto max-w-[var(--content-max)] p-4 lg:p-6"><AlertsList canAck={ctx.role !== "viewer"} title="Unacknowledged alerts" /></div>
    </div>
  );
}
