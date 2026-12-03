import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { AnalysisWizard, type WizardAsset } from "@/components/analysis/wizard";

export const metadata: Metadata = { title: "New analysis" };

export default async function NewAnalysis() {
  const item = findByHref("/analysis/new");
  const ctx = await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const org = ctx.activeOrgId;
  const { data } = await supabase.from("infrastructure_assets_geo").select("id,name,latitude,longitude").eq("status", "active").eq("domain", "terrestrial")
    .match(org ? { organisation_id: org } : {}).order("name").limit(500);
  return (
    <div>
      <PageHeader item={item} />
      <div className="mx-auto max-w-[var(--content-max)] p-4 lg:p-6">
        <AnalysisWizard organisationId={org} assets={(data ?? []) as WizardAsset[]} />
      </div>
    </div>
  );
}
