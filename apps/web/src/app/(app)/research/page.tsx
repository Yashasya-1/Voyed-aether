import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { CapabilityMatrix } from "@/components/research/capabilities";

export const metadata: Metadata = { title: "Research" };

export default async function ResearchLanding() {
  const item = findByHref("/research");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} title="Research" description="What each engine can do, how well that is evidenced, and whether it runs in this deployment." />
      <div className="mx-auto max-w-[var(--content-max)] p-4 lg:p-6"><CapabilityMatrix /></div>
    </div>
  );
}
