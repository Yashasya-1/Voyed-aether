"use client";
 
import Link from "next/link";
import { useState } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { useAether } from "@/lib/science";
import { MODEL_STATUS_LABEL, MODEL_STATUS_TONE } from "@/lib/earth-ai";

const ENGINE_PAGE: Record<string, string> = {
  flood_detection: "/earth/flood-intelligence", flood_susceptibility: "/earth/flood-intelligence", atmospheric_forecast: "/earth/extreme-weather",
  heatwave: "/earth/heatwave-intelligence", wildfire: "/earth/wildfire-intelligence", drought: "/earth/drought-intelligence", cyclone: "/earth/cyclone-intelligence",
  change_detection: "/earth/change-detection", data_fusion: "/earth/forecast-workspace",
};

export function EarthAiOverview() {
  const eng = useAether<{ engines: any[]; statement: string }>("v1/earth-ai/engines");
  const ev = useAether<{ items: any[] }>("v1/earth-ai/hazard-events?limit=15");
  return (
    <div className="space-y-4">
      <Panel>
        <PanelHeader title="Earth AI engines" meta={eng.data?.statement} />
        <PanelBody>
          {eng.error ? <Unavailable message={eng.error} /> : (
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {(eng.data?.engines ?? []).map((e) => (
                <div key={e.id} className="rounded border border-line p-3 text-xs">
                  <div className="flex items-center justify-between gap-2"><span className="font-mono">{e.id}</span>
                    <Badge tone={e.priority === 1 ? "accent" : "neutral"}>{e.priority === 1 ? "priority" : "secondary"}</Badge></div>
                  <div className="mt-1 text-sm font-medium">{e.name}</div>
                  <div className="mt-1 text-muted">Status: {e.status}</div>
                  <div className="text-muted">Evidence: {e.evidence}</div>
                  {e.job_type && ENGINE_PAGE[e.job_type] && <Link className="mt-2 inline-block text-accent underline" href={ENGINE_PAGE[e.job_type]}>Open</Link>}
                </div>))}
            </div>)}
        </PanelBody>
      </Panel>
      <HazardEventList q={ev} title="Recent hazard results for your organisation" />
    </div>
  );
}

function HazardEventList({ q, title }: { q: ReturnType<typeof useAether<{ items: any[] }>>; title: string }) {
  return (
    <Panel>
      <PanelHeader title={title} meta="Observed, susceptibility, forecast and historical results are labelled separately." />
      <PanelBody className="text-xs">
        {q.error ? <Unavailable message={q.error} /> : !(q.data?.items ?? []).length ? <p className="text-muted">No hazard results yet. Run an analysis from one of the engine pages.</p> : (
          <table className="w-full"><thead className="text-left text-muted"><tr><th>Created</th><th>Hazard</th><th>Kind</th><th>Engine</th><th>Time</th><th>Export</th></tr></thead>
            <tbody>{q.data!.items.map((e) => (
              <tr key={e.id} className="border-t border-line"><td className="font-mono">{e.created_at.slice(0, 16)}</td><td>{e.hazard_type.replace(/_/g, " ")}</td>
                <td><Badge tone={e.hazard_kind === "observed" ? "cyan" : e.hazard_kind === "forecast" ? "violet" : "neutral"}>{e.hazard_kind.replace(/_/g, " ")}</Badge></td>
                <td className="font-mono">{e.engine} {e.model_version}</td><td className="font-mono">{e.observed_at ?? e.issued_at ?? e.valid_from ?? "—"}</td>
                <td><a className="text-accent underline" href={`/api/aether/v1/earth-ai/hazard-events/${e.id}/export?format=geojson`}>GeoJSON</a>{" · "}
                  <a className="text-accent underline" href={`/api/aether/v1/earth-ai/hazard-events/${e.id}/export?format=csv`}>CSV</a></td></tr>))}</tbody></table>)}
      </PanelBody>
    </Panel>
  );
}

export function ModelRegistry() {
  const q = useAether<{ source: string; models: any[] }>("v1/earth-ai/models");
  const [sel, setSel] = useState<string | null>(null);
  const ev = useAether<{ evaluations: any[]; versions: any[] }>(sel ? `v1/earth-ai/models/${sel}/evaluations` : null);
  if (q.error) return <Unavailable message={q.error} />;
  const rows = q.data?.models ?? [];
  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_420px]">
      <Panel>
        <PanelHeader title={`Scientific model registry (${rows.length})`} meta={`Source: ${q.data?.source ?? "…"}. Status is assigned from evidence, not from passing software tests.`} />
        <PanelBody className="overflow-x-auto text-xs">
          <table className="w-full"><thead className="text-left text-muted"><tr><th>Model</th><th>Engine</th><th>Status</th><th>Validation scope</th></tr></thead>
            <tbody>{rows.map((m) => (
              <tr key={`${m.model_id}@${m.version}`} className={`cursor-pointer border-t border-line hover:bg-surface-2 ${sel === m.model_id ? "bg-surface-2" : ""}`} onClick={() => setSel(m.model_id)}>
                <td className="py-1"><div className="font-mono">{m.model_id}@{m.version}</div><div className="text-muted">{m.scientific_models?.name ?? m.name}</div></td>
                <td className="font-mono">{m.scientific_models?.engine ?? m.engine}</td>
                <td><Badge tone={MODEL_STATUS_TONE[m.status] ?? "neutral"}>{MODEL_STATUS_LABEL[m.status] ?? m.status}</Badge></td>
                <td>{m.geographic_validation_scope}</td></tr>))}</tbody></table>
        </PanelBody>
      </Panel>
      <Panel>
        <PanelHeader title={sel ?? "Select a model"} />
        <PanelBody className="space-y-2 text-xs">
          {sel && (() => {
            const m = rows.find((r) => r.model_id === sel);
            return m && (<>
              <p><span className="text-muted">Objective: </span>{m.scientific_models?.objective ?? m.objective}</p>
              <p><span className="text-muted">Algorithm: </span>{m.scientific_models?.algorithm ?? m.algorithm}</p>
              <p><span className="text-muted">Compute: </span>{m.computational_requirements}</p>
              <p><span className="text-muted">Temporal scope: </span>{m.temporal_validation_scope}</p>
              <div><div className="text-muted">Known limitations</div><ul className="list-inside list-disc">{(m.known_limitations ?? []).map((l: string) => <li key={l}>{l}</li>)}</ul></div>
              <div><div className="text-muted">References</div><ul className="list-inside list-disc">{(m.scientific_models?.references_ ?? m.references ?? []).map((l: string) => <li key={l}>{l}</li>)}</ul></div>
              <div><div className="text-muted">Evidence</div>{(m.evidence ?? []).length ? <ul className="list-inside list-disc font-mono">{m.evidence.map((l: string) => <li key={l}>{l}</li>)}</ul> : <span>none recorded</span>}</div>
              <div><div className="text-muted">Evaluations</div>{ev.loading ? "Loading…" : !(ev.data?.evaluations ?? []).length ? <span>No evaluations recorded.</span> : (
                <div className="overflow-x-auto"><table className="w-full border-separate border-spacing-x-2 border-spacing-y-1 text-left">
                  <thead className="text-muted"><tr><th className="font-normal">Metric</th><th className="font-normal">Value [95 % CI]</th><th className="font-normal">Split</th><th className="font-normal">Data</th></tr></thead>
                  <tbody>{[...ev.data!.evaluations].sort((a, b) => String(a.geographic_scope ?? "").localeCompare(String(b.geographic_scope ?? ""))).flatMap((e, i, all) => {
                    const row = <tr key={i} className="align-top">
                      <td className="whitespace-nowrap font-mono">{e.metric}</td>
                      <td className="whitespace-nowrap font-mono">{Number(e.value).toFixed(3)}{Array.isArray(e.interval_95) && e.interval_95.length === 2 ? ` [${Number(e.interval_95[0]).toFixed(2)}–${Number(e.interval_95[1]).toFixed(2)}]` : ""}</td>
                      <td className="whitespace-nowrap">{e.split ?? "—"}</td><td>{e.real_data ? "real" : "synthetic"}</td></tr>;
                    return i === 0 || all[i - 1].geographic_scope !== e.geographic_scope
                      ? [<tr key={`s${i}`}><td colSpan={4} className="pt-2 text-xs text-muted">{e.geographic_scope}</td></tr>, row] : [row];
                  })}</tbody></table></div>)}</div>
            </>);
          })()}
        </PanelBody>
      </Panel>
    </div>
  );
}

// bounded skill scores drawn as bars; raw counts and areas are not bars
const SCORE_KEYS = ["iou", "f1", "precision", "recall", "far", "coverage", "pod", "csi"] as const;

export function ModelPerformance() {
  const ex = useAether<{ experiments: any[] }>("v1/earth-ai/experiments");
  const mods = useAether<{ models: any[] }>("v1/earth-ai/models");
  const evaluated = (mods.data?.models ?? []).filter((m) => m.validation_metrics && Object.keys(m.validation_metrics).length);
  return (
    <div className="space-y-4">
      <Panel>
        <PanelHeader title="Real-data evaluations" meta="Only evaluations against independent real data appear here. Synthetic software tests are not performance evidence." />
        <PanelBody className="space-y-3 text-xs">
          {!evaluated.length ? <p className="text-muted">No real-data evaluation recorded yet.</p> : evaluated.map((m) => {
            const metrics = Object.entries(m.validation_metrics).filter(([k]) => k !== "note");
            return (<div key={m.model_id} className="rounded border border-line p-2">
              <div className="flex items-center justify-between"><span className="font-mono">{m.model_id}</span><Badge tone={MODEL_STATUS_TONE[m.status] ?? "neutral"}>{MODEL_STATUS_LABEL[m.status]}</Badge></div>
              {metrics.map(([scope, vals]: [string, any]) => (<div key={scope} className="mt-1"><div className="text-muted">{scope.replace(/_/g, " ")}
                {typeof vals?.n_chips === "number" && ` — ${vals.n_chips} chips scored, ${vals.abstained_chips ?? 0} abstained`}{typeof vals?.selected === "string" && `: ${vals.selected} (${vals.criterion})`}</div>
                {SCORE_KEYS.filter((k) => typeof vals?.[k] === "number").map((k) => { const v = vals[k] as number; const ci = k === "iou" ? vals.iou_95ci_chip_bootstrap : null; return (
                  <div key={k} className="flex items-center gap-2"><span className="w-20">{k}</span><div className="h-2 flex-1 rounded bg-surface-2"><div className="h-2 rounded bg-accent" style={{ width: `${Math.max(0, Math.min(1, v)) * 100}%` }} /></div>
                    <span className="w-32 text-right font-mono">{v.toFixed(3)}{Array.isArray(ci) && ci.length === 2 ? ` [${Number(ci[0]).toFixed(2)}–${Number(ci[1]).toFixed(2)}]` : ""}</span></div>); })}</div>))}
              {m.validation_metrics.note && <p className="mt-1 text-warn">{m.validation_metrics.note}</p>}
            </div>);
          })}
        </PanelBody>
      </Panel>
      <Panel>
        <PanelHeader title="Experiment runs" meta="Reproducible runs (config, seed, hardware, timings) stored under experiments/runs." />
        <PanelBody className="text-xs">
          {ex.error ? <Unavailable message={ex.error} /> : (
            <table className="w-full"><thead className="text-left text-muted"><tr><th>Run</th><th>Engine</th><th>Data</th><th>Status</th><th>Peak RSS</th></tr></thead>
              <tbody>{(ex.data?.experiments ?? []).map((e) => <tr key={e.id} className="border-t border-line"><td className="font-mono">{e.name}</td><td>{e.engine}</td>
                <td>{e.real_data ? "real" : "synthetic"}</td><td>{e.status}</td><td className="font-mono">{Math.max(0, ...Object.values(e.resources ?? {}).map((r: any) => r.peak_rss_mb_process ?? 0)).toFixed(0)} MB</td></tr>)}</tbody></table>)}
          <p className="mt-2 text-muted">Pending: the ATM-001 post-processing experiment (runs in the “Scientific demonstrations (live data)” GitHub workflow); its results are added here when committed.</p>
        </PanelBody>
      </Panel>
    </div>
  );
}

export function HistoricalEventExplorer() {
  const cs = useAether<{ case_studies: any[]; rule: string }>("v1/earth-ai/case-studies");
  const ev = useAether<{ items: any[] }>("v1/earth-ai/hazard-events?limit=100");
  const link = (c: any) => {
    const bbox = c.region.join(",");
    if (c.hazard === "flood") return `/earth/flood-intelligence?bbox=${bbox}&event_date=${c.dates[0]}`;
    if (c.hazard === "tropical_cyclone") return `/earth/cyclone-intelligence?season=${c.dates[0].slice(0, 4)}&name=${encodeURIComponent(c.name.split(" ")[1] ?? "")}`;
    return "/earth/heatwave-intelligence";
  };
  return (
    <div className="space-y-4">
      <Panel>
        <PanelHeader title="Historical case studies" meta={cs.data?.rule} />
        <PanelBody className="grid gap-3 text-xs md:grid-cols-2">
          {(cs.data?.case_studies ?? []).map((c) => (
            <div key={c.id} className="rounded border border-line p-3">
              <div className="text-sm font-medium">{c.name}</div>
              <div className="text-muted">{c.hazard.replace(/_/g, " ")} · {c.dates.join(" → ")}</div>
              <ul className="mt-1 list-inside list-disc">{Object.entries(c.data_availability).map(([k, v]) => <li key={k}><span className="text-muted">{k}:</span> {String(v)}</li>)}</ul>
              <div className="mt-1">Status: {c.status}</div>{c.notes && <div className="text-muted">{c.notes}</div>}
              <Link className="mt-1 inline-block text-accent underline" href={link(c)}>Load in engine</Link>
            </div>))}
        </PanelBody>
      </Panel>
      <HazardEventList q={ev} title="Your organisation's stored hazard results" />
    </div>
  );
}
