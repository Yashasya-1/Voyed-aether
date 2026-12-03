import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import type { AssetGeo } from "@/lib/types";
import { PageHeader } from "@/components/shell/page-header";
import { EarthWorkspace } from "@/components/earth/earth-workspace";

export const metadata: Metadata = { title: "Earth Intelligence" };

export default async function EarthMap() {
  const item = findByHref("/earth");
  const ctx = await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const org = ctx.activeOrgId;
  const { data } = await supabase.from("infrastructure_assets_geo").select("id,name,category,domain,status,criticality,latitude,longitude,created_at")
    .eq("status", "active").match(org && !ctx.isSuperAdmin ? { organisation_id: org } : {}).limit(1000);
  return (
    <div>
      <PageHeader item={item} title="Earth Intelligence" />
      <EarthWorkspace assets={(data ?? []) as AssetGeo[]} />
    </div>
  );
}
