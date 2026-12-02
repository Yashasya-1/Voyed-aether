"use client";
import { errorMessage } from "@/lib/science";

/** Types mirroring services/api/app/routers/infrastructure.py */
export interface ParamDef { key: string; label: string; section: string; kind: string; unit: string | null; minimum: number | null; maximum: number | null; options: string[]; help: string }
export interface InfraType { code: string; label: string; group: string; group_code: string; group_label: string; domain: "terrestrial" | "orbital";
  geometry_kinds: string[]; exposure_variables: string[]; functional: boolean; schema: ParamDef[]; schema_kind: string }
export interface Catalogue { groups: Record<string, string>; types: InfraType[]; provenance: Record<string, string>; threshold_variables: Record<string, string>; threshold_sources: string[] }
export interface AssetRow { id: string; organisation_id: string; name: string; asset_code: string | null; category: string; category_label: string; group_code: string;
  domain: "terrestrial" | "orbital"; status: string; operational_status: string; criticality: number | null; monitoring_priority: number; latitude: number | null;
  longitude: number | null; geometry_kind: string | null; updated_at: string; geometry_geojson?: GeoJSONGeometry | null; description?: string | null;
  construction_date?: string | null; responsible_person?: string | null; elevation_m?: number | null; created_at?: string }
export type GeoJSONGeometry = { type: "Point" | "LineString" | "MultiLineString" | "Polygon" | "MultiPolygon"; coordinates: unknown };
export interface Parameter { id: string; key: string; section: string; value_num: number | null; value_text: string | null; value_json: unknown; unit: string | null;
  provenance: string; source_reference: string | null; uncertainty: string | null; updated_at: string }
export interface Threshold { id: string; name: string; variable: string; operator: "above" | "below"; limit_value: number; unit: string; approach_margin: number | null;
  min_duration_minutes: number; condition_group: string | null; applies_to: "observed" | "forecast" | "both"; source_type: string; source_reference: string; enabled: boolean }
export interface Monitoring { id: string; variables: string[]; interval_minutes: number; priority: number; status: string; alert_preferences: { min_class: string; cooldown_minutes: number };
  last_evaluated_at: string | null; last_success_at: string | null; next_due_at: string | null; last_error: string | null }
export interface AssetDetail { asset: AssetRow; parameters: Parameter[]; thresholds: Threshold[]; spacecraft: Record<string, unknown>[]; element_sets: Record<string, unknown>[];
  monitoring: Monitoring[]; vulnerability: unknown[]; groups: { group_id: string; asset_groups: { name: string } }[];
  recent_exposure: { id: string; mode: string; engine: string; summary: Record<string, unknown>; overall_class: string | null; created_at: string }[];
  type: { code: string; label: string; group: string; domain: string; functional: boolean; exposure_variables: string[]; schema: ParamDef[] }; limitations: string[] }
export interface AlertRow { id: string; asset_id: string | null; severity: string; title: string; body: string | null; source: string | null; data_class: string; classification: string | null;
  occurrences: number; raised_at: string; last_seen_at: string | null; acknowledged_at: string | null; acknowledged_by: string | null; infrastructure_assets?: { name: string; category: string } | null }

export const PROVENANCE_LABEL: Record<string, string> = {
  user_provided: "User-provided", manufacturer_specification: "Manufacturer spec", public_source: "Public source",
  model_estimate: "Model estimate", engineering_assumption: "Engineering assumption", unknown: "Unknown",
};
export const PROVENANCE_TONE: Record<string, "ok" | "accent" | "cyan" | "violet" | "warn" | "neutral"> = {
  manufacturer_specification: "ok", public_source: "cyan", user_provided: "accent", model_estimate: "violet", engineering_assumption: "warn", unknown: "neutral",
};
export const CLASS_LABEL: Record<string, string> = { within_limits: "Within configured limits", approaching_limits: "Approaching configured limits",
  threshold_exceeded: "Threshold exceeded", insufficient_information: "Insufficient information" };
export const CLASS_TONE: Record<string, "ok" | "warn" | "alert" | "neutral"> = { within_limits: "ok", approaching_limits: "warn", threshold_exceeded: "alert", insufficient_information: "neutral" };
export const VAR_LABEL: Record<string, string> = { air_temperature_2m: "Air temperature (2 m)", surface_temperature: "Surface temperature", pressure_msl: "MSL pressure",
  relative_humidity_2m: "Relative humidity", precipitation: "Precipitation", wind_speed_10m: "Wind speed (10 m)", wind_direction_10m: "Wind direction (10 m)",
  wind_gusts_10m: "Wind gusts (10 m)", cloud_cover: "Cloud cover", visibility: "Visibility", shortwave_radiation: "Shortwave radiation",
  soil_moisture_surface: "Surface soil moisture", fire_proximity: "Nearby fire detections", kp_index: "Kp index", dst_index: "Dst index",
  proton_flux_ge10mev: "≥10 MeV protons", xray_flux_long: "X-ray flux", solar_wind_speed: "Solar wind speed", imf_bz_gsm: "IMF Bz", thermospheric_density: "Thermospheric density",
  air_temperature_2m_max: "Daily max temperature", wind_speed_10m_max: "Daily max wind", surface_pressure: "Surface pressure" };
export const UNIT_LABEL: Record<string, string> = { degC: "°C", "W/m2": "W/m²", "m3/m3": "m³/m³", deg: "°" };
export const unit = (u: string | null | undefined) => (u ? UNIT_LABEL[u] ?? u : "");

/** Threshold *name* suggestions per type. No values are ever suggested: limits must come from a cited source. */
export const THRESHOLD_SUGGESTIONS: Record<string, { name: string; variable: string; operator: "above" | "below" }[]> = {
  solar_farm: [{ name: "Maximum operating ambient temperature", variable: "air_temperature_2m", operator: "above" },
    { name: "Maximum wind gust tolerance", variable: "wind_gusts_10m", operator: "above" },
    { name: "Minimum operating irradiance", variable: "shortwave_radiation", operator: "below" },
    { name: "Heavy precipitation (flooding proxy)", variable: "precipitation", operator: "above" }],
  airport: [{ name: "Wind speed limit", variable: "wind_speed_10m", operator: "above" }, { name: "Gust limit", variable: "wind_gusts_10m", operator: "above" },
    { name: "Minimum visibility", variable: "visibility", operator: "below" }, { name: "Heavy precipitation", variable: "precipitation", operator: "above" },
    { name: "High temperature (performance)", variable: "air_temperature_2m", operator: "above" }],
  wind_farm: [{ name: "Cut-out wind (10 m proxy — state shear assumption)", variable: "wind_gusts_10m", operator: "above" },
    { name: "Cut-in wind (10 m proxy)", variable: "wind_speed_10m", operator: "below" }, { name: "Equipment temperature limit", variable: "air_temperature_2m", operator: "above" }],
  data_centre: [{ name: "Cooling design ambient temperature", variable: "air_temperature_2m", operator: "above" }],
  transmission_line: [{ name: "Ambient temperature for conductor rating", variable: "air_temperature_2m", operator: "above" }, { name: "Wind gust limit", variable: "wind_gusts_10m", operator: "above" }],
  railway: [{ name: "High ambient temperature (rail buckling procedures)", variable: "air_temperature_2m", operator: "above" }, { name: "Heavy precipitation", variable: "precipitation", operator: "above" }],
  highway: [{ name: "Heavy precipitation", variable: "precipitation", operator: "above" }],
  bridge: [{ name: "Heavy precipitation", variable: "precipitation", operator: "above" }, { name: "Wind gust limit", variable: "wind_gusts_10m", operator: "above" }],
};

export type ApiResult<T> = { ok: boolean; status: number; data: T | null; error: string | null };

export async function api<T>(method: "GET" | "POST" | "PATCH" | "PUT" | "DELETE", path: string, body?: unknown): Promise<ApiResult<T>> {
  try {
    const isForm = typeof FormData !== "undefined" && body instanceof FormData;
    const r = await fetch(`/api/aether/${path}`, { method, cache: "no-store",
      body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
      headers: body === undefined || isForm ? undefined : { "Content-Type": "application/json" } });
    const j = await r.json().catch(() => null);
    return r.ok ? { ok: true, status: r.status, data: j as T, error: null } : { ok: false, status: r.status, data: null, error: errorMessage(j, r.status) };
  } catch {
    return { ok: false, status: 0, data: null, error: "Network error contacting the platform." };
  }
}

export function paramValue(p: Parameter): string {
  if (p.provenance === "unknown") return "unknown";
  if (p.value_num != null) return `${p.value_num}${p.unit ? ` ${unit(p.unit)}` : ""}`;
  if (p.value_json != null) return JSON.stringify(p.value_json);
  return p.value_text ?? "";
}
