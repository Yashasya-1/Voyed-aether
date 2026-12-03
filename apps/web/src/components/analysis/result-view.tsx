"use client";
import Link from "next/link";
import { useEffect } from "react";
import { Bookmark, BookmarkCheck, Download, FileText } from "lucide-react";
import { postAether, useAether } from "@/lib/science";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState, JOB_STATE, JobStateBadge, LoadingState, jobDisplayState } from "@/components/system/states";
import { ScientificDetails } from "@/components/system/science";
import { AtmosResult, S2Result, SwResult, TYPE_LABEL } from "@/components/research/workspace";
import { formatUtc } from "@/lib/utils";
import { DataClassBadge } from "@/components/data/indicators";
import type { DataClass } from "@/lib/types";

export interface JobRecord {
  id: string; job_type: "atmospheric_point" | "space_weather_history" | "sentinel2_indices"; title: string | null; saved: boolean; status: string;
  queued_at: string; started_at: string | null; finished_at: string | null; error: { message?: string; type?: string } | null; attempts?: number | null;
  input_parameters: Record<string, unknown>; selected_datasets?: string[] | null;
}
export type JobResponse = { job: JobRecord; results: { result: Record<string, any>; data_class?: string; provenance?: unknown; created_at?: string }[] };

/** One plain-language sentence per job type: the conclusion first, before any chart. */
export function summarise(job: JobRecord, r: Record<string, any> | undefined): string | null {
  if (!r) return null;
  if (job.job_type === "sentinel2_indices") {
    if (r.status === "no_scene") return "No usable Sentinel-2 scene was found for this area and period, so no index was computed.";
    const n = r.results?.ndvi?.stats?.mean, w = r.results?.ndwi?.stats?.mean;
    return `Clearest scene acquired ${formatUtc(r.datetime)}: mean NDVI ${n?.toFixed?.(2) ?? "—"}, mean NDWI ${w?.toFixed?.(2) ?? "—"}, with ${r.results?.ndvi?.stats?.missing_pct ?? "—"}% of the area masked or missing.`;
  }
  const d = (r.detections ?? []) as { event_type: string }[];
  const kinds = [...new Set(d.map((x) => x.event_type.replaceAll("_", " ")))];
  if (job.job_type === "space_weather_history")
    return d.length ? `${d.length} space-weather classification${d.length > 1 ? "s" : ""} in this period: ${kinds.join(", ")}.${r.dst_summary ? ` Minimum Dst ${r.dst_summary.min_dst_nT} nT (${r.dst_summary.category}).` : ""}`
      : "No geomagnetic storm or other classified space-weather condition in this period.";
  return d.length ? `${d.length} condition${d.length > 1 ? "s" : ""} outside the reference climate requiring further investigation: ${kinds.join(", ")}.`
    : "No condition in this period met the engine's anomaly criteria relative to the reference climate.";
}

export interface NearbyAsset { id: string; name: string; latitude: number | null; longitude: number | null }
const NEAR_KM = 25;
function km(a: [number, number], b: [number, number]) {
  const r = Math.PI / 180, dLat = (b[0] - a[0]) * r, dLon = (b[1] - a[1]) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin(dLon / 2) ** 2;
  return 2 * 6371.0088 * Math.asin(Math.sqrt(h));
}
/** Registered assets near the analysed place: proximity only — exposure context, never a damage statement. */
function nearby(job: JobRecord, assets: NearbyAsset[]): { a: NearbyAsset; d: number }[] | null {
  const p = job.input_parameters as { latitude?: number; longitude?: number; bbox?: number[] };
  let centre: [number, number] | null = null, extra = 0;
  if (typeof p.latitude === "number" && typeof p.longitude === "number") centre = [p.latitude, p.longitude];
  else if (Array.isArray(p.bbox) && p.bbox.length === 4) {
    centre = [(p.bbox[1] + p.bbox[3]) / 2, (p.bbox[0] + p.bbox[2]) / 2];
    extra = km(centre, [p.bbox[3], p.bbox[2]]);
  }
  if (!centre) return null;
  return assets.filter((a) => a.latitude != null && a.longitude != null).map((a) => ({ a, d: km(centre!, [a.latitude!, a.longitude!]) }))
    .filter((x) => x.d <= NEAR_KM + extra).sort((x, y) => x.d - y.d).slice(0, 10);
}
const NEXT: Record<JobRecord["job_type"], string[]> = {
  atmospheric_point: ["Compare any detection with official IMD observations or bulletins for the same dates before acting on it.",
    "For the coming days at this place, open the Heatwave or Severe weather workspace (forecast indicators)."],
  space_weather_history: ["Check NOAA SWPC alerts and the definitive GFZ Kp for the same period.", "Review drag and radiation context for your orbital assets under Infrastructure → Orbital."],
  sentinel2_indices: ["Read the masked/missing share before interpreting mean values.", "To see change between two dates, use the Environmental change workspace."],
};

export function AnalysisResultView({ id, assets = [] }: { id: string; assets?: NearbyAsset[] }) {
  const q = useAether<JobResponse>(`v1/analyses/${id}`);
  const running = q.data && ["queued", "processing"].includes(q.data.job.status);
  useEffect(() => { if (!running) return; const t = setInterval(q.reload, 4000); return () => clearInterval(t); }, [running, q.reload]);
  if (!q.data) return q.loading && !q.kind ? <LoadingState lines={6} /> : <ErrorState kind={q.kind} message={q.error} retryIn={q.retryIn} onRetry={q.reload} />;
  const { job, results } = q.data;
  const r = results[0]?.result;
  const state = jobDisplayState(job);
  const summary = summarise(job, r);
  const limitations: string[] = [...(r?.limitations ?? []), ...(r?.notes ?? []), ...(r?.warnings ?? [])];
  async function toggleSave() { await postAether(`v1/analyses/${id}`, { saved: !job.saved }, "PATCH"); q.reload(); }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <JobStateBadge job={job} />
        <span className="num text-xs text-faint">queued {formatUtc(job.queued_at)}{job.finished_at ? ` · finished ${formatUtc(job.finished_at)}` : ""}</span>
        <div className="ml-auto flex flex-wrap gap-2 no-print">
          <button onClick={toggleSave} className={buttonVariants({ variant: "outline", size: "sm" })}>{job.saved ? <BookmarkCheck className="text-accent" /> : <Bookmark />}{job.saved ? "Saved" : "Save"}</button>
          {r && <a href={`/api/aether/v1/analyses/${id}/download?format=csv`} className={buttonVariants({ variant: "outline", size: "sm" })}><Download />CSV</a>}
          {r && <a href={`/api/aether/v1/analyses/${id}/download?format=json`} className={buttonVariants({ variant: "outline", size: "sm" })}><Download />JSON</a>}
          {r && <Link href={`/reports/${id}`} className={buttonVariants({ variant: "secondary", size: "sm" })}><FileText />Report</Link>}
        </div>
      </div>

      {state !== "completed" && <Panel><PanelBody><p className="text-sm text-muted">{JOB_STATE[state].explain}</p>
        {job.error?.message && <p className="mt-1 text-xs text-faint">Reason: {job.error.message}</p>}
        {(state === "failed" || state === "interrupted") && <Link href="/analysis/new" className="mt-2 inline-block text-sm text-accent hover:underline">Start a new analysis</Link>}</PanelBody></Panel>}

      {summary && (
        <Panel>
          <PanelHeader title="What we found" meta={results[0]?.data_class ? <DataClassBadge value={results[0].data_class as DataClass} /> : undefined} />
          <PanelBody className="space-y-3">
            <p className="text-base text-fg">{summary}</p>
            {limitations.length > 0 && (
              <div className="rounded-[var(--radius-sm)] bg-warn/5 p-2 text-xs text-muted"><div className="mb-1 font-medium text-warn">Read with these limitations</div>
                <ul className="list-disc space-y-0.5 pl-4">{[...new Set(limitations)].slice(0, 6).map((l) => <li key={l}>{l}</li>)}</ul></div>
            )}
          </PanelBody>
        </Panel>
      )}

      {r && (
        <Panel>
          <PanelHeader title="Evidence" />
          <PanelBody className="space-y-4 text-xs">
            {job.job_type === "atmospheric_point" && <AtmosResult r={r} />}
            {job.job_type === "space_weather_history" && <SwResult r={r} />}
            {job.job_type === "sentinel2_indices" && <S2Result r={r} id={id} />}
          </PanelBody>
        </Panel>
      )}

      {r && (() => {
        const near = nearby(job, assets);
        return (
          <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-2">
            <Panel>
              <PanelHeader title="Infrastructure implications" />
              <PanelBody className="space-y-2 text-sm">
                {near === null ? <p className="text-muted">{job.job_type === "space_weather_history" ? "Geomagnetic indices are planetary: they describe conditions for the whole Earth and near-Earth space, not at a particular asset." : "This analysis has no location to relate to assets."}</p>
                  : near.length === 0 ? <p className="text-muted">None of your mapped assets lies within {NEAR_KM} km of the analysed {job.job_type === "sentinel2_indices" ? "area" : "point"}.</p> : (
                  <ul className="divide-y divide-line">{near.map(({ a, d }) => (
                    <li key={a.id} className="flex items-center gap-2 py-1.5"><Link href={`/infrastructure/assets/${a.id}`} className="min-w-0 flex-1 truncate text-fg hover:text-accent">{a.name}</Link>
                      <span className="num text-xs text-faint">{d.toFixed(1)} km</span></li>))}</ul>
                )}
                <p className="text-[11px] text-faint">Proximity to the analysed {job.job_type === "sentinel2_indices" ? "area" : "location"} only. It is exposure context, not an assessment of damage or of the asset&apos;s vulnerability.</p>
              </PanelBody>
            </Panel>
            <Panel>
              <PanelHeader title="Suggested next steps" />
              <PanelBody className="space-y-2 text-sm text-muted">
                <ul className="list-disc space-y-1 pl-4">{NEXT[job.job_type].map((n) => <li key={n}>{n}</li>)}</ul>
                <p className="text-[11px] text-faint">General guidance for this type of analysis, not a recommendation derived from the result. Official warnings always take precedence.</p>
              </PanelBody>
            </Panel>
          </div>
        );
      })()}

      <ScientificDetails title="Advanced details — inputs, datasets, processing record">
        <dl className="grid grid-cols-[140px_1fr] gap-x-3 gap-y-1">
          <dt className="text-faint">Analysis</dt><dd>{TYPE_LABEL[job.job_type]}</dd>
          <dt className="text-faint">Job ID</dt><dd className="num">{job.id}</dd>
          <dt className="text-faint">Datasets</dt><dd>{(job.selected_datasets ?? []).join(", ") || "—"}</dd>
          <dt className="text-faint">Attempts</dt><dd className="num">{job.attempts ?? "—"}</dd>
          <dt className="text-faint">Started</dt><dd className="num">{formatUtc(job.started_at)}</dd>
        </dl>
        <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap text-[10.5px] text-muted">{JSON.stringify(job.input_parameters, null, 1)}</pre>
      </ScientificDetails>
    </div>
  );
}
