import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { findNavItem } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { ModuleStatusBadge } from "@/components/data/indicators";
import { createSupabaseServerClient } from "@/lib/supabase/server";

type Params = { section: string; module: string };

export async function generateMetadata({ params }: { params: Promise<Params> }): Promise<Metadata> {
  const p = await params;
  return { title: findNavItem(p.section, p.module)?.label ?? "Module" };
}

/** Honest status page for modules that are not yet implemented. Never shows placeholder data. */
export default async function ModulePage({ params }: { params: Promise<Params> }) {
  const p = await params;
  const item = findNavItem(p.section, p.module);
  if (!item) notFound();
  await requireModuleAccess(item);
  const supabase = (await createSupabaseServerClient())!;
  const { data: sources } = item.dataSources?.length
    ? await supabase.from("data_sources").select("id,name,provider,integration_status,documentation_url,licence").in("id", item.dataSources)
    : { data: [] as { id: string; name: string; provider: string; integration_status: string; documentation_url: string | null; licence: string | null }[] };

  return (
    <div>
      <PageHeader item={item} />
      <div className="grid gap-3 p-4 lg:grid-cols-2 lg:p-6">
        <Panel>
          <PanelHeader title="Development status" meta={<ModuleStatusBadge value={item.status} />} />
          <PanelBody className="space-y-2 text-sm text-muted">
            <p>This module is scheduled for <span className="text-fg">Phase {item.phase}</span> of the Voyed Aether roadmap.</p>
            <p>No results are displayed until the underlying engine is implemented and its validation strategy (metrics against established baselines) has been run. Voyed Aether does not show placeholder or synthetic values in place of scientific output.</p>
          </PanelBody>
        </Panel>
        <Panel>
          <PanelHeader title="Planned data sources" />
          <PanelBody>
            {sources && sources.length > 0 ? (
              <ul className="space-y-2 text-xs">{sources.map((s) => (
                <li key={s.id} className="flex items-start justify-between gap-3">
                  <div><div className="text-fg">{s.name}</div><div className="text-faint">{s.provider}{s.licence ? ` · ${s.licence}` : ""}</div></div>
                  <span className="label-caps !text-[10px]">{s.integration_status}</span>
                </li>
              ))}</ul>
            ) : <p className="text-xs text-faint">Data sources will be selected and verified during this module&apos;s phase.</p>}
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
