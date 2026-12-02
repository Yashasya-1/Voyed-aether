"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { Crosshair, Layers, Loader2, Search } from "lucide-react";
import type { AssetGeo, Envelope, OrbitalTracks } from "@/lib/types";
import { DataClassBadge, FreshnessBadge } from "@/components/data/indicators";
import { formatUtc } from "@/lib/utils";
import { parseLatLon } from "@/lib/geo";

type CesiumNS = typeof import("cesium");
type LayerState = { satellites: boolean; orbits: boolean; infrastructure: boolean; labels: boolean };

export function webglAvailable(): boolean {
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

export default function Globe({ assets, mode }: { assets: AssetGeo[]; mode: "earth" | "space" }) {
  const container = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<any>(null);
  const cesiumRef = useRef<CesiumNS | null>(null);
  const satSource = useRef<any>(null);
  const assetSource = useRef<any>(null);
  const [phase, setPhase] = useState<"loading" | "ready" | "error">("loading");
  const [initError, setInitError] = useState<string | null>(null);
  const [tracks, setTracks] = useState<Envelope<OrbitalTracks> | null>(null);
  const [tracksMsg, setTracksMsg] = useState<string | null>(null);
  const [layers, setLayers] = useState<LayerState>({ satellites: true, orbits: true, infrastructure: true, labels: true });
  const [picked, setPicked] = useState<{ lat: number; lon: number } | null>(null);
  const [query, setQuery] = useState("");
  const [searchMsg, setSearchMsg] = useState<string | null>(null);
  const [showLayers, setShowLayers] = useState(false);

  // ---- initialise Cesium (client only)
  useEffect(() => {
    let destroyed = false;
    (async () => {
      try {
        if (!webglAvailable()) throw new Error("WebGL is not available in this browser or device.");
        (window as any).CESIUM_BASE_URL = "/cesium/";
        const Cesium = await import("cesium");
        if (destroyed || !container.current) return;
        cesiumRef.current = Cesium;
        // No Cesium ion services are used: bundled Natural Earth II imagery + ellipsoid terrain.
        const imagery = await Cesium.TileMapServiceImageryProvider.fromUrl(Cesium.buildModuleUrl("Assets/Textures/NaturalEarthII"));
        if (destroyed || !container.current) return;
        const viewer = new Cesium.Viewer(container.current, {
          baseLayer: new Cesium.ImageryLayer(imagery),
          terrainProvider: new Cesium.EllipsoidTerrainProvider(),
          baseLayerPicker: false, geocoder: false, homeButton: true, sceneModePicker: true, navigationHelpButton: false,
          animation: true, timeline: true, fullscreenButton: false, infoBox: true, selectionIndicator: true,
        });
        viewer.scene.backgroundColor = Cesium.Color.fromCssColorString("#07090c");
        viewer.scene.globe.baseColor = Cesium.Color.fromCssColorString("#0c0f14");
        viewer.scene.globe.showGroundAtmosphere = true;
        satSource.current = new Cesium.CustomDataSource("satellites");
        assetSource.current = new Cesium.CustomDataSource("infrastructure");
        await viewer.dataSources.add(satSource.current);
        await viewer.dataSources.add(assetSource.current);
        const handler = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas);
        handler.setInputAction((e: any) => {
          const cart = viewer.camera.pickEllipsoid(e.position, viewer.scene.globe.ellipsoid);
          if (!cart) return;
          const c = Cesium.Cartographic.fromCartesian(cart);
          setPicked({ lat: Cesium.Math.toDegrees(c.latitude), lon: Cesium.Math.toDegrees(c.longitude) });
        }, Cesium.ScreenSpaceEventType.LEFT_CLICK);
        viewerRef.current = viewer;
        setPhase("ready");
      } catch (e) {
        if (!destroyed) {
          setInitError(e instanceof Error ? e.message : "The 3D globe failed to initialise.");
          setPhase("error");
        }
      }
    })();
    return () => {
      destroyed = true;
      try { viewerRef.current?.destroy(); } catch { /* already destroyed */ }
      viewerRef.current = null;
    };
  }, []);

  // ---- fetch propagated tracks (derived data) from the backend via the same-origin bridge
  useEffect(() => {
    let cancelled = false;
    fetch("/api/aether/v1/orbital/tracks?group=stations&minutes_before=45&minutes_after=95&step_s=60&limit=12", { cache: "no-store" })
      .then(async (r) => {
        const body = await r.json().catch(() => null);
        if (cancelled) return;
        if (body && "status" in body) setTracks(body as Envelope<OrbitalTracks>);
        if (!r.ok) setTracksMsg((body?.error as string) || body?.detail?.message || `Orbital service responded ${r.status}`);
      })
      .catch(() => !cancelled && setTracksMsg("Orbital service is unreachable."));
    return () => { cancelled = true; };
  }, []);

  // ---- satellites
  useEffect(() => {
    const Cesium = cesiumRef.current;
    const viewer = viewerRef.current;
    const src = satSource.current;
    if (phase !== "ready" || !Cesium || !viewer || !src) return;
    src.entities.removeAll();
    const objs = tracks?.data?.objects ?? [];
    let start: any = null;
    let stop: any = null;
    for (const o of objs) {
      if (o.samples.length < 2) continue;
      const pos = new Cesium.SampledPositionProperty();
      pos.setInterpolationOptions({ interpolationDegree: 3, interpolationAlgorithm: Cesium.LagrangePolynomialApproximation });
      for (const [t, lat, lon, alt] of o.samples) pos.addSample(Cesium.JulianDate.fromIso8601(t), Cesium.Cartesian3.fromDegrees(lon, lat, alt * 1000));
      const s = Cesium.JulianDate.fromIso8601(o.samples[0][0]);
      const e = Cesium.JulianDate.fromIso8601(o.samples[o.samples.length - 1][0]);
      start = start && Cesium.JulianDate.lessThan(start, s) ? start : s;
      stop = stop && Cesium.JulianDate.greaterThan(stop, e) ? stop : e;
      src.entities.add({
        id: `sat-${o.norad_id}`,
        name: o.name,
        availability: new Cesium.TimeIntervalCollection([new Cesium.TimeInterval({ start: s, stop: e })]),
        position: pos,
        point: { pixelSize: 6, color: Cesium.Color.fromCssColorString("#36c2d9"), outlineColor: Cesium.Color.BLACK, outlineWidth: 1 },
        label: { text: o.name, font: "11px sans-serif", fillColor: Cesium.Color.fromCssColorString("#c7d0db"), pixelOffset: new Cesium.Cartesian2(8, -8),
          horizontalOrigin: Cesium.HorizontalOrigin.LEFT, show: layers.labels, distanceDisplayCondition: new Cesium.DistanceDisplayCondition(0, 6.0e7) },
        path: { show: layers.orbits, leadTime: 3000, trailTime: 2700, width: 1, resolution: 60,
          material: Cesium.Color.fromCssColorString("#36c2d9").withAlpha(0.45) },
        description: `<p><b>NORAD ${o.norad_id}</b></p><p>Data class: DERIVED — SGP4 propagated estimate, not a tracking measurement.</p><p>Element-set epoch: ${o.element_epoch}</p><p>Source: CelesTrak GP data</p>`,
      });
    }
    if (start && stop) {
      viewer.clock.startTime = start.clone();
      viewer.clock.stopTime = stop.clone();
      viewer.clock.currentTime = Cesium.JulianDate.now();
      viewer.clock.clockRange = Cesium.ClockRange.CLAMPED;
      viewer.clock.multiplier = 1;
      viewer.clock.shouldAnimate = true;
      viewer.timeline?.zoomTo(start, stop);
    }
  }, [phase, tracks]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---- infrastructure markers
  useEffect(() => {
    const Cesium = cesiumRef.current;
    const src = assetSource.current;
    if (phase !== "ready" || !Cesium || !src) return;
    src.entities.removeAll();
    for (const a of assets) {
      if (a.latitude == null || a.longitude == null) continue;
      src.entities.add({
        id: `asset-${a.id}`,
        name: a.name,
        position: Cesium.Cartesian3.fromDegrees(a.longitude, a.latitude),
        point: { pixelSize: 8, color: Cesium.Color.fromCssColorString("#4c9eeb"), outlineColor: Cesium.Color.WHITE, outlineWidth: 1 },
        label: { text: a.name, font: "11px sans-serif", fillColor: Cesium.Color.WHITE, pixelOffset: new Cesium.Cartesian2(10, 0),
          horizontalOrigin: Cesium.HorizontalOrigin.LEFT, show: layers.labels, distanceDisplayCondition: new Cesium.DistanceDisplayCondition(0, 8.0e6) },
        description: `<p>Category: ${a.category}</p><p>Location: ${a.latitude.toFixed(4)}, ${a.longitude.toFixed(4)}</p><p>Registered asset (your organisation)</p>`,
      });
    }
  }, [phase, assets]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---- layer visibility
  useEffect(() => {
    if (phase !== "ready") return;
    applyLayerVisibility(satSource.current, assetSource.current, layers);
  }, [layers, phase, tracks, assets]);

  // ---- camera framing per mode
  useEffect(() => {
    const Cesium = cesiumRef.current;
    const viewer = viewerRef.current;
    if (phase !== "ready" || !Cesium || !viewer) return;
    viewer.camera.flyTo({ destination: Cesium.Cartesian3.fromDegrees(78, 20, mode === "space" ? 3.2e7 : 1.6e7), duration: 1.2 });
  }, [mode, phase]);

  const searchIndex = useMemo(() => [
    ...assets.map((a) => ({ kind: "asset", id: `asset-${a.id}`, name: a.name })),
    ...(tracks?.data?.objects ?? []).map((o) => ({ kind: "satellite", id: `sat-${o.norad_id}`, name: `${o.name} ${o.norad_id}` })),
  ], [assets, tracks]);

  function onSearch(e: React.FormEvent) {
    e.preventDefault();
    setSearchMsg(null);
    const Cesium = cesiumRef.current;
    const viewer = viewerRef.current;
    if (!Cesium || !viewer || !query.trim()) return;
    const ll = parseLatLon(query);
    if (ll) {
      viewer.camera.flyTo({ destination: Cesium.Cartesian3.fromDegrees(ll.lon, ll.lat, 1.5e6), duration: 1.2 });
      setPicked(ll);
      return;
    }
    const q = query.toLowerCase();
    const hit = searchIndex.find((x) => x.name.toLowerCase().includes(q));
    const entity = hit && (satSource.current.entities.getById(hit.id) ?? assetSource.current.entities.getById(hit.id));
    if (entity) {
      viewer.flyTo(entity, { duration: 1.2 });
      viewer.selectedEntity = entity;
    } else {
      setSearchMsg("No matching asset or satellite. Enter coordinates as “lat, lon”. Place-name geocoding is not yet integrated.");
    }
  }

  const epochs = (tracks?.data?.objects ?? []).map((o) => o.element_epoch).sort();

  return (
    <div className="relative h-full min-h-[420px] w-full overflow-hidden bg-bg">
      {/* eslint-disable-next-line @next/next/no-css-tags */}
      <link rel="stylesheet" href="/cesium/Widgets/widgets.css" precedence="default" />
      <div ref={container} className="absolute inset-0" aria-label="Interactive 3D globe" role="application" />

      {phase === "loading" && (
        <div className="absolute inset-0 flex items-center justify-center gap-2 text-sm text-muted"><Loader2 className="size-4 animate-spin" /> Initialising globe…</div>
      )}

      {phase === "error" && (
        <div className="absolute inset-0 overflow-auto p-4">
          <div className="rounded border border-warn/40 bg-warn/5 p-3 text-xs">
            <div className="font-semibold text-warn">3D globe unavailable — tabular fallback</div>
            <p className="mt-1 text-muted">{initError} The data below is the same propagated satellite data the globe would display.</p>
          </div>
          <FallbackTable tracks={tracks} />
        </div>
      )}

      {phase === "ready" && (
        <>
          <form onSubmit={onSearch} className="absolute left-3 top-3 z-10 flex w-[min(360px,calc(100%-112px))] items-center gap-1 rounded border border-line-strong bg-surface/95 px-2">
            <Search className="size-3.5 text-faint" />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="lat, lon · asset · satellite"
              aria-label="Search coordinates, assets or satellites" className="h-8 flex-1 bg-transparent text-xs text-fg placeholder:text-faint focus:outline-none" />
            <button type="button" onClick={() => setShowLayers((s) => !s)} aria-expanded={showLayers} aria-label="Layers" className="text-muted hover:text-fg"><Layers className="size-4" /></button>
          </form>
                    {showLayers && (
            <div className="absolute right-3 top-3 z-10 w-60 rounded border border-line-strong bg-surface/95 p-3 text-xs">
              <div className="label-caps mb-2">Layers</div>
              {([["satellites", "Satellites (propagated)"], ["orbits", "Orbital trajectories"], ["infrastructure", "Registered infrastructure"], ["labels", "Labels"]] as const).map(([k, label]) => (
                <label key={k} className="flex cursor-pointer items-center gap-2 py-1 text-muted">
                  <input type="checkbox" checked={layers[k]} onChange={(e) => setLayers((l) => ({ ...l, [k]: e.target.checked }))} className="accent-[var(--color-accent)]" />{label}
                </label>
              ))}
              <div className="mt-2 border-t border-line pt-2 text-[10.5px] leading-relaxed text-faint">
                Atmospheric, hazard and ionospheric layers are not shown: they are only added once backed by validated data (Phase 2–4).
              </div>
            </div>
          )}
          <div className="absolute left-3 top-14 z-10 max-w-[min(420px,calc(100%-24px))] rounded border border-line-strong bg-surface/95 p-2.5 text-[11px]">
            {searchMsg && <div className="mb-1.5 border-b border-line pb-1.5 text-muted">{searchMsg}</div>}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="inline-block size-2 rounded-full bg-cyan" /> <span className="text-muted">Satellites</span>
              <DataClassBadge value="derived" />
              {tracks && <FreshnessBadge value={tracks.status} />}
              <span className="ml-2 inline-block size-2 rounded-full bg-accent" /> <span className="text-muted">Infrastructure ({assets.filter((a) => a.latitude != null).length})</span>
            </div>
            <div className="mt-1 text-faint">
              {tracks?.data ? <>SGP4 from CelesTrak elements · epochs {formatUtc(epochs[0])} – {formatUtc(epochs[epochs.length - 1])} · retrieved {formatUtc(tracks.provenance.retrieved_at)}</> : tracksMsg ? <span className="text-alert">Satellites unavailable: {tracksMsg}</span> : "Loading orbital data…"}
            </div>
            <div className="text-faint">Basemap: Natural Earth II (static, not live imagery). Timeline: −45 / +95 min.</div>
            {picked && <div className="num mt-1 flex items-center gap-1 text-fg"><Crosshair className="size-3" /> {picked.lat.toFixed(4)}°, {picked.lon.toFixed(4)}°</div>}
          </div>
        </>
      )}
    </div>
  );
}

/** Mutates Cesium data sources (external, imperative objects) to match the layer toggles. */
function applyLayerVisibility(sat: any, asset: any, layers: LayerState) {
  if (sat) {
    sat.show = layers.satellites;
    for (const e of sat.entities.values) {
      if (e.path) e.path.show = layers.orbits;
      if (e.label) e.label.show = layers.labels;
    }
  }
  if (asset) {
    asset.show = layers.infrastructure;
    for (const e of asset.entities.values) if (e.label) e.label.show = layers.labels;
  }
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
    <table className="mt-3 w-full text-left text-xs">
      <thead className="text-faint"><tr><th className="py-1">Object</th><th>Lat</th><th>Lon</th><th>Alt km</th><th>Sample time</th></tr></thead>
      <tbody className="num">
        {rows.map(({ o, s }) => (
          <tr key={o.norad_id} className="border-t border-line"><td className="py-1 font-sans">{o.name}</td><td>{s[1].toFixed(2)}</td><td>{s[2].toFixed(2)}</td><td>{s[3].toFixed(0)}</td><td>{formatUtc(s[0])}</td></tr>
        ))}
      </tbody>
    </table>
  );
}
