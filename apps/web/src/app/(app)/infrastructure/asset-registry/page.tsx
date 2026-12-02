import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Input } from "@/components/ui/input";
import { formatUtc } from "@/lib/utils";
import type { AssetGeo } from "@/lib/types";
import { AssetForm } from "./asset-form";
import { archiveAsset } from "./actions";

export const metadata: Metadata = { title: "Asset Registry" };

export default async function AssetRegistry({ searchParams }: { searchParams: Promise<{ q?: string; category?: string; status?: string }> }) {
  const item = findByHref("/infrastructure/asset-registry");
  const ctx = await requireModuleAccess(item);
  const sp = await searchParams;
  const supabase = (await createSupabaseServerClient())!;
  const canWrite = ctx.role !== "viewer";
  const status = sp.status === "archived" ? "archived" : "active";

  let q = supabase.from("infrastructure_assets_geo").select("id,name,category,domain,status,criticality,latitude,longitude,created_at,organisation_id").eq("status", status).order("created_at", { ascending: false }).limit(500);
  if (!ctx.isSuperAdmin && ctx.activeOrgId) q = q.eq("organisation_id", ctx.activeOrgId);
  if (sp.q) q = q.ilike("name", `%${sp.q.replace(/[%_]/g, "")}%`);
  if (sp.category) q = q.eq("category", sp.category);
  const [{ data: assets, error }, { data: categories }, { data: orgs }] = await Promise.all([
    q, supabase.from("asset_categories").select("code,label,domain").order("label"), supabase.from("organisations").select("id,name").order("name"),
  ]);
  const writableOrgs = ctx.isSuperAdmin ? orgs ?? [] : (orgs ?? []).filter((o) => o.id === ctx.activeOrgId);

  return (
    <div>
      <PageHeader item={item} />
      <div className="grid gap-3 p-4 lg:p-6 2xl:grid-cols-[minmax(0,1fr)_480px]">
        <Panel>
          <PanelHeader title={`${status === "active" ? "Active" : "Archived"} assets (${assets?.length ?? 0})`} />
          <form className="flex flex-wrap gap-2 border-b border-line p-3">
            <Input name="q" defaultValue={sp.q} placeholder="Search by name" className="h-8 max-w-56 text-xs" aria-label="Search assets" />
            <select name="category" defaultValue={sp.category ?? ""} className="h-8 rounded-[3px] border border-line-strong bg-surface px-2 text-xs" aria-label="Filter by category">
              <option value="">All categories</option>{(categories ?? []).map((c) => <option key={c.code} value={c.code}>{c.label}</option>)}
            </select>
            <select name="status" defaultValue={status} className="h-8 rounded-[3px] border border-line-strong bg-surface px-2 text-xs" aria-label="Filter by status">
              <option value="active">Active</option><option value="archived">Archived</option>
            </select>
            <button className="h-8 rounded-[3px] border border-line-strong px-3 text-xs text-muted hover:text-fg">Apply</button>
          </form>
          {error ? <PanelBody><p className="text-xs text-alert">{error.message}</p></PanelBody> : (assets ?? []).length === 0 ? (
            <PanelBody><p className="text-xs text-faint">No assets match. {canWrite ? "Register one using the form." : ""}</p></PanelBody>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-xs">
                <thead className="border-b border-line text-faint"><tr>{["Name", "Category", "Location", "Crit.", "Registered", ""].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
                <tbody>{(assets as AssetGeo[]).map((a) => (
                  <tr key={a.id} className="border-b border-line/60 hover:bg-panel-2">
                    <td className="px-3 py-1.5 text-fg">{a.name}</td><td className="px-3 text-muted">{a.category.replaceAll("_", " ")}</td>
                    <td className="num px-3 text-muted">{a.latitude != null ? `${a.latitude.toFixed(4)}, ${a.longitude!.toFixed(4)}` : "—"}</td>
                    <td className="num px-3">{a.criticality ?? "—"}</td><td className="px-3 text-faint">{formatUtc(a.created_at)}</td>
                    <td className="px-3 text-right">{canWrite && status === "active" && (
                      <form action={archiveAsset}><input type="hidden" name="id" value={a.id} /><button className="text-[11px] text-muted hover:text-alert">Archive</button></form>
                    )}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
        </Panel>
        {canWrite && (
          <Panel>
            <PanelHeader title="Register infrastructure" />
            <PanelBody>
              {writableOrgs.length ? <AssetForm categories={categories ?? []} orgs={writableOrgs} defaultOrg={ctx.activeOrgId} /> : <p className="text-xs text-faint">Create an organisation first.</p>}
            </PanelBody>
          </Panel>
        )}
      </div>
    </div>
  );
}
