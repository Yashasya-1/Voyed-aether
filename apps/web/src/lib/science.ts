"use client";
import { useCallback, useEffect, useState } from "react";

/** Phase 2 envelope for series endpoints (mirrors services/api/app/ingest.py::bundle_response). */
export interface SeriesEnvelope {
  status: "fresh" | "stale" | "unavailable";
  freshness: { status: string; latest_time: string | null; age_hours: number | null };
  observation_kinds: string[];
  data: { series: Record<string, { unit: string; kinds: string[]; index_status: string[]; platforms: string[]; points: [string, number | null, string | null][] }> };
  requested_variables: string[];
  missing_variables: string[];
  rejected_records: number;
  provenance: { source_id: string; provider: string; dataset: string; url: string; retrieved_at: string; licence: string; attribution: string; underlying_system: string; from_cache: boolean };
  warnings: string[];
  limitations: string[];
}

export type Fetched<T> = { loading: boolean; data: T | null; error: string | null; status: number | null; reload: () => void };

export function errorMessage(body: unknown, status: number): string {
  const b = body as { detail?: { message?: string } | string; error?: string } | null;
  if (b && typeof b.detail === "object" && b.detail?.message) return b.detail.message;
  if (b && typeof b.detail === "string") return b.detail;
  return b?.error ?? `Request failed (${status})`;
}

/** Fetch JSON through the same-origin bridge. Errors are surfaced verbatim; nothing is substituted. */
export function useAether<T>(path: string | null): Fetched<T> {
  const [state, setState] = useState<Omit<Fetched<T>, "reload">>({ loading: !!path, data: null, error: null, status: null });
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  useEffect(() => {
    if (!path) return;
    let cancelled = false;
    const run = async () => {
      setState((s) => ({ ...s, loading: true }));
      try {
        const r = await fetch(`/api/aether/${path}`, { cache: "no-store" });
        const body = await r.json().catch(() => null);
        if (cancelled) return;
        setState(r.ok ? { loading: false, data: body as T, error: null, status: r.status } : { loading: false, data: null, error: errorMessage(body, r.status), status: r.status });
      } catch {
        if (!cancelled) setState({ loading: false, data: null, error: "Network error contacting the platform.", status: null });
      }
    };
    run();
    return () => { cancelled = true; };
  }, [path, tick]);
  return { ...state, reload };
}

export async function postAether<T>(path: string, body: unknown, method: "POST" | "PATCH" = "POST"): Promise<{ ok: boolean; data: T | null; error: string | null }> {
  const r = await fetch(`/api/aether/${path}`, { method, body: JSON.stringify(body), headers: { "Content-Type": "application/json" } });
  const j = await r.json().catch(() => null);
  return r.ok ? { ok: true, data: j as T, error: null } : { ok: false, data: null, error: errorMessage(j, r.status) };
}

export const KIND_LABEL: Record<string, string> = {
  direct_observation: "Direct observation", satellite_derived: "Satellite-derived", model_output: "Model output", forecast: "Forecast",
  reanalysis: "Reanalysis", derived_index: "Derived index", simulated: "Simulated", derived: "Derived",
};
export const STATUS_LABEL: Record<string, string> = { realtime_estimate: "real-time estimate", provisional: "provisional", definitive: "definitive", not_applicable: "" };

export const VARIABLE_LABEL: Record<string, string> = {
  air_temperature_2m: "Air temperature (2 m)", air_temperature_2m_max: "Max air temperature (2 m)", air_temperature_2m_min: "Min air temperature (2 m)",
  surface_temperature: "Surface temperature", pressure_msl: "Mean sea-level pressure", surface_pressure: "Surface pressure", relative_humidity_2m: "Relative humidity (2 m)",
  dew_point_2m: "Dew point (2 m)", precipitation: "Precipitation", wind_speed_10m: "Wind speed (10 m)", wind_speed_10m_max: "Max wind speed (10 m)",
  wind_direction_10m: "Wind direction (10 m)", wind_gusts_10m: "Wind gusts (10 m)", cloud_cover: "Cloud cover", visibility: "Visibility", shortwave_radiation: "Shortwave radiation",
  cape: "CAPE", soil_moisture_surface: "Soil moisture (top layer)", soil_wetness_surface: "Surface soil wetness",
  solar_wind_speed: "Solar wind speed", proton_density: "Proton density", proton_temperature: "Proton temperature", imf_bt: "IMF |B|", imf_bz_gsm: "IMF Bz (GSM)",
  xray_flux_long: "X-ray 0.1–0.8 nm", xray_flux_short: "X-ray 0.05–0.4 nm", proton_flux_ge10mev: "Protons ≥10 MeV", kp_index: "Kp", dst_index: "Dst",
};
