"use client";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Archive, Download, Loader2, Play, RefreshCw, RotateCcw, Trash2 } from "lucide-react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { SeriesChart } from "@/components/data/series-chart";
import { EmptyState, ErrorState, LoadingState } from "@/components/system/states";
import { useAether } from "@/lib/science";
import { formatUtc } from "@/lib/utils";
import { api, CLASS_LABEL, CLASS_TONE, paramValue, PROVENANCE_LABEL, PROVENANCE_TONE, unit, VAR_LABEL, type AlertRow, type AssetDetail, type Catalogue } from "@/lib/infrastructure";
import { ParamForm, ThresholdEditor, type ParamEntry, type ThrEntry } from "./registration-wizard";

const AssetMap = dynamic(() => import("./asset-map"), { ssr: false });
const TABS = ["Overview", "Exposure analysis", "Environmental conditions", "Engineering", "Thresholds", "Monitoring", "Alerts", "Historical", "Provenance", "Limitations"] as const;
/** Phase 4.6 labels (the spec's asset tabs); internal ids unchanged so links (?assess=1) keep working. */
const TAB_LABEL: Record<string, string> = { "Exposure analysis": "Environmental exposure", "Environmental conditions": "Conditions & forecasts",
  Engineering: "Engineering specifications", Historical: "History", Provenance: "Evidence" };
type Tab = (typeof TABS)[number];
const SELECT = "h-9 rounded-[var(--radius-md)] border border-line-strong bg-surface px-2 text-sm";

export function AssetDetailView({ id, canWrite, canAck }: { id: string; canWrite: boolean; canAck: boolean }) {
  const router = useRouter();
  const sp = useSearchParams();
  const d = useAether<AssetDetail>(`v1/infrastructure/assets/${id}`);
  const cat = useAether<Catalogue>("v1/infrastructure/categories");
  const [tab, setTab] = useState<Tab>(sp.get("assess") ? "Exposure analysis" : "Overview");
  const [exp, setExp] = useState<any>(null);
  const [expBusy, setExpBusy] = useState(false);
  const [expErr, setExpErr] = useState<string | null>(null);
  const [orb, setOrb] = useState({ start: "", hours: "24", step: "300", f107: "", f107a: "", ap: "" });

  const a = d.data?.asset;
  const orbital = a?.domain === "orbital";

  const runExposure = useCallback(async (mode?: "current_forecast" | "orbital") => {
    setExpBusy(true); setExpErr(null);
    const body: Record<string, unknown> = { mode: mode ?? "current_forecast" };
    if (mode === "orbital") {
      if (orb.start) body.start = new Date(orb.start).toISOString();
      body.hours = Number(orb.hours); body.step_s = Number(orb.step);
      if (orb.f107 && orb.f107a && orb.ap) body.drivers = { f107: Number(orb.f107), f107a: Number(orb.f107a), ap: Number(orb.ap) };
    }
    const r = await api<any>("POST", `v1/infrastructure/assets/${id}/exposure`, body);
    setExpBusy(false);
    if (!r.ok) { setExpErr(r.error); return; }
    setExp(r.data);
    d.reload();
  }, [id, orb, d]);

  const [autoRun, setAutoRun] = useState(!!sp.get("assess"));
  useEffect(() => {
    if (!autoRun || !d.data) return;
    const t = setTimeout(() => { setAutoRun(false); runExposure(d.data!.asset.domain === "orbital" ? "orbital" : "current_forecast"); }, 0);
    return () => clearTimeout(t);
  }, [autoRun, d.data, runExposure]);

  if (!d.data) return d.loading ? <p className="text-sm text-muted"><Loader2 className="mr-2 inline size-4 animate-spin" />Loading asset…</p> : <Unavailable title="Asset not available" message={d.error} />;
  const x = d.data;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="accent">{x.type.label}</Badge><Badge tone="neutral">{x.asset.geometry_kind ?? "no geometry"}</Badge>
        <Badge tone={x.asset.status === "active" ? "ok" : "neutral"}>{x.asset.status}</Badge><Badge tone="neutral">{x.asset.operational_status.replace("_", " ")}</Badge>
        {x.monitoring[0] && <Badge tone={x.monitoring[0].status === "error" ? "alert" : "cyan"}>monitoring {x.monitoring[0].status}</Badge>}
        <span className="ml-auto flex gap-1">
          <Button size="sm" variant="outline" asChild><a href={`/api/aether/v1/infrastructure/assets/${id}/export?format=geojson`}><Download />GeoJSON</a></Button>
          <Button size="sm" variant="outline" asChild><a href={`/api/aether/v1/infrastructure/assets/${id}/export?format=csv`}><Download />Parameters CSV</a></Button>
          {canWrite && <Button size="sm" variant="ghost" onClick={async () => { await api("POST", `v1/infrastructure/assets/${id}/archive${x.asset.status === "archived" ? "?restore=true" : ""}`); d.reload(); router.refresh(); }}>
            {x.asset.status === "archived" ? <><RotateCcw />Restore</> : <><Archive />Archive</>}</Button>}
        </span>
      </div>
      <div role="tablist" aria-label="Asset sections" className="flex flex-wrap gap-1 border-b border-line">
        {TABS.map((t) => <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
          className={`-mb-px border-b-2 px-2.5 py-1.5 text-xs ${tab === t ? "border-accent text-fg" : "border-transparent text-muted hover:text-fg"}`}>{TAB_LABEL[t] ?? t}</button>)}
      </div>

      {tab === "Overview" && <Overview x={x} canWrite={canWrite} reload={d.reload} track={exp?.exposure?.timeline} />}
      {tab === "Engineering" && cat.data && <Engineering x={x} canWrite={canWrite} reload={d.reload} provenance={cat.data.provenance} />}
      {tab === "Environmental conditions" && (orbital ? <p className="text-sm text-muted">See Exposure analysis for the orbital environment.</p> :
        <Conditions exp={exp} busy={expBusy} err={expErr} run={() => runExposure("current_forecast")} />)}
      {tab === "Exposure analysis" && (
        <Panel><PanelHeader title={orbital ? "Orbital exposure (AETHER-EXP-S01)" : "Exposure analysis (AETHER-EXP-E01 · THR-001)"} actions={
          <Button size="sm" onClick={() => runExposure(orbital ? "orbital" : "current_forecast")} disabled={expBusy}>{expBusy ? <Loader2 className="animate-spin" /> : <Play />}Run assessment</Button>} />
          <PanelBody className="space-y-3">
            {orbital && (
              <div className="grid gap-2 text-xs sm:grid-cols-3 lg:grid-cols-6">
                <div className="space-y-1 sm:col-span-2"><Label htmlFor="os">Window start (UTC, default now)</Label><Input id="os" type="datetime-local" value={orb.start} onChange={(e) => setOrb({ ...orb, start: e.target.value })} /></div>
                <div className="space-y-1"><Label htmlFor="oh">Hours (≤ 168)</Label><Input id="oh" type="number" min={1} max={168} value={orb.hours} onChange={(e) => setOrb({ ...orb, hours: e.target.value })} /></div>
                <div className="space-y-1"><Label htmlFor="ost">Step (s)</Label><Input id="ost" type="number" min={60} max={3600} value={orb.step} onChange={(e) => setOrb({ ...orb, step: e.target.value })} /></div>
                <div className="space-y-1 sm:col-span-2"><Label>Scenario drivers (optional: F10.7, F10.7a, Ap)</Label>
                  <div className="flex gap-1"><Input aria-label="F10.7" placeholder="F10.7" value={orb.f107} onChange={(e) => setOrb({ ...orb, f107: e.target.value })} />
                    <Input aria-label="F10.7 81-day" placeholder="F10.7a" value={orb.f107a} onChange={(e) => setOrb({ ...orb, f107a: e.target.value })} />
                    <Input aria-label="Ap" placeholder="Ap" value={orb.ap} onChange={(e) => setOrb({ ...orb, ap: e.target.value })} /></div></div>
                <p className="text-faint sm:col-span-3 lg:col-span-6">Without scenario values, observed drivers are requested from GFZ (F10.7 observed, daily Ap). Scenario values are labelled as assumptions, not observations.</p>
              </div>
            )}
            {expErr && <Unavailable title="Assessment failed" message={expErr} />}
            {!exp && !expBusy && !expErr && <p className="text-xs text-muted">Run an assessment to retrieve current data. Previous assessments: {x.recent_exposure.length}.</p>}
            {exp && (orbital ? <OrbitalResult r={exp} /> : <TerrestrialResult r={exp} />)}
          </PanelBody></Panel>
      )}
      {tab === "Thresholds" && cat.data && <Thresholds x={x} cat={cat.data} canWrite={canWrite} reload={d.reload} />}
      {tab === "Historical" && <Historical id={id} orbital={!!orbital} recent={x.recent_exposure} />}
      {tab === "Monitoring" && <MonitoringTab x={x} canWrite={canWrite} reload={d.reload} />}
      {tab === "Alerts" && <AlertsList assetId={id} canAck={canAck} />}
      {tab === "Provenance" && <ProvenanceTab x={x} />}
      {tab === "Limitations" && (
        <Panel><PanelHeader title="Scientific limitations" /><PanelBody className="space-y-2 text-sm text-muted">
          {x.limitations.map((l, i) => <p key={i}>{l}</p>)}
          <p>Environmental values are numerical-model grid-cell values (analysis or forecast) and satellite detections — not on-site measurements. Local effects below the model resolution are not represented.</p>
          <p>No structural integrity, safety certification, failure probability or operational clearance is produced. The probabilistic risk engine is planned for Phase 6.</p>
          {orbital && <p>Positions are SGP4 propagations of public mean elements (km-level error growing with element age), not tracking measurements. Global space-weather indices are general context and do not give the local environment at the spacecraft.</p>}
          {!x.type.functional && <p>This category uses the generic specification schema; type-specific engineering parameters are not yet defined.</p>}
        </PanelBody></Panel>
      )}
    </div>
  );
}

function Overview({ x, canWrite, reload, track }: { x: AssetDetail; canWrite: boolean; reload: () => void; track?: any[] }) {
  const a = x.asset;
  const [edit, setEdit] = useState(false);
  const [f, setF] = useState({ name: a.name, asset_code: a.asset_code ?? "", criticality: a.criticality?.toString() ?? "", monitoring_priority: String(a.monitoring_priority),
    responsible_person: a.responsible_person ?? "", operational_status: a.operational_status, description: a.description ?? "" });
  const [msg, setMsg] = useState<string | null>(null);
  const features = useMemo(() => (a.geometry_geojson ? [{ id: a.id, name: a.name, geometry: a.geometry_geojson }] : []), [a]);
  const sc = x.spacecraft[0] as any, es = x.element_sets[0] as any;
  async function save() {
    const r = await api("PATCH", `v1/infrastructure/assets/${a.id}`, { name: f.name, asset_code: f.asset_code || null, criticality: f.criticality ? Number(f.criticality) : null,
      monitoring_priority: Number(f.monitoring_priority), responsible_person: f.responsible_person || null, operational_status: f.operational_status, description: f.description || null });
    setMsg(r.ok ? "Saved." : r.error);
    if (r.ok) { setEdit(false); reload(); }
  }
  return (
    <div className="grid gap-3 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
      <Panel><PanelHeader title="General information" actions={canWrite && <Button size="sm" variant="ghost" onClick={() => setEdit(!edit)}>{edit ? "Cancel" : "Edit"}</Button>} />
        <PanelBody className="space-y-2 text-sm">
          {!edit ? (
            <dl className="grid grid-cols-[150px_minmax(0,1fr)] gap-x-3 gap-y-1 text-xs">
              {([["Identifier", a.asset_code ?? "—"], ["Category", `${a.category_label} (${x.type.group})`], ["Operational status", a.operational_status], ["Criticality", a.criticality ?? "not set"],
                ["Monitoring priority", a.monitoring_priority], ["Construction / launch", a.construction_date ?? "unknown"], ["Responsible", a.responsible_person ?? "—"],
                ["Location", a.latitude != null ? `${a.latitude.toFixed(5)}, ${a.longitude!.toFixed(5)} (representative point)` : "orbital"], ["Elevation", a.elevation_m != null ? `${a.elevation_m} m` : "unknown"],
                ["Groups", x.groups.map((g) => g.asset_groups?.name).join(", ") || "—"], ["Description", a.description ?? "—"]] as [string, unknown][]).map(([k, v]) => (
                <div key={k} className="contents"><dt className="text-faint">{k}</dt><dd>{String(v)}</dd></div>))}
              {sc && <><dt className="text-faint">NORAD / COSPAR</dt><dd>{sc.norad_id ?? "—"} / {sc.international_designator ?? "—"}</dd>
                <dt className="text-faint">Operator · mission</dt><dd>{sc.operator_name ?? "—"} · {sc.mission_type ?? "—"}</dd>
                <dt className="text-faint">Orbit class</dt><dd>{sc.orbit_class ?? "—"} ({sc.catalogue_source})</dd></>}
              {es && <><dt className="text-faint">Element set</dt><dd>epoch {formatUtc(es.epoch)} · {es.source} · perigee {Number(es.perigee_km).toFixed(0)} km · apogee {Number(es.apogee_km).toFixed(0)} km · i {Number(es.inclination_deg).toFixed(2)}° · P {Number(es.period_min).toFixed(1)} min</dd></>}
            </dl>
          ) : (
            <div className="grid gap-2 sm:grid-cols-2">
              <Input aria-label="Name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
              <Input aria-label="Asset identifier" value={f.asset_code} onChange={(e) => setF({ ...f, asset_code: e.target.value })} placeholder="Identifier" />
              <select aria-label="Operational status" className={SELECT} value={f.operational_status} onChange={(e) => setF({ ...f, operational_status: e.target.value })}>
                {["operational", "under_construction", "planned", "standby", "decommissioned", "unknown"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}</select>
              <select aria-label="Criticality" className={SELECT} value={f.criticality} onChange={(e) => setF({ ...f, criticality: e.target.value })}><option value="">criticality not set</option>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select>
              <select aria-label="Monitoring priority" className={SELECT} value={f.monitoring_priority} onChange={(e) => setF({ ...f, monitoring_priority: e.target.value })}>{[1, 2, 3, 4].map((n) => <option key={n}>{n}</option>)}</select>
              <Input aria-label="Responsible personnel" value={f.responsible_person} onChange={(e) => setF({ ...f, responsible_person: e.target.value })} placeholder="Responsible personnel" />
              <textarea aria-label="Description" className="min-h-16 rounded border border-line-strong bg-surface p-2 text-sm sm:col-span-2" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
              <Button size="sm" onClick={save}>Save</Button>
            </div>
          )}
          {msg && <p className="text-xs text-muted" role="status">{msg}</p>}
          <p className="text-[11px] text-faint">Digital representation = location + engineering profile + configured limits + monitoring + recorded exposure history. It is not a validated engineering digital twin.</p>
        </PanelBody></Panel>
      <Panel><PanelHeader title={a.domain === "orbital" ? "Propagated trajectory" : "Geographic extent"} />
        <PanelBody>{a.domain === "orbital" ? (track?.length ? <AssetMap track={track.filter((p: any) => !p.error)} /> : <p className="text-xs text-muted">Run an orbital assessment to show the propagated trajectory for the chosen window.</p>)
          : features.length ? <AssetMap features={features} /> : <p className="text-xs text-muted">No geometry recorded.</p>}</PanelBody></Panel>
    </div>
  );
}

function Engineering({ x, canWrite, reload, provenance }: { x: AssetDetail; canWrite: boolean; reload: () => void; provenance: Record<string, string> }) {
  const [vals, setVals] = useState<Record<string, ParamEntry>>({});
  const [msg, setMsg] = useState<string | null>(null);
  async function save() {
    const body = Object.entries(vals).filter(([, v]) => v.provenance === "unknown" || v.value.trim()).map(([key, v]) => {
      const def = x.type.schema.find((p) => p.key === key)!;
      let value: unknown = v.provenance === "unknown" ? null : v.value.trim();
      if (value !== null && (def.kind === "number" || def.kind === "integer")) value = Number(value);
      if (value !== null && def.kind === "json") { try { value = JSON.parse(String(value)); } catch { /* reported */ } }
      return { key, value, unit: def.unit, provenance: v.provenance, source_reference: v.source_reference || null, uncertainty: v.uncertainty || null };
    });
    const r = await api<any>("PUT", `v1/infrastructure/assets/${x.asset.id}/parameters`, body);
    setMsg(r.ok ? `Saved ${body.length} parameter(s).` : r.error);
    if (r.ok) { setVals({}); reload(); }
  }
  const sections = Array.from(new Set(x.type.schema.map((p) => p.section)));
  return (
    <div className="space-y-3">
      <Panel><PanelHeader title="Recorded engineering specifications" meta={<span className="text-[11px] text-faint">{x.parameters.length} recorded · {x.type.schema.length - x.parameters.length} not recorded</span>} />
        <div className="overflow-x-auto"><table className="w-full text-xs"><thead className="text-left text-faint"><tr><th className="px-3 py-1.5">Section</th><th>Parameter</th><th>Value</th><th>Source</th><th>Reference</th><th /></tr></thead>
          <tbody>{sections.flatMap((s) => x.type.schema.filter((p) => p.section === s).map((p) => {
            const v = x.parameters.find((q) => q.key === p.key);
            return (<tr key={p.key} className="border-t border-line"><td className="px-3 py-1 text-faint">{s}</td><td>{p.label}</td><td className="font-mono">{v ? paramValue(v) : <span className="text-faint">not recorded</span>}</td>
              <td>{v && <Badge tone={PROVENANCE_TONE[v.provenance]}>{PROVENANCE_LABEL[v.provenance]}</Badge>}</td><td className="max-w-[260px] truncate" title={v?.source_reference ?? ""}>{v?.source_reference ?? ""}</td>
              <td>{v && canWrite && <Button size="icon" variant="ghost" aria-label={`Delete ${p.label}`} onClick={async () => { await api("DELETE", `v1/infrastructure/assets/${x.asset.id}/parameters/${p.key}`); reload(); }}><Trash2 className="size-3.5" /></Button>}</td></tr>);
          }))}</tbody></table></div></Panel>
      {canWrite && <Panel><PanelHeader title="Add or update parameters" actions={<Button size="sm" onClick={save} disabled={!Object.keys(vals).length}>Save</Button>} />
        <PanelBody>{msg && <p className="mb-2 text-xs text-muted" role="status">{msg}</p>}<ParamForm schema={x.type.schema} values={vals} setValues={setVals} provenance={provenance} /></PanelBody></Panel>}
    </div>
  );
}

function Conditions({ exp, busy, err, run }: { exp: any; busy: boolean; err: string | null; run: () => void }) {
  const series = exp?.exposure?.series ?? {};
  return (
    <Panel><PanelHeader title="Current and forecast conditions (model output · spatial worst case across the asset)" actions={<Button size="sm" onClick={run} disabled={busy}>{busy ? <Loader2 className="animate-spin" /> : <RefreshCw />}Retrieve</Button>} />
      <PanelBody className="space-y-4">
        {err && <Unavailable message={err} />}
        {!exp && !busy && <p className="text-xs text-muted">Retrieve current conditions for this asset.</p>}
        {Object.entries(series).map(([v, s]: [string, any]) => {
          const past = s.points.filter((p: any) => p[2] !== "forecast").map((p: any) => [p[0], p[1]]);
          const fc = s.points.filter((p: any) => p[2] === "forecast").map((p: any) => [p[0], p[1]]);
          return (<div key={v}><p className="text-xs font-semibold">{VAR_LABEL[v] ?? v} <span className="font-normal text-faint">({unit(s.unit)}; {s.aggregation})</span></p>
            <SeriesChart height={150} unit={unit(s.unit)} nowLine series={[{ name: "Model analysis / past hours", points: past }, { name: "Forecast", points: fc, dashed: true }]} ariaLabel={`${v} time series`} /></div>);
        })}
        {exp && <p className="text-[11px] text-faint">Sources: {exp.exposure.sources.join("; ")} · model {exp.exposure.model} · {exp.exposure.sampling.description} ({exp.exposure.sampling.distinct_grid_cells} distinct grid cells).</p>}
      </PanelBody></Panel>
  );
}

function TerrestrialResult({ r }: { r: any }) {
  const e = r.explanation, t = r.thresholds, ex = r.exposure;
  return (
    <div className="space-y-3 text-sm">
      <div className="flex flex-wrap items-center gap-2"><Badge tone={CLASS_TONE[t.overall]}>{CLASS_LABEL[t.overall]}</Badge><span className="font-semibold">{e.headline}</span>
        <span className="text-[11px] text-faint">{formatUtc(ex.assessed_at)} · {r.stored ? "saved to asset history" : "not stored (service key not configured)"}</span></div>
      <Section title="What conditions were found" items={e.sections.conditions} />
      <Section title="Asset exposed" items={e.sections.asset} />
      <Section title="Threshold evaluation (THR-001)" items={e.sections.thresholds.length ? e.sections.thresholds : ["No thresholds configured."]} />
      {ex.runway_components && <div><h3 className="label-caps mb-1">Runway wind components (illustrative)</h3>
        {ex.runway_components.runways ? <table className="text-xs"><thead className="text-faint"><tr><th className="pr-3 text-left">Runway dir. (true)</th><th className="pr-3">Max crosswind</th><th className="pr-3">Max gust crosswind</th><th>Max tailwind</th></tr></thead>
          <tbody>{ex.runway_components.runways.map((w: any, i: number) => <tr key={i}><td className="pr-3">{w.runway} · {w.direction_true_deg.toFixed(0)}°</td><td className="pr-3">{w.crosswind?.value ?? "—"} m/s</td><td className="pr-3">{w.gust_crosswind?.value ?? "—"} m/s</td><td>{w.tailwind?.value ?? "—"} m/s</td></tr>)}</tbody></table> : null}
        <p className="text-[11px] text-faint">{ex.runway_components.note} {ex.runway_components.source ?? ""}</p></div>}
      {ex.fire_proximity && <Section title="Nearby fire detections" items={[ex.fire_proximity.note ?? `${ex.fire_proximity.detections_within_radius} detection(s) within ${ex.fire_proximity.radius_m / 1000} km${ex.fire_proximity.nearest_distance_m != null ? `, nearest ${(ex.fire_proximity.nearest_distance_m / 1000).toFixed(1)} km` : ""} (${ex.fire_proximity.source ?? ""})`]} />}
      <Section title="Engineering parameters available" items={e.sections.parameters_available.length ? e.sections.parameters_available : ["None recorded"]} />
      <Section title="Engineering parameters missing" items={[e.sections.parameters_missing.join(", ") || "None"]} />
      <Section title="Potential consequences that may require investigation" items={e.sections.investigate.length ? e.sections.investigate : ["No type-specific prompts for the conditions found."]} />
      <Section title="Vulnerability" items={[`${r.vulnerability.mode === "exposure_only" ? "Exposure-only assessment" : "Conditional fragility (user-supplied validated curve)"} — ${r.vulnerability.note}`]} />
      <Section title="Data and limitations" items={[...e.sections.data, ...ex.warnings, ...e.sections.limitations].filter(Boolean)} muted />
    </div>
  );
}

function OrbitalResult({ r }: { r: any }) {
  const ex = r.exposure, o = ex.orbit;
  const alt = (ex.timeline ?? []).filter((p: any) => !p.error).map((p: any) => [p.time, p.altitude_km]);
  const sens = ex.drag?.sensitivity?.table?.filter((s: any) => Math.abs(s.change) === 0.2) ?? [];
  return (
    <div className="space-y-3 text-sm">
      <p className="font-semibold">{r.explanation.headline}</p>
      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs sm:grid-cols-4">
        {([["Class", `${o.classification.label}${o.classification.subclass ? ` · ${o.classification.subclass}` : ""}`], ["Perigee / apogee", `${o.perigee_altitude_km.toFixed(0)} / ${o.apogee_altitude_km.toFixed(0)} km`],
          ["Inclination", `${o.inclination_deg.toFixed(2)}°`], ["Period", `${o.period_min.toFixed(2)} min`], ["Eccentricity", o.eccentricity.toFixed(5)], ["Element age", `${ex.element_age_days.toFixed(2)} d`],
          ["Element source", `${ex.element_set.source} (epoch ${formatUtc(ex.element_set.epoch)})`], ["Samples", ex.propagation.samples]] as [string, unknown][]).map(([k, v]) => (
          <div key={k}><dt className="text-faint">{k}</dt><dd>{String(v)}</dd></div>))}
      </dl>
      <p className="text-[11px] text-warn">{ex.propagation.nature}. {ex.propagation.accuracy_note}.</p>
      {alt.length > 1 && <SeriesChart height={140} unit="km" series={[{ name: "Altitude (SGP4 estimate)", points: alt }]} ariaLabel="Altitude along window" />}
      <Section title="Thermosphere" items={[ex.thermosphere.min != null ? `NRLMSIS 2.0 density ${ex.thermosphere.min.toExponential(2)} – ${ex.thermosphere.max.toExponential(2)} kg/m³ · drivers F10.7 ${ex.thermosphere.drivers.f107}, F10.7a ${Number(ex.thermosphere.drivers.f107a).toFixed(1)}, Ap ${ex.thermosphere.drivers.ap} (${ex.thermosphere.drivers.source ?? ""})` : ex.thermosphere.note]} />
      <div><h3 className="label-caps mb-1">Preliminary drag</h3>
        {ex.drag.status === "preliminary" ? (<>
          <p className="text-xs">Force {ex.drag.result.force_N.toExponential(3)} N · acceleration {ex.drag.result.acceleration_m_s2.toExponential(3)} m/s² · ballistic coefficient {ex.drag.result.ballistic_coefficient_kg_m2.toFixed(1)} kg/m² ·
            da/dt ≈ {ex.drag.result.da_dt_m_per_day.toFixed(1)} m/day ({ex.drag.result.decay_model})</p>
          <table className="mt-1 text-xs"><thead className="text-faint"><tr><th className="pr-3 text-left">Parameter ±20 %</th><th className="pr-3">Force ratio</th><th>Acceleration ratio</th></tr></thead>
            <tbody>{sens.map((s: any, i: number) => <tr key={i}><td className="pr-3">{s.parameter} {s.change > 0 ? "+" : ""}{s.change * 100}%</td><td className="pr-3">{s.force_ratio?.toFixed(3) ?? s.error}</td><td>{s.acceleration_ratio?.toFixed(3) ?? ""}</td></tr>)}</tbody></table>
          <p className="text-[11px] text-faint">{ex.drag.note}</p></>) : <p className="text-xs text-muted">{ex.drag.status === "not_applicable" ? "Not applicable at this altitude." : `Insufficient information: missing ${(ex.drag.missing_parameters ?? []).join(", ")}.`}</p>}
      </div>
      <Section title="Space-weather context" items={[...(r.explanation.sections.conditions ?? []), ex.space_weather?.note ?? ""].filter(Boolean)} />
      <Section title="Relevance of the environment for this orbit class" items={ex.environment_relevance} />
      <Section title="Limitations" items={ex.limitations} muted />
    </div>
  );
}

function Section({ title, items, muted }: { title: string; items: string[]; muted?: boolean }) {
  return <div><h3 className="label-caps mb-1">{title}</h3><ul className={`list-disc space-y-0.5 pl-5 text-xs ${muted ? "text-faint" : ""}`}>{items.map((s, i) => <li key={i}>{s}</li>)}</ul></div>;
}

function Thresholds({ x, cat, canWrite, reload }: { x: AssetDetail; cat: Catalogue; canWrite: boolean; reload: () => void }) {
  const [items, setItems] = useState<ThrEntry[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const t = cat.types.find((y) => y.code === x.type.code)!;
  async function save() {
    for (const e of items) {
      const r = await api("POST", `v1/infrastructure/assets/${x.asset.id}/thresholds`, { name: e.name, variable: e.variable, operator: e.operator, limit_value: Number(e.limit_value),
        unit: cat.threshold_variables[e.variable], approach_margin: e.approach_margin ? Number(e.approach_margin) : null, min_duration_minutes: Number(e.min_duration_minutes || 0),
        applies_to: e.applies_to, source_type: e.source_type, source_reference: e.source_reference, condition_group: e.condition_group || null });
      if (!r.ok) { setMsg(r.error); return; }
    }
    setItems([]); setMsg("Saved."); reload();
  }
  return (
    <div className="space-y-3">
      <Panel><PanelHeader title="Configured operational thresholds" />
        <div className="overflow-x-auto"><table className="w-full text-xs"><thead className="text-left text-faint"><tr><th className="px-3 py-1.5">Name</th><th>Condition</th><th>Margin</th><th>Duration</th><th>Applies to</th><th>Group</th><th>Source</th><th /></tr></thead>
          <tbody>{x.thresholds.length === 0 ? <tr><td colSpan={8} className="px-3 py-2 text-muted">None configured — assessments are exposure-only.</td></tr> : x.thresholds.map((h) => (
            <tr key={h.id} className="border-t border-line"><td className="px-3 py-1">{h.name}</td><td>{VAR_LABEL[h.variable] ?? h.variable} {h.operator} {h.limit_value} {unit(h.unit)}</td><td>{h.approach_margin ?? "—"}</td>
              <td>{h.min_duration_minutes ? `${h.min_duration_minutes} min` : "instant"}</td><td>{h.applies_to}</td><td>{h.condition_group ?? "—"}</td>
              <td title={h.source_reference}><Badge tone="neutral">{h.source_type.replaceAll("_", " ")}</Badge> {h.source_reference}</td>
              <td>{canWrite && <Button size="icon" variant="ghost" aria-label={`Delete ${h.name}`} onClick={async () => { await api("DELETE", `v1/infrastructure/thresholds/${h.id}`); reload(); }}><Trash2 className="size-3.5" /></Button>}</td></tr>))}</tbody></table></div>
        <PanelBody><p className="text-[11px] text-faint">Classes: within / approaching / exceeded / insufficient information. They are comparisons with these configured numbers — not structural safety certification or operational clearance.</p></PanelBody></Panel>
      {canWrite && <Panel><PanelHeader title="Add thresholds" actions={<Button size="sm" onClick={save} disabled={!items.length}>Save</Button>} />
        <PanelBody>{msg && <p className="mb-2 text-xs text-muted" role="status">{msg}</p>}<ThresholdEditor type={t} vars={cat.threshold_variables} sources={cat.threshold_sources} items={items} setItems={setItems} /></PanelBody></Panel>}
    </div>
  );
}

function Historical({ id, orbital, recent }: { id: string; orbital: boolean; recent: AssetDetail["recent_exposure"] }) {
  const [y, setY] = useState({ start: "1991", end: "2020" });
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const hist = useAether<{ audit: any[]; monitoring_executions: any[] }>(`v1/infrastructure/assets/${id}/history`);
  async function run() {
    setBusy(true); setErr(null);
    const r = await api<any>("POST", `v1/infrastructure/assets/${id}/exposure`, { mode: "historical", start_year: Number(y.start), end_year: Number(y.end) });
    setBusy(false);
    if (!r.ok) setErr(r.error); else setRes(r.data);
  }
  return (
    <div className="grid gap-3 xl:grid-cols-2">
      {!orbital && <Panel><PanelHeader title="Historical exposure (NASA POWER daily reanalysis)" actions={<Button size="sm" onClick={run} disabled={busy}>{busy ? <Loader2 className="animate-spin" /> : <Play />}Analyse</Button>} />
        <PanelBody className="space-y-2">
          <div className="flex gap-2"><Input aria-label="Start year" type="number" min={1981} value={y.start} onChange={(e) => setY({ ...y, start: e.target.value })} />
            <Input aria-label="End year" type="number" value={y.end} onChange={(e) => setY({ ...y, end: e.target.value })} /></div>
          {err && <Unavailable message={err} />}
          {res && (<><table className="w-full text-xs"><thead className="text-left text-faint"><tr><th>Variable</th><th>Max (date)</th><th>Mean</th><th>p95</th><th>Days &gt; limit</th><th>Trend / decade</th></tr></thead>
            <tbody>{Object.values(res.variables).map((v: any) => v.max ? <tr key={v.variable} className="border-t border-line"><td>{VAR_LABEL[v.variable] ?? v.variable} ({unit(v.unit)})</td><td>{v.max.value.toFixed(1)} ({v.max.date})</td>
              <td>{v.mean.toFixed(2)}</td><td>{v.p95.toFixed(2)}</td><td>{v.days_above ? `${v.days_above.days} (> ${v.days_above.limit})` : "—"}</td>
              <td>{v.trend?.theil_sen_per_decade != null ? `${v.trend.theil_sen_per_decade.toFixed(2)} (p=${v.trend.kendall_p.toFixed(3)})` : v.trend?.note ?? "—"}</td></tr> : null)}</tbody></table>
            <p className="text-[11px] text-faint">{res.sampling}. {res.limitations.join(" ")}</p></>)}
        </PanelBody></Panel>}
      <Panel><PanelHeader title="Assessment history" /><PanelBody className="space-y-1 text-xs">
        {recent.length === 0 ? <p className="text-muted">No stored assessments.</p> : recent.map((r) => <p key={r.id}>{formatUtc(r.created_at)} · {r.mode} · {r.engine} · {r.overall_class ? <Badge tone={CLASS_TONE[r.overall_class]}>{CLASS_LABEL[r.overall_class]}</Badge> : "exposure only"}</p>)}
      </PanelBody></Panel>
      <Panel className="xl:col-span-2"><PanelHeader title="Change history (audit)" /><div className="max-h-72 overflow-auto"><table className="w-full text-xs"><tbody>
        {(hist.data?.audit ?? []).map((h) => <tr key={h.id} className="border-t border-line align-top"><td className="px-3 py-1 whitespace-nowrap">{formatUtc(h.created_at)}</td><td>{h.action}</td><td>{h.table_name}</td>
          <td className="max-w-[520px] truncate font-mono text-[10px]" title={JSON.stringify(h.changes)}>{JSON.stringify(h.changes)}</td></tr>)}</tbody></table></div></Panel>
    </div>
  );
}

function MonitoringTab({ x, canWrite, reload }: { x: AssetDetail; canWrite: boolean; reload: () => void }) {
  const m = x.monitoring[0];
  const hist = useAether<{ audit: any[]; monitoring_executions: any[] }>(`v1/infrastructure/assets/${x.asset.id}/history`);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [f, setF] = useState({ interval: String(m?.interval_minutes ?? 360), status: m?.status === "paused" ? "paused" : "active", variables: (m?.variables ?? []).join(","),
    cooldown: String(m?.alert_preferences?.cooldown_minutes ?? 360), min_class: m?.alert_preferences?.min_class ?? "threshold_exceeded" });
  async function run() {
    setBusy(true); setMsg(null);
    const r = await api<any>("POST", `v1/infrastructure/assets/${x.asset.id}/monitoring/run`);
    setBusy(false);
    setMsg(r.ok ? `Execution ${r.data.status}: ${CLASS_LABEL[r.data.overall]} · alerts created ${r.data.alerts.created}, updated ${r.data.alerts.updated}, suppressed ${r.data.alerts.suppressed}` : r.error);
    hist.reload(); reload();
  }
  async function save() {
    const r = await api("PUT", `v1/infrastructure/assets/${x.asset.id}/monitoring`, { variables: f.variables.split(",").map((s) => s.trim()).filter(Boolean), interval_minutes: Number(f.interval),
      status: f.status, cooldown_minutes: Number(f.cooldown), alert_min_class: f.min_class, priority: x.asset.monitoring_priority });
    setMsg(r.ok ? "Monitoring configuration saved." : r.error);
    if (r.ok) reload();
  }
  return (
    <div className="grid gap-3 xl:grid-cols-2">
      <Panel><PanelHeader title="Monitoring configuration" actions={canWrite && x.asset.domain !== "orbital" && <Button size="sm" onClick={run} disabled={busy}>{busy ? <Loader2 className="animate-spin" /> : <Play />}Run monitoring now</Button>} />
        <PanelBody className="space-y-2 text-xs">
          {m ? <dl className="grid grid-cols-[160px_minmax(0,1fr)] gap-y-1"><dt className="text-faint">Status</dt><dd>{m.status}</dd><dt className="text-faint">Interval</dt><dd>{m.interval_minutes} min</dd>
            <dt className="text-faint">Variables</dt><dd>{m.variables.map((v) => VAR_LABEL[v] ?? v).join(", ") || "—"}</dd><dt className="text-faint">Alerts</dt><dd>{m.alert_preferences.min_class.replace("_", " ")} · cooldown {m.alert_preferences.cooldown_minutes} min</dd>
            <dt className="text-faint">Last success</dt><dd>{m.last_success_at ? formatUtc(m.last_success_at) : "never"}</dd><dt className="text-faint">Next scheduled</dt><dd>{m.next_due_at ? formatUtc(m.next_due_at) : "—"} (only if an external scheduler is configured)</dd>
            {m.last_error && <><dt className="text-faint">Last error</dt><dd className="text-alert">{m.last_error}</dd></>}</dl> : <p className="text-muted">Not configured.</p>}
          {canWrite && x.asset.domain !== "orbital" && (
            <div className="grid gap-2 border-t border-line pt-2 sm:grid-cols-2">
              <Input aria-label="Variables (comma separated)" value={f.variables} onChange={(e) => setF({ ...f, variables: e.target.value })} placeholder="air_temperature_2m,precipitation" className="sm:col-span-2" />
              <Input aria-label="Interval minutes" type="number" min={60} value={f.interval} onChange={(e) => setF({ ...f, interval: e.target.value })} />
              <select aria-label="Status" className={SELECT} value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}><option value="active">active</option><option value="paused">paused</option></select>
              <Input aria-label="Cooldown minutes" type="number" min={0} value={f.cooldown} onChange={(e) => setF({ ...f, cooldown: e.target.value })} />
              <select aria-label="Alert on" className={SELECT} value={f.min_class} onChange={(e) => setF({ ...f, min_class: e.target.value })}><option value="threshold_exceeded">exceeded</option><option value="approaching_limits">approaching or exceeded</option></select>
              <Button size="sm" variant="secondary" onClick={save}>Save configuration</Button>
            </div>)}
          {msg && <p role="status" className="text-muted">{msg}</p>}
          <p className="text-[11px] text-faint">Monitoring is on demand. Scheduled evaluation needs an external scheduler; 24/7 monitoring is not claimed. Repeated identical alerts are merged (occurrence count); after acknowledgement, the same alert is suppressed for the cooldown period.</p>
        </PanelBody></Panel>
      <Panel><PanelHeader title="Monitoring executions" /><div className="max-h-80 overflow-auto"><table className="w-full text-xs"><thead className="text-left text-faint"><tr><th className="px-3 py-1.5">Started</th><th>Trigger</th><th>Status</th><th>Result</th><th>Events</th><th>Alerts</th></tr></thead>
        <tbody>{(hist.data?.monitoring_executions ?? []).map((e) => <tr key={e.id} className="border-t border-line"><td className="px-3 py-1">{formatUtc(e.started_at)}</td><td>{e.trigger}</td>
          <td>{e.status}{e.error ? ` — ${e.error}` : ""}</td><td>{e.overall_class ? <Badge tone={CLASS_TONE[e.overall_class]}>{CLASS_LABEL[e.overall_class]}</Badge> : "—"}</td><td>{e.exceedance_count}</td><td>{e.alerts_created}</td></tr>)}</tbody></table></div></Panel>
    </div>
  );
}

export function AlertsList({ assetId, canAck, initialOpenOnly = true, title = "Infrastructure alerts" }: { assetId?: string; canAck: boolean; initialOpenOnly?: boolean; title?: string }) {
  const [openOnly, setOpenOnly] = useState(initialOpenOnly);
  const q = useAether<{ items: AlertRow[] }>(`v1/infrastructure/alerts?open_only=${openOnly}${assetId ? `&asset_id=${assetId}` : ""}&limit=100`);
  const [msg, setMsg] = useState<string | null>(null);
  return (
    <Panel><PanelHeader title={title} actions={<label className="flex items-center gap-1 text-xs"><input type="checkbox" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} />open only</label>} />
      {!q.data ? <PanelBody>{q.loading && !q.kind ? <LoadingState /> : <ErrorState kind={q.kind} message={q.error} retryIn={q.retryIn} onRetry={q.reload} />}</PanelBody>
        : q.data.items.length === 0 ? <PanelBody><EmptyState title={openOnly ? "No unacknowledged alerts" : "No alerts recorded"}>Alerts are raised when monitoring runs against an asset&apos;s thresholds — on demand or from an external scheduler, not continuously.</EmptyState></PanelBody> : (
        <ul className="divide-y divide-line">{q.data.items.map((a) => (
          <li key={a.id} className="space-y-1 px-3 py-2 text-xs">
            <div className="flex flex-wrap items-center gap-2"><Badge tone={a.severity === "warning" || a.severity === "critical" ? "alert" : "warn"}>{a.severity}</Badge>
              {a.classification && <Badge tone={CLASS_TONE[a.classification]}>{CLASS_LABEL[a.classification]}</Badge>}<Badge tone="neutral">{a.data_class}</Badge>
              <span className="font-semibold">{a.title}</span>{a.occurrences > 1 && <span className="text-faint">×{a.occurrences}</span>}
              <span className="ml-auto text-faint">{formatUtc(a.raised_at)}{a.last_seen_at && a.last_seen_at !== a.raised_at ? ` · last ${formatUtc(a.last_seen_at)}` : ""}</span></div>
            {a.body && <p className="text-muted">{a.body}</p>}
            <div className="flex items-center gap-2">
              {!assetId && a.asset_id && <a className="text-accent" href={`/infrastructure/assets/${a.asset_id}`}>{a.infrastructure_assets?.name ?? "asset"}</a>}
              {a.acknowledged_at ? <span className="text-faint">acknowledged {formatUtc(a.acknowledged_at)}</span> : canAck &&
                <Button size="sm" variant="outline" onClick={async () => { const r = await api("POST", `v1/infrastructure/alerts/${a.id}/acknowledge`); setMsg(r.ok ? "Acknowledged." : r.error); q.reload(); }}>Acknowledge</Button>}
            </div>
          </li>))}</ul>)}
      {msg && <PanelBody><p className="text-xs text-muted" role="status">{msg}</p></PanelBody>}
    </Panel>
  );
}

function ProvenanceTab({ x }: { x: AssetDetail }) {
  const by: Record<string, typeof x.parameters> = {};
  for (const p of x.parameters) (by[p.provenance] ??= []).push(p);
  const es = x.element_sets[0] as any;
  return (
    <div className="grid gap-3 xl:grid-cols-2">
      <Panel><PanelHeader title="Engineering parameters by provenance" /><PanelBody className="space-y-2 text-xs">
        {Object.keys(PROVENANCE_LABEL).map((k) => by[k] ? <div key={k}><Badge tone={PROVENANCE_TONE[k]}>{PROVENANCE_LABEL[k]}</Badge>
          <ul className="mt-1 list-disc pl-5">{by[k].map((p) => <li key={p.key}>{p.key}: {paramValue(p)}{p.source_reference ? ` — ${p.source_reference}` : ""}{p.uncertainty ? ` (± ${p.uncertainty})` : ""}</li>)}</ul></div> : null)}
        {!x.parameters.length && <p className="text-muted">No parameters recorded.</p>}</PanelBody></Panel>
      <Panel><PanelHeader title="Data provenance" /><PanelBody className="space-y-1 text-xs">
        {es && <p>Orbital elements: {es.source === "celestrak" ? "CelesTrak GP (US Space Force catalogue)" : "user-supplied TLE"}, epoch {formatUtc(es.epoch)}, retrieved {formatUtc(es.retrieved_at)}.</p>}
        {x.thresholds.map((t) => <p key={t.id}>Threshold “{t.name}”: {t.source_type.replaceAll("_", " ")} — {t.source_reference}</p>)}
        {x.recent_exposure.map((r) => <p key={r.id}>Assessment {formatUtc(r.created_at)}: {r.engine} {r.mode}</p>)}
        <p className="text-faint">Environmental data provenance (provider, model, retrieval time, resolution) is stored with every assessment record.</p></PanelBody></Panel>
    </div>
  );
}
