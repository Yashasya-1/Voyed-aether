"use client";
import { Loader2, RefreshCw } from "lucide-react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { Unavailable, Warnings } from "@/components/data/indicators";
import { KIND_LABEL, STATUS_LABEL, type Fetched, type SeriesEnvelope } from "@/lib/science";
import { ageLabel, formatUtc } from "@/lib/utils";

const FRESH_TONE = { fresh: "ok", stale: "warn", unavailable: "alert" } as const;

export function KindBadges({ kinds, statuses = [] }: { kinds: string[]; statuses?: string[] }) {
  return (
    <>
      {kinds.map((k) => <Badge key={k} tone={k === "forecast" ? "violet" : k === "simulated" ? "warn" : k.includes("model") || k === "reanalysis" ? "cyan" : "accent"} title={k}>{KIND_LABEL[k] ?? k}</Badge>)}
      {statuses.filter((s) => STATUS_LABEL[s]).map((s) => <Badge key={s} tone="neutral">{STATUS_LABEL[s]}</Badge>)}
    </>
  );
}

export function SourceFooter({ env }: { env: SeriesEnvelope }) {
  const p = env.provenance;
  return (
    <div className="space-y-1 text-[11px] leading-relaxed text-faint">
      <p>Source: <a href={p.url.startsWith("http") ? p.url.split("?")[0] : undefined} target="_blank" rel="noreferrer noopener" className="text-muted underline decoration-line-strong underline-offset-2">{p.provider}</a>
        {" · "}{p.dataset} · retrieved {ageLabel(p.retrieved_at)}{p.from_cache ? " (cached)" : ""}{env.freshness.latest_time && <> · latest value {formatUtc(env.freshness.latest_time)}</>}</p>
      <p>System: {p.underlying_system}</p>
      <p>Licence: {p.licence} · {p.attribution}</p>
    </div>
  );
}

/** Standard panel for any series envelope: status, kinds, warnings, missing variables, limitations, provenance. */
export function EnvelopePanel({ title, q, children, actions }: { title: string; q: Fetched<SeriesEnvelope>; children: (env: SeriesEnvelope) => React.ReactNode; actions?: React.ReactNode }) {
  const env = q.data;
  const kinds = env ? env.observation_kinds : [];
  const statuses = env ? [...new Set(Object.values(env.data.series).flatMap((s) => s.index_status))] : [];
  return (
    <Panel>
      <PanelHeader title={title} meta={env && <><KindBadges kinds={kinds} statuses={statuses} /><Badge tone={FRESH_TONE[env.status]}>{env.status === "fresh" ? "Current" : env.status}</Badge></>}
        actions={<>{actions}<button onClick={q.reload} className="text-faint hover:text-fg" aria-label={`Reload ${title}`}>{q.loading ? <Loader2 className="size-3.5 animate-spin" /> : <RefreshCw className="size-3.5" />}</button></>} />
      <PanelBody className="space-y-3">
        {q.loading && !env ? <p className="text-xs text-faint">Retrieving…</p> : !env ? <Unavailable title={`${title} unavailable`} message={q.error} /> : (
          <>
            {children(env)}
            {env.missing_variables.length > 0 && <p className="text-[11px] text-warn">Not provided by this source (not estimated): {env.missing_variables.join(", ")}</p>}
            <Warnings items={env.warnings} />
            <SourceFooter env={env} />
            {env.limitations.length > 0 && <ul className="list-disc pl-4 text-[11px] text-faint">{env.limitations.map((l) => <li key={l}>{l}</li>)}</ul>}
          </>
        )}
      </PanelBody>
    </Panel>
  );
}

export function pts(env: SeriesEnvelope, v: string): [string, number | null][] {
  return (env.data.series[v]?.points ?? []).map(([t, x]) => [t, x]);
}

export function latest(env: SeriesEnvelope, v: string): { t: string; v: number } | null {
  const p = env.data.series[v]?.points ?? [];
  for (let i = p.length - 1; i >= 0; i--) if (p[i][1] != null) return { t: p[i][0], v: p[i][1] as number };
  return null;
}
