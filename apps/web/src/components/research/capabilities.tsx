"use client";
import { useAether } from "@/lib/science";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { DataState, EmptyState } from "@/components/system/states";
import { ScientificDetails } from "@/components/system/science";
import { formatUtc } from "@/lib/utils";

/* Two independent axes (Phase 4.5 capability status system): how well the science is evidenced, and whether the
   capability actually runs in this deployment. A capability can be available but not validated — that is shown. */
export const SCIENTIFIC_STATUS: Record<string, { label: string; tone: "ok" | "accent" | "warn" | "neutral"; explain: string }> = {
  validated: { label: "Validated", tone: "ok", explain: "Met pre-registered criteria against an independent real-world reference." },
  evaluated: { label: "Evaluated", tone: "accent", explain: "Measured against an independent reference; results published, including where it falls short." },
  validation_pending: { label: "Evaluation pending", tone: "warn", explain: "A real-data evaluation is designed and scheduled; no performance claim yet." },
  not_validated: { label: "Not validated", tone: "neutral", explain: "Software-tested only. Formulas and behaviour are checked; real-world accuracy is not established." },
};
export const OPERATIONAL_STATUS: Record<string, { label: string; tone: "ok" | "accent" | "warn" | "neutral" }> = {
  available: { label: "Available", tone: "ok" }, available_baseline: { label: "Available (baseline method)", tone: "accent" },
  requires_key: { label: "Needs provider key", tone: "warn" }, experimental: { label: "Experimental", tone: "warn" }, framework_only: { label: "Framework only", tone: "neutral" },
};

interface Engine { id: string; name: string; scientific_status: string; operational_status: string; status: string; evidence: string; inputs: string[] }
interface Deployment { id: string; engine: string; model_id: string; version: string; active: boolean; activated_at: string; reason?: string; deactivated_at?: string | null }
interface Decision { id: string; model_id: string; version: string; decision: string; rule: string; evidence: unknown; decided_at: string }

export function CapabilityMatrix() {
  const eng = useAether<{ engines: Engine[]; statement: string }>("v1/earth-ai/engines");
  const dep = useAether<{ status: string; deployments: Deployment[]; decisions: Decision[]; message?: string }>("v1/earth-ai/deployments");
  const active = new Map((dep.data?.deployments ?? []).filter((d) => d.active).map((d) => [d.engine, d]));
  return (
    <div className="space-y-4">
      <Panel>
        <PanelHeader title="Earth engines — scientific status and deployment" />
        <DataState q={eng} loadingLines={8}>{(d) => (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="border-b border-line text-xs text-faint"><tr>
                <th className="px-3 py-2 font-medium">Capability</th><th className="px-3 font-medium">Scientific status</th><th className="px-3 font-medium">In this deployment</th><th className="px-3 font-medium">Model in use</th></tr></thead>
              <tbody>{d.engines.map((e) => {
                const s = SCIENTIFIC_STATUS[e.scientific_status] ?? SCIENTIFIC_STATUS.not_validated;
                const o = OPERATIONAL_STATUS[e.operational_status] ?? OPERATIONAL_STATUS.available;
                const m = active.get(e.id);
                return (
                  <tr key={e.id} className="border-b border-line/60 align-top">
                    <td className="px-3 py-2"><div className="text-fg">{e.name}</div><div className="num text-[11px] text-faint">{e.id}</div>
                      <p className="mt-1 max-w-md text-xs text-muted">{e.evidence}</p></td>
                    <td className="px-3 py-2"><Badge tone={s.tone}>{s.label}</Badge><p className="mt-1 max-w-[220px] text-[11px] text-faint">{s.explain}</p></td>
                    <td className="px-3 py-2"><Badge tone={o.tone}>{o.label}</Badge></td>
                    <td className="px-3 py-2 text-xs">{m ? <><span className="num text-fg">{m.model_id} {m.version}</span><div className="text-faint">since {formatUtc(m.activated_at)}</div></>
                      : <span className="text-muted">Built-in baseline</span>}</td>
                  </tr>
                );
              })}</tbody>
            </table>
            <p className="px-3 py-2 text-xs text-faint">{d.statement}</p>
          </div>
        )}</DataState>
      </Panel>
      <dl className="grid gap-2 text-xs md:grid-cols-2">{Object.entries(SCIENTIFIC_STATUS).map(([k, v]) => (
        <div key={k} className="flex gap-2"><dt><Badge tone={v.tone}>{v.label}</Badge></dt><dd className="text-muted">{v.explain}</dd></div>))}</dl>
    </div>
  );
}

export function ValidationView() {
  const dep = useAether<{ status: string; deployments: Deployment[]; decisions: Decision[]; message?: string; note?: string }>("v1/earth-ai/deployments");
  const ex = useAether<{ experiments: { id: string; name: string; engine: string; status: string; real_data: boolean; summary: unknown; started_at: string }[] }>("v1/earth-ai/experiments");
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-2">
      <Panel>
        <PanelHeader title="Model deployments" />
        <PanelBody>
          <DataState q={dep} loadingLines={4}>{(d) => d.status !== "ok" ? <p className="text-sm text-muted">{d.message}</p> : (
            <div className="space-y-3 text-sm">
              {d.deployments.length === 0 ? <EmptyState title="No model has been activated">Every engine runs its built-in baseline method. A learned model is activated only after a recorded promotion decision in which every pre-registered criterion passed.</EmptyState> : (
                <ul className="divide-y divide-line">{d.deployments.map((x) => (
                  <li key={x.id} className="py-2"><div className="flex flex-wrap items-center gap-2"><span className="num text-fg">{x.engine}</span><span className="num text-muted">{x.model_id} {x.version}</span>
                    <Badge tone={x.active ? "ok" : "neutral"}>{x.active ? "active" : "rolled back"}</Badge><span className="ml-auto text-xs text-faint">{formatUtc(x.activated_at)}</span></div>
                    {x.reason && <p className="text-xs text-muted">{x.reason}</p>}</li>))}</ul>
              )}
              {d.note && <p className="text-xs text-faint">{d.note}</p>}
              <h3 className="pt-2 text-xs font-medium text-muted">Promotion decisions</h3>
              {d.decisions.length === 0 ? <p className="text-xs text-muted">No promotion decision has been recorded.</p> : (
                <ul className="divide-y divide-line">{d.decisions.map((x) => (
                  <li key={x.id} className="py-2 text-xs"><div className="flex flex-wrap items-center gap-2"><span className="num text-fg">{x.model_id} {x.version}</span>
                    <Badge tone={x.decision === "promoted" ? "ok" : "warn"}>{x.decision}</Badge><span className="ml-auto text-faint">{formatUtc(x.decided_at)}</span></div>
                    <p className="text-muted">{x.rule}</p>
                    <ScientificDetails title="Evidence" className="mt-1"><pre className="max-h-56 overflow-auto whitespace-pre-wrap text-[10.5px]">{JSON.stringify(x.evidence, null, 1)}</pre></ScientificDetails></li>))}</ul>
              )}
            </div>
          )}</DataState>
        </PanelBody>
      </Panel>
      <Panel>
        <PanelHeader title="Experiment runs" />
        <PanelBody>
          <DataState q={ex} loadingLines={5} isEmpty={(d) => d.experiments.length === 0} empty={<EmptyState title="No experiment runs recorded">Experiment runs are imported from the reproducible experiment scripts.</EmptyState>}>{(d) => (
            <ul className="divide-y divide-line">{d.experiments.map((x) => (
              <li key={x.id} className="py-2 text-sm"><div className="flex flex-wrap items-center gap-2"><span className="text-fg">{x.name}</span><span className="num text-xs text-faint">{x.engine}</span>
                <Badge tone={x.real_data ? "cyan" : "neutral"}>{x.real_data ? "real data" : "software test"}</Badge><span className="ml-auto text-xs text-faint">{formatUtc(x.started_at)}</span></div>
                <ScientificDetails title="Summary" className="mt-1"><pre className="max-h-56 overflow-auto whitespace-pre-wrap text-[10.5px]">{JSON.stringify(x.summary, null, 1)}</pre></ScientificDetails></li>))}</ul>
          )}</DataState>
        </PanelBody>
      </Panel>
    </div>
  );
}

export function DatasetsView() {
  const q = useAether<{ datasets: Record<string, any>[]; versions: Record<string, any>[] }>("v1/earth-ai/datasets");
  return (
    <Panel>
      <PanelHeader title="Training and evaluation datasets" />
      <PanelBody>
        <DataState q={q} loadingLines={5} isEmpty={(d) => d.datasets.length === 0} empty={<EmptyState title="No datasets registered" />}>{(d) => (
          <ul className="divide-y divide-line">{d.datasets.map((x) => (
            <li key={x.id} className="space-y-1 py-3 text-sm">
              <div className="flex flex-wrap items-center gap-2"><span className="font-medium text-fg">{x.name ?? x.id}</span>{x.licence && <Badge tone="neutral">{x.licence}</Badge>}</div>
              <p className="text-xs text-muted">Source: {x.source}{x.commercial_use ? ` · commercial use: ${x.commercial_use}` : ""} · {x.real_data ? "real observations" : "synthetic (software tests only)"}</p>
              {x.citation && <p className="text-xs text-faint">Cite: {x.citation}</p>}
              <p className="text-[11px] text-faint">{d.versions.filter((v) => v.dataset_id === x.id).map((v) => `version ${String(v.version).slice(0, 8)}${v.n_files ? ` (${v.n_files} files)` : ""}`).join(" · ") || "No versions recorded"}</p>
            </li>))}</ul>
        )}</DataState>
      </PanelBody>
    </Panel>
  );
}
