import Link from "next/link";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { DataClassBadge, NotImplemented } from "@/components/data/indicators";
import type { DataClass } from "@/lib/types";
import { ageLabel, formatUtc } from "@/lib/utils";

export interface DataSourceRow { id: string; name: string; provider: string; integration_status: string; verified_on: string | null; update_frequency: string | null }
export interface JobRow { id: string; job_type: string; status: string; queued_at: string; finished_at: string | null }
export interface AlertRow { id: string; severity: string; title: string; raised_at: string; data_class: DataClass }
export interface EventRow { id: string; event_type: string; severity: string | null; starts_at: string; data_class: DataClass; description: string | null }
export interface SystemStatus { api?: { status: string; version: string }; auth?: { status: string }; upstream_sources?: Record<string, { ok: boolean; at: string; error?: string }> }

const STATUS_TONE: Record<string, "ok" | "warn" | "neutral" | "accent" | "alert"> = {
  validated: "ok", experimental: "warn", in_development: "accent", planned: "neutral", deprecated: "alert",
  completed: "ok", processing: "accent", queued: "neutral", failed: "alert", cancelled: "neutral",
};

export function DataAvailabilityPanel({ rows, error }: { rows: DataSourceRow[]; error?: string | null }) {
  return (
    <Panel>
      <PanelHeader title="Scientific data availability" meta={<span className="text-[10.5px] text-faint">{rows.filter((r) => r.integration_status !== "planned").length}/{rows.length} integrated</span>} />
      <div className="max-h-64 overflow-auto">
        {error ? <p className="p-3 text-xs text-alert">{error}</p> : (
          <table className="w-full text-left text-xs">
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-b border-line last:border-0">
                  <td className="px-3 py-1.5"><div className="text-fg">{r.name}</div><div className="text-[10.5px] text-faint">{r.provider}</div></td>
                  <td className="px-3 py-1.5 text-right"><Badge tone={STATUS_TONE[r.integration_status] ?? "neutral"}>{r.integration_status.replace("_", " ")}</Badge>
                    {r.verified_on && <div className="mt-0.5 text-[10px] text-faint">verified {r.verified_on}</div>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </Panel>
  );
}

export function RecentAnalysesPanel({ rows }: { rows: JobRow[] }) {
  return (
    <Panel>
      <PanelHeader title="Recent analyses" actions={<Link href="/research/analysis-history" className="text-[11px] text-accent hover:underline">History</Link>} />
      <PanelBody>
        {rows.length === 0 ? <p className="text-xs text-faint">No analysis jobs have been run for this organisation.</p> : (
          <ul className="space-y-1.5 text-xs">
            {rows.map((j) => (
              <li key={j.id} className="flex items-center justify-between gap-2">
                <span className="num truncate text-muted">{j.job_type}</span>
                <span className="flex items-center gap-2"><span className="text-[10.5px] text-faint">{ageLabel(j.queued_at)}</span><Badge tone={STATUS_TONE[j.status]}>{j.status}</Badge></span>
              </li>
            ))}
          </ul>
        )}
      </PanelBody>
    </Panel>
  );
}

export function InfrastructurePanel({ assetCount, located, alerts }: { assetCount: number; located: number; alerts: AlertRow[] }) {
  return (
    <Panel>
      <PanelHeader title="Registered infrastructure & exposure alerts" actions={<Link href="/infrastructure/asset-registry" className="text-[11px] text-accent hover:underline">Registry</Link>} />
      <PanelBody className="space-y-3">
        <div className="flex gap-6 text-xs">
          <div><div className="num text-xl">{assetCount}</div><div className="text-faint">active assets</div></div>
          <div><div className="num text-xl">{located}</div><div className="text-faint">with coordinates</div></div>
          <div><div className="num text-xl">{alerts.length}</div><div className="text-faint">open alerts</div></div>
        </div>
        {alerts.length > 0 ? (
          <ul className="space-y-1 text-xs">{alerts.map((a) => (
            <li key={a.id} className="flex items-center justify-between gap-2"><span className="truncate">{a.title}</span><span className="flex gap-1"><DataClassBadge value={a.data_class} /><Badge tone="warn">{a.severity}</Badge></span></li>
          ))}</ul>
        ) : (
          <NotImplemented phase={6}>Automated exposure alerts require the infrastructure risk engine; no alerts are inferred.</NotImplemented>
        )}
      </PanelBody>
    </Panel>
  );
}

export function EventsPanel({ rows }: { rows: EventRow[] }) {
  return (
    <Panel>
      <PanelHeader title="Active environmental events" />
      <PanelBody>
        {rows.length > 0 ? (
          <ul className="space-y-1.5 text-xs">{rows.map((e) => (
            <li key={e.id} className="flex items-center justify-between gap-2"><span className="truncate">{e.event_type.replaceAll("_", " ")} {e.severity && `· ${e.severity}`}</span>
              <span className="flex items-center gap-1"><span className="text-[10.5px] text-faint">{formatUtc(e.starts_at)}</span><DataClassBadge value={e.data_class} /></span></li>
          ))}</ul>
        ) : (
          <NotImplemented phase={4}>Flood, wildfire and severe-weather event ingestion (FIRMS, GPM, Sentinel-1, GFS) is not yet connected, so no events are listed.</NotImplemented>
        )}
      </PanelBody>
    </Panel>
  );
}

export function SolarPanel() {
  return (
    <Panel>
      <PanelHeader title="Solar activity" />
      <PanelBody><NotImplemented phase={2}>GOES X-ray flare flux, SDO imagery and DSCOVR solar-wind plasma/IMF will appear here once integrated and verified.</NotImplemented></PanelBody>
    </Panel>
  );
}

export function SystemStatusPanel({ status, message }: { status: SystemStatus | null; message?: string }) {
  const items: [string, string, "ok" | "warn" | "alert"][] = [];
  if (status) {
    items.push(["Scientific API", `v${status.api?.version}`, "ok"]);
    items.push(["Authentication", status.auth?.status ?? "unknown", status.auth?.status === "operational" ? "ok" : "warn"]);
    for (const [k, v] of Object.entries(status.upstream_sources ?? {})) items.push([k, v.ok ? `ok · ${ageLabel(v.at)}` : `failing · ${ageLabel(v.at)}`, v.ok ? "ok" : "alert"]);
  } else {
    items.push(["Scientific API", message ?? "unreachable", "alert"]);
  }
  return (
    <Panel>
      <PanelHeader title="System operational status" />
      <PanelBody>
        <ul className="space-y-1.5 text-xs">{items.map(([k, v, tone]) => (
          <li key={k} className="flex items-center justify-between gap-2"><span className="text-muted">{k}</span>
            <span className="flex items-center gap-1.5 text-faint"><span className={`size-1.5 rounded-full ${tone === "ok" ? "bg-ok" : tone === "warn" ? "bg-warn" : "bg-alert"}`} />{v}</span></li>
        ))}</ul>
      </PanelBody>
    </Panel>
  );
}
