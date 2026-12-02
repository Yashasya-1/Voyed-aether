import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { AssetList } from "@/components/infrastructure/views";
import { canWriteInfra } from "@/lib/infrastructure-server";

export const metadata: Metadata = { title: "Orbital Infrastructure" };

export default async function Page() {
  const item = findByHref("/infrastructure/orbital");
  const ctx = await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        <AssetList domain="orbital" canWrite={canWriteInfra(ctx)} organisationId={ctx.activeOrgId} />
      </div>
    </div>
  );
}
