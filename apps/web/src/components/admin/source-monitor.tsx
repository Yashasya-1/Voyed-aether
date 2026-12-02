"use client";
import { useState } from "react";
import { Loader2, RefreshCw } from "lucide-react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { postAether, useAether } from "@/lib/science";
import { ageLabel } from "@/lib/utils";

interface Source { source_id: string; name: string; provider: string; underlying_system: string; licence: string; commercial_use: string; domains: string[]; variables: string[];
  update_frequency: string; latency: string; resolution: string; status: string; last_successful_retrieval: string | null; last_attempt: string | null;
  recent_failures: { started_at: string; error: string; http_status: number | null; status: string }[]; median_latency_ms: number | null; bytes_retrieved: number;
  missing_credentials: string[]; rate_limited_recently: boolean; registration: string }
interface Payload { sources: Source[]; not_integrated: { source_id: string; name: string; provider: string; blocker: string }[]; cache: { entries: number; bytes: number; max_bytes: number }; note: string }
const TONE: Record<string, "ok" | "warn" | "alert" | "neutral"> = { operational: "ok", degraded: "warn", failing: "alert", credentials_missing: "warn", unverified: "neutral" };

export function SourceMonitor({ canRefresh }: { canRefresh: boolean }) {
  const q = useAether<Payload>("v1/sources");
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  async function refresh(id: string) {
    setBusy(id); setMsg(null);
    const r = await postAether<{ ok: boolean; error: string | null }>(`v1/sources/${id}/refresh`, {});
    setBusy(null);
    setMsg(r.ok ? (r.data!.ok ? `${id}: retrieval succeeded.` : `${id}: retrieval failed — ${r.data!.error}`) : `${id}: ${r.error}`);
    q.reload();
  }
  return (
    <div className="space-y-3">
      <Panel>
        <PanelHeader title="Live data-source status (this API server)" actions={<button onClick={q.reload} aria-label="Reload status" className="text-faint hover:text-fg">{q.loading ? <Loader2 className="size-3.5 animate-spin" /> : <RefreshCw className="size-3.5" />}</button>} />
        {!q.data ? <PanelBody>{q.loading ? <p className="text-xs text-faint">Loading…</p> : <Unavailable message={q.error} />}</PanelBody> : (
          <>
            <div className="overflow-x-auto"><table className="w-full min-w-[1000px] text-left text-xs">
              <thead className="border-b border-line text-faint"><tr>{["Provider / dataset", "Status", "Last success", "Last attempt", "Latency", "Data volume", "Variables", "Recent failure", ""].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
              <tbody>{q.data.sources.map((s) => (
                <tr key={s.source_id} className="border-b border-line/60 align-top">
                  <td className="px-3 py-2"><div className="text-fg">{s.name}</div><div className="text-faint">{s.provider}</div><div className="mt-0.5 text-[10.5px] text-faint">{s.underlying_system}</div>
                    <div className="mt-0.5 text-[10.5px] text-faint">Licence: {s.licence} · Commercial: {s.commercial_use}</div></td>
                  <td className="px-3 py-2"><Badge tone={TONE[s.status] ?? "neutral"}>{s.status.replaceAll("_", " ")}</Badge>{s.missing_credentials.length > 0 && <div className="mt-1 text-[10.5px] text-warn">needs {s.missing_credentials.join(", ")}</div>}
                    {s.rate_limited_recently && <div className="mt-1 text-[10.5px] text-warn">rate-limited recently</div>}</td>
                  <td className="px-3 py-2 text-muted">{s.last_successful_retrieval ? ageLabel(s.last_successful_retrieval) : "never (this process)"}</td>
                  <td className="px-3 py-2 text-muted">{s.last_attempt ? ageLabel(s.last_attempt) : "—"}</td>
                  <td className="num px-3 py-2">{s.median_latency_ms != null ? `${Math.round(s.median_latency_ms)} ms` : "—"}</td>
                  <td className="num px-3 py-2">{(s.bytes_retrieved / 1024).toFixed(0)} KiB</td>
                  <td className="max-w-48 px-3 py-2 text-faint">{s.variables.join(", ") || "—"}</td>
                  <td className="max-w-64 px-3 py-2 text-[10.5px] text-alert">{s.recent_failures.at(-1)?.error ?? ""}</td>
                  <td className="px-3 py-2">{canRefresh && <button disabled={busy === s.source_id} onClick={() => refresh(s.source_id)} className="rounded-[3px] border border-line-strong px-2 py-1 text-[11px] text-muted hover:text-fg disabled:opacity-50">{busy === s.source_id ? "…" : "Test now"}</button>}</td>
                </tr>
              ))}</tbody>
            </table></div>
            <PanelBody className="space-y-1 text-[11px] text-faint">
              {msg && <p className="text-muted">{msg}</p>}
              <p>{q.data.note} Status resets when the server restarts; with the service-role key configured, attempts are also logged to the database (ingestion_runs).</p>
              <p>HTTP cache: {q.data.cache.entries} entries, {(q.data.cache.bytes / 1048576).toFixed(1)} of {(q.data.cache.max_bytes / 1048576).toFixed(0)} MiB.</p>
            </PanelBody>
          </>
        )}
      </Panel>
      {q.data && (
        <Panel>
          <PanelHeader title="Catalogued, not integrated in Phase 2" />
          <PanelBody><ul className="space-y-1 text-xs">{q.data.not_integrated.map((n) => <li key={n.source_id}><span className="text-fg">{n.name}</span> <span className="text-faint">({n.provider})</span> — <span className="text-muted">{n.blocker}</span></li>)}</ul></PanelBody>
        </Panel>
      )}
    </div>
  );
}
