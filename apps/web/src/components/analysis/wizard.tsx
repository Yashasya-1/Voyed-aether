"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { ArrowLeft, ArrowRight, Check, CloudSun, ExternalLink, Flame, Leaf, Orbit, Thermometer, Waves, Wind, Sprout, ScanSearch, Tornado, type LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { ErrorState } from "@/components/system/states";
import { postAether, useAether, VARIABLE_LABEL } from "@/lib/science";
import { cn } from "@/lib/utils";

type JobType = "atmospheric_point" | "space_weather_history" | "sentinel2_indices";
interface Objective {
  id: string; icon: LucideIcon; question: string; detail: string;
  job?: JobType;        // runs as a background analysis
  href?: string;        // runs in a hazard workspace (interactive engine)
  where: "point" | "area" | "none";
  datasets: string[]; method: string; limitations: string[]; time: string;
}

/** Objectives map plain questions onto the engines that can answer them. Hazard engines run interactively in their
 *  workspaces (bounded, synchronous); the three background job types run through the durable queue. */
const OBJECTIVES: Objective[] = [
  { id: "anomaly", icon: CloudSun, question: "Was the weather at a place unusual?", detail: "Compare a period with a 30-year reference: heat, cold, heavy rain, wind and pressure anomalies.",
    job: "atmospheric_point", where: "point", datasets: ["NASA POWER daily (MERRA-2 / GEOS based)"], time: "about 10–60 seconds",
    method: "AETHER-ENV-001: day-of-year climatology over the reference period, percentile and standard-score thresholds, minimum durations.",
    limitations: ["NASA POWER is a gridded reanalysis-based product (about 0.5°), not a station record.", "Detections are conditions requiring further investigation, not confirmed events or impacts."] },
  { id: "vegetation", icon: Leaf, question: "What do satellite images show about vegetation and water in an area?", detail: "Cloud-masked NDVI and NDWI from the clearest Sentinel-2 scene in a period.",
    job: "sentinel2_indices", where: "area", datasets: ["Sentinel-2 L2A (Element 84 Earth Search, Copernicus licence)"], time: "about 30 seconds to 3 minutes",
    method: "Scene selection by cloud cover, SCL cloud/shadow masking, NDVI = (B08−B04)/(B08+B04), NDWI = (B03−B08)/(B03+B08).",
    limitations: ["Area limited to about 20 × 20 km to bound memory.", "Clouds can leave no usable scene; the analysis then reports that instead of estimating."] },
  { id: "geomagnetic", icon: Orbit, question: "Was there a geomagnetic storm or other space-weather event in a past period?", detail: "Kp and Dst history with NOAA G-scale classification.",
    job: "space_weather_history", where: "none", datasets: ["GFZ Potsdam Kp", "WDC Kyoto Dst"], time: "about 10–30 seconds",
    method: "AETHER-SW-001: NOAA G-scale from 3-hourly Kp; Dst intensity categories; definitive values preferred where published.",
    limitations: ["Kp and Dst are planetary indices; they do not resolve regional intensity."] },
  { id: "flood", icon: Waves, question: "Is there flood water in an area, or how susceptible is it to flooding?", detail: "Sentinel-1 radar water mapping, susceptibility and river discharge context.",
    href: "/earth/flood-intelligence", where: "area", datasets: ["Sentinel-1 RTC (Planetary Computer)", "GloFAS via Open-Meteo"], time: "interactive",
    method: "AETHER-FLD-001/002 — runs in the Flood workspace.", limitations: ["Radar water mapping misses water under dense vegetation and in urban areas."] },
  { id: "wildfire", icon: Flame, question: "Are there active fires near my assets?", detail: "Satellite thermal detections grouped into fire events, with fire-weather index.",
    href: "/earth/wildfire-intelligence", where: "area", datasets: ["NASA FIRMS", "Open-Meteo"], time: "interactive", method: "AETHER-FIR-001 — runs in the Wildfire workspace.",
    limitations: ["A thermal detection is not a confirmed wildfire."] },
  { id: "heat", icon: Thermometer, question: "Is a heatwave occurring or forecast?", detail: "India Meteorological Department criteria, heat index and wet-bulb temperature.",
    href: "/earth/heatwave-intelligence", where: "point", datasets: ["NASA POWER", "Open-Meteo"], time: "interactive", method: "AETHER-HTW-001 — runs in the Heatwave workspace.",
    limitations: ["Official IMD heatwave declarations always prevail."] },
  { id: "severe", icon: Wind, question: "Is severe weather forecast for a place?", detail: "Convective, heavy-rain and pressure indicators from weather models.",
    href: "/earth/extreme-weather", where: "point", datasets: ["Open-Meteo (GFS, ECMWF IFS)"], time: "interactive", method: "AETHER-ATM-001 — runs in the Severe weather workspace.",
    limitations: ["Model forecasts, not official warnings."] },
  { id: "drought", icon: Sprout, question: "Is an area in drought?", detail: "SPI and SPEI with a 30-year reference.", href: "/earth/drought-intelligence", where: "point",
    datasets: ["NASA POWER"], time: "interactive", method: "AETHER-DRT-001 — runs in the Drought workspace.", limitations: ["Meteorological drought only."] },
  { id: "cyclone", icon: Tornado, question: "How close have historical cyclones come to my assets?", detail: "IBTrACS best tracks and closest approach.", href: "/earth/cyclone-intelligence", where: "point",
    datasets: ["IBTrACS"], time: "interactive", method: "AETHER-CYC-001 — runs in the Cyclone workspace.", limitations: ["Historical tracks only; not a forecast."] },
  { id: "change", icon: ScanSearch, question: "Has the land surface changed between two dates?", detail: "Vegetation change with a seasonal guard.", href: "/earth/change-detection", where: "area",
    datasets: ["Sentinel-2 L2A"], time: "interactive", method: "AETHER-CHG-001 — runs in the Environmental change workspace.", limitations: ["Change is not damage."] },
];
const ATMOS_VARS = ["air_temperature_2m_max", "air_temperature_2m_min", "air_temperature_2m", "precipitation", "wind_speed_10m_max", "surface_pressure", "relative_humidity_2m", "shortwave_radiation"];
const STEPS = ["Objective", "Location", "Period", "Options", "Review", "Run"] as const;

export interface WizardAsset { id: string; name: string; latitude: number | null; longitude: number | null }
interface GeoResult { name: string; admin1?: string; country?: string; latitude: number; longitude: number }

const iso = (d: Date) => d.toISOString().slice(0, 10);
const daysAgo = (n: number) => iso(new Date(Date.now() - n * 864e5));
const isFuture = (ms: number) => ms > Date.now();

export function AnalysisWizard({ organisationId, assets }: { organisationId: string | null; assets: WizardAsset[] }) {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [obj, setObj] = useState<Objective | null>(null);
  const [lat, setLat] = useState("");
  const [lon, setLon] = useState("");
  const [placeName, setPlaceName] = useState("");
  const [sideKm, setSideKm] = useState(10);
  const [start, setStart] = useState(daysAgo(37));
  const [end, setEnd] = useState(daysAgo(7));
  const [vars, setVars] = useState<string[]>(["air_temperature_2m_max", "precipitation", "wind_speed_10m_max"]);
  const [refStart, setRefStart] = useState(1991);
  const [refEnd, setRefEnd] = useState(2020);
  const [maxCloud, setMaxCloud] = useState(20);
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState<string | null>(null);
  const geo = useAether<{ results: GeoResult[] }>(search ? `v1/geocode?q=${encodeURIComponent(search)}` : null);

  const point = useMemo(() => {
    const la = Number(lat), lo = Number(lon);
    return lat !== "" && lon !== "" && Number.isFinite(la) && Number.isFinite(lo) && Math.abs(la) <= 90 && Math.abs(lo) <= 180 ? { la, lo } : null;
  }, [lat, lon]);
  const bbox = useMemo(() => {
    if (!point) return null;
    const dLat = sideKm / 2 / 110.574, dLon = sideKm / 2 / (111.32 * Math.cos((point.la * Math.PI) / 180));
    return [point.lo - dLon, point.la - dLat, point.lo + dLon, point.la + dLat].map((x) => Number(x.toFixed(5)));
  }, [point, sideKm]);

  const periodError = useMemo(() => {
    if (!obj?.job) return null;
    const s = Date.parse(start), e = Date.parse(end), days = (e - s) / 864e5;
    if (!Number.isFinite(s) || !Number.isFinite(e) || e < s) return "The end date must be on or after the start date.";
    if (obj.job === "atmospheric_point") { if (days > 366) return "At most 367 days."; if (isFuture(e)) return "NASA POWER provides past data only."; }
    if (obj.job === "sentinel2_indices" && days > 120) return "At most 120 days.";
    if (obj.job === "space_weather_history" && (days > 31 || days <= 0)) return "Between 1 and 31 days.";
    return null;
  }, [obj, start, end]);
  const optionsError = obj?.job === "atmospheric_point" ? (vars.length < 1 || vars.length > 6 ? "Choose 1–6 variables." : refEnd - refStart + 1 < 10 || refEnd - refStart + 1 > 45 ? "Reference period must span 10–45 years." : null) : null;
  const locationOk = !obj || obj.where === "none" || !!point;

  function canNext(): boolean {
    if (step === 0) return !!obj;
    if (step === 1) return locationOk;
    if (step === 2) return !periodError;
    if (step === 3) return !optionsError;
    return true;
  }

  function request(): Record<string, unknown> | null {
    if (!obj?.job) return null;
    if (obj.job === "atmospheric_point" && point) return { type: obj.job, latitude: point.la, longitude: point.lo, location_name: placeName || null, start, end, variables: vars, reference_start_year: refStart, reference_end_year: refEnd };
    if (obj.job === "sentinel2_indices" && bbox) return { type: obj.job, bbox, start, end, max_cloud: maxCloud };
    if (obj.job === "space_weather_history") return { type: obj.job, start: `${start}T00:00:00Z`, end: `${end}T00:00:00Z` };
    return null;
  }

  async function submit() {
    const r = request();
    if (!r || !organisationId) return;
    setBusy(true); setError(null);
    const res = await postAether<{ job: { id: string } }>("v1/analyses", { organisation_id: organisationId, title: title || null, request: r });
    setBusy(false);
    if (res.ok && res.data) router.push(`/analysis/${res.data.job.id}`);
    else setError(res.error);
  }

  function pickObjective(o: Objective) {
    setObj(o);
    if (o.job === "space_weather_history") { setStart(daysAgo(31)); setEnd(daysAgo(1)); }
    else if (o.job === "sentinel2_indices") { setStart(daysAgo(60)); setEnd(daysAgo(0)); }
    else if (o.job === "atmospheric_point") { setStart(daysAgo(37)); setEnd(daysAgo(7)); }
  }

  const handoff = obj?.href ? `${obj.href}${point ? `?lat=${point.la}&lon=${point.lo}` : ""}` : null;

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[200px_minmax(0,1fr)]">
      <ol className="flex gap-1 overflow-x-auto lg:flex-col" aria-label="Steps">
        {STEPS.map((s, i) => (
          <li key={s} aria-current={i === step ? "step" : undefined}
            className={cn("flex shrink-0 items-center gap-2 rounded-md px-2 py-1.5 text-sm", i === step ? "bg-panel-2 text-fg" : i < step ? "text-muted" : "text-faint")}>
            <span className={cn("num flex size-5 items-center justify-center rounded-full border text-[11px]", i < step ? "border-ok text-ok" : i === step ? "border-accent text-accent" : "border-line")}>
              {i < step ? <Check className="size-3" /> : i + 1}</span>{s}
          </li>
        ))}
      </ol>

      <div className="min-w-0 space-y-5">
        {step === 0 && (
          <fieldset className="space-y-3">
            <legend className="text-base font-semibold text-fg">What do you want to know?</legend>
            <div className="grid gap-2 md:grid-cols-2">
              {OBJECTIVES.map((o) => {
                const Icon = o.icon;
                return (
                  <label key={o.id} className={cn("flex cursor-pointer gap-3 rounded-[var(--radius-md)] border p-3",
                    obj?.id === o.id ? "border-accent bg-accent/10" : "border-line hover:border-line-strong")}>
                    <input type="radio" name="objective" className="sr-only" checked={obj?.id === o.id} onChange={() => pickObjective(o)} />
                    <Icon className="mt-0.5 size-5 shrink-0 text-accent" aria-hidden />
                    <span className="min-w-0"><span className="block text-sm font-medium text-fg">{o.question}</span>
                      <span className="mt-0.5 block text-xs text-muted">{o.detail}</span>
                      {o.href && <span className="mt-1 inline-block text-[11px] text-faint">Runs interactively in its hazard workspace</span>}</span>
                  </label>
                );
              })}
            </div>
          </fieldset>
        )}

        {step === 1 && obj && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-fg">{obj.where === "none" ? "No location needed" : obj.where === "area" ? "Where? (area)" : "Where? (point)"}</h2>
            {obj.where === "none" ? <p className="text-sm text-muted">Geomagnetic indices are planetary; this analysis covers the whole Earth.</p> : (
              <>
                {assets.length > 0 && (
                  <div className="space-y-1"><Label htmlFor="asset-pick">One of your assets</Label>
                    <select id="asset-pick" defaultValue="" onChange={(e) => { const a = assets.find((x) => x.id === e.target.value); if (a?.latitude != null && a.longitude != null) { setLat(String(a.latitude)); setLon(String(a.longitude)); setPlaceName(a.name); } }}
                      className="h-9 w-full max-w-md rounded-[var(--radius-md)] border border-line-strong bg-surface px-2 text-sm">
                      <option value="">Choose an asset…</option>
                      {assets.filter((a) => a.latitude != null).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                    </select></div>
                )}
                <form className="space-y-1" onSubmit={(e) => { e.preventDefault(); if (q.trim().length >= 2) setSearch(q.trim()); }}>
                  <Label htmlFor="wiz-place">Or search a place</Label>
                  <div className="flex max-w-md gap-2"><Input id="wiz-place" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. Jabalpur" /><Button type="submit" variant="secondary">Search</Button></div>
                  {search && (geo.data ? <ul className="max-w-md divide-y divide-line rounded-md border border-line text-sm">{geo.data.results.slice(0, 6).map((g) => (
                    <li key={`${g.latitude},${g.longitude}`}><button type="button" className="w-full px-2 py-1.5 text-left hover:bg-panel-2" onClick={() => { setLat(String(g.latitude)); setLon(String(g.longitude)); setPlaceName([g.name, g.admin1].filter(Boolean).join(", ")); setSearch(null); }}>
                      {g.name} <span className="text-xs text-faint">{[g.admin1, g.country].filter(Boolean).join(", ")}</span></button></li>))}
                    {!geo.data.results.length && <li className="px-2 py-1.5 text-muted">No matching place.</li>}</ul>
                    : <ErrorState compact kind={geo.kind} message={geo.error} retryIn={geo.retryIn} onRetry={geo.reload} />)}
                </form>
                <div className="flex max-w-md gap-3">
                  <div className="flex-1 space-y-1"><Label htmlFor="wiz-lat">Latitude</Label><Input id="wiz-lat" inputMode="decimal" value={lat} onChange={(e) => setLat(e.target.value)} aria-invalid={lat !== "" && !point} /></div>
                  <div className="flex-1 space-y-1"><Label htmlFor="wiz-lon">Longitude</Label><Input id="wiz-lon" inputMode="decimal" value={lon} onChange={(e) => setLon(e.target.value)} aria-invalid={lon !== "" && !point} /></div>
                </div>
                {obj.where === "area" && obj.job && (
                  <div className="max-w-md space-y-1"><Label htmlFor="wiz-side">Area size: {sideKm} × {sideKm} km, centred on the point</Label>
                    <input id="wiz-side" type="range" min={2} max={20} value={sideKm} onChange={(e) => setSideKm(Number(e.target.value))} className="w-full" />
                    <p className="text-xs text-faint">Limited to about 20 × 20 km so the analysis fits in memory.</p></div>
                )}
                {obj.href && <p className="text-sm text-muted">This objective runs in its hazard workspace. The location is passed on; you can also choose it there.</p>}
              </>
            )}
          </div>
        )}

        {step === 2 && obj && (obj.job ? (
          <div className="space-y-3">
            <h2 className="text-base font-semibold text-fg">When?</h2>
            <div className="flex max-w-md gap-3">
              <div className="flex-1 space-y-1"><Label htmlFor="wiz-start">Start</Label><Input id="wiz-start" type="date" value={start} onChange={(e) => setStart(e.target.value)} /></div>
              <div className="flex-1 space-y-1"><Label htmlFor="wiz-end">End</Label><Input id="wiz-end" type="date" value={end} onChange={(e) => setEnd(e.target.value)} aria-invalid={!!periodError} /></div>
            </div>
            {periodError ? <p className="text-sm text-alert" role="alert">{periodError}</p> : <p className="text-xs text-faint">
              {obj.job === "atmospheric_point" ? "Up to 367 days, in the past (NASA POWER lags real time by several days)." : obj.job === "sentinel2_indices" ? "Up to 120 days; the clearest scene in the period is used." : "Up to 31 days."}</p>}
          </div>
        ) : <p className="text-sm text-muted">The period is chosen in the hazard workspace.</p>)}

        {step === 3 && obj && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-fg">Options</h2>
            {obj.job === "atmospheric_point" && (
              <>
                <fieldset className="space-y-2"><legend className="text-sm text-muted">Variables (1–6)</legend>
                  <div className="grid gap-1.5 sm:grid-cols-2">{ATMOS_VARS.map((v) => (
                    <label key={v} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={vars.includes(v)} onChange={(e) => setVars(e.target.checked ? [...vars, v] : vars.filter((x) => x !== v))} />{VARIABLE_LABEL[v] ?? v}</label>))}</div>
                </fieldset>
                <div className="flex max-w-md gap-3">
                  <div className="flex-1 space-y-1"><Label htmlFor="ref-s">Reference start year</Label><Input id="ref-s" type="number" min={1981} max={2024} value={refStart} onChange={(e) => setRefStart(Number(e.target.value))} /></div>
                  <div className="flex-1 space-y-1"><Label htmlFor="ref-e">Reference end year</Label><Input id="ref-e" type="number" min={1990} max={2025} value={refEnd} onChange={(e) => setRefEnd(Number(e.target.value))} /></div>
                </div>
                <p className="text-xs text-faint">1991–2020 is the current WMO climatological standard normal.</p>
              </>
            )}
            {obj.job === "sentinel2_indices" && (
              <div className="max-w-md space-y-1"><Label htmlFor="cloud">Maximum scene cloud cover: {maxCloud}%</Label>
                <input id="cloud" type="range" min={0} max={100} value={maxCloud} onChange={(e) => setMaxCloud(Number(e.target.value))} className="w-full" /></div>
            )}
            {(obj.job === "space_weather_history" || obj.href) && <p className="text-sm text-muted">No further options.</p>}
            {optionsError && <p className="text-sm text-alert" role="alert">{optionsError}</p>}
            {obj.job && <div className="max-w-md space-y-1"><Label htmlFor="wiz-title">Title (optional)</Label><Input id="wiz-title" maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} placeholder={placeName || obj.question} /></div>}
          </div>
        )}

        {step >= 4 && obj && (
          <div className="space-y-4">
            <h2 className="text-base font-semibold text-fg">{step === 4 ? "Review" : "Run"}</h2>
            <dl className="grid max-w-2xl grid-cols-[140px_1fr] gap-x-4 gap-y-2 text-sm">
              <dt className="text-faint">Question</dt><dd className="text-fg">{obj.question}</dd>
              {obj.where !== "none" && <><dt className="text-faint">Location</dt><dd className="num text-muted">{point ? `${placeName ? placeName + " · " : ""}${point.la.toFixed(4)}°, ${point.lo.toFixed(4)}°${obj.where === "area" && obj.job ? ` · ${sideKm} × ${sideKm} km` : ""}` : "chosen in the workspace"}</dd></>}
              {obj.job && <><dt className="text-faint">Period</dt><dd className="num text-muted">{start} → {end}</dd></>}
              <dt className="text-faint">Data</dt><dd className="text-muted">{obj.datasets.join("; ")}</dd>
              <dt className="text-faint">Method</dt><dd className="text-muted">{obj.method}</dd>
              <dt className="text-faint">Expected time</dt><dd className="text-muted">{obj.time}{obj.job ? "; longer if the service is waking from sleep" : ""}</dd>
              <dt className="text-faint">Limitations</dt><dd className="text-muted"><ul className="list-disc space-y-0.5 pl-4">{obj.limitations.map((l) => <li key={l}>{l}</li>)}</ul></dd>
            </dl>
            {obj.job && !organisationId && <p className="text-sm text-alert">You are not a member of an organisation, so analyses cannot be run.</p>}
            {error && <p className="text-sm text-alert" role="alert">{error}</p>}
            {obj.job && <Badge tone="neutral">Runs in the background — you can leave this page; the result is saved to Analysis history.</Badge>}
          </div>
        )}

        <div className="flex items-center gap-2 border-t border-line pt-4">
          {step > 0 && <Button variant="ghost" onClick={() => setStep(step - 1)} disabled={busy}><ArrowLeft />Back</Button>}
          <div className="ml-auto flex gap-2">
            {step < 4 && <Button onClick={() => setStep(obj?.href && step === 1 ? 4 : step + 1)} disabled={!canNext()}>Next<ArrowRight /></Button>}
            {step >= 4 && handoff && <Button asChild><Link href={handoff}>Open the {obj?.href?.split("/").pop()?.replace("-intelligence", "").replace("-", " ")} workspace<ExternalLink /></Link></Button>}
            {step >= 4 && obj?.job && <Button onClick={() => { setStep(5); submit(); }} disabled={busy || !organisationId || !request()}>{busy ? "Submitting…" : "Run analysis"}</Button>}
          </div>
        </div>
      </div>
    </div>
  );
}
