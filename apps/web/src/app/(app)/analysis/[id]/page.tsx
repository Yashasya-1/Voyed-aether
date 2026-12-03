import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { AnalysisResultView, type NearbyAsset } from "@/components/analysis/result-view";

export const metadata: Metadata = { title: "Analysis result" };
const LABEL: Record<string, string> = { atmospheric_point: "Environmental anomaly analysis", space_weather_history: "Historical space weather", sentinel2_indices: "Sentinel-2 vegetation & water" };

/** Standard results template: status → what we found → limitations → evidence → advanced details → export. */
export default async function AnalysisResult({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-fA-F-]{36}$/.test(id)) notFound();
  const ctx = await requireModuleAccess(findByHref("/analysis"));
  const supabase = (await createSupabaseServerClient())!;
  const { data: job } = await supabase.from("analysis_jobs").select("id,title,job_type").eq("id", id).maybeSingle();
  if (!job) notFound();   // not visible under RLS = not found (no existence leak)
  const { data: assets } = await supabase.from("infrastructure_assets_geo").select("id,name,latitude,longitude").eq("status", "active").eq("domain", "terrestrial")
    .match(ctx.activeOrgId ? { organisation_id: ctx.activeOrgId } : {}).limit(1000);
  return (
    <div>
      <PageHeader title={(job.title as string | null) || LABEL[job.job_type as string] || "Analysis"} description={LABEL[job.job_type as string]} />
      <div className="mx-auto max-w-[var(--content-max)] p-4 lg:p-6"><AnalysisResultView id={id} assets={(assets ?? []) as NearbyAsset[]} /></div>
    </div>
  );
}
