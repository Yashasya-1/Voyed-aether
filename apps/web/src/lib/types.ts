export type DataClass = "observed" | "forecast" | "historical" | "simulated" | "derived";
export type Freshness = "fresh" | "stale" | "unavailable";

export interface Provenance {
  source_id: string;
  source_name: string;
  provider: string;
  url: string;
  retrieved_at: string | null;
  licence?: string | null;
  attribution?: string | null;
}

export interface Envelope<T> {
  status: Freshness;
  data_class: DataClass;
  data: T | null;
  valid_time: string | null;
  provenance: Provenance;
  methodology?: string | null;
  model?: { id: string; version: string } | null;
  limitations: string[];
  warnings: string[];
  error?: string | null;
}

export interface KpData {
  series: { time_tag: string; kp: number; g_scale: string | null; station_count: number | null }[];
  summary: {
    latest: { time_tag: string; kp: number; g_scale: string | null; label: string } | null;
    max_24h: { time_tag: string; kp: number; g_scale: string | null } | null;
    storm_intervals_24h: number;
  };
  interval_hours: number;
}

export interface OrbitalPositions {
  group: string;
  computed_at: string;
  objects: {
    norad_id: number; name: string; latitude_deg: number; longitude_deg: number; altitude_km: number;
    speed_km_s: number; inclination_deg: number; element_epoch: string; element_age_days: number;
  }[];
}

export interface OrbitalTracks {
  group: string;
  start: string;
  step_s: number;
  objects: { norad_id: number; name: string; element_epoch: string; samples: [string, number, number, number][] }[];
}

export interface AssetGeo {
  id: string;
  name: string;
  category: string;
  domain: "terrestrial" | "orbital";
  status: string;
  criticality: number | null;
  latitude: number | null;
  longitude: number | null;
  created_at: string;
}
