"use client";
import { useSyncExternalStore } from "react";
import { PREFERENCES_KEY as KEY } from "./theme-bootstrap";

/** Per-browser display preferences (theme, information depth). Stored in localStorage when available; storage can be
 *  blocked or cleared, so every read has a default and every write is best-effort. Never used for scientific state. */
export type Theme = "dark" | "light" | "system";
export type ViewMode = "standard" | "research";
export interface Preferences { theme: Theme; view: ViewMode; reduceMotion: boolean }
export const DEFAULT_PREFERENCES: Preferences = { theme: "dark", view: "standard", reduceMotion: false };
const EVENT = "va-preferences-change";

function read(): Preferences {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? { ...DEFAULT_PREFERENCES, ...(JSON.parse(raw) as Partial<Preferences>) } : DEFAULT_PREFERENCES;
  } catch { return DEFAULT_PREFERENCES; }
}
let cache: { raw: string | null; value: Preferences } = { raw: null, value: DEFAULT_PREFERENCES };
function snapshot(): Preferences {
  let raw: string | null = null;
  try { raw = localStorage.getItem(KEY); } catch { raw = null; }
  if (raw !== cache.raw) cache = { raw, value: read() };
  return cache.value;
}
function subscribe(cb: () => void) {
  window.addEventListener(EVENT, cb);
  window.addEventListener("storage", cb);
  return () => { window.removeEventListener(EVENT, cb); window.removeEventListener("storage", cb); };
}

export function applyTheme(theme: Theme) {
  const dark = theme === "dark" || (theme === "system" && window.matchMedia?.("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}

export function setPreferences(patch: Partial<Preferences>) {
  const next = { ...snapshot(), ...patch };
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* storage unavailable: applies to this page view only */ cache = { raw: "__mem__", value: next }; }
  if (patch.theme) applyTheme(next.theme);
  window.dispatchEvent(new Event(EVENT));
}

export function usePreferences(): Preferences {
  return useSyncExternalStore(subscribe, snapshot, () => DEFAULT_PREFERENCES);
}
