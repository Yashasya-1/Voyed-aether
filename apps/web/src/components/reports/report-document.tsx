"use client";
import { Printer } from "lucide-react";
import { useAether } from "@/lib/science";
import { Button } from "@/components/ui/button";
import { ErrorState, LoadingState } from "@/components/system/states";
import { VoyedWordmark } from "@/components/brand";
import { AtmosResult, S2Result, SwResult, TYPE_LABEL } from "@/components/research/workspace";
import { summarise, type JobResponse } from "@/components/analysis/result-view";
import { formatUtc } from "@/lib/utils";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="break-inside-avoid space-y-2 border-t border-line pt-4"><h2 className="text-sm font-semibold uppercase tracking-wide text-muted">{title}</h2>{children}</section>;
}

/** A printable scientific report of one completed analysis. Print → "Save as PDF" produces the PDF; nothing is
 *  rendered server-side, so the report always matches what the API returns under the reader's own permissions. */
export function ReportDocument({ id, organisation }: { id: string; organisation: string | null }) {
  const q = useAether<JobResponse>(`v1/analyses/${id}`);
  if (!q.data) return q.loading && !q.kind ? <LoadingState lines={8} /> : <ErrorState kind={q.kind} message={q.error} retryIn={q.retryIn} onRetry={q.reload} />;
  const { job, results } = q.data;
  const r = results[0]?.result;
  if (!r) return <ErrorState kind="invalid" message="This analysis has no result yet, so a report cannot be generated." />;
  const limitations = [...new Set<string>([...(r.limitations ?? []), ...(r.notes ?? []), ...(r.warnings ?? [])])];
  return (
    <article className="mx-auto max-w-4xl space-y-5 rounded-[var(--radius-md)] border border-line bg-panel p-6 print:border-0 print:p-0">
      <div className="flex items-start justify-between gap-4">
        <VoyedWordmark />
        <Button size="sm" variant="outline" className="no-print" onClick={() => window.print()}><Printer />Print / save as PDF</Button>
      </div>
      <header className="space-y-1">
        <p className="text-xs uppercase tracking-wide text-faint">Scientific analysis report</p>
        <h1 className="text-2xl font-semibold text-fg">{job.title || TYPE_LABEL[job.job_type]}</h1>
        <p className="num text-xs text-muted">{organisation ? `${organisation} · ` : ""}Analysis {job.id} · completed {formatUtc(job.finished_at)} · report generated {formatUtc(new Date().toISOString())}</p>
      </header>
      <Section title="Summary"><p className="text-base text-fg">{summarise(job, r)}</p>
        {results[0]?.data_class && <p className="text-xs text-muted">Type of values: <span className="text-fg">{results[0].data_class}</span>{results[0].data_class === "simulated" ? " — not real-world data" : ""}</p>}</Section>
      <Section title="Inputs">
        <dl className="grid grid-cols-[160px_1fr] gap-x-3 gap-y-1 text-sm">
          <dt className="text-faint">Analysis</dt><dd>{TYPE_LABEL[job.job_type]}</dd>
          {Object.entries(job.input_parameters).filter(([k]) => k !== "type").map(([k, v]) => <div key={k} className="contents"><dt className="text-faint">{k.replaceAll("_", " ")}</dt><dd className="num">{Array.isArray(v) ? v.join(", ") : String(v)}</dd></div>)}
          <dt className="text-faint">Datasets</dt><dd>{(job.selected_datasets ?? []).join(", ")}</dd>
        </dl>
      </Section>
      <Section title="Results and evidence">
        <div className="space-y-4 text-xs">
          {job.job_type === "atmospheric_point" && <AtmosResult r={r} />}
          {job.job_type === "space_weather_history" && <SwResult r={r} />}
          {job.job_type === "sentinel2_indices" && <S2Result r={r} id={id} />}
        </div>
      </Section>
      {limitations.length > 0 && <Section title="Limitations"><ul className="list-disc space-y-0.5 pl-5 text-sm text-muted">{limitations.map((l) => <li key={l}>{l}</li>)}</ul></Section>}
      <Section title="Use of this report">
        <p className="text-xs text-muted">Produced by Voyed Aether from public scientific data with the methods stated above. It is decision support, not a safety certification, and it does not replace
          official warnings from national meteorological, space-weather or disaster-management agencies. Detections are conditions requiring further investigation; exposure is not damage.</p>
      </Section>
    </article>
  );
}
