import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { CompareView } from "@/components/infrastructure/views";

export const metadata: Metadata = { title: "Compare Infrastructure" };

export default async function Page() {
  const item = findByHref("/infrastructure/compare");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        <CompareView />
      </div>
    </div>
  );
}
