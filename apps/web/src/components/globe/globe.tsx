"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { Crosshair, Layers, Loader2, Search, SquareDashed } from "lucide-react";
import type { AssetGeo, Envelope, OrbitalTracks } from "@/lib/types";
import { DataClassBadge, FreshnessBadge } from "@/components/data/indicators";
import { formatUtc, ageLabel } from "@/lib/utils";
import { applyBasemap, crispen, currentBasemap, storeBasemap, type BasemapId } from "./basemaps";
import { BasemapPicker, useBasemap } from "./basemap-picker";
import { parseLatLon } from "@/lib/geo";
import { errorMessage } from "@/lib/science";
import { colourFor, SCALES, type ScaleKey } from "./scales";

type CesiumNS = typeof import("cesium");
type LayerState = { satellites: boolean; orbits: boolean; infrastructure: boolean; labels: boolean };
interface GridResp { variable: string; unit: string; kind: string; underlying_system: string; points: { latitude: number; longitude: number; value: number | null; time: string | null }[];
  provenance: { retrieved_at: string; provider: string }; spacing_deg: [number, number]; limitations: string[] }
interface FireResp { detections: { latitude: number; longitude: number; time: string; frp_MW: number | null }[]; count: number; provenance: { retrieved_at: string } }
interface SatResp { object: { norad_id: number; name: string; epoch: string; period_min: number; inclination_deg: number; frame_note: string }; propagated_at: string;
  current: { latitude_deg: number; longitude_deg: number; altitude_km: number } | null; element_age_days: number; stale_elements: boolean; track: [string, number, number, number][] }
interface GeoResult { name: string; admin1?: string; country?: string; latitude: number; longitude: number }

const INDIA_BOX: [number, number, number, number] = [68, 6, 98, 37.5];

export function webglAvailable(): boolean {
  try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); } catch { return false; }
}

async function getJson<T>(path: string): Promise<{ data: T | null; error: string | null }> {
  try {
    const r = await fetch(`/api/aether/${path}`, { cache: "no-store" });
    const b = await r.json().catch(() => null);
    return r.ok ? { data: b as T, error: null } : { data: null, error: errorMessage(b, r.status) };
  } catch { return { data: null, error: "Network error" }; }
}

export interface GlobeProps {
  assets: AssetGeo[]; mode: "earth" | "space";
  /** Phase 4.6 map workspace: report the picked location to the inspector, and accept an external fly-to target. */
  onPick?: (lat: number, lon: number) => void;
  focus?: { lat: number; lon: number; key: number } | null;
}

export default function Globe({ assets, mode, onPick, focus }: GlobeProps) {
  const container = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<any>(null);
  const cesiumRef = useRef<CesiumNS | null>(null);
  const src = useRef<Record<string, any>>({});
  const pickHandler = useRef<((lat: number, lon: number) => void) | null>(null);
  const [phase, setPhase] = useState<"loading" | "ready" | "error">("loading");
  const [initError, setInitError] = useState<string | null>(null);
  const [tracks, setTracks] = useState<Envelope<OrbitalTracks> | null>(null);
  const [tracksMsg, setTracksMsg] = useState<string | null>(null);
  const [layers, setLayers] = useState<LayerState>({ satellites: true, orbits: true, infrastructure: true, labels: true });
  const [picked, setPicked] = useState<{ lat: number; lon: number } | null>(null);
  const [query, setQuery] = useState("");
  const [searchMsg, setSearchMsg] = useState<string | null>(null);
  const [geoResults, setGeoResults] = useState<GeoResult[]>([]);
  const [showLayers, setShowLayers] = useState(false);
  // scientific layers
  const [gridVar, setGridVar] = useState<ScaleKey | "">(mode === "earth" ? "air_temperature_2m" : "");
  const [gridBox, setGridBox] = useState<[number, number, number, number]>(INDIA_BOX);
  const [gridOpacity, setGridOpacity] = useState(0.85);
  const [grid, setGrid] = useState<GridResp | null>(null);
  const [gridMsg, setGridMsg] = useState<string | null>(null);
  const [gridLoading, setGridLoading] = useState(false);
  const [firesOn, setFiresOn] = useState(false);
  const [fireOpacity, setFireOpacity] = useState(0.9);
  const [fires, setFires] = useState<FireResp | null>(null);
  const [firesMsg, setFiresMsg] = useState<string | null>(null);
  const [norad, setNorad] = useState("");
  const [sats, setSats] = useState<SatResp[]>([]);
  const [satMsg, setSatMsg] = useState<string | null>(null);
  const [regionPick, setRegionPick] = useState<number[] | null>(null);
  const basemap = useBasemap();
  const [basemapNote, setBasemapNote] = useState<string | null>(null);
  const [legendOpen, setLegendOpen] = useState(true);

  function chooseBasemap(id: BasemapId) {
    storeBasemap(id); setBasemapNote(null);
    const Cesium = cesiumRef.current, viewer = viewerRef.current;
    if (Cesium && viewer) applyBasemap(Cesium, viewer, id, setBasemapNote);
  }

  // ---- initialise Cesium (client only; no Cesium ion services)
  useEffect(() => {
    let destroyed = false;
    (async () => {
      try {
        if (!webglAvailable()) throw new Error("WebGL is not available in this browser or device.");
        (window as unknown as { CESIUM_BASE_URL: string }).CESIUM_BASE_URL = "/cesium/";
        const Cesium = await import("cesium");
        if (destroyed || !container.current) return;
        cesiumRef.current = Cesium;
        const viewer = new Cesium.Viewer(container.current, {
          baseLayer: false, terrainProvider: new Cesium.EllipsoidTerrainProvider(),
          baseLayerPicker: false, geocoder: false, homeButton: true, sceneModePicker: true, navigationHelpButton: false,
          animation: true, timeline: true, fullscreenButton: false, infoBox: true, selectionIndicator: true,
        });
        viewer.scene.backgroundColor = Cesium.Color.fromCssColorString("#07090c");
        viewer.scene.globe.baseColor = Cesium.Color.fromCssColorString("#0c0f14");
        crispen(Cesium, viewer);
        await applyBasemap(Cesium, viewer, currentBasemap(), setBasemapNote);
        if (destroyed) return;
        for (const name of ["satellites", "infrastructure", "grid", "fires", "selected", "region"]) {
          src.current[name] = new Cesium.CustomDataSource(name);
          await viewer.dataSources.add(src.current[name]);
        }
        // Phase 3: cluster registered infrastructure markers so large registries stay readable and fast
        Object.assign(src.current.infrastructure.clustering, { enabled: true, pixelRange: 36, minimumClusterSize: 3 });
        const handler = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas);
        handler.setInputAction((e: { position: unknown }) => {
          const cart = viewer.camera.pickEllipsoid(e.position as never, viewer.scene.globe.ellipsoid);
          if (!cart) return;
          const c = Cesium.Cartographic.fromCartesian(cart);
          const ll = { lat: Cesium.Math.toDegrees(c.latitude), lon: Cesium.Math.toDegrees(c.longitude) };
          setPicked(ll);
          pickHandler.current?.(ll.lat, ll.lon);
        }, Cesium.ScreenSpaceEventType.LEFT_CLICK);
        viewerRef.current = viewer;
        setLegendOpen(container.current.clientWidth >= 1000);   // small maps start with the legend folded away
        setPhase("ready");
      } catch (e) {
        if (!destroyed) { setInitError(e instanceof Error ? e.message : "The 3D globe failed to initialise."); setPhase("error"); }
      }
    })();
    return () => { destroyed = true; try { viewerRef.current?.destroy(); } catch { /* already destroyed */ } viewerRef.current = null; };
  }, []);

  // ---- stations group tracks (derived)
  useEffect(() => {
    let cancelled = false;
    getJson<Envelope<OrbitalTracks>>("v1/orbital/tracks?group=stations&minutes_before=45&minutes_after=95&step_s=60&limit=12").then(({ data, error }) => {
      if (cancelled) return;
      if (data) setTracks(data);
      if (error) setTracksMsg(error);
    });
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    const Cesium = cesiumRef.current, viewer = viewerRef.current, s = src.current.satellites;
    if (phase !== "ready" || !Cesium || !viewer || !s) return;
    s.entities.removeAll();
    let start: any = null, stop: any = null;
    for (const o of tracks?.data?.objects ?? []) {
      if (o.samples.length < 2) continue;
      const pos = new Cesium.SampledPositionProperty();
      pos.setInterpolationOptions({ interpolationDegree: 3, interpolationAlgorithm: Cesium.LagrangePolynomialApproximation });
      for (const [t, lat, lon, alt] of o.samples) pos.addSample(Cesium.JulianDate.fromIso8601(t), Cesium.Cartesian3.fromDegrees(lon, lat, alt * 1000));
      const a = Cesium.JulianDate.fromIso8601(o.samples[0][0]), b = Cesium.JulianDate.fromIso8601(o.samples[o.samples.length - 1][0]);
      start = start && Cesium.JulianDate.lessThan(start, a) ? start : a;
      stop = stop && Cesium.JulianDate.greaterThan(stop, b) ? stop : b;
      s.entities.add({ id: `sat-${o.norad_id}`, name: o.name, availability: new Cesium.TimeIntervalCollection([new Cesium.TimeInterval({ start: a, stop: b })]), position: pos,
        point: { pixelSize: 6, color: Cesium.Color.fromCssColorString("#36c2d9"), outlineColor: Cesium.Color.BLACK, outlineWidth: 1 },
        label: { text: o.name, font: "11px sans-serif", fillColor: Cesium.Color.fromCssColorString("#c7d0db"), pixelOffset: new Cesium.Cartesian2(8, -8), horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
          show: layers.labels, distanceDisplayCondition: new Cesium.DistanceDisplayCondition(0, 6.0e7) },
        path: { show: layers.orbits, leadTime: 3000, trailTime: 2700, width: 1, resolution: 60, material: Cesium.Color.fromCssColorString("#36c2d9").withAlpha(0.45) },
        description: `<p><b>NORAD ${o.norad_id}</b></p><p>DERIVED — SGP4 propagated estimate, not a tracking measurement.</p><p>Element epoch: ${o.element_epoch}</p><p>Frame: TEME → ITRS/WGS84</p>` });
    }
    if (start && stop) {
      Object.assign(viewer.clock, { startTime: start.clone(), stopTime: stop.clone(), currentTime: Cesium.JulianDate.now(), clockRange: Cesium.ClockRange.CLAMPED, multiplier: 1, shouldAnimate: true });
      viewer.timeline?.zoomTo(start, stop);
    }
  }, [phase, tracks]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---- infrastructure markers
  useEffect(() => {
    const Cesium = cesiumRef.current, s = src.current.infrastructure;
    if (phase !== "ready" || !Cesium || !s) return;
    s.entities.removeAll();
    for (const a of assets) {
      if (a.latitude == null || a.longitude == null) continue;
      s.entities.add({ id: `asset-${a.id}`, name: a.name, position: Cesium.Cartesian3.fromDegrees(a.longitude, a.latitude),
        point: { pixelSize: 8, color: Cesium.Color.fromCssColorString("#4c9eeb"), outlineColor: Cesium.Color.WHITE, outlineWidth: 1 },
        label: { text: a.name, font: "11px sans-serif", fillColor: Cesium.Color.WHITE, pixelOffset: new Cesium.Cartesian2(10, 0), horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
          show: layers.labels, distanceDisplayCondition: new Cesium.DistanceDisplayCondition(0, 8.0e6) },
        description: `<p>Category: ${a.category}</p><p>${a.latitude.toFixed(4)}, ${a.longitude.toFixed(4)}</p><p>Registered asset (your organisation)</p>` +
          `<p><a href="/infrastructure/assets/${encodeURIComponent(a.id)}" target="_blank" rel="noopener">Open asset profile, exposure and thresholds</a></p>` });
    }
  }, [phase, assets]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---- atmospheric sample grid (model output)
  useEffect(() => {
    if (phase !== "ready" || !gridVar) return;
    let cancelled = false;
    const [w, s, e, n] = gridBox;
    const t = setTimeout(() => { if (!cancelled) { setGridLoading(true); setGridMsg(null); } }, 0);
    getJson<GridResp>(`v1/atmosphere/grid?west=${w}&south=${s}&east=${e}&north=${n}&variable=${gridVar}&n=10`).then(({ data, error }) => {
      if (cancelled) return;
      setGridLoading(false); setGrid(data); setGridMsg(error);
    });
    return () => { cancelled = true; clearTimeout(t); };
  }, [phase, gridVar, gridBox]);

  useEffect(() => {
    const Cesium = cesiumRef.current, s = src.current.grid;
    if (phase !== "ready" || !Cesium || !s) return;
    s.entities.removeAll();
    if (!grid || !gridVar || grid.variable !== gridVar) return;
    for (const p of grid.points) {
      if (p.value == null) continue;
      const [r, g, b] = colourFor(gridVar as ScaleKey, p.value);
      s.entities.add({ position: Cesium.Cartesian3.fromDegrees(p.longitude, p.latitude), name: `${grid.variable} sample`,
        point: { pixelSize: 16, color: new Cesium.Color(r / 255, g / 255, b / 255, gridOpacity), outlineColor: Cesium.Color.BLACK.withAlpha(0.4 * gridOpacity), outlineWidth: 1 },
        label: { text: `${p.value.toFixed(gridVar === "pressure_msl" ? 0 : 1)}`, font: "10px sans-serif", fillColor: Cesium.Color.WHITE.withAlpha(gridOpacity), show: layers.labels,
          distanceDisplayCondition: new Cesium.DistanceDisplayCondition(0, 9.0e6), pixelOffset: new Cesium.Cartesian2(0, -14) },
        description: `<p>${grid.variable}: ${p.value} ${grid.unit}</p><p>MODEL OUTPUT (${grid.underlying_system}) — not a measurement</p><p>Valid: ${p.time} UTC</p><p>Grid point ${p.latitude.toFixed(2)}, ${p.longitude.toFixed(2)}</p>` });
    }
  }, [phase, grid, gridOpacity, layers.labels, gridVar]);

  // ---- FIRMS fires (satellite-derived)
  useEffect(() => {
    if (phase !== "ready" || !firesOn) return;
    let cancelled = false;
    const [w, s, e, n] = gridBox;
    getJson<FireResp>(`v1/eo/fires?west=${w}&south=${s}&east=${Math.min(e, w + 20)}&north=${Math.min(n, s + 20)}&days=1`).then(({ data, error }) => {
      if (!cancelled) { setFires(data); setFiresMsg(error); }
    });
    return () => { cancelled = true; };
  }, [phase, firesOn, gridBox]);

  useEffect(() => {
    const Cesium = cesiumRef.current, s = src.current.fires;
    if (phase !== "ready" || !Cesium || !s) return;
    s.entities.removeAll();
    for (const f of firesOn ? fires?.detections ?? [] : []) {
      s.entities.add({ position: Cesium.Cartesian3.fromDegrees(f.longitude, f.latitude), name: "Active fire detection",
        point: { pixelSize: Math.min(10, 3 + Math.sqrt(f.frp_MW ?? 1)), color: Cesium.Color.fromCssColorString("#ff5a2a").withAlpha(fireOpacity) },
        description: `<p>SATELLITE-DERIVED thermal anomaly (FIRMS)</p><p>${f.time}</p><p>FRP: ${f.frp_MW ?? "n/a"} MW</p>` });
    }
  }, [phase, fires, fireOpacity, firesOn]);

  // ---- individually selected satellites
  useEffect(() => {
    const Cesium = cesiumRef.current, s = src.current.selected;
    if (phase !== "ready" || !Cesium || !s) return;
    s.entities.removeAll();
    for (const o of sats) {
      const positions = o.track.map(([, lat, lon, alt]) => Cesium.Cartesian3.fromDegrees(lon, lat, alt * 1000));
      s.entities.add({ polyline: { positions, width: 1.5, material: Cesium.Color.fromCssColorString("#a48be0").withAlpha(0.8) } });
      if (o.current) s.entities.add({ position: Cesium.Cartesian3.fromDegrees(o.current.longitude_deg, o.current.latitude_deg, o.current.altitude_km * 1000), name: o.object.name,
        point: { pixelSize: 8, color: Cesium.Color.fromCssColorString("#a48be0"), outlineColor: Cesium.Color.WHITE, outlineWidth: 1 },
        label: { text: o.object.name, font: "11px sans-serif", fillColor: Cesium.Color.WHITE, pixelOffset: new Cesium.Cartesian2(10, 0), horizontalOrigin: Cesium.HorizontalOrigin.LEFT },
        description: `<p>NORAD ${o.object.norad_id} · DERIVED (SGP4)</p><p>Element epoch ${o.object.epoch} (${o.element_age_days} d old)</p><p>Propagated at ${o.propagated_at}</p><p>${o.object.frame_note}</p>` });
    }
  }, [phase, sats]);

  // ---- region selection (two clicks) draws a rectangle and re-samples layers there
  useEffect(() => {
    if (!regionPick) { pickHandler.current = null; return; }
    pickHandler.current = (lat, lon) => {
      if (regionPick.length === 0) { setRegionPick([lat, lon]); return; }
      const [lat0, lon0] = regionPick;
      const box: [number, number, number, number] = [Math.min(lon0, lon), Math.min(lat0, lat), Math.max(lon0, lon), Math.max(lat0, lat)];
      if ((box[2] - box[0]) * (box[3] - box[1]) > 2500 || box[2] - box[0] < 0.2 || box[3] - box[1] < 0.2) { setSearchMsg("Region must be between 0.2° and ~50° on each side."); setRegionPick(null); return; }
      setGridBox(box);
      setRegionPick(null);
      const Cesium = cesiumRef.current, s = src.current.region;
      if (Cesium && s) { s.entities.removeAll(); s.entities.add({ rectangle: { coordinates: Cesium.Rectangle.fromDegrees(...box), material: Cesium.Color.fromCssColorString("#4c9eeb").withAlpha(0.08),
        outline: true, outlineColor: Cesium.Color.fromCssColorString("#4c9eeb"), height: 0 } }); }
    };
  }, [regionPick]);

  // ---- layer visibility
  useEffect(() => {
    if (phase !== "ready") return;
    applyLayerVisibility(src.current.satellites, src.current.infrastructure, layers);
  }, [layers, phase, tracks, assets]);

  useEffect(() => {
    const Cesium = cesiumRef.current, viewer = viewerRef.current;
    if (phase !== "ready" || !Cesium || !viewer) return;
    viewer.camera.flyTo({ destination: Cesium.Cartesian3.fromDegrees(80, 21, mode === "space" ? 3.2e7 : 9e6), duration: 1.2 });
  }, [mode, phase]);

  const searchIndex = useMemo(() => [
    ...assets.map((a) => ({ id: `asset-${a.id}`, name: a.name, src: "infrastructure" })),
    ...(tracks?.data?.objects ?? []).map((o) => ({ id: `sat-${o.norad_id}`, name: `${o.name} ${o.norad_id}`, src: "satellites" })),
  ], [assets, tracks]);

  const onPickRef = useRef(onPick);
  useEffect(() => { onPickRef.current = onPick; }, [onPick]);
  useEffect(() => { if (picked) onPickRef.current?.(picked.lat, picked.lon); }, [picked]);
  useEffect(() => {
    if (!focus || phase !== "ready") return;
    const Cesium = cesiumRef.current, viewer = viewerRef.current;
    if (Cesium && viewer) viewer.camera.flyTo({ destination: Cesium.Cartesian3.fromDegrees(focus.lon, focus.lat, 4e5), duration: 1.2 });
  }, [focus, phase]);

  function flyTo(lat: number, lon: number, h = 1.5e6) {
    const Cesium = cesiumRef.current, viewer = viewerRef.current;
    if (Cesium && viewer) viewer.camera.flyTo({ destination: Cesium.Cartesian3.fromDegrees(lon, lat, h), duration: 1.2 });
    setPicked({ lat, lon });
  }

  async function onSearch(e: React.FormEvent) {
    e.preventDefault();
    setSearchMsg(null); setGeoResults([]);
    if (!query.trim()) return;
    const ll = parseLatLon(query);
    if (ll) return flyTo(ll.lat, ll.lon);
    const hit = searchIndex.find((x) => x.name.toLowerCase().includes(query.toLowerCase()));
    const entity = hit && src.current[hit.src]?.entities.getById(hit.id);
    if (entity) { viewerRef.current.flyTo(entity, { duration: 1.2 }); viewerRef.current.selectedEntity = entity; return; }
    const { data, error } = await getJson<{ results: GeoResult[] }>(`v1/geocode?q=${encodeURIComponent(query.trim())}`);
    if (data?.results.length) setGeoResults(data.results);
    else setSearchMsg(error ?? "No matching place, asset or satellite.");
  }

  async function addSatellite(e: React.FormEvent) {
    e.preventDefault();
    setSatMsg(null);
    if (!/^\d{1,9}$/.test(norad.trim())) { setSatMsg("Enter a numeric NORAD ID."); return; }
    if (sats.length >= 5) { setSatMsg("At most 5 individually selected satellites."); return; }
    const { data, error } = await getJson<SatResp>(`v1/orbital/objects/${norad.trim()}?minutes=100&step_s=60`);
    if (data) { setSats((s) => [...s.filter((x) => x.object.norad_id !== data.object.norad_id), data]); setNorad(""); } else setSatMsg(error);
  }

  const epochs = (tracks?.data?.objects ?? []).map((o) => o.element_epoch).sort();
  const scale = gridVar ? SCALES[gridVar] : null;
  const shownGrid = grid && grid.variable === gridVar ? grid : null;

  return (
    <div className="relative h-full min-h-[420px] w-full overflow-hidden bg-bg">
      {/* eslint-disable-next-line @next/next/no-css-tags */}
      <link rel="stylesheet" href="/cesium/Widgets/widgets.css" precedence="default" />
      <div ref={container} className="absolute inset-0" aria-label="Interactive 3D globe" role="application" />
      {phase === "loading" && <div className="absolute inset-0 flex items-center justify-center gap-2 text-sm text-muted"><Loader2 className="size-4 animate-spin" /> Initialising globe…</div>}
      {phase === "error" && (
        <div className="absolute inset-0 overflow-auto p-4">
          <div className="rounded border border-warn/40 bg-warn/5 p-3 text-xs"><div className="font-semibold text-warn">3D globe unavailable — tabular fallback</div>
            <p className="mt-1 text-muted">{initError} The data below is the same propagated satellite data the globe would display.</p></div>
          <FallbackTable tracks={tracks} />
        </div>
      )}
      {phase === "ready" && (
        <>
          <form onSubmit={onSearch} className="absolute left-3 top-3 z-10 flex w-[min(360px,calc(100%-112px))] items-center gap-1 rounded border border-line-strong bg-surface/95 px-2">
            <Search className="size-3.5 text-faint" />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="place · lat, lon · asset · satellite" aria-label="Search places, coordinates, assets or satellites"
              className="h-8 flex-1 bg-transparent text-xs text-fg placeholder:text-faint focus:outline-none" />
            <button type="button" onClick={() => setRegionPick(regionPick ? null : [])} aria-pressed={!!regionPick} title="Select a region (two clicks)" aria-label="Select a region (two clicks)" className={`rounded p-1 ${regionPick ? "text-accent" : "text-muted hover:text-fg"}`}><SquareDashed className="size-4" /></button>
            <button type="button" onClick={() => setShowLayers((s) => !s)} aria-expanded={showLayers} aria-label="Layers" className="rounded p-1 text-muted hover:text-fg"><Layers className="size-4" /></button>
          </form>
          {geoResults.length > 0 && (
            <ul className="absolute left-3 top-12 z-20 w-[min(360px,calc(100%-112px))] rounded border border-line-strong bg-surface text-xs">{geoResults.map((g) => (
              <li key={`${g.latitude},${g.longitude}`}><button className="w-full px-2 py-1.5 text-left hover:bg-panel-2" onClick={() => { flyTo(g.latitude, g.longitude, 4e5); setGeoResults([]); }}>
                {g.name}<span className="text-faint">{[g.admin1, g.country].filter(Boolean).join(", ") && ` · ${[g.admin1, g.country].filter(Boolean).join(", ")}`}</span></button></li>
            ))}<li className="px-2 py-1 text-[10px] text-faint">Geocoding: Open-Meteo / GeoNames (CC BY 4.0)</li></ul>
          )}
          {regionPick && <div className="absolute left-3 top-12 z-10 rounded border border-accent/50 bg-surface/95 px-2 py-1 text-[11px] text-fg">{regionPick.length ? "Click the opposite corner" : "Click the first corner of the region"}</div>}
          {showLayers && (
            <div className="absolute right-3 top-14 z-10 max-h-[calc(100%-100px)] w-72 overflow-auto rounded border border-line-strong bg-surface/95 p-3 text-xs">
              <div className="label-caps mb-1">Orbital & assets</div>
              {([["satellites", "Satellites (propagated)"], ["orbits", "Orbital trajectories"], ["infrastructure", "Registered infrastructure"], ["labels", "Labels"]] as const).map(([k, label]) => (
                <label key={k} className="flex cursor-pointer items-center gap-2 py-0.5 text-muted"><input type="checkbox" checked={layers[k]} onChange={(e) => setLayers((l) => ({ ...l, [k]: e.target.checked }))} className="accent-[var(--color-accent)]" />{label}</label>
              ))}
              <form onSubmit={addSatellite} className="mt-1 flex gap-1"><input value={norad} onChange={(e) => setNorad(e.target.value)} placeholder="Add NORAD ID" aria-label="Add satellite by NORAD ID"
                className="h-7 flex-1 rounded-[3px] border border-line-strong bg-bg px-2 text-xs" /><button className="rounded-[3px] border border-line-strong px-2 text-muted hover:text-fg">Add</button></form>
              {satMsg && <p className="mt-1 text-alert">{satMsg}</p>}
              {sats.map((o) => <p key={o.object.norad_id} className="mt-1 text-[10.5px] text-faint"><span className="text-[#a48be0]">●</span> {o.object.name} · epoch {formatUtc(o.object.epoch)} ({o.element_age_days.toFixed(1)} d{o.stale_elements ? ", STALE" : ""}) · propagated {formatUtc(o.propagated_at)}
                <button className="ml-1 text-muted hover:text-alert" onClick={() => setSats((s) => s.filter((x) => x !== o))} aria-label={`Remove ${o.object.name}`}>×</button></p>)}

              <div className="label-caps mb-1 mt-3">Atmosphere (model output)</div>
              <select value={gridVar} onChange={(e) => setGridVar(e.target.value as ScaleKey | "")} aria-label="Atmospheric layer" className="h-7 w-full rounded-[3px] border border-line-strong bg-bg px-1 text-xs">
                <option value="">Off</option>{Object.entries(SCALES).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}</select>
              {gridVar && <label className="mt-1 flex items-center gap-2 text-muted">Opacity<input type="range" min={0.1} max={1} step={0.05} value={gridOpacity} onChange={(e) => setGridOpacity(+e.target.value)} className="flex-1" /></label>}
              <div className="label-caps mb-1 mt-3">Active fires (satellite-derived)</div>
              <label className="flex cursor-pointer items-center gap-2 text-muted"><input type="checkbox" checked={firesOn} onChange={(e) => setFiresOn(e.target.checked)} className="accent-[var(--color-accent)]" />NASA FIRMS VIIRS, last 24 h</label>
              {firesOn && <label className="mt-1 flex items-center gap-2 text-muted">Opacity<input type="range" min={0.1} max={1} step={0.05} value={fireOpacity} onChange={(e) => setFireOpacity(+e.target.value)} className="flex-1" /></label>}
              {firesOn && <p className="mt-1 text-[10.5px] text-faint">{fires ? `${fires.count} detections in region (max 20°×20°)` : firesMsg ?? "Loading…"}</p>}
              <p className="mt-2 border-t border-line pt-2 text-[10.5px] leading-relaxed text-faint">Region: {gridBox.map((x) => x.toFixed(1)).join(", ")} (W,S,E,N). Use the dashed-square tool to select another region. Ionospheric and hazard layers are added only once backed by validated data.</p>
            </div>
          )}
          <BasemapPicker value={basemap} onChange={chooseBasemap} note={basemapNote} className="absolute bottom-12 right-3 z-10" />
          <button type="button" onClick={() => setLegendOpen((o) => !o)} aria-expanded={legendOpen}
            className="absolute left-3 top-14 z-10 rounded border border-line-strong bg-surface/95 px-2 py-1 text-[11px] text-muted hover:text-fg" hidden={legendOpen}>Show legend</button>
          <div hidden={!legendOpen} className="absolute left-3 top-14 z-10 max-w-[min(420px,calc(100%-24px))] space-y-1.5 rounded border border-line-strong bg-surface/95 p-2.5 text-[11px]">
            <button type="button" onClick={() => setLegendOpen(false)} className="float-right -mr-1 -mt-1 rounded px-1 text-faint hover:text-fg" aria-label="Hide legend">×</button>
            {searchMsg && <div className="border-b border-line pb-1.5 text-muted">{searchMsg}</div>}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="inline-block size-2 rounded-full bg-cyan" /><span className="text-muted">Satellites</span><DataClassBadge value="derived" />{tracks && <FreshnessBadge value={tracks.status} />}
              <span className="ml-2 inline-block size-2 rounded-full bg-accent" /><span className="text-muted">Infrastructure ({assets.filter((a) => a.latitude != null).length})</span>
            </div>
            <div className="text-faint">{tracks?.data ? <>SGP4 from CelesTrak elements · epochs {formatUtc(epochs[0])} – {formatUtc(epochs[epochs.length - 1])} · retrieved {formatUtc(tracks.provenance.retrieved_at)}</> : tracksMsg ? <span className="text-alert">Satellites unavailable: {tracksMsg}</span> : "Loading orbital data…"}</div>
            {scale && (
              <div className="border-t border-line pt-1.5">
                <div className="flex items-center justify-between text-muted"><span>{scale.label}</span><span className="text-faint">{gridLoading ? "loading…" : shownGrid ? `${shownGrid.points.filter((p) => p.value != null).length} points` : ""}</span></div>
                <div className="my-1 h-2 w-full rounded-sm" style={{ background: `linear-gradient(to right, ${scale.stops.map(([, c]) => `rgb(${c.join(",")})`).join(",")})` }} />
                <div className="num flex justify-between text-faint"><span>{scale.stops[0][0]}</span><span>{scale.unit}</span><span>{scale.stops[scale.stops.length - 1][0]}</span></div>
                {shownGrid ? <p className="text-faint">Model output · {shownGrid.underlying_system.split(" served")[0]} · valid {formatUtc(shownGrid.points.find((p) => p.time)?.time)} · sample spacing {shownGrid.spacing_deg[0]}° × {shownGrid.spacing_deg[1]}° (points, not interpolated) · retrieved {ageLabel(shownGrid.provenance.retrieved_at)} · Open-Meteo (CC BY 4.0, non-commercial)</p>
                  : gridMsg && <p className="text-alert">Layer unavailable: {gridMsg}</p>}
              </div>
            )}
            <div className="text-faint">Basemap is a background image (Sentinel-2 cloudless is a 2024 composite, not live imagery). Timeline: −45 / +95 min.</div>
            {picked && <div className="num flex items-center gap-1 text-fg"><Crosshair className="size-3" /> {picked.lat.toFixed(4)}°, {picked.lon.toFixed(4)}°</div>}
          </div>
        </>
      )}
    </div>
  );
}

/** Mutates Cesium data sources (external, imperative objects) to match the layer toggles. */
function applyLayerVisibility(sat: any, inf: any, layers: LayerState) {
  if (sat) { sat.show = layers.satellites; for (const e of sat.entities.values) { if (e.path) e.path.show = layers.orbits; if (e.label) e.label.show = layers.labels; } }
  if (inf) { inf.show = layers.infrastructure; for (const e of inf.entities.values) if (e.label) e.label.show = layers.labels; }
}

function FallbackTable({ tracks }: { tracks: Envelope<OrbitalTracks> | null }) {
  const [now] = useState(() => Date.now());
  const rows = (tracks?.data?.objects ?? []).map((o) => {
    let best = o.samples[0];
    for (const s of o.samples) if (Math.abs(new Date(s[0]).getTime() - now) < Math.abs(new Date(best[0]).getTime() - now)) best = s;
    return { o, s: best };
  });
  if (!rows.length) return <p className="mt-3 text-xs text-faint">No satellite data available.</p>;
  return (
    <table className="mt-3 w-full text-left text-xs"><thead className="text-faint"><tr><th className="py-1">Object</th><th>Lat</th><th>Lon</th><th>Alt km</th><th>Sample time</th></tr></thead>
      <tbody className="num">{rows.map(({ o, s }) => <tr key={o.norad_id} className="border-t border-line"><td className="py-1 font-sans">{o.name}</td><td>{s[1].toFixed(2)}</td><td>{s[2].toFixed(2)}</td><td>{s[3].toFixed(0)}</td><td>{formatUtc(s[0])}</td></tr>)}</tbody></table>
  );
}
