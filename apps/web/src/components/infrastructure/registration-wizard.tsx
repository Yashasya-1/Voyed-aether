"use client";
import dynamic from "next/dynamic";
import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Check, ChevronLeft, ChevronRight, Loader2, Plus, Trash2, Upload } from "lucide-react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { useAether } from "@/lib/science";
import { api, PROVENANCE_LABEL, THRESHOLD_SUGGESTIONS, unit, VAR_LABEL, type Catalogue, type GeoJSONGeometry, type InfraType, type ParamDef } from "@/lib/infrastructure";
import type { DrawMode } from "./geometry-picker";

const GeometryPicker = dynamic(() => import("./geometry-picker"), { ssr: false, loading: () => <p className="text-xs text-muted">Loading globe…</p> });
const STEPS = ["Identification", "Location", "Engineering", "Monitoring", "Thresholds", "Verification", "Registration"];
const SELECT = "h-9 w-full rounded-[var(--radius-md)] border border-line-strong bg-surface px-2 text-sm";
const MONITORABLE = ["air_temperature_2m", "surface_temperature", "pressure_msl", "relative_humidity_2m", "precipitation", "wind_speed_10m", "wind_direction_10m",
  "wind_gusts_10m", "cloud_cover", "visibility", "shortwave_radiation", "soil_moisture_surface", "fire_proximity"];

interface ParamEntry { value: string; provenance: string; source_reference: string; uncertainty: string }
interface ThrEntry { name: string; variable: string; operator: "above" | "below"; limit_value: string; approach_margin: string; min_duration_minutes: string;
  applies_to: "observed" | "forecast" | "both"; source_type: string; source_reference: string; condition_group: string }
interface Lookup { norad_id: number; object_name: string; international_designator: string; orbit: { classification: { class: string; label: string }; perigee_altitude_km: number;
  apogee_altitude_km: number; inclination_deg: number; period_min: number }; element_set: { epoch: string }; note: string }

export function RegistrationWizard({ organisations }: { organisations: { id: string; name: string }[] }) {
  const router = useRouter();
  const cat = useAether<Catalogue>("v1/infrastructure/categories");
  const [step, setStep] = useState(0);
  const [org, setOrg] = useState(organisations[0]?.id ?? "");
  const [category, setCategory] = useState("");
  const [ident, setIdent] = useState({ name: "", asset_code: "", operational_status: "unknown", construction_date: "", criticality: "", monitoring_priority: "3",
    responsible_person: "", description: "" });
  const [geom, setGeom] = useState<{ geometry?: GeoJSONGeometry; bbox?: number[]; error?: string }>({ error: "No location selected." });
  const [fileMsg, setFileMsg] = useState<string | null>(null);
  const [norad, setNorad] = useState("");
  const [tle, setTle] = useState("");
  const [lookup, setLookup] = useState<Lookup | null>(null);
  const [lookupMsg, setLookupMsg] = useState<string | null>(null);
  const [sc, setSc] = useState({ operator_name: "", mission_type: "", launch_date: "", operational_status: "unknown" });
  const [params, setParams] = useState<Record<string, ParamEntry>>({});
  const [monOn, setMonOn] = useState(true);
  const [mon, setMon] = useState({ variables: [] as string[], interval_minutes: "360", cooldown_minutes: "360", alert_min_class: "threshold_exceeded" });
  const [thr, setThr] = useState<ThrEntry[]>([]);
  const [runNow, setRunNow] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const types = useMemo(() => cat.data?.types ?? [], [cat.data]);
  const t: InfraType | undefined = types.find((x) => x.code === category);
  const orbital = t?.domain === "orbital";
  const grouped = useMemo(() => {
    const g: Record<string, InfraType[]> = {};
    for (const x of types) (g[x.group_label] ??= []).push(x);
    return g;
  }, [types]);
  const drawModes: DrawMode[] = useMemo(() => {
    const k = t?.geometry_kinds ?? [];
    return (["point", "line", "polygon", "bbox"] as DrawMode[]).filter((m) => k.includes(m) || (m === "polygon" && k.includes("multipolygon")));
  }, [t]);

  function chooseCategory(code: string) {
    setCategory(code);
    const nt = types.find((x) => x.code === code);
    setParams({});
    setThr([]);
    setGeom({ error: "No location selected." });
    setLookup(null);
    setMon((m) => ({ ...m, variables: (nt?.exposure_variables ?? []).filter((v) => MONITORABLE.includes(v)).slice(0, 6) }));
  }

  const recordedParams = Object.entries(params).filter(([, v]) => v.provenance === "unknown" || v.value.trim() !== "");
  const missing = (t?.schema ?? []).filter((p) => (p.section === "engineering" || p.section === "spacecraft") && !recordedParams.some(([k, v]) => k === p.key && v.provenance !== "unknown"));

  function stepError(i: number): string | null {
    if (i === 0) {
      if (!org) return "Select an organisation.";
      if (!t) return "Select an infrastructure category.";
      if (!ident.name.trim()) return "Enter the asset name.";
    }
    if (i === 1) {
      if (orbital) return lookup || tle.trim() ? null : "Look up a NORAD catalogue number or paste a two-line element set.";
      return geom.error ?? null;
    }
    if (i === 2) {
      for (const [k, v] of recordedParams) {
        if (v.provenance !== "unknown" && ["manufacturer_specification", "public_source", "model_estimate", "engineering_assumption"].includes(v.provenance) && !v.source_reference.trim())
          return `${k}: cite the source, method or reasoning for this value.`;
      }
    }
    if (i === 4) {
      for (const x of thr) {
        if (!x.name.trim() || x.limit_value.trim() === "" || Number.isNaN(Number(x.limit_value))) return "Each threshold needs a name and a numeric limit.";
        if (!x.source_reference.trim()) return `Threshold “${x.name}”: cite the datasheet, operator procedure, standard or stated assumption.`;
      }
    }
    return null;
  }

  async function doLookup() {
    setLookupMsg(null); setLookup(null);
    const n = Number(norad);
    if (!Number.isInteger(n) || n <= 0) { setLookupMsg("Enter a numeric NORAD catalogue number."); return; }
    const r = await api<Lookup>("GET", `v1/infrastructure/spacecraft/lookup/${n}`);
    if (!r.ok) { setLookupMsg(r.error); return; }
    setLookup(r.data);
    if (!ident.name.trim() && r.data) setIdent((s) => ({ ...s, name: r.data!.object_name }));
  }

  async function uploadGeometry(file: File) {
    setFileMsg(null);
    if (file.size > 5 * 1024 * 1024) { setFileMsg("File exceeds the 5 MB limit."); return; }
    const fd = new FormData();
    fd.set("file", file); fd.set("organisation_id", org); fd.set("dry_run", "true"); fd.set("default_category", category);
    const r = await api<{ valid: number; errors: { error: string }[] }>("POST", "v1/infrastructure/import", fd);
    if (!r.ok) { setFileMsg(r.error); return; }
    // Re-read the first feature client-side for GeoJSON; other formats are validated server-side and imported via the Import tool.
    if (file.name.toLowerCase().endsWith(".geojson") || file.name.toLowerCase().endsWith(".json")) {
      const j = JSON.parse(await file.text());
      const f = j.type === "FeatureCollection" ? j.features?.[0] : j;
      if (f?.geometry) { setGeom({ geometry: f.geometry }); setFileMsg(`Boundary loaded from ${file.name} (validated: ${r.data?.valid ?? 0} valid feature(s)).`); return; }
    }
    setFileMsg(r.data && r.data.valid > 0 ? `${file.name} is valid. For KML, KMZ, GeoPackage and multi-feature files use Import (Infrastructure → Terrestrial → Import).`
      : `No valid features: ${r.data?.errors?.[0]?.error ?? "unknown error"}`);
  }

  async function submit() {
    setBusy(true); setError(null);
    const parameters = recordedParams.map(([key, v]) => {
      const def = t!.schema.find((p) => p.key === key)!;
      let value: unknown = v.provenance === "unknown" ? null : v.value.trim();
      if (value !== null && (def.kind === "number" || def.kind === "integer")) value = Number(value);
      if (value !== null && def.kind === "json") { try { value = JSON.parse(String(value)); } catch { /* server reports */ } }
      return { key, value, unit: def.unit, provenance: v.provenance, source_reference: v.source_reference || null, uncertainty: v.uncertainty || null };
    });
    const body: Record<string, unknown> = {
      organisation_id: org, name: ident.name.trim(), category, asset_code: ident.asset_code.trim() || null, operational_status: ident.operational_status,
      construction_date: ident.construction_date || null, criticality: ident.criticality ? Number(ident.criticality) : null, monitoring_priority: Number(ident.monitoring_priority),
      responsible_person: ident.responsible_person.trim() || null, description: ident.description.trim() || null, parameters,
      thresholds: thr.map((x) => ({ name: x.name, variable: x.variable, operator: x.operator, limit_value: Number(x.limit_value), unit: cat.data!.threshold_variables[x.variable],
        approach_margin: x.approach_margin ? Number(x.approach_margin) : null, min_duration_minutes: Number(x.min_duration_minutes || 0), applies_to: x.applies_to,
        source_type: x.source_type, source_reference: x.source_reference, condition_group: x.condition_group || null })),
      monitoring: monOn && !orbital ? { variables: mon.variables, interval_minutes: Number(mon.interval_minutes), cooldown_minutes: Number(mon.cooldown_minutes),
        alert_min_class: mon.alert_min_class, priority: Number(ident.monitoring_priority) } : null,
    };
    if (orbital) {
      body.spacecraft = { ...(lookup ? { norad_id: lookup.norad_id } : { tle: tle.trim().split(/\r?\n/).map((l) => l.trim()).filter(Boolean) }),
        operator_name: sc.operator_name || null, mission_type: sc.mission_type || null, launch_date: sc.launch_date || null, operational_status: sc.operational_status };
    } else Object.assign(body, geom.geometry ? { geometry: geom.geometry } : { bbox: geom.bbox });
    const r = await api<{ id: string }>("POST", "v1/infrastructure/assets", body);
    setBusy(false);
    if (!r.ok) { setError(r.error); return; }
    router.push(`/infrastructure/assets/${r.data!.id}${runNow ? "?assess=1" : ""}`);
  }

  if (!cat.data) return cat.error ? <Unavailable message={cat.error} /> : <p className="text-sm text-muted"><Loader2 className="mr-2 inline size-4 animate-spin" />Loading catalogue…</p>;
  const err = stepError(step);

  return (
    <div className="grid gap-3 xl:grid-cols-[220px_minmax(0,1fr)]">
      <nav aria-label="Registration steps" className="space-y-1">
        {STEPS.map((s, i) => (
          <button key={s} type="button" onClick={() => i < step && setStep(i)} disabled={i > step}
            className={`flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-sm ${i === step ? "bg-accent/15 text-fg" : i < step ? "text-muted hover:bg-panel-2" : "text-faint"}`}
            aria-current={i === step ? "step" : undefined}>
            <span className={`flex size-5 items-center justify-center rounded-full border text-[10px] ${i < step ? "border-ok text-ok" : "border-line-strong"}`}>{i < step ? <Check className="size-3" /> : i + 1}</span>{s}
          </button>
        ))}
      </nav>
      <Panel>
        <PanelHeader title={`Step ${step + 1} — ${STEPS[step]}`} meta={t && <Badge tone={t.functional ? "ok" : "neutral"}>{t.functional ? "type-specific schema" : "generic schema"}</Badge>} />
        <PanelBody className="space-y-3">
          {step === 0 && (
            <div className="grid gap-3 md:grid-cols-2">
              <div className="space-y-1"><Label htmlFor="org">Organisation</Label>
                <select id="org" className={SELECT} value={org} onChange={(e) => setOrg(e.target.value)}>{organisations.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</select></div>
              <div className="space-y-1"><Label htmlFor="cat">Infrastructure category</Label>
                <select id="cat" className={SELECT} value={category} onChange={(e) => chooseCategory(e.target.value)}>
                  <option value="">Select…</option>
                  {Object.entries(grouped).map(([g, xs]) => <optgroup key={g} label={g}>{xs.map((x) => <option key={x.code} value={x.code}>{x.label}{x.functional ? "" : " (generic schema)"}</option>)}</optgroup>)}
                </select></div>
              <div className="space-y-1"><Label htmlFor="name">Asset name</Label><Input id="name" value={ident.name} maxLength={200} onChange={(e) => setIdent({ ...ident, name: e.target.value })} /></div>
              <div className="space-y-1"><Label htmlFor="code">Asset identifier (optional, unique)</Label><Input id="code" value={ident.asset_code} maxLength={64} onChange={(e) => setIdent({ ...ident, asset_code: e.target.value })} /></div>
              <div className="space-y-1"><Label htmlFor="ops">Operational status</Label>
                <select id="ops" className={SELECT} value={ident.operational_status} onChange={(e) => setIdent({ ...ident, operational_status: e.target.value })}>
                  {["operational", "under_construction", "planned", "standby", "decommissioned", "unknown"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}</select></div>
              <div className="space-y-1"><Label htmlFor="cd">Construction / launch date</Label><Input id="cd" type="date" value={ident.construction_date} onChange={(e) => setIdent({ ...ident, construction_date: e.target.value })} /></div>
              <div className="space-y-1"><Label htmlFor="crit">Criticality (1 low – 5 high, organisation-defined)</Label>
                <select id="crit" className={SELECT} value={ident.criticality} onChange={(e) => setIdent({ ...ident, criticality: e.target.value })}><option value="">Not set</option>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></div>
              <div className="space-y-1"><Label htmlFor="prio">Monitoring priority (1 highest – 4)</Label>
                <select id="prio" className={SELECT} value={ident.monitoring_priority} onChange={(e) => setIdent({ ...ident, monitoring_priority: e.target.value })}>{[1, 2, 3, 4].map((n) => <option key={n}>{n}</option>)}</select></div>
              <div className="space-y-1"><Label htmlFor="resp">Responsible personnel</Label><Input id="resp" value={ident.responsible_person} maxLength={200} onChange={(e) => setIdent({ ...ident, responsible_person: e.target.value })} /></div>
              <div className="space-y-1 md:col-span-2"><Label htmlFor="desc">Description</Label>
                <textarea id="desc" className="min-h-20 w-full rounded-[var(--radius-md)] border border-line-strong bg-surface p-2 text-sm" maxLength={4000} value={ident.description} onChange={(e) => setIdent({ ...ident, description: e.target.value })} /></div>
            </div>
          )}

          {step === 1 && !orbital && t && (
            <div className="space-y-2">
              <p className="text-xs text-muted">{t.label} accepts: {t.geometry_kinds.join(", ")}. Extended assets are assessed across their whole extent, not only a centre point.</p>
              <GeometryPicker modes={drawModes} onChange={setGeom} />
              <div className="flex flex-wrap items-center gap-2">
                <Label htmlFor="gfile" className="flex cursor-pointer items-center gap-1 text-xs text-accent"><Upload className="size-3.5" />Upload boundary (GeoJSON, KML, KMZ, GeoPackage ≤ 5 MB)</Label>
                <input id="gfile" type="file" accept=".geojson,.json,.kml,.kmz,.gpkg" className="sr-only" onChange={(e) => e.target.files?.[0] && uploadGeometry(e.target.files[0])} />
                {fileMsg && <span className="text-xs text-muted" role="status">{fileMsg}</span>}
              </div>
            </div>
          )}
          {step === 1 && orbital && (
            <div className="grid gap-3 md:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="norad">Publicly catalogued spacecraft — NORAD ID</Label>
                <div className="flex gap-1"><Input id="norad" inputMode="numeric" value={norad} onChange={(e) => setNorad(e.target.value)} placeholder="e.g. 25544" />
                  <Button type="button" size="sm" variant="outline" onClick={doLookup}>Look up</Button></div>
                {lookupMsg && <p className="text-xs text-alert" role="alert">{lookupMsg}</p>}
                {lookup && (
                  <div className="rounded border border-line p-2 text-xs">
                    <p className="font-semibold">{lookup.object_name} · {lookup.international_designator}</p>
                    <p>{lookup.orbit.classification.label} · perigee {lookup.orbit.perigee_altitude_km.toFixed(0)} km · apogee {lookup.orbit.apogee_altitude_km.toFixed(0)} km ·
                      i {lookup.orbit.inclination_deg.toFixed(2)}° · P {lookup.orbit.period_min.toFixed(1)} min</p>
                    <p className="text-faint">Element epoch {lookup.element_set.epoch} (CelesTrak GP). {lookup.note}</p>
                  </div>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="tle">…or a spacecraft not in public catalogues — two-line element set</Label>
                <textarea id="tle" className="min-h-20 w-full rounded-[var(--radius-md)] border border-line-strong bg-surface p-2 font-mono text-[11px]" value={tle} onChange={(e) => setTle(e.target.value)}
                  placeholder={"1 NNNNNU ...\n2 NNNNN ..."} disabled={!!lookup} />
                <div className="grid grid-cols-2 gap-2">
                  <Input aria-label="Operator" placeholder="Operator" value={sc.operator_name} onChange={(e) => setSc({ ...sc, operator_name: e.target.value })} />
                  <Input aria-label="Mission type" placeholder="Mission type" value={sc.mission_type} onChange={(e) => setSc({ ...sc, mission_type: e.target.value })} />
                  <Input aria-label="Launch date" type="date" value={sc.launch_date} onChange={(e) => setSc({ ...sc, launch_date: e.target.value })} />
                  <select aria-label="Spacecraft status" className={SELECT} value={sc.operational_status} onChange={(e) => setSc({ ...sc, operational_status: e.target.value })}>
                    {["operational", "partially_operational", "non_operational", "decayed", "unknown"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}</select>
                </div>
              </div>
            </div>
          )}

          {step === 2 && t && <ParamForm schema={t.schema} values={params} setValues={setParams} provenance={cat.data.provenance} />}

          {step === 3 && (orbital ? (
            <p className="text-sm text-muted">Spacecraft are assessed on demand (orbital exposure: propagation, thermospheric density, general space-weather context). Scheduled threshold monitoring of spacecraft is planned for Phase 5.</p>
          ) : (
            <div className="space-y-3">
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={monOn} onChange={(e) => setMonOn(e.target.checked)} />Configure environmental monitoring</label>
              {monOn && (<>
                <fieldset className="grid gap-1 sm:grid-cols-2 lg:grid-cols-3"><legend className="mb-1 text-xs text-muted">Variables</legend>
                  {MONITORABLE.map((v) => (
                    <label key={v} className="flex items-center gap-2 text-xs"><input type="checkbox" checked={mon.variables.includes(v)}
                      onChange={(e) => setMon((m) => ({ ...m, variables: e.target.checked ? [...m.variables, v] : m.variables.filter((x) => x !== v) }))} />{VAR_LABEL[v] ?? v}
                      {t?.exposure_variables.includes(v) && <Badge tone="cyan">relevant</Badge>}</label>
                  ))}
                </fieldset>
                <div className="grid gap-2 sm:grid-cols-3">
                  <div className="space-y-1"><Label htmlFor="int">Interval (minutes, ≥ 60)</Label><Input id="int" type="number" min={60} max={10080} value={mon.interval_minutes} onChange={(e) => setMon({ ...mon, interval_minutes: e.target.value })} /></div>
                  <div className="space-y-1"><Label htmlFor="cool">Alert cooldown after acknowledgement (min)</Label><Input id="cool" type="number" min={0} max={10080} value={mon.cooldown_minutes} onChange={(e) => setMon({ ...mon, cooldown_minutes: e.target.value })} /></div>
                  <div className="space-y-1"><Label htmlFor="amin">Alert on</Label>
                    <select id="amin" className={SELECT} value={mon.alert_min_class} onChange={(e) => setMon({ ...mon, alert_min_class: e.target.value })}>
                      <option value="threshold_exceeded">Threshold exceeded</option><option value="approaching_limits">Approaching or exceeded</option></select></div>
                </div>
                <p className="text-[11px] text-faint">Evaluations run when you press “Run monitoring” or when an external scheduler calls the platform. Free hosting provides no background scheduler, so continuous monitoring is not claimed.</p>
              </>)}
            </div>
          ))}

          {step === 4 && t && <ThresholdEditor type={t} vars={cat.data.threshold_variables} sources={cat.data.threshold_sources} items={thr} setItems={setThr} />}

          {step === 5 && t && (
            <div className="space-y-3 text-sm">
              <div><h3 className="label-caps mb-1">Parameters by source</h3>
                {recordedParams.length === 0 ? <p className="text-xs text-muted">No engineering parameters recorded. The asset can still be registered; exposure will be assessed without engineering context.</p> : (
                  <ul className="space-y-0.5 text-xs">{recordedParams.map(([k, v]) => <li key={k}><Badge tone="neutral">{PROVENANCE_LABEL[v.provenance]}</Badge> {t.schema.find((p) => p.key === k)?.label}: {v.provenance === "unknown" ? "unknown" : v.value}{v.source_reference ? ` — ${v.source_reference}` : ""}</li>)}</ul>)}</div>
              <div><h3 className="label-caps mb-1">Missing engineering information ({missing.length})</h3>
                <p className="text-xs text-muted">{missing.map((p) => p.label).join(" · ") || "None"}</p></div>
              <div><h3 className="label-caps mb-1">Analyses that cannot be performed yet</h3>
                <ul className="list-disc pl-5 text-xs text-muted">
                  {thr.length === 0 && <li>Threshold evaluation — no operational thresholds configured (exposure-only assessment).</li>}
                  <li>Vulnerability / failure assessment — no validated fragility information (the probabilistic risk engine is Phase 6).</li>
                  {orbital && missing.some((p) => ["mass_kg", "cross_section_m2", "drag_coefficient"].includes(p.key)) && <li>Drag force and decay rate — needs mass, area and drag coefficient.</li>}
                  {t.code === "airport" && missing.some((p) => p.key === "runways") && <li>Runway headwind/crosswind components — needs runway true headings.</li>}
                </ul></div>
              <div><h3 className="label-caps mb-1">Limitations</h3>
                <p className="text-xs text-muted">Exposure uses numerical-model grid values and satellite detections, not on-site sensors. Threshold classes compare data with your configured limits; they are not structural safety certification or operational clearance. The asset profile is a lightweight digital representation, not a validated engineering digital twin.</p></div>
            </div>
          )}

          {step === 6 && (
            <div className="space-y-3 text-sm">
              <p>Register <b>{ident.name}</b> ({t?.label}) in {organisations.find((o) => o.id === org)?.name}. {recordedParams.length} parameter(s), {thr.length} threshold(s){monOn && !orbital ? ", monitoring configured" : ""}.</p>
              <label className="flex items-center gap-2"><input type="checkbox" checked={runNow} onChange={(e) => setRunNow(e.target.checked)} />Run an environmental exposure assessment after registration</label>
              {error && <p role="alert" className="text-sm text-alert">{error}</p>}
              <Button type="button" onClick={submit} disabled={busy}>{busy && <Loader2 className="animate-spin" />}Register asset</Button>
            </div>
          )}

          {step < 6 && (
            <div className="flex items-center justify-between border-t border-line pt-3">
              <Button type="button" variant="ghost" size="sm" onClick={() => setStep((s) => s - 1)} disabled={step === 0}><ChevronLeft />Back</Button>
              <span className="text-xs text-warn" role="status">{err}</span>
              <Button type="button" size="sm" onClick={() => setStep((s) => s + 1)} disabled={!!err}>Next<ChevronRight /></Button>
            </div>
          )}
        </PanelBody>
      </Panel>
    </div>
  );
}

export function ParamForm({ schema, values, setValues, provenance }: { schema: ParamDef[]; values: Record<string, ParamEntry>; setValues: (v: Record<string, ParamEntry>) => void;
  provenance: Record<string, string> }) {
  const sections = ["general", "geographic", "engineering", "operational", "spacecraft"].filter((s) => schema.some((p) => p.section === s));
  const EMPTY: ParamEntry = { value: "", provenance: "user_provided", source_reference: "", uncertainty: "" };
  const set = (k: string, patch: Partial<ParamEntry>) => setValues({ ...values, [k]: { ...EMPTY, ...values[k], ...patch } });
  return (
    <div className="space-y-4">
      <p className="text-xs text-muted">Leave a field empty if it is not known — nothing is filled in for you. Mark a parameter “Unknown” to record the gap explicitly. Values from a datasheet, public source, model or assumption must cite their source or reasoning.</p>
      {sections.map((s) => (
        <fieldset key={s} className="space-y-2"><legend className="label-caps">{s}</legend>
          {schema.filter((p) => p.section === s).map((p) => {
            const v = values[p.key];
            return (
              <div key={p.key} className="grid items-start gap-1 md:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_160px_minmax(0,1fr)]">
                <Label htmlFor={`p-${p.key}`} className="pt-2 text-xs" title={p.help}>{p.label}{p.unit ? ` (${unit(p.unit)})` : ""}</Label>
                {p.kind === "enum" ? (
                  <select id={`p-${p.key}`} className={SELECT} value={v?.value ?? ""} disabled={v?.provenance === "unknown"} onChange={(e) => set(p.key, { value: e.target.value })}>
                    <option value="">—</option>{p.options.map((o) => <option key={o}>{o}</option>)}</select>
                ) : (
                  <Input id={`p-${p.key}`} value={v?.value ?? ""} disabled={v?.provenance === "unknown"} inputMode={p.kind === "number" || p.kind === "integer" ? "decimal" : undefined}
                    placeholder={p.kind === "json" ? '[{"designator":"09/27","true_heading_deg":92,"length_m":3000}]' : p.minimum != null ? `${p.minimum} – ${p.maximum ?? "…"}` : ""}
                    onChange={(e) => set(p.key, { value: e.target.value })} />
                )}
                <select aria-label={`${p.label} source`} className={SELECT} value={v?.provenance ?? "user_provided"} onChange={(e) => set(p.key, { provenance: e.target.value, ...(e.target.value === "unknown" ? { value: "" } : {}) })}>
                  {Object.keys(provenance).map((k) => <option key={k} value={k}>{PROVENANCE_LABEL[k]}</option>)}</select>
                <Input aria-label={`${p.label} source reference`} placeholder="Source / reasoning" value={v?.source_reference ?? ""} onChange={(e) => set(p.key, { source_reference: e.target.value })} />
              </div>
            );
          })}
        </fieldset>
      ))}
    </div>
  );
}

export function ThresholdEditor({ type, vars, sources, items, setItems }: { type: InfraType; vars: Record<string, string>; sources: string[]; items: ThrEntry[]; setItems: (x: ThrEntry[]) => void }) {
  const blank = (name = "", variable = "air_temperature_2m", operator: "above" | "below" = "above"): ThrEntry => ({ name, variable, operator, limit_value: "", approach_margin: "",
    min_duration_minutes: "0", applies_to: "both", source_type: "operator_defined", source_reference: "", condition_group: "" });
  const upd = (i: number, patch: Partial<ThrEntry>) => setItems(items.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  const sugg = THRESHOLD_SUGGESTIONS[type.code] ?? [];
  return (
    <div className="space-y-3">
      <p className="text-xs text-muted">Limits are never pre-filled: enter values from the manufacturer datasheet, your operating procedures, an applicable standard, or an explicitly stated research assumption, and cite it. Thresholds with the same condition group must all be met simultaneously.</p>
      {sugg.length > 0 && <div className="flex flex-wrap gap-1">{sugg.map((s) => <Button key={s.name} type="button" size="sm" variant="outline" onClick={() => setItems([...items, blank(s.name, s.variable, s.operator)])}><Plus />{s.name}</Button>)}</div>}
      {items.map((x, i) => (
        <div key={i} className="grid gap-2 rounded border border-line p-2 md:grid-cols-4">
          <Input aria-label="Threshold name" placeholder="Name" value={x.name} onChange={(e) => upd(i, { name: e.target.value })} className="md:col-span-2" />
          <select aria-label="Variable" className={SELECT} value={x.variable} onChange={(e) => upd(i, { variable: e.target.value })}>{Object.keys(vars).map((v) => <option key={v} value={v}>{VAR_LABEL[v] ?? v}</option>)}</select>
          <div className="flex gap-1">
            <select aria-label="Operator" className={SELECT} value={x.operator} onChange={(e) => upd(i, { operator: e.target.value as "above" | "below" })}><option value="above">above</option><option value="below">below</option></select>
            <Input aria-label="Limit" placeholder={`limit (${unit(vars[x.variable])})`} value={x.limit_value} onChange={(e) => upd(i, { limit_value: e.target.value })} />
          </div>
          <Input aria-label="Approach margin" placeholder={`approach margin (${unit(vars[x.variable])}, optional)`} value={x.approach_margin} onChange={(e) => upd(i, { approach_margin: e.target.value })} />
          <Input aria-label="Minimum duration" placeholder="min duration (minutes)" value={x.min_duration_minutes} onChange={(e) => upd(i, { min_duration_minutes: e.target.value })} />
          <select aria-label="Applies to" className={SELECT} value={x.applies_to} onChange={(e) => upd(i, { applies_to: e.target.value as ThrEntry["applies_to"] })}>
            <option value="both">observed + forecast</option><option value="observed">observed / analysis only</option><option value="forecast">forecast only</option></select>
          <Input aria-label="Condition group" placeholder="condition group (optional)" value={x.condition_group} onChange={(e) => upd(i, { condition_group: e.target.value })} />
          <select aria-label="Source type" className={SELECT} value={x.source_type} onChange={(e) => upd(i, { source_type: e.target.value })}>{sources.map((s) => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}</select>
          <Input aria-label="Source reference" placeholder="Source reference (required)" value={x.source_reference} onChange={(e) => upd(i, { source_reference: e.target.value })} className="md:col-span-2" />
          <Button type="button" size="sm" variant="ghost" onClick={() => setItems(items.filter((_, j) => j !== i))} aria-label="Remove threshold"><Trash2 /></Button>
        </div>
      ))}
      <Button type="button" size="sm" variant="secondary" onClick={() => setItems([...items, blank()])}><Plus />Add threshold</Button>
    </div>
  );
}

export type { ParamEntry, ThrEntry };
