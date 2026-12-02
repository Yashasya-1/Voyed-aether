import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { AssetList } from "@/components/infrastructure/views";
import { canWriteInfra } from "@/lib/infrastructure-server";

export const metadata: Metadata = { title: "Terrestrial Infrastructure" };

export default async function Page({ searchParams }: { searchParams: Promise<{ group?: string }> }) {
  const item = findByHref("/infrastructure/terrestrial");
  const ctx = await requireModuleAccess(item);
  const sp = await searchParams;
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        <AssetList domain="terrestrial" canWrite={canWriteInfra(ctx)} organisationId={ctx.activeOrgId} initialGroup={sp.group ?? ""} />
      </div>
    </div>
  );
}
