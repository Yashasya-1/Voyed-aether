/** Phase 4 Earth AI client helpers. Types mirror services/api/app/routers/earth_ai.py. Limits are repeated here
 * only for early user feedback — the API re-validates every request. */

export type EngineKey = "flood_detection" | "flood_susceptibility" | "river_discharge" | "atmospheric_forecast" | "heatwave" | "wildfire" | "drought"
  | "cyclone" | "change_detection" | "data_fusion";

export interface FieldSpec {
  key: string; label: string; kind: "date" | "datetime" | "number" | "select" | "text"; default?: string | number;
  options?: string[]; min?: number; max?: number; step?: number; help?: string;
}

export interface EngineSpec {
  key: EngineKey; engineId: string; title: string; region: "bbox" | "point" | "asset_or_point" | "none"; maxAreaDeg2?: number;
  hazardType: string; category: "observed" | "static_susceptibility" | "forecast" | "historical" | "context"; fields: FieldSpec[];
  datasets: string[]; models: string[]; note: string;
}

const today = () => new Date().toISOString().slice(0, 10);
const daysAgo = (n: number) => new Date(Date.now() - n * 86400_000).toISOString().slice(0, 10);

export const ENGINES: Record<EngineKey, EngineSpec> = {
  flood_detection: { key: "flood_detection", engineId: "AETHER-FLD-001", title: "Satellite flood detection", region: "bbox", maxAreaDeg2: 0.1, hazardType: "flood",
    category: "observed", datasets: ["Sentinel-1 RTC (Planetary Computer)", "JRC Global Surface Water (permanent water)"],
    models: ["fld001-sar-splitbased-otsu-vh", "fld001-sar-otsu-vh-lee", "fld001-sar-ki-vh-lee", "fld001-sar-change-detection"],
    note: "Observed water at the satellite overpass. Without a pre-event scene or permanent-water reference the result is labelled surface water, not flood.",
    fields: [{ key: "event_date", label: "Event / observation date", kind: "date", default: daysAgo(7) },
      { key: "post_days", label: "Post-event search window (days)", kind: "number", default: 6, min: 1, max: 12 },
      { key: "pre_days", label: "Pre-event search window (days)", kind: "number", default: 24, min: 6, max: 48 },
      { key: "band", label: "Polarisation", kind: "select", default: "VH", options: ["VH", "VV"] },
      { key: "method", label: "Threshold method", kind: "select", default: "otsu", options: ["otsu", "ki"], help: "Otsu (1979) or Kittler–Illingworth (1986)" },
      { key: "permanent_occurrence_pct", label: "Permanent water: JRC occurrence ≥ (%)", kind: "number", default: 75, min: 10, max: 100 }] },
  flood_susceptibility: { key: "flood_susceptibility", engineId: "AETHER-FLD-002", title: "Static flood susceptibility (HAND screening)", region: "bbox", maxAreaDeg2: 0.05,
    hazardType: "flood_susceptibility", category: "static_susceptibility", datasets: ["Copernicus DEM GLO-30"], models: ["fld002-hand-screening"],
    note: "Terrain-based relative susceptibility. It is NOT a flood forecast and carries no probability.",
    fields: [{ key: "stream_threshold_km2", label: "Stream initiation area (km²)", kind: "number", default: 1, min: 0.1, max: 50, step: 0.1 }] },
  river_discharge: { key: "river_discharge", engineId: "AETHER-FLD-002", title: "River discharge forecast context (GloFAS)", region: "point", hazardType: "flood",
    category: "context", datasets: ["GloFAS v4 via Open-Meteo Flood API"], models: [],
    note: "External hydrological model output compared with its own climatology. Voyed does not run a hydrological model; member fractions are not probabilities.",
    fields: [{ key: "forecast_days", label: "Forecast days", kind: "number", default: 30, min: 1, max: 30 }] },
  atmospheric_forecast: { key: "atmospheric_forecast", engineId: "AETHER-ATM-001", title: "Extreme weather indicators & forecast exposure", region: "asset_or_point",
    hazardType: "convective_environment", category: "forecast", datasets: ["Open-Meteo (GFS / ECMWF IFS / best match)"], models: ["atm001-indicators", "atm001-mos-t2m"],
    note: "Indicators describe the model environment; they are not storm forecasts. Post-processing is applied only where validated (none yet).",
    fields: [{ key: "forecast_days", label: "Forecast horizon (days)", kind: "number", default: 3, min: 1, max: 7 },
      { key: "model", label: "NWP model", kind: "select", default: "gfs", options: ["gfs", "ecmwf", "best_match"] }] },
  heatwave: { key: "heatwave", engineId: "AETHER-HTW-001", title: "Heatwave intelligence", region: "point", hazardType: "extreme_heat", category: "forecast",
    datasets: ["NASA POWER 1991–2020 (reference)", "NASA POWER recent", "Open-Meteo forecast"], models: ["htw001-imd-percentile"],
    note: "IMD criteria at a single location plus percentile-based events. Region type must be chosen — no universal threshold.",
    fields: [{ key: "region", label: "IMD region type", kind: "select", default: "plains", options: ["plains", "coastal", "hills"] },
      { key: "forecast_days", label: "Forecast days", kind: "number", default: 7, min: 1, max: 10 }] },
  wildfire: { key: "wildfire", engineId: "AETHER-FIR-001", title: "Wildfire intelligence", region: "bbox", maxAreaDeg2: 25, hazardType: "wildfire", category: "observed",
    datasets: ["NASA FIRMS (server key required)", "Open-Meteo (FWI inputs)"], models: ["fir001-clustering", "fir001-fwi"],
    note: "Satellite thermal detections are not confirmed wildfires. No fire-spread prediction.",
    fields: [{ key: "days", label: "Detection days", kind: "number", default: 3, min: 1, max: 10 },
      { key: "source", label: "Sensor", kind: "select", default: "VIIRS_SNPP_NRT", options: ["VIIRS_SNPP_NRT", "VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT", "MODIS_NRT"] },
      { key: "radius_m", label: "Asset proximity radius (m)", kind: "number", default: 10000, min: 100, max: 100000 }] },
  drought: { key: "drought", engineId: "AETHER-DRT-001", title: "Drought indices (SPI / SPEI)", region: "point", hazardType: "drought", category: "observed",
    datasets: ["NASA POWER 1981–present"], models: ["drt001-spi-spei"], note: "Requires a 30-year reference; abstains otherwise.",
    fields: [{ key: "scale", label: "Accumulation (months)", kind: "number", default: 3, min: 1, max: 24, help: "1–2 meteorological · 3–6 agricultural · ≥ 7 hydrological" }] },
  cyclone: { key: "cyclone", engineId: "AETHER-CYC-001", title: "Cyclone tracks & asset proximity", region: "none", hazardType: "tropical_cyclone", category: "historical",
    datasets: ["IBTrACS v04r01"], models: ["cyc001-ibtracs-proximity"], note: "Historical best tracks. Voyed issues no cyclone forecasts; follow IMD/RSMC warnings.",
    fields: [{ key: "subset", label: "IBTrACS subset", kind: "select", default: "NI", options: ["NI", "ACTIVE", "last3years"] },
      { key: "season", label: "Season (year, optional)", kind: "number", min: 1850, max: 2100 }, { key: "name", label: "Storm name (optional)", kind: "text" },
      { key: "radius_km", label: "Proximity radius (km)", kind: "number", default: 300, min: 1, max: 1000 }] },
  change_detection: { key: "change_detection", engineId: "AETHER-CHG-001", title: "Environmental change detection (NDVI)", region: "bbox", maxAreaDeg2: 0.04,
    hazardType: "environmental_change", category: "observed", datasets: ["Sentinel-2 L2A (Earth Search)"], models: ["chg001-change"],
    note: "Statistical change is not damage. Prefer same-season dates.",
    fields: [{ key: "before_start", label: "Before: from", kind: "date", default: daysAgo(400) }, { key: "before_end", label: "Before: to", kind: "date", default: daysAgo(370) },
      { key: "after_start", label: "After: from", kind: "date", default: daysAgo(35) }, { key: "after_end", label: "After: to", kind: "date", default: daysAgo(5) },
      { key: "max_cloud", label: "Max cloud (%)", kind: "number", default: 20, min: 0, max: 100 }] },
  data_fusion: { key: "data_fusion", engineId: "AETHER-FUS-001", title: "Multimodal data fusion", region: "bbox", maxAreaDeg2: 0.05, hazardType: "fusion", category: "context",
    datasets: ["Sentinel-1 RTC", "Copernicus DEM", "Open-Meteo GFS precipitation"], models: ["fus001-alignment"],
    note: "Aligns layers without inventing resolution; the coarsest contributing layer limits interpretation.",
    fields: [{ key: "target_time", label: "Target time (UTC)", kind: "datetime", default: `${daysAgo(3)}T06:00` },
      { key: "resolution_deg", label: "Grid resolution (°)", kind: "number", default: 0.001, min: 0.0002, max: 0.05, step: 0.0001 },
      { key: "tolerance_h", label: "Time tolerance (h)", kind: "number", default: 144, min: 1, max: 480 }] },
};

export const bboxArea = (b: number[]) => (b.length === 4 ? Math.max(0, b[2] - b[0]) * Math.max(0, b[3] - b[1]) : 0);

/** Build the API request body; returns an error string instead when inputs are invalid. */
export function buildRequest(spec: EngineSpec, values: Record<string, string>, region: { bbox?: number[]; point?: [number, number]; assetId?: string }):
  { request?: Record<string, unknown>; error?: string } {
  const req: Record<string, unknown> = { type: spec.key };
  if (spec.region === "bbox") {
    if (!region.bbox) return { error: "Draw or enter a bounding box." };
    const a = bboxArea(region.bbox);
    if (spec.maxAreaDeg2 && a > spec.maxAreaDeg2) return { error: `Area ${a.toFixed(3)} deg² exceeds the ${spec.maxAreaDeg2} deg² limit for this engine.` };
    req.bbox = region.bbox.map((x) => Math.round(x * 1e5) / 1e5);
  } else if (spec.region === "point" || spec.region === "asset_or_point") {
    if (spec.region === "asset_or_point" && region.assetId) req.asset_id = region.assetId;
    else if (region.point) { req.longitude = region.point[0]; req.latitude = region.point[1]; }
    else return { error: spec.region === "point" ? "Place a point on the map." : "Select an asset or place a point." };
  }
  for (const f of spec.fields) {
    const raw = values[f.key] ?? (f.default !== undefined ? String(f.default) : "");
    if (raw === "") continue;
    if (f.kind === "number") {
      const v = Number(raw);
      if (!Number.isFinite(v)) return { error: `${f.label}: not a number` };
      if ((f.min !== undefined && v < f.min) || (f.max !== undefined && v > f.max)) return { error: `${f.label} must be between ${f.min} and ${f.max}.` };
      req[f.key] = v;
    } else if (f.kind === "datetime") req[f.key] = raw.length === 16 ? `${raw}:00Z` : raw;
    else req[f.key] = raw;
  }
  if (spec.key === "change_detection" && String(req.after_start) <= String(req.before_end)) return { error: "The 'after' window must start after the 'before' window ends." };
  if (spec.key === "flood_detection" && (String(req.event_date) < "2014-10-01" || String(req.event_date) > today())) return { error: "Event date must be between 2014-10-01 and today." };
  return { request: req };
}

export const MODEL_STATUS_TONE: Record<string, "ok" | "cyan" | "accent" | "warn" | "neutral" | "alert"> = {
  validated_within_scope: "ok", scientifically_evaluated: "cyan", software_tested: "accent", trained: "accent", experimental: "warn", deprecated: "neutral", blocked: "alert",
};
export const MODEL_STATUS_LABEL: Record<string, string> = {
  validated_within_scope: "Validated within scope", scientifically_evaluated: "Scientifically evaluated", software_tested: "Software tested",
  trained: "Trained", experimental: "Experimental", deprecated: "Deprecated", blocked: "Blocked",
};
export const EXPOSURE_TONE: Record<string, "alert" | "warn" | "ok" | "neutral"> = {
  intersects: "alert", within_radius: "warn", threshold_exceeded: "alert", approaching_limits: "warn", not_exposed: "ok", within_limits: "ok",
  insufficient_information: "neutral", no_hazard_geometry: "neutral",
};

export interface JobEnvelope { job: { id: string; status: string; job_type: string; error?: { message?: string } | null; queued_at: string; completed_at?: string | null };
  results: { result: Record<string, unknown> }[] }
