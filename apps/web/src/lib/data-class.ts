import type { DataClass, Freshness } from "./types";
import type { ModuleStatus } from "./navigation";

export const DATA_CLASS_META: Record<DataClass, { label: string; tone: "accent" | "violet" | "neutral" | "warn" | "cyan"; description: string }> = {
  observed: { label: "Observed", tone: "accent", description: "Measured by an instrument or network; may be provisional." },
  forecast: { label: "Forecast", tone: "violet", description: "Model prediction for a future valid time." },
  historical: { label: "Historical", tone: "neutral", description: "Archived observation or reanalysis for a past period." },
  simulated: { label: "Simulated", tone: "warn", description: "Synthetic or scenario data. Not a real measurement." },
  derived: { label: "Derived", tone: "cyan", description: "Computed from other data by a model (e.g. SGP4 propagation)." },
};

export const FRESHNESS_META: Record<Freshness, { label: string; tone: "ok" | "warn" | "alert" }> = {
  fresh: { label: "Current", tone: "ok" },
  stale: { label: "Stale", tone: "warn" },
  unavailable: { label: "Unavailable", tone: "alert" },
};

export const MODULE_STATUS_META: Record<ModuleStatus, { label: string; tone: "ok" | "warn" | "neutral" }> = {
  operational: { label: "Operational", tone: "ok" },
  partial: { label: "Partially implemented", tone: "warn" },
  planned: { label: "Not yet implemented", tone: "neutral" },
};
