"use client";
import { Map as MapIcon } from "lucide-react";
import { useSyncExternalStore } from "react";
import { BASEMAPS, currentBasemap, DEFAULT_BASEMAP, subscribeBasemap, type BasemapId } from "./basemaps";

/** The user's basemap choice (shared by every map, persisted per browser). */
export function useBasemap(): BasemapId { return useSyncExternalStore(subscribeBasemap, currentBasemap, () => DEFAULT_BASEMAP); }

/** Compact basemap switcher shown on every Cesium map, with the attribution the tile licences require. */
export function BasemapPicker({ value, onChange, note, className }: { value: BasemapId; onChange: (id: BasemapId) => void; note?: string | null; className?: string }) {
  const chosen = BASEMAPS.find((b) => b.id === value) ?? BASEMAPS[0];
  // when the tile service is unreachable the offline basemap is shown: credit what is actually on screen
  const current = note ? BASEMAPS.find((b) => b.id === "offline")! : chosen;
  return (
    <div className={`pointer-events-auto max-w-[min(340px,calc(100%-24px))] rounded border border-line-strong bg-surface/95 p-1.5 text-[11px] shadow ${className ?? ""}`}>
      <label className="flex items-center gap-1.5">
        <MapIcon className="size-3.5 text-muted" aria-hidden />
        <span className="sr-only">Basemap</span>
        <select value={value} onChange={(e) => onChange(e.target.value as BasemapId)} title={chosen.hint}
          className="h-7 min-w-0 flex-1 rounded-[3px] border border-line-strong bg-bg px-1 text-xs text-fg" aria-label="Basemap">
          {BASEMAPS.map((b) => <option key={b.id} value={b.id}>{b.label}</option>)}
        </select>
      </label>
      {note && <p className="mt-1 text-warn" role="status">{note}</p>}
      <p className="mt-1 line-clamp-2 text-[10px] leading-snug text-faint hover:line-clamp-none [&_a]:underline" dangerouslySetInnerHTML={{ __html: current.attributionHtml }} />
    </div>
  );
}
