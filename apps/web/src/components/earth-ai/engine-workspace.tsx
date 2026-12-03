"use client";
 
import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Warnings, Unavailable } from "@/components/data/indicators";
import { postAether, useAether } from "@/lib/science";
import { buildRequest, ENGINES, EXPOSURE_TONE, MODEL_STATUS_LABEL, MODEL_STATUS_TONE, type EngineKey, type JobEnvelope } from "@/lib/earth-ai";
import type { AssetRow, GeoJSONGeometry } from "@/lib/infrastructure";
import type { MapFeature } from "@/components/infrastructure/asset-map";

const GeometryPicker = dynamic(() => import("@/components/infrastructure/geometry-picker"), { ssr: false });
const AssetMap = dynamic(() => import("@/components/infrastructure/asset-map"), { ssr: false });
const SELECT = "h-8 w-full rounded-[var(--radius-md)] border border-line-strong bg-surface px-2 text-xs";
const TERMINAL = ["completed", "failed", "cancelled"];

export interface Org { id: string; name: string }

/** Generic Earth AI analysis workflow: region → datasets/model → parameters → submit → monitor → inspect → exposure → save/export. */
export function EngineWorkspace({ engines, organisations, initial }: { engines: EngineKey[]; organisations: Org[]; initial?: { engine?: EngineKey; bbox?: number[]; values?: Record<string, string> } }) {
  const [engine, setEngine] = useState<EngineKey>(initial?.engine && engines.includes(initial.engine) ? initial.engine : engines[0]);
  const spec = ENGINES[engine];
  const [org, setOrg] = useState(organisations[0]?.id ?? "");
  const [region, setRegion] = useState<{ bbox?: number[]; point?: [number, number]; assetId?: string }>({ bbox: initial?.bbox });
  const [values, setValues] = useState<Record<string, string>>(initial?.values ?? {});
  const [title, setTitle] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const models = useAether<{ models: any[] }>("v1/earth-ai/models");
  const assets = useAether<{ items: AssetRow[] }>(spec.region === "asset_or_point" ? "v1/infrastructure/assets?limit=200&status=active" : null);
  const job = useAether<JobEnvelope>(jobId ? `v1/analyses/${jobId}` : null);
  const status = job.data?.job.status;
  useEffect(() => {
    if (!jobId || (status && TERMINAL.includes(status))) return;
    const t = setTimeout(job.reload, 2000);
    return () => clearTimeout(t);
  }, [jobId, status, job.reload, job.data]);
  const switchEngine = (k: EngineKey) => { setEngine(k); setJobId(null); setErr(null); };

  const engineModels = useMemo(() => (models.data?.models ?? []).filter((m: any) => spec.models.includes(m.model_id)), [models.data, spec.models]);
  const canRun = organisations.length > 0;

  async function run() {
    setErr(null);
    const b = buildRequest(spec, values, region);
    if (b.error) return setErr(b.error);
    const r = await postAether<{ job: { id: string } }>("v1/earth-ai/analyses", { organisation_id: org, title: title || spec.title, request: b.request });
    if (!r.ok) return setErr(r.error);
    setJobId(r.data!.job.id);
  }
  async function cancel() {
    if (!jobId) return;
    const r = await postAether(`v1/earth-ai/analyses/${jobId}/cancel`, {});
    if (!r.ok) setErr(r.error);
    job.reload();
  }
  async function saveConfig() {
    const b = buildRequest(spec, values, region);
    if (b.error) return setErr(b.error);
    const name = title || `${spec.title} ${new Date().toISOString().slice(0, 16)}`;
    const r = await postAether("v1/earth-ai/configurations", { organisation_id: org, name, engine: spec.key, config: b.request });
    setSaved(r.ok ? `Saved configuration “${name}”.` : r.error);
  }

  const result = job.data?.results?.[0]?.result as any;
  return (
    <div className="grid gap-4 xl:grid-cols-[380px_1fr]">
      <Panel>
        <PanelHeader title="1 · Configure" meta={<span className="font-mono text-[11px]">{spec.engineId}</span>} />
        <PanelBody className="space-y-3 text-xs">
          {engines.length > 1 && (
            <label className="block space-y-1"><span className="text-muted">Hazard / engine</span>
              <select className={SELECT} value={engine} onChange={(e) => switchEngine(e.target.value as EngineKey)} aria-label="Engine">
                {engines.map((k) => <option key={k} value={k}>{ENGINES[k].title}</option>)}
              </select></label>)}
          <p className="rounded border border-line bg-surface-2 p-2 leading-relaxed text-muted">{spec.note}</p>
          {organisations.length > 1 && (
            <label className="block space-y-1"><span className="text-muted">Organisation</span>
              <select className={SELECT} value={org} onChange={(e) => setOrg(e.target.value)}>{organisations.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</select></label>)}
          {spec.region !== "none" && (
            <div className="space-y-1">
              <div className="text-muted">Region {spec.maxAreaDeg2 ? `(≤ ${spec.maxAreaDeg2} deg²)` : ""}</div>
              {spec.region === "asset_or_point" && (
                <select className={SELECT} value={region.assetId ?? ""} onChange={(e) => setRegion({ ...region, assetId: e.target.value || undefined })} aria-label="Asset">
                  <option value="">— custom point —</option>
                  {(assets.data?.items ?? []).filter((a) => a.domain === "terrestrial").map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                </select>)}
              {!(spec.region === "asset_or_point" && region.assetId) && (
                <GeometryPicker key={`${engine}-${spec.region}`} modes={spec.region === "bbox" ? ["bbox"] : ["point"]}
                  onChange={(g) => {
                    if (g.bbox) setRegion({ bbox: g.bbox });
                    else if (g.geometry?.type === "Point") setRegion({ point: g.geometry.coordinates as [number, number] });
                  }} />)}
              {region.bbox && <div className="font-mono text-[11px] text-muted">bbox {region.bbox.map((x) => x.toFixed(3)).join(", ")}</div>}
            </div>)}
          <div className="space-y-1">
            <div className="text-muted">Datasets</div>
            <ul className="list-inside list-disc text-[11px]">{spec.datasets.map((d) => <li key={d}>{d}</li>)}</ul>
          </div>
          {spec.models.length > 0 && (
            <div className="space-y-1"><div className="text-muted">Models (registry status)</div>
              {engineModels.length ? engineModels.map((m: any) => (
                <div key={m.model_id} className="flex items-center justify-between gap-2"><span className="font-mono text-[11px]">{m.model_id}@{m.version}</span>
                  <Badge tone={MODEL_STATUS_TONE[m.status] ?? "neutral"}>{MODEL_STATUS_LABEL[m.status] ?? m.status}</Badge></div>))
                : <div className="text-[11px] text-muted">{models.loading ? "Loading…" : "Registry unavailable"}</div>}
            </div>)}
          {spec.fields.map((f) => (
            <label key={f.key} className="block space-y-1"><span className="text-muted">{f.label}</span>
              {f.kind === "select"
                ? <select className={SELECT} value={values[f.key] ?? String(f.default ?? "")} onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}>
                    {f.options!.map((o) => <option key={o}>{o}</option>)}</select>
                : <Input type={f.kind === "datetime" ? "datetime-local" : f.kind === "number" ? "number" : f.kind} step={f.step} min={f.min} max={f.max}
                    value={values[f.key] ?? (f.default !== undefined ? String(f.default) : "")} onChange={(e) => setValues({ ...values, [f.key]: e.target.value })} />}
              {f.help && <span className="block text-[10px] text-muted">{f.help}</span>}
            </label>))}
          <label className="block space-y-1"><span className="text-muted">Title (optional)</span><Input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} /></label>
          {err && <p role="alert" className="text-alert">{err}</p>}
          {canRun ? (
            <div className="flex flex-wrap gap-2">
              <Button size="sm" onClick={run} disabled={!!jobId && !TERMINAL.includes(status ?? "")}>Run analysis</Button>
              <Button size="sm" variant="secondary" onClick={saveConfig}>Save configuration</Button>
            </div>) : <p className="text-muted">Your role is read-only: analysts and administrators can run analyses.</p>}
          {saved && <p className="text-muted">{saved}</p>}
        </PanelBody>
      </Panel>
      <div className="space-y-4">
        <Panel>
          <PanelHeader title="2 · Execution" meta={jobId ? <span className="font-mono text-[11px]">{jobId.slice(0, 8)}</span> : null}
            actions={jobId && status && !TERMINAL.includes(status) ? <Button size="sm" variant="secondary" onClick={cancel}>Cancel</Button> : null} />
          <PanelBody className="text-xs">
            {!jobId ? <p className="text-muted">No analysis submitted in this session. Jobs run on the API with bounded area, memory and time.</p> : (
              <div className="flex flex-wrap items-center gap-3">
                <Badge tone={status === "completed" ? "ok" : status === "failed" ? "alert" : status === "cancelled" ? "neutral" : "accent"}>{status ?? "submitting"}</Badge>
                {job.data?.job.error?.message && <span className="text-alert">{job.data.job.error.message}</span>}
              </div>)}
          </PanelBody>
        </Panel>
        {result && <ResultView result={result} jobId={jobId!} hazard={spec.hazardType} />}
      </div>
    </div>
  );
}

function ResultView({ result, jobId, hazard }: { result: any; jobId: string; hazard: string }) {
  const [opacity, setOpacity] = useState(0.8);
  if (result.status && !["ok"].includes(result.status)) {
    return (<Panel><PanelHeader title="3 · Result" meta={<Badge tone="warn">{result.status}</Badge>} />
      <PanelBody className="space-y-2 text-xs"><p>{result.reason ?? result.message ?? "No result was produced."}</p>
        {result.explanation && <Explanation e={result.explanation} />}</PanelBody></Panel>);
  }
  const features: MapFeature[] = [];
  for (const [i, f] of (result.polygons?.features ?? []).slice(0, 400).entries()) features.push({ id: `h${i}`, name: f.properties?.class ?? hazard, geometry: f.geometry as GeoJSONGeometry, tone: "alert" });
  for (const t of result.tracks ?? []) if (t.points?.length > 1) features.push({ id: t.sid, name: `${t.name} ${t.season}`, tone: "warn",
    geometry: { type: "LineString", coordinates: t.points.map((p: any) => [p.lon, p.lat]) } });
  const exposure: any[] = result.exposure ?? (result.forecast_exposure ? [result.forecast_exposure] : result.asset_proximity ?? []);
  const png = (result.files ?? []).find((f: string) => f.endsWith(".png"));
  return (
    <>
      <Panel>
        <PanelHeader title="3 · Scientific result" meta={<span className="font-mono text-[11px]">{result.engine?.id} v{result.engine?.version}</span>} />
        <PanelBody className="space-y-3 text-xs">
          <dl className="grid gap-x-4 gap-y-1 sm:grid-cols-2">
            {result.method && <><dt className="text-muted">Method</dt><dd>{result.method}</dd></>}
            {result.observed_at && <><dt className="text-muted">Observation time (UTC)</dt><dd className="font-mono">{result.observed_at}</dd></>}
            {result.retrieved_at && <><dt className="text-muted">Forecast retrieved (UTC)</dt><dd className="font-mono">{result.retrieved_at}</dd></>}
            {result.issue_time_basis && <><dt className="text-muted">Issue-time basis</dt><dd>{result.issue_time_basis}</dd></>}
            {result.threshold_db != null && <><dt className="text-muted">Threshold</dt><dd className="font-mono">{Number(result.threshold_db).toFixed(2)} dB</dd></>}
            {result.category && <><dt className="text-muted">Category</dt><dd>{String(result.category).replace(/_/g, " ")}</dd></>}
            {result.hazard_type && <><dt className="text-muted">Classification</dt><dd>{String(result.hazard_type).replace(/_/g, " ")}</dd></>}
            {result.coarsest_effective_resolution_m && <><dt className="text-muted">Coarsest effective resolution</dt><dd>{result.coarsest_effective_resolution_m} m</dd></>}
          </dl>
          {result.areas && <AreaTable areas={result.areas} />}
          {result.indicators && <IndicatorSummary ind={result.indicators} />}
          {result.days && Array.isArray(result.days) && result.imd_runs && <HeatTable days={result.days} />}
          {result.spi && <IndexTable months={result.months} spi={result.spi} spei={result.spei} />}
          {result.fire_weather && <FwiTable fw={result.fire_weather} det={result.detections} />}
          {result.audit && <pre className="max-h-56 overflow-auto rounded bg-surface-2 p-2 text-[10px]">{JSON.stringify(result.audit, null, 1)}</pre>}
          {result.days && result.category === "forecast_hazard_context" && <pre className="max-h-56 overflow-auto rounded bg-surface-2 p-2 text-[10px]">{JSON.stringify(result.days.slice(0, 15), null, 1)}</pre>}
          <div className="rounded border border-line p-2"><div className="mb-1 font-medium">Uncertainty</div><p>{typeof result.uncertainty === "string" ? result.uncertainty : result.uncertainty?.note ?? JSON.stringify(result.uncertainty ?? "No calibrated uncertainty available.")}</p></div>
          <Warnings items={(result.limitations ?? []) as string[]} />
          <div className="flex flex-wrap gap-2">
            {result.hazard_event_id && <>
              <a className="text-accent underline" href={`/api/aether/v1/earth-ai/hazard-events/${result.hazard_event_id}/export?format=geojson`}>Export GeoJSON</a>
              <a className="text-accent underline" href={`/api/aether/v1/earth-ai/hazard-events/${result.hazard_event_id}/export?format=csv`}>Export CSV</a></>}
            {(result.files ?? []).map((f: string) => <a key={f} className="text-accent underline" href={`/api/aether/v1/analyses/${jobId}/files/${f}`}>{f}</a>)}
            <a className="text-accent underline" href={`/api/aether/v1/analyses/${jobId}/download`}>Full result (JSON)</a>
          </div>
        </PanelBody>
      </Panel>
      {(features.length > 0 || png) && (
        <Panel>
          <PanelHeader title="Hazard map" meta="Geometries are drawn at the resolution of the source data; do not zoom beyond it." />
          <PanelBody className="space-y-3">
            {features.length > 0 && <AssetMap features={features} height={340} />}
            {png && (<div className="space-y-2 text-xs">
              <div className="flex items-center gap-3"><span className="text-muted">Raster layer opacity</span>
                <input type="range" min={0} max={1} step={0.05} value={opacity} onChange={(e) => setOpacity(Number(e.target.value))} aria-label="Layer opacity" /></div>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={`/api/aether/v1/analyses/${jobId}/files/${png}`} alt="Classified raster" style={{ opacity }} className="max-h-80 rounded border border-line bg-[repeating-conic-gradient(#1e293b_0_25%,#0f172a_0_50%)] bg-[length:16px_16px]" />
              <Legend hazard={hazard} bounds={result.bounds_lonlat} />
            </div>)}
          </PanelBody>
        </Panel>)}
      <Panel>
        <PanelHeader title="4 · Infrastructure exposure" meta="Exposure is not damage" />
        <PanelBody className="text-xs">
          {exposure.length === 0 ? <p className="text-muted">No registered asset of your organisation lies in or near the analysed area.</p> : (
            <table className="w-full"><thead className="text-left text-muted"><tr><th>Asset</th><th>Status</th><th>Distance / overlap</th><th>Arrival</th></tr></thead>
              <tbody>{exposure.map((e: any, i: number) => {
                const st = e.status ?? e.overall ?? (e.closest_approach_km != null ? "proximity" : "—");
                return (<tr key={i} className="border-t border-line"><td className="py-1">{e.asset_name}</td>
                  <td><Badge tone={EXPOSURE_TONE[st] ?? "neutral"}>{String(st).replace(/_/g, " ")}</Badge></td>
                  <td className="font-mono">{e.overlap?.overlap_fraction != null ? `${(e.overlap.overlap_fraction * 100).toFixed(1)} % overlap` : e.distance_m != null ? `${(e.distance_m / 1000).toFixed(2)} km` : e.closest_approach_km != null ? `${e.closest_approach_km} km (closest approach)` : e.count_within_radius != null ? `${e.count_within_radius} within radius` : ""}</td>
                  <td className="font-mono">{e.potential_arrival_time ?? e.closest_time ?? ""}</td></tr>);
              })}</tbody></table>)}
        </PanelBody>
      </Panel>
      {result.explanation && <Panel><PanelHeader title="Explanation" meta={result.explanation.generated_by} /><PanelBody><Explanation e={result.explanation} /></PanelBody></Panel>}
      {result.provenance && <Panel><PanelHeader title="Data provenance" /><PanelBody><pre className="max-h-64 overflow-auto text-[10px]">{JSON.stringify(result.provenance, null, 1)}</pre></PanelBody></Panel>}
    </>
  );
}

function Explanation({ e }: { e: any }) {
  return (<dl className="grid gap-1 text-xs sm:grid-cols-[180px_1fr]">{Object.entries(e.sections ?? {}).map(([k, v]) => (
    <div key={k} className="contents"><dt className="text-muted">{k.replace(/_/g, " ")}</dt><dd>{Array.isArray(v) ? v.join("; ") : typeof v === "string" ? v : JSON.stringify(v)}</dd></div>))}</dl>);
}

function Legend({ hazard, bounds }: { hazard: string; bounds?: number[] }) {
  const flood = hazard === "flood";
  return (<div className="flex flex-wrap items-center gap-3 text-[11px] text-muted">
    {flood ? <>
      <span><i className="mr-1 inline-block h-2 w-3 bg-red-600" />flood (new water)</span><span><i className="mr-1 inline-block h-2 w-3 bg-blue-600" />permanent / reference water</span>
      <span><i className="mr-1 inline-block h-2 w-3 bg-sky-500" />water, permanence unknown</span><span><i className="mr-1 inline-block h-2 w-3 bg-slate-500" />excluded / no data</span></>
      : <span>Colour scale: low → high (see engine documentation for units)</span>}
    {bounds && <span className="font-mono">extent {bounds.map((b) => b.toFixed(3)).join(", ")}</span>}
  </div>);
}

function AreaTable({ areas }: { areas: Record<string, { pixels: number; area_km2: number }> }) {
  return (<table className="w-full"><thead className="text-left text-muted"><tr><th>Class</th><th>Pixels</th><th>Area (km²)</th></tr></thead>
    <tbody>{Object.entries(areas).map(([k, v]) => <tr key={k} className="border-t border-line"><td>{k}</td><td className="font-mono">{v.pixels}</td><td className="font-mono">{v.area_km2}</td></tr>)}</tbody></table>);
}

function IndicatorSummary({ ind }: { ind: any }) {
  const rows = (ind.rows ?? []).filter((_: any, i: number) => i % 3 === 0).slice(0, 40);
  return (<div className="space-y-1"><div className="font-medium">Environment indicators (every 3 h)</div>
    <p className="text-muted">{ind.interpretation}</p>
    <div className="max-h-64 overflow-auto"><table className="w-full font-mono text-[10px]"><thead className="text-left text-muted"><tr><th>Valid (UTC)</th><th>Lead h</th><th>CAPE</th><th>CIN</th><th>Shear</th><th>Δp 3 h</th><th>Screen</th></tr></thead>
      <tbody>{rows.map((r: any) => <tr key={r.time}><td>{r.time.slice(5, 16)}</td><td>{r.lead_h}</td><td>{r.cape_j_kg ?? "–"}</td><td>{r.cin_j_kg ?? "–"}</td><td>{r.shear_0_500hpa_m_s ?? "–"}</td>
        <td>{r.pressure_tendency_3h_hpa ?? "–"}</td><td>{r.convective_environment_screen == null ? "n/a" : r.convective_environment_screen ? "flag" : "–"}</td></tr>)}</tbody></table></div>
    {ind.daily_rain?.length > 0 && <p>Daily rain: {ind.daily_rain.map((d: any) => `${d.date} ${d.total_mm} mm${d.imd_category ? ` (${d.imd_category})` : d.complete_day ? "" : " (partial)"}`).join(" · ")}</p>}</div>);
}

function HeatTable({ days }: { days: any[] }) {
  return (<div className="max-h-64 overflow-auto"><table className="w-full font-mono text-[10px]"><thead className="text-left text-muted"><tr><th>Date</th><th>Kind</th><th>Tmax</th><th>Normal</th><th>P90</th><th>IMD</th></tr></thead>
    <tbody>{days.map((d) => <tr key={d.date}><td>{d.date}</td><td>{d.kind === "forecast" ? `fc +${d.lead_days}d` : "obs/analysis"}</td><td>{d.tmax_c ?? "–"}</td><td>{d.normal_c ?? "–"}</td><td>{d.p90_c ?? "–"}</td>
      <td>{d.imd?.class ?? d.imd?.status ?? "–"}</td></tr>)}</tbody></table></div>);
}

function IndexTable({ months, spi, spei }: { months: string[]; spi: any; spei: any }) {
  if (spi.status !== "ok") return <Unavailable title="SPI not computed" message={spi.reason} />;
  return (<div className="max-h-64 overflow-auto"><table className="w-full font-mono text-[10px]"><thead className="text-left text-muted"><tr><th>Month</th><th>{spi.index}</th><th>Category</th><th>{spei?.index ?? "SPEI"}</th></tr></thead>
    <tbody>{months.map((m, i) => <tr key={m}><td>{m}</td><td>{spi.values[i] ?? "–"}</td><td>{spi.categories[i] ?? "–"}</td><td>{spei?.values?.[i] ?? "–"}</td></tr>)}</tbody></table></div>);
}

function FwiTable({ fw, det }: { fw: any; det: any }) {
  const d = (fw.days ?? []).slice(-10);
  return (<div className="space-y-1">
    <p>{det?.status === "unavailable" ? `Detections: ${det.reason}` : `Detections: ${det?.count ?? 0} · clusters ${det?.clusters?.length ?? 0} · tracked events ${det?.events?.length ?? 0}`}</p>
    <table className="w-full font-mono text-[10px]"><thead className="text-left text-muted"><tr><th>Date</th><th>FFMC</th><th>DMC</th><th>DC</th><th>ISI</th><th>BUI</th><th>FWI</th></tr></thead>
      <tbody>{d.map((r: any) => <tr key={r.date}><td>{r.date}</td>{r.status === "ok" ? <><td>{r.ffmc}</td><td>{r.dmc}</td><td>{r.dc}</td><td>{r.isi}</td><td>{r.bui}</td><td>{r.fwi}</td></> : <td colSpan={6}>{r.reason}</td>}</tr>)}</tbody></table>
    <p className="text-muted">{fw.interpretation}</p></div>);
}
