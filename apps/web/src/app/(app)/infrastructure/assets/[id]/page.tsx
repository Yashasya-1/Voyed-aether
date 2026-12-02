import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { AssetDetailView } from "@/components/infrastructure/asset-detail";
import { canAckAlerts, canWriteInfra } from "@/lib/infrastructure-server";

export const metadata: Metadata = { title: "Infrastructure Asset" };

export default async function AssetPage({ params }: { params: Promise<{ id: string }> }) {
  const item = findByHref("/infrastructure/terrestrial");
  const ctx = await requireModuleAccess(item);
  const { id } = await params;
  if (!/^[0-9a-fA-F-]{36}$/.test(id)) notFound();
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        <Suspense><AssetDetailView id={id} canWrite={canWriteInfra(ctx)} canAck={canAckAlerts(ctx)} /></Suspense>
      </div>
    </div>
  );
}
