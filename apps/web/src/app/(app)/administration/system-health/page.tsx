import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { backendFetch } from "@/lib/backend";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";

export const metadata: Metadata = { title: "System Health" };

interface Diagnostics { configured: Record<string, boolean>; supabase_auth_health: string; upstream_sources: Record<string, { ok: boolean; at: string; error?: string }> }
interface Modules { engines_version: string; modules: { id: string; name: string; status: string; phase: number; validation: string }[] }

export default async function SystemHealth() {
  const item = findByHref("/administration/system-health");
  const ctx = await requireModuleAccess(item);
  const [diag, mods] = await Promise.all([
    backendFetch<Diagnostics>("/v1/admin/diagnostics", ctx.accessToken),
    backendFetch<Modules>("/v1/system/modules", ctx.accessToken),
  ]);
  return (
    <div>
      <PageHeader item={item} />
      <div className="grid gap-3 p-4 lg:grid-cols-2 lg:p-6">
        <Panel>
          <PanelHeader title="Backend configuration (presence only)" />
          <PanelBody>
            {!diag.ok ? <Unavailable title="Backend unreachable" message={diag.message} /> : (
              <ul className="space-y-1.5 text-xs">
                {Object.entries(diag.body.configured).map(([k, v]) => <li key={k} className="flex justify-between"><span className="num text-muted">{k}</span><Badge tone={v ? "ok" : "neutral"}>{v ? "set" : "not set"}</Badge></li>)}
                <li className="flex justify-between border-t border-line pt-1.5"><span className="text-muted">Supabase Auth health</span><span className="text-fg">{diag.body.supabase_auth_health}</span></li>
                {Object.entries(diag.body.upstream_sources).map(([k, v]) => <li key={k} className="flex justify-between"><span className="num text-muted">{k}</span><Badge tone={v.ok ? "ok" : "alert"}>{v.ok ? "ok" : v.error?.slice(0, 40)}</Badge></li>)}
              </ul>
            )}
          </PanelBody>
        </Panel>
        <Panel>
          <PanelHeader title={`Scientific engines${mods.ok ? ` · v${mods.body.engines_version}` : ""}`} />
          <PanelBody>
            {!mods.ok ? <Unavailable message={mods.message} /> : (
              <ul className="space-y-2 text-xs">{mods.body.modules.map((m) => (
                <li key={m.id}><div className="flex items-center justify-between"><span className="text-fg">{m.name}</span><Badge tone={m.status === "planned" ? "neutral" : m.status === "validated" ? "ok" : "warn"}>{m.status} · P{m.phase}</Badge></div>
                  <p className="text-faint">{m.validation}</p></li>
              ))}</ul>
            )}
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
