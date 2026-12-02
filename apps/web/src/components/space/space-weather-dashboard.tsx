"use client";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { SeriesChart } from "@/components/data/series-chart";
import { EnvelopePanel, latest, pts } from "@/components/data/envelope-panel";
import { useAether, type SeriesEnvelope } from "@/lib/science";
import { formatUtc } from "@/lib/utils";

interface Scales { current: { as_of: string; R: number | null; S: number | null; G: number | null }; definitions: Record<string, string>; provenance: { retrieved_at: string } }
interface Flares { events: { begin_time: string; max_time: string; end_time: string | null; max_class: string; max_xrlong_w_m2: number }[] }
interface Alerts { alerts: { product_id: string; issued_at: string; title: string; message: string }[] }
interface Detection { event_id: string; event_type: string; level: string | null; start: string; end: string; methodology: string; threshold: Record<string, unknown>;
  supporting_measurements: Record<string, unknown>; source_datasets: string[]; limitations: string[]; general_impacts: Record<string, string>; official_classification: boolean }
interface Assessment { engine: string; version: string; detections: Detection[]; inputs_missing: string[]; input_errors: Record<string, string>; notes: string[]; generated_at: string }

const SCALE_NAME = { R: "Radio blackouts", S: "Solar radiation storms", G: "Geomagnetic storms" } as const;

export function ScalesPanel() {
  const q = useAether<Scales>("v1/space-weather/scales");
  return (
    <Panel>
      <PanelHeader title="Official NOAA space weather scales (current)" meta={<Badge tone="accent">Official</Badge>} />
      <PanelBody>
        {!q.data ? (q.loading ? <p className="text-xs text-faint">Retrieving…</p> : <Unavailable message={q.error} />) : (
          <>
            <div className="grid grid-cols-3 gap-2">
              {(["R", "S", "G"] as const).map((k) => {
                const v = q.data!.current[k];
                return (
                  <div key={k} className="rounded-[3px] border border-line bg-surface p-2">
                    <div className="label-caps !text-[9.5px]">{SCALE_NAME[k]}</div>
                    <div className={`num mt-1 text-2xl ${v ? "text-warn" : "text-fg"}`}>{k}{v ?? "–"}</div>
                    <div className="text-[10.5px] text-faint">{v ? `${k}${v} in effect` : "none"}</div>
                  </div>
                );
              })}
            </div>
            <ul className="mt-2 space-y-0.5 text-[11px] text-faint">{Object.entries(q.data.definitions).map(([k, v]) => <li key={k}>{v}</li>)}</ul>
            <p className="mt-1 text-[11px] text-faint">As of {q.data.current.as_of.replace("T", " ")} · NOAA SWPC. The three scales measure different phenomena and are not interchangeable.</p>
          </>
        )}
      </PanelBody>
    </Panel>
  );
}

export function SolarWindPanel({ hours = 24 }: { hours?: number }) {
  const q = useAether<SeriesEnvelope>(`v1/space-weather/solar-wind?hours=${hours}`);
  return (
    <EnvelopePanel title={`Solar wind plasma at L1 (${hours} h)`} q={q}>
      {(env) => {
        const sp = latest(env, "solar_wind_speed"), n = latest(env, "proton_density"), t = latest(env, "proton_temperature");
        return (
          <>
            <div className="grid grid-cols-3 gap-2 text-xs">
              <Stat label="Speed" v={sp ? `${sp.v.toFixed(0)} km/s` : "—"} t={sp?.t} />
              <Stat label="Density" v={n ? `${n.v.toFixed(2)} cm⁻³` : "—"} t={n?.t} />
              <Stat label="Temperature" v={t ? `${(t.v / 1000).toFixed(0)} kK` : "—"} t={t?.t} />
            </div>
            <SeriesChart series={[{ name: "Speed", points: pts(env, "solar_wind_speed") }]} unit="km/s" height={150} thresholds={[{ value: 500, label: "500 km/s (elevated, convention)" }]} ariaLabel="Solar wind speed time series" />
            <SeriesChart series={[{ name: "Density", points: pts(env, "proton_density"), color: "#36c2d9" }]} unit="cm⁻³" height={110} ariaLabel="Proton density time series" />
            <SeriesChart series={[{ name: "Temperature", points: pts(env, "proton_temperature"), color: "#a48be0" }]} unit="K" height={110} log ariaLabel="Proton temperature time series" />
          </>
        );
      }}
    </EnvelopePanel>
  );
}

export function ImfPanel({ hours = 24 }: { hours?: number }) {
  const q = useAether<SeriesEnvelope>(`v1/space-weather/imf?hours=${hours}`);
  return (
    <EnvelopePanel title={`Interplanetary magnetic field at L1 (${hours} h)`} q={q}>
      {(env) => {
        const bz = latest(env, "imf_bz_gsm"), bt = latest(env, "imf_bt");
        return (
          <>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <Stat label="|B|" v={bt ? `${bt.v.toFixed(1)} nT` : "—"} t={bt?.t} />
              <Stat label="Bz (GSM)" v={bz ? `${bz.v.toFixed(1)} nT` : "—"} t={bz?.t} warn={!!bz && bz.v <= -10} />
            </div>
            <SeriesChart series={[{ name: "|B|", points: pts(env, "imf_bt"), color: "#8b95a3" }, { name: "Bz GSM", points: pts(env, "imf_bz_gsm") }]} unit="nT" height={170}
              thresholds={[{ value: -10, label: "−10 nT (Gonzalez et al. 1994)", color: "#e0614f" }, { value: 0, label: "", color: "#2b3440" }]} ariaLabel="IMF magnitude and Bz time series" />
            <p className="text-[11px] text-faint">Sustained southward Bz (negative) couples solar-wind energy into the magnetosphere; ≤ −10 nT for ≥ 3 h is the Gonzalez et al. (1994) intense-storm criterion.</p>
          </>
        );
      }}
    </EnvelopePanel>
  );
}

export function XrayPanel({ days = 1 }: { days?: number }) {
  const q = useAether<SeriesEnvelope>(`v1/space-weather/xray?days=${days}`);
  return (
    <EnvelopePanel title="GOES X-ray flux" q={q}>
      {(env) => (
        <SeriesChart series={[{ name: "0.1–0.8 nm", points: pts(env, "xray_flux_long") }, { name: "0.05–0.4 nm", points: pts(env, "xray_flux_short"), color: "#a48be0", dashed: true }]}
          unit="W/m²" height={190} log yMin={1e-9} yMax={1e-2}
          thresholds={[{ value: 1e-5, label: "M1 · R1" }, { value: 1e-4, label: "X1 · R3", color: "#e0614f" }, { value: 1e-3, label: "X10 · R4", color: "#e0614f" }]}
          ariaLabel="GOES X-ray flux, logarithmic scale, with NOAA R-scale thresholds" />
      )}
    </EnvelopePanel>
  );
}

export function ProtonPanel() {
  const q = useAether<SeriesEnvelope>("v1/space-weather/protons");
  return (
    <EnvelopePanel title="GOES integral protons ≥10 MeV" q={q}>
      {(env) => (
        <SeriesChart series={[{ name: "≥10 MeV", points: pts(env, "proton_flux_ge10mev") }]} unit="pfu" height={150} log yMin={0.01} yMax={1e5}
          thresholds={[{ value: 10, label: "S1 (10 pfu)" }, { value: 100, label: "S2", color: "#e0614f" }]} ariaLabel="Proton flux with NOAA S-scale thresholds" />
      )}
    </EnvelopePanel>
  );
}

export function FlaresPanel() {
  const q = useAether<Flares>("v1/space-weather/flares");
  return (
    <Panel>
      <PanelHeader title="Recent solar flares (official SWPC event list, 7 days)" />
      <PanelBody>
        {!q.data ? (q.loading ? <p className="text-xs text-faint">Retrieving…</p> : <Unavailable message={q.error} />) : q.data.events.length === 0 ? <p className="text-xs text-faint">No flares in the list.</p> : (
          <table className="w-full text-left text-xs">
            <thead className="text-faint"><tr><th className="py-1">Class</th><th>Begin</th><th>Peak</th><th>End</th></tr></thead>
            <tbody className="num">{q.data.events.slice(-12).reverse().map((f) => (
              <tr key={f.begin_time} className="border-t border-line"><td className={`py-1 font-sans ${f.max_class.startsWith("X") ? "text-alert" : f.max_class.startsWith("M") ? "text-warn" : ""}`}>{f.max_class}</td>
                <td>{formatUtc(f.begin_time)}</td><td>{formatUtc(f.max_time)}</td><td>{formatUtc(f.end_time)}</td></tr>
            ))}</tbody>
          </table>
        )}
      </PanelBody>
    </Panel>
  );
}

export function AlertsPanel() {
  const q = useAether<Alerts>("v1/space-weather/alerts?limit=15");
  return (
    <Panel>
      <PanelHeader title="Official SWPC alerts, watches & warnings" meta={<Badge tone="accent">Official</Badge>} />
      <PanelBody>
        {!q.data ? (q.loading ? <p className="text-xs text-faint">Retrieving…</p> : <Unavailable message={q.error} />) : (
          <ul className="max-h-72 space-y-2 overflow-auto text-xs">{q.data.alerts.map((a) => (
            <li key={a.product_id + a.issued_at}><details><summary className="cursor-pointer"><span className="text-fg">{a.title || a.product_id}</span> <span className="text-faint">· {formatUtc(a.issued_at)}</span></summary>
              <pre className="mt-1 whitespace-pre-wrap text-[11px] text-muted">{a.message}</pre></details></li>
          ))}</ul>
        )}
      </PanelBody>
    </Panel>
  );
}

export function AssessmentPanel() {
  const q = useAether<Assessment>("v1/space-weather/assessment");
  return (
    <Panel>
      <PanelHeader title="AETHER-SW-001 assessment (latest real-time data)" meta={<Badge tone="cyan">Derived</Badge>} />
      <PanelBody className="space-y-2 text-xs">
        {!q.data ? (q.loading ? <p className="text-faint">Analysing…</p> : <Unavailable message={q.error} />) : (
          <>
            {q.data.detections.length === 0 ? <p className="text-muted">No conditions above the engine&apos;s thresholds in the available data.</p> : (
              <ul className="space-y-2">{q.data.detections.map((d) => (
                <li key={d.event_id} className="rounded-[3px] border border-line bg-surface p-2">
                  <div className="flex flex-wrap items-center gap-1.5"><span className="text-fg">{d.event_type.replaceAll("_", " ")}</span><Badge tone="warn">{d.level}</Badge>
                    {d.official_classification && <Badge tone="accent">official scale</Badge>}<span className="text-faint">{formatUtc(d.start)} → {formatUtc(d.end)}</span></div>
                  <p className="mt-1 text-faint">{d.methodology}</p>
                  <p className="num mt-0.5 text-muted">{Object.entries(d.supporting_measurements).map(([k, v]) => `${k}: ${v}`).join(" · ")}</p>
                  <details className="mt-1"><summary className="cursor-pointer text-faint">General impacts (not asset-specific)</summary>
                    <ul className="mt-1 list-disc pl-4 text-muted">{Object.entries(d.general_impacts).map(([k, v]) => <li key={k}><span className="text-fg">{k.replaceAll("_", " ")}:</span> {v}</li>)}</ul></details>
                </li>
              ))}</ul>
            )}
            {q.data.inputs_missing.length > 0 && <p className="text-warn">Inputs unavailable (not assumed): {q.data.inputs_missing.join(", ")}</p>}
            {Object.keys(q.data.input_errors).length > 0 && <p className="text-faint">Errors: {Object.entries(q.data.input_errors).map(([k, v]) => `${k}: ${v}`).join(" · ")}</p>}
            <ul className="list-disc pl-4 text-[11px] text-faint">{q.data.notes.map((n) => <li key={n}>{n}</li>)}</ul>
          </>
        )}
      </PanelBody>
    </Panel>
  );
}

function Stat({ label, v, t, warn }: { label: string; v: string; t?: string; warn?: boolean }) {
  return (
    <div className="rounded-[3px] border border-line bg-surface px-2 py-1.5">
      <div className="label-caps !text-[9.5px]">{label}</div>
      <div className={`num text-base ${warn ? "text-alert" : "text-fg"}`}>{v}</div>
      {t && <div className="text-[10px] text-faint">{formatUtc(t)}</div>}
    </div>
  );
}
