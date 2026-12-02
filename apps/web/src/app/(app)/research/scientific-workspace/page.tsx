import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { Workspace } from "@/components/research/workspace";

export const metadata: Metadata = { title: "Scientific Workspace" };

export default async function ScientificWorkspacePage() {
  const item = findByHref("/research/scientific-workspace");
  const ctx = await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        {ctx.activeOrgId ? <Workspace organisationId={ctx.activeOrgId} /> : <p className="text-sm text-muted">Analyses are stored in an organisation workspace. Join or create an organisation first.</p>}
      </div>
    </div>
  );
}
