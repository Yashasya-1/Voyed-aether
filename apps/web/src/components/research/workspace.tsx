"use client";
import { useEffect, useState } from "react";
import { Bookmark, BookmarkCheck, Download, Loader2 } from "lucide-react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { SeriesChart } from "@/components/data/series-chart";
import { INDIA_PRESETS } from "@/components/earth/atmosphere-explorer";
import { postAether, useAether, VARIABLE_LABEL } from "@/lib/science";
import { formatUtc } from "@/lib/utils";

type JobType = "atmospheric_point" | "space_weather_history" | "sentinel2_indices";
interface Job { id: string; job_type: JobType; title: string | null; saved: boolean; status: string; queued_at: string; finished_at: string | null; error: { message?: string } | null }
const TONE: Record<string, "ok" | "accent" | "neutral" | "alert"> = { completed: "ok", processing: "accent", queued: "neutral", failed: "alert", cancelled: "neutral" };
const ENV_VARS = ["air_temperature_2m_max", "precipitation", "wind_speed_10m_max", "surface_pressure", "air_temperature_2m", "air_temperature_2m_min", "relative_humidity_2m"];
export const TYPE_LABEL: Record<JobType, string> = { atmospheric_point: "Environmental anomaly analysis (AETHER-ENV-001)", space_weather_history: "Historical space weather (AETHER-SW-001)",
  sentinel2_indices: "Sentinel-2 NDVI / NDWI" };

export function Workspace({ organisationId }: { organisationId: string }) {
  const [type, setType] = useState<JobType>("atmospheric_point");
  const [msg, setMsg] = useState<{ tone: "error" | "ok"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const list = useAether<{ items: Job[] }>("v1/analyses?limit=25");
  const active = (list.data?.items ?? []).some((j) => j.status === "queued" || j.status === "processing");
  useEffect(() => { if (!active) return; const t = setInterval(list.reload, 3000); return () => clearInterval(t); }, [active, list.reload]);

  async function submit(request: Record<string, unknown>, title: string) {
    setBusy(true); setMsg(null);
    const r = await postAether<{ job: Job }>("v1/analyses", { organisation_id: organisationId, title: title || null, request });
    setBusy(false);
    if (!r.ok) { setMsg({ tone: "error", text: r.error ?? "Submission failed" }); return; }
    setMsg({ tone: "ok", text: "Queued. Results appear below when processing completes." });
    setSelected(r.data!.job.id);
    list.reload();
  }

  return (
    <div className="grid gap-3 xl:grid-cols-[380px_minmax(0,1fr)]">
      <div className="space-y-3">
        <Panel>
          <PanelHeader title="New analysis" />
          <PanelBody className="space-y-3">
            <div className="space-y-1"><Label htmlFor="type">Analysis</Label>
              <select id="type" value={type} onChange={(e) => setType(e.target.value as JobType)} className="h-9 w-full rounded-[var(--radius-md)] border border-line-strong bg-surface px-2 text-sm">
                {Object.entries(TYPE_LABEL).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
            {type === "atmospheric_point" && <AtmosForm busy={busy} onSubmit={submit} />}
            {type === "space_weather_history" && <SwForm busy={busy} onSubmit={submit} />}
            {type === "sentinel2_indices" && <S2Form busy={busy} onSubmit={submit} />}
            {msg && <p role={msg.tone === "error" ? "alert" : "status"} className={`text-xs ${msg.tone === "error" ? "text-alert" : "text-ok"}`}>{msg.text}</p>}
            <p className="text-[11px] text-faint">Requests are bounded (period, area, variables). Analyses run on demand on the API server; there is no continuous background monitoring.</p>
          </PanelBody>
        </Panel>
        <Panel>
          <PanelHeader title="Analyses" actions={list.loading ? <Loader2 className="size-3.5 animate-spin text-faint" /> : null} />
          <div className="max-h-[480px] overflow-auto">
            {!list.data ? <PanelBody><Unavailable message={list.error} /></PanelBody> : list.data.items.length === 0 ? <PanelBody><p className="text-xs text-faint">No analyses yet.</p></PanelBody> : (
              <ul>{list.data.items.map((j) => (
                <li key={j.id}><button onClick={() => setSelected(j.id)} className={`flex w-full items-center justify-between gap-2 border-b border-line px-3 py-2 text-left text-xs hover:bg-panel-2 ${selected === j.id ? "bg-panel-2" : ""}`}>
                  <span className="min-w-0"><span className="block truncate text-fg">{j.title || TYPE_LABEL[j.job_type]}</span><span className="text-faint">{formatUtc(j.queued_at)}</span></span>
                  <span className="flex shrink-0 items-center gap-1">{j.saved && <BookmarkCheck className="size-3.5 text-accent" />}<Badge tone={TONE[j.status]}>{j.status}</Badge></span>
                </button></li>
              ))}</ul>
            )}
          </div>
        </Panel>
      </div>
      {selected ? <JobView id={selected} onChange={list.reload} /> : <Panel><PanelBody><p className="text-sm text-muted">Submit an analysis or select one to inspect its results.</p></PanelBody></Panel>}
    </div>
  );
}

function Field({ id, label, ...props }: { id: string; label: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return <div className="space-y-1"><Label htmlFor={id}>{label}</Label><Input id={id} {...props} /></div>;
}

function AtmosForm({ busy, onSubmit }: { busy: boolean; onSubmit: (r: Record<string, unknown>, t: string) => void }) {
  const [p, setP] = useState({ name: "New Delhi", lat: "28.6139", lon: "77.209", start: "2024-05-01", end: "2024-06-15", r0: "1991", r1: "2020", title: "" });
  const [vars, setVars] = useState<string[]>(["air_temperature_2m_max", "precipitation", "wind_speed_10m_max", "surface_pressure"]);
  const set = (k: keyof typeof p) => (e: React.ChangeEvent<HTMLInputElement>) => setP({ ...p, [k]: e.target.value });
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-1">{INDIA_PRESETS.map((x) => <button key={x.name} type="button" onClick={() => setP({ ...p, name: x.name, lat: String(x.lat), lon: String(x.lon) })} className="rounded-[3px] border border-line-strong px-2 py-0.5 text-[11px] text-muted hover:text-fg">{x.name}</button>)}</div>
      <div className="grid grid-cols-2 gap-2"><Field id="a-lat" label="Latitude °" value={p.lat} onChange={set("lat")} /><Field id="a-lon" label="Longitude °" value={p.lon} onChange={set("lon")} />
        <Field id="a-start" label="From" type="date" value={p.start} onChange={set("start")} /><Field id="a-end" label="To" type="date" value={p.end} onChange={set("end")} />
        <Field id="a-r0" label="Reference from" value={p.r0} onChange={set("r0")} /><Field id="a-r1" label="Reference to" value={p.r1} onChange={set("r1")} /></div>
      <fieldset className="space-y-0.5"><legend className="text-xs text-muted">Variables (NASA POWER daily)</legend>{ENV_VARS.map((v) => (
        <label key={v} className="flex items-center gap-2 text-xs text-muted"><input type="checkbox" checked={vars.includes(v)} onChange={() => setVars((s) => s.includes(v) ? s.filter((x) => x !== v) : [...s, v].slice(0, 6))} className="accent-[var(--color-accent)]" />{VARIABLE_LABEL[v]}</label>
      ))}</fieldset>
      <Field id="a-title" label="Title (optional)" value={p.title} onChange={set("title")} />
      <Button className="w-full" disabled={busy || !vars.length} onClick={() => onSubmit({ type: "atmospheric_point", latitude: +p.lat, longitude: +p.lon, location_name: p.name,
        start: p.start, end: p.end, variables: vars, reference_start_year: +p.r0, reference_end_year: +p.r1 }, p.title)}>{busy ? "Submitting…" : "Run analysis"}</Button>
    </div>
  );
}

function SwForm({ busy, onSubmit }: { busy: boolean; onSubmit: (r: Record<string, unknown>, t: string) => void }) {
  const [s, setS] = useState("2024-05-09T00:00"); const [e, setE] = useState("2024-05-13T00:00"); const [title, setTitle] = useState("May 2024 geomagnetic storm");
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-2"><Field id="s-s" label="From (UTC)" type="datetime-local" value={s} onChange={(x) => setS(x.target.value)} /><Field id="s-e" label="To (UTC)" type="datetime-local" value={e} onChange={(x) => setE(x.target.value)} /></div>
      <Field id="s-title" label="Title" value={title} onChange={(x) => setTitle(x.target.value)} />
      <p className="text-[11px] text-faint">GFZ Kp (definitive where available) and WDC Kyoto Dst; ≤ 31 days.</p>
      <Button className="w-full" disabled={busy} onClick={() => onSubmit({ type: "space_weather_history", start: `${s}:00Z`, end: `${e}:00Z` }, title)}>{busy ? "Submitting…" : "Run analysis"}</Button>
    </div>
  );
}

function S2Form({ busy, onSubmit }: { busy: boolean; onSubmit: (r: Record<string, unknown>, t: string) => void }) {
  const [b, setB] = useState({ w: "79.93", s: "23.13", e: "80.03", n: "23.23" });
  const [start, setStart] = useState(() => new Date(Date.now() - 60 * 86400000).toISOString().slice(0, 10));
  const [end, setEnd] = useState(() => new Date().toISOString().slice(0, 10));
  const [title, setTitle] = useState("Jabalpur NDVI/NDWI");
  const area = (+b.e - +b.w) * (+b.n - +b.s);
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-2">{(["w", "s", "e", "n"] as const).map((k) => <Field key={k} id={`b-${k}`} label={{ w: "West °", s: "South °", e: "East °", n: "North °" }[k]} value={b[k]} onChange={(x) => setB({ ...b, [k]: x.target.value })} />)}
        <Field id="b-start" label="From" type="date" value={start} onChange={(x) => setStart(x.target.value)} /><Field id="b-end" label="To" type="date" value={end} onChange={(x) => setEnd(x.target.value)} /></div>
      <p className={`text-[11px] ${area > 0.04 ? "text-alert" : "text-faint"}`}>Area {area.toFixed(4)} deg² (limit 0.04 ≈ 20 × 20 km). Least-cloudy scene ≤ 20 % is used.</p>
      <Field id="b-title" label="Title" value={title} onChange={(x) => setTitle(x.target.value)} />
      <Button className="w-full" disabled={busy || area > 0.04 || area <= 0} onClick={() => onSubmit({ type: "sentinel2_indices", bbox: [+b.w, +b.s, +b.e, +b.n], start, end, max_cloud: 20 }, title)}>{busy ? "Submitting…" : "Run analysis"}</Button>
    </div>
  );
}

interface Detection { event_id: string; event_type: string; level: string | null; observation_period?: { start: string; end: string }; start?: string; end?: string;
  detection_methodology?: string; methodology?: string; threshold: Record<string, unknown>; supporting_measurements: Record<string, unknown>; source_datasets: string[];
  data_quality?: Record<string, unknown>; scientific_limitations?: string[]; limitations?: string[] }

function JobView({ id, onChange }: { id: string; onChange: () => void }) {
  const q = useAether<{ job: Job & { input_parameters: Record<string, unknown> }; results: { result: Record<string, unknown> }[] }>(`v1/analyses/${id}`);
  const running = q.data && ["queued", "processing"].includes(q.data.job.status);
  useEffect(() => { if (!running) return; const t = setInterval(q.reload, 3000); return () => clearInterval(t); }, [running, q.reload]);
  if (!q.data) return <Panel><PanelBody>{q.loading ? <p className="text-xs text-faint">Loading…</p> : <Unavailable message={q.error} />}</PanelBody></Panel>;
  const { job, results } = q.data;
  const r = results[0]?.result as Record<string, any> | undefined;
  async function toggleSave() { await postAether(`v1/analyses/${id}`, { saved: !job.saved }, "PATCH"); q.reload(); onChange(); }
  return (
    <Panel>
      <PanelHeader title={job.title || TYPE_LABEL[job.job_type]} meta={<Badge tone={TONE[job.status]}>{job.status}</Badge>}
        actions={<>
          {r && <a href={`/api/aether/v1/analyses/${id}/download?format=csv`} className="flex items-center gap-1 text-[11px] text-accent hover:underline"><Download className="size-3.5" />CSV</a>}
          {r && <a href={`/api/aether/v1/analyses/${id}/download?format=json`} className="flex items-center gap-1 text-[11px] text-accent hover:underline"><Download className="size-3.5" />JSON</a>}
          <button onClick={toggleSave} className="flex items-center gap-1 text-[11px] text-muted hover:text-fg">{job.saved ? <BookmarkCheck className="size-3.5 text-accent" /> : <Bookmark className="size-3.5" />}{job.saved ? "Saved" : "Save"}</button>
        </>} />
      <PanelBody className="space-y-4 text-xs">
        <p className="num text-faint">Job {id} · queued {formatUtc(job.queued_at)}{job.finished_at && ` · finished ${formatUtc(job.finished_at)}`}</p>
        {running && <p className="flex items-center gap-2 text-muted"><Loader2 className="size-3.5 animate-spin" />Processing — retrieving data and running the engine…</p>}
        {job.status === "failed" && <Unavailable title="Analysis failed" message={job.error?.message} />}
        {r && job.job_type === "atmospheric_point" && <AtmosResult r={r} />}
        {r && job.job_type === "space_weather_history" && <SwResult r={r} />}
        {r && job.job_type === "sentinel2_indices" && <S2Result r={r} id={id} />}
      </PanelBody>
    </Panel>
  );
}

function Detections({ items }: { items: Detection[] }) {
  if (!items?.length) return <p className="text-muted">No conditions met the engine&apos;s criteria in this period.</p>;
  return (
    <ul className="space-y-2">{items.map((d) => {
      const per = d.observation_period ?? { start: d.start!, end: d.end! };
      return (
        <li key={d.event_id} className="rounded-[3px] border border-line bg-surface p-2">
          <div className="flex flex-wrap items-center gap-1.5"><span className="text-fg">{d.event_type.replaceAll("_", " ")}</span>{d.level && <Badge tone="warn">{d.level}</Badge>}
            <span className="num text-faint">{per.start.slice(0, 16)} → {per.end.slice(0, 16)}</span></div>
          <p className="mt-1 text-faint">{d.detection_methodology ?? d.methodology}</p>
          <details className="mt-1"><summary className="cursor-pointer text-faint">Evidence, thresholds, quality, limitations</summary>
            <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap text-[10.5px] text-muted">{JSON.stringify({ threshold: d.threshold, measurements: d.supporting_measurements,
              sources: d.source_datasets, data_quality: d.data_quality, limitations: d.scientific_limitations ?? d.limitations }, null, 1)}</pre></details>
          <p className="mt-1 font-mono text-[10px] text-faint">{d.event_id}</p>
        </li>
      );
    })}</ul>
  );
}

export function AtmosResult({ r }: { r: Record<string, any> }) {
  return (
    <>
      <section><h3 className="label-caps mb-1">Detections — conditions requiring further investigation</h3><Detections items={r.detections} />
        {r.abstentions?.map((a: any) => <p key={a.event_type} className="mt-1 text-warn">{a.event_type}: {a.message}</p>)}</section>
      <section className="space-y-3"><h3 className="label-caps">Series & statistics</h3>{Object.entries(r.series ?? {}).map(([v, points]: [string, any]) => {
        const s = r.statistics?.[v];
        return (
          <div key={v}>
            <div className="text-muted">{VARIABLE_LABEL[v] ?? v}{s && <span className="num text-faint"> · min {s.min?.toFixed(1)} · mean {s.mean?.toFixed(1)} · median {s.median?.toFixed(1)} · max {s.max?.toFixed(1)} · σ {s.std?.toFixed(2)} · p95 {s.percentiles?.p95?.toFixed(1)} · missing {s.missing_pct}%</span>}</div>
            <SeriesChart series={[{ name: v, points }]} unit="" height={120} ariaLabel={`${v} daily series`} />
          </div>
        );
      })}</section>
      {Object.keys(r.trends ?? {}).length > 0 && <section><h3 className="label-caps mb-1">Long-term trend (reference period)</h3><ul className="space-y-0.5 text-muted">{Object.entries(r.trends).map(([v, t]: [string, any]) =>
        <li key={v}>{VARIABLE_LABEL[v] ?? v}: {t.status === "ok" ? <span className="num">{t.slope_per_decade.toFixed(3)} per decade (95% CI {t.slope_ci95.map((x: number) => x.toFixed(3)).join(" to ")}), p = {t.p_value.toFixed(3)}, {t.years_used} years</span> : `insufficient data (${t.n} complete years)`}</li>)}</ul></section>}
      <Provenance p={r.provenance} notes={[...(r.notes ?? []), ...(r.warnings ?? [])]} missing={r.missing_variables} />
    </>
  );
}

export function SwResult({ r }: { r: Record<string, any> }) {
  return (
    <>
      <section><h3 className="label-caps mb-1">Classifications</h3><Detections items={r.detections} /></section>
      {r.dst_summary && <p className="text-muted">Minimum Dst <span className="num text-fg">{r.dst_summary.min_dst_nT} nT</span> (hour starting {formatUtc(r.dst_summary.min_hour_start)}) — {r.dst_summary.category}; {r.dst_summary.index_status} WDC Kyoto values.</p>}
      <SeriesChart series={[{ name: "Kp", points: r.series?.kp_index ?? [] }]} unit="Kp" height={150} yMin={0} yMax={9} thresholds={[{ value: 5, label: "G1" }, { value: 9, label: "G5", color: "#e0614f" }]} ariaLabel="Historical Kp" />
      {(r.series?.dst_index ?? []).length > 0 && <SeriesChart series={[{ name: "Dst", points: r.series.dst_index, color: "#a48be0" }]} unit="nT" height={150} thresholds={[{ value: -100, label: "intense (−100 nT)", color: "#e0614f" }]} ariaLabel="Historical Dst" />}
      <Provenance p={r.provenance} notes={r.notes} />
    </>
  );
}

export function S2Result({ r, id }: { r: Record<string, any>; id: string }) {
  if (r.status === "no_scene") return <p className="text-warn">{r.message}</p>;
  return (
    <>
      <p className="text-muted">Scene {r.item_id} · acquired {formatUtc(r.datetime)} · scene cloud {r.cloud_cover_scene_pct?.toFixed?.(1)}% · native {r.native_crs} at {r.native_resolution_m} m</p>
      <div className="grid gap-3 md:grid-cols-2">{(["ndvi", "ndwi"] as const).map((k) => {
        const x = r.results?.[k];
        return x && (
          <figure key={k} className="space-y-1">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={`/api/aether/v1/analyses/${id}/files/${x.png}`} alt={`${k.toUpperCase()} map of the selected area`} className="w-full rounded-[3px] border border-line bg-black" />
            <figcaption className="text-faint">{k.toUpperCase()} — {r.definitions?.[k]} · mean {x.stats.mean?.toFixed(3)}, median {x.stats.median?.toFixed(3)}, masked/missing {x.stats.missing_pct}%
              · <a className="text-accent hover:underline" href={`/api/aether/v1/analyses/${id}/files/${x.geotiff}`}>GeoTIFF (EPSG:4326)</a></figcaption>
          </figure>
        );
      })}</div>
      {r.quality?.scl_class_pct && <p className="text-faint">Scene classification in window: {Object.entries(r.quality.scl_class_pct).map(([k, v]) => `${k} ${v}%`).join(" · ")}</p>}
      <Provenance p={r.provenance} notes={r.limitations} />
    </>
  );
}

function Provenance({ p, notes, missing }: { p: any; notes?: string[]; missing?: string[] }) {
  return (
    <section className="space-y-1 border-t border-line pt-2 text-[11px] text-faint">
      {missing?.length ? <p className="text-warn">Not provided by the source (not estimated): {missing.join(", ")}</p> : null}
      <details><summary className="cursor-pointer">Provenance</summary><pre className="mt-1 whitespace-pre-wrap">{JSON.stringify(p, null, 1)}</pre></details>
      {notes?.length ? <ul className="list-disc pl-4">{notes.map((n) => <li key={n}>{n}</li>)}</ul> : null}
    </section>
  );
}
