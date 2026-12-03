import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { AlertsList } from "@/components/infrastructure/asset-detail";

export const metadata: Metadata = { title: "Alert history" };

export default async function AlertHistory() {
  const item = findByHref("/alerts/history");
  const ctx = await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="mx-auto max-w-[var(--content-max)] p-4 lg:p-6"><AlertsList canAck={ctx.role !== "viewer"} initialOpenOnly={false} title="All alerts (most recent 100)" /></div>
    </div>
  );
}
