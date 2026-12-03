"use client";
import Link from "next/link";
import { useCallback, useMemo, useRef, useState } from "react";
import { Maximize2, Minimize2, PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, Search } from "lucide-react";
import { GlobeClient } from "@/components/globe/globe-client";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { DataState, ErrorState, EmptyState } from "@/components/system/states";
import { ScientificDetails, ScientificInfo } from "@/components/system/science";
import { useAether, VARIABLE_LABEL, type SeriesEnvelope } from "@/lib/science";
import type { AssetGeo } from "@/lib/types";
import { cn, formatUtc } from "@/lib/utils";

interface GeoResult { name: string; admin1?: string; country?: string; latitude: number; longitude: number }
const HAZARDS: [string, string][] = [["/earth/flood-intelligence", "Flood"], ["/earth/wildfire-intelligence", "Wildfire"], ["/earth/heatwave-intelligence", "Heatwave"],
  ["/earth/extreme-weather", "Severe weather"], ["/earth/cyclone-intelligence", "Cyclone"], ["/earth/drought-intelligence", "Drought"],
  ["/earth/change-detection", "Environmental change"], ["/earth/satellite-observations", "Satellite imagery"]];
const NEARBY_KM = 50;
const nowMs = () => Date.now();

function haversineKm(a: { lat: number; lon: number }, b: { lat: number; lon: number }) {
  const r = Math.PI / 180, dLat = (b.lat - a.lat) * r, dLon = (b.lon - a.lon) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLon / 2) ** 2;
  return 2 * 6371.0088 * Math.asin(Math.sqrt(h));
}

/** Three-panel geospatial workspace: controls (left) · globe (centre) · inspector (right). Panels collapse; the whole
 *  workspace can go full screen. The globe keeps its own layer controls (atmosphere grid, fires, satellites). */
export function EarthWorkspace({ assets }: { assets: AssetGeo[] }) {
  const root = useRef<HTMLDivElement>(null);
  const [left, setLeft] = useState(true);
  const [right, setRight] = useState(true);
  const [full, setFull] = useState(false);
  const [place, setPlace] = useState<{ lat: number; lon: number; name?: string } | null>(null);
  const [focus, setFocus] = useState<{ lat: number; lon: number; key: number } | null>(null);
  const focusSeq = useRef(0);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState<string | null>(null);
  const results = useAether<{ results: GeoResult[] }>(search ? `v1/geocode?q=${encodeURIComponent(search)}` : null);

  const onPick = useCallback((lat: number, lon: number) => setPlace((p) => (p && Math.abs(p.lat - lat) < 1e-6 && Math.abs(p.lon - lon) < 1e-6 ? p : { lat, lon })), []);
  function choose(g: GeoResult) {
    setPlace({ lat: g.latitude, lon: g.longitude, name: [g.name, g.admin1, g.country].filter(Boolean).join(", ") });
    focusSeq.current += 1;
    setFocus({ lat: g.latitude, lon: g.longitude, key: focusSeq.current });
    setSearch(null);
  }
  async function toggleFull() {
    try {
      if (!document.fullscreenElement) { await root.current?.requestFullscreen(); setFull(true); } else { await document.exitFullscreen(); setFull(false); }
    } catch { setFull((f) => !f); /* fullscreen API unavailable: fall back to a fixed overlay */ }
  }

  const nearby = useMemo(() => !place ? [] : assets.filter((a) => a.latitude != null && a.longitude != null)
    .map((a) => ({ a, km: haversineKm(place, { lat: a.latitude as number, lon: a.longitude as number }) }))
    .filter((x) => x.km <= NEARBY_KM).sort((x, y) => x.km - y.km).slice(0, 12), [assets, place]);

  return (
    <div ref={root} className={cn("flex h-[calc(100dvh-var(--topbar-h)-118px)] min-h-[520px] bg-bg", full && "fixed inset-0 z-50 h-dvh")}>
      {left && (
        <aside aria-label="Map controls" className="hidden w-72 shrink-0 flex-col overflow-y-auto border-r border-line md:flex">
          <form className="space-y-2 border-b border-line p-3" onSubmit={(e) => { e.preventDefault(); if (q.trim().length >= 2) setSearch(q.trim()); }}>
            <label htmlFor="place-q" className="text-xs font-medium text-muted">Find a place</label>
            <div className="flex gap-1.5"><Input id="place-q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="City, district or region" className="h-8" />
              <button className="rounded-md border border-line-strong px-2 text-muted hover:text-fg" aria-label="Search place"><Search className="size-4" /></button></div>
            {search && (results.data ? (
              results.data.results.length ? <ul className="max-h-56 overflow-auto rounded-md border border-line text-sm">{results.data.results.map((g) => (
                <li key={`${g.latitude},${g.longitude}`}><button type="button" onClick={() => choose(g)} className="w-full px-2 py-1.5 text-left hover:bg-panel-2">
                  {g.name}<span className="text-xs text-faint"> {[g.admin1, g.country].filter(Boolean).join(", ")}</span></button></li>))}</ul>
                : <p className="text-xs text-muted">No matching place.</p>
            ) : results.loading && !results.kind ? <p className="text-xs text-faint">Searching…</p> : <ErrorState compact kind={results.kind} message={results.error} retryIn={results.retryIn} onRetry={results.reload} />)}
            <p className="text-[11px] text-faint">Or click anywhere on the globe. Place search: Open-Meteo geocoding (GeoNames, CC BY 4.0).</p>
          </form>
          <div className="space-y-2 p-3">
            <div className="text-xs font-medium text-muted">Hazards</div>
            <ul className="grid grid-cols-2 gap-1.5 text-sm">{HAZARDS.map(([href, label]) => (
              <li key={href}><Link href={place ? `${href}?lat=${place.lat.toFixed(4)}&lon=${place.lon.toFixed(4)}` : href}
                className="block rounded-md border border-line px-2 py-1.5 text-fg hover:border-line-strong">{label}</Link></li>))}</ul>
            <p className="text-[11px] text-faint">Layers (model temperature grid, active fires, satellites, your assets) are in the globe&apos;s layer menu.</p>
          </div>
        </aside>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-9 shrink-0 items-center gap-1 border-b border-line px-2 text-xs text-muted no-print" role="toolbar" aria-label="Map workspace">
          <button onClick={() => setLeft(!left)} aria-pressed={left} className="hidden h-7 items-center gap-1.5 rounded-md px-2 hover:bg-panel-2 hover:text-fg md:inline-flex">
            {left ? <PanelLeftClose className="size-4" /> : <PanelLeftOpen className="size-4" />}<span>{left ? "Hide controls" : "Show controls"}</span></button>
          <span className="num ml-2 hidden truncate text-faint sm:inline">{place ? `${place.name ?? "Point"} · ${place.lat.toFixed(3)}°, ${place.lon.toFixed(3)}°` : "No location selected"}</span>
          <div className="ml-auto flex items-center gap-1">
            <button onClick={toggleFull} aria-pressed={full} className="inline-flex h-7 items-center gap-1.5 rounded-md px-2 hover:bg-panel-2 hover:text-fg">
              {full ? <Minimize2 className="size-4" /> : <Maximize2 className="size-4" />}<span>{full ? "Exit full screen" : "Full screen"}</span></button>
            <button onClick={() => setRight(!right)} aria-pressed={right} className="hidden h-7 items-center gap-1.5 rounded-md px-2 hover:bg-panel-2 hover:text-fg lg:inline-flex">
              {right ? <PanelRightClose className="size-4" /> : <PanelRightOpen className="size-4" />}<span>{right ? "Hide inspector" : "Show inspector"}</span></button>
          </div>
        </div>
        <div className="relative min-h-0 flex-1">
        <GlobeClient assets={assets} mode="earth" onPick={onPick} focus={focus} />
        </div>
      </div>
      {right && (
        <aside aria-label="Inspector" className="hidden w-80 shrink-0 overflow-y-auto border-l border-line lg:block">
          {!place ? <div className="p-4"><EmptyState title="Select a location">Search for a place or click the globe to see current conditions there and which of your assets are nearby.</EmptyState></div>
            : <Inspector place={place} nearby={nearby} />}
        </aside>
      )}
    </div>
  );
}

function Inspector({ place, nearby }: { place: { lat: number; lon: number; name?: string }; nearby: { a: AssetGeo; km: number }[] }) {
  const vars = "air_temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,wind_gusts_10m,pressure_msl";
  const cond = useAether<SeriesEnvelope>(`v1/atmosphere/point?latitude=${place.lat.toFixed(4)}&longitude=${place.lon.toFixed(4)}&variables=${vars}&past_days=0&forecast_days=1`);
  return (
    <div className="space-y-4 p-3 text-sm">
      <div>
        <div className="font-medium text-fg">{place.name ?? "Selected point"}</div>
        <div className="num text-xs text-faint">{place.lat.toFixed(4)}°, {place.lon.toFixed(4)}°</div>
      </div>
      <section className="space-y-2">
        <div className="flex items-center gap-2"><h2 className="text-xs font-medium text-muted">Conditions now</h2><Badge tone="violet">model output</Badge></div>
        <DataState q={cond} loadingLines={4}>{(e) => {
          const now = nowMs();
          const rows = Object.entries(e.data?.series ?? {}).map(([v, s]) => {
            const past = s.points.filter((p) => p[1] != null && Date.parse(p[0]) <= now);
            const last = past[past.length - 1];
            return { v, unit: s.unit, value: last?.[1] ?? null, at: last?.[0] ?? null };
          });
          return (
            <div className="space-y-2">
              <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 text-xs">
                {rows.map((r) => <div key={r.v} className="contents"><dt className="text-muted">{VARIABLE_LABEL[r.v] ?? r.v}</dt><dd className="num text-right text-fg">{r.value == null ? "—" : `${r.value.toFixed(1)} ${r.unit}`}</dd></div>)}
              </dl>
              <p className="text-[11px] text-faint">Latest hourly value at or before now, {rows[0]?.at ? formatUtc(rows[0].at) : "—"}. Model grid value, not a station measurement.</p>
              <ScientificDetails title="Source and limitations">
                <ScientificInfo dataClass={e.observation_kinds.join(", ")} source={`${e.provenance.provider} — ${e.provenance.dataset}`} retrievedAt={formatUtc(e.provenance.retrieved_at)} limitations={e.limitations} />
              </ScientificDetails>
            </div>
          );
        }}</DataState>
      </section>
      <section className="space-y-2">
        <h2 className="text-xs font-medium text-muted">Your assets within {NEARBY_KM} km</h2>
        {nearby.length === 0 ? <p className="text-xs text-muted">None of your mapped assets are within {NEARBY_KM} km.</p> : (
          <ul className="divide-y divide-line">{nearby.map(({ a, km }) => (
            <li key={a.id} className="flex items-center gap-2 py-1.5 text-xs"><Link href={`/infrastructure/assets/${a.id}`} className="min-w-0 flex-1 truncate text-fg hover:text-accent">{a.name}</Link>
              <span className="num text-faint">{km.toFixed(1)} km</span></li>))}</ul>
        )}
        <p className="text-[11px] text-faint">Distance from the asset&apos;s reference point (great-circle). Proximity is exposure context, not damage.</p>
      </section>
    </div>
  );
}
