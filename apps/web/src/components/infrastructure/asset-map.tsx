"use client";
import { useEffect, useRef, useState } from "react";
import { applyBasemap, crispen, currentBasemap, storeBasemap, type BasemapId } from "@/components/globe/basemaps";
import { BasemapPicker, useBasemap } from "@/components/globe/basemap-picker";
import { Loader2 } from "lucide-react";
import { webglAvailable } from "@/components/globe/globe";
import type { GeoJSONGeometry } from "@/lib/infrastructure";

type CesiumNS = typeof import("cesium");
export interface MapFeature { id: string; name: string; geometry: GeoJSONGeometry; category?: string; tone?: "normal" | "alert" | "warn"; href?: string }
export interface TrackPoint { time: string; latitude: number; longitude: number; altitude_km: number }

const COLOURS = { normal: "#4c9eeb", warn: "#f5b14c", alert: "#ef5350" };

/** Cesium map of registered asset geometries (clustered points, lines, polygons) and/or a propagated orbit track. */
export default function AssetMap({ features = [], track, height = 360, onSelect }: { features?: MapFeature[]; track?: TrackPoint[]; height?: number; onSelect?: (id: string) => void }) {
  const el = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<any>(null);
  const C = useRef<CesiumNS | null>(null);
  const ds = useRef<any>(null);
  const [ready, setReady] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const basemap = useBasemap();
  const [basemapNote, setBasemapNote] = useState<string | null>(null);
  function chooseBasemap(id: BasemapId) {
    storeBasemap(id); setBasemapNote(null);
    const Cm = C.current, vw = viewerRef.current;
    if (Cm && vw) applyBasemap(Cm, vw, id, setBasemapNote);
  }
  const selectRef = useRef(onSelect);
  useEffect(() => { selectRef.current = onSelect; }, [onSelect]);

  useEffect(() => {
    let destroyed = false;
    (async () => {
      try {
        if (!webglAvailable()) throw new Error("WebGL unavailable — the map cannot be shown on this device.");
        (window as unknown as { CESIUM_BASE_URL: string }).CESIUM_BASE_URL = "/cesium/";
        const Ce = await import("cesium");
        if (destroyed || !el.current) return;
        C.current = Ce;
        const v = new Ce.Viewer(el.current, { baseLayer: false, terrainProvider: new Ce.EllipsoidTerrainProvider(), baseLayerPicker: false,
          geocoder: false, homeButton: true, sceneModePicker: true, navigationHelpButton: false, animation: false, timeline: false, fullscreenButton: false,
          infoBox: false, selectionIndicator: true });
        v.scene.backgroundColor = Ce.Color.fromCssColorString("#07090c");
        crispen(Ce, v);
        await applyBasemap(Ce, v, currentBasemap(), setBasemapNote);
        if (destroyed) return;
        const d = new Ce.CustomDataSource("assets");
        // Marker clustering keeps large registries responsive (Cesium EntityCluster)
        d.clustering.enabled = true;
        d.clustering.pixelRange = 36;
        d.clustering.minimumClusterSize = 3;
        await v.dataSources.add(d);
        ds.current = d;
        v.selectedEntityChanged.addEventListener((e: { id?: string } | undefined) => {
          if (e?.id && typeof e.id === "string" && e.id.startsWith("asset:")) selectRef.current?.(e.id.slice(6));
        });
        viewerRef.current = v;
        setReady(true);
      } catch (e) { if (!destroyed) setErr(e instanceof Error ? e.message : "Map failed to load."); }
    })();
    return () => { destroyed = true; try { viewerRef.current?.destroy(); } catch { /* noop */ } viewerRef.current = null; };
  }, []);

  useEffect(() => {
    const Ce = C.current, v = viewerRef.current, d = ds.current;
    if (!ready || !Ce || !v || !d) return;
    d.entities.removeAll();
    v.entities.removeAll();
    for (const f of features) {
      const col = Ce.Color.fromCssColorString(COLOURS[f.tone ?? "normal"]);
      const g = f.geometry;
      const label = { text: f.name, font: "11px sans-serif", fillColor: Ce.Color.WHITE, pixelOffset: new Ce.Cartesian2(9, 0), horizontalOrigin: Ce.HorizontalOrigin.LEFT,
        distanceDisplayCondition: new Ce.DistanceDisplayCondition(0, 2.5e6) };
      if (g.type === "Point") {
        const [lon, lat] = g.coordinates as [number, number];
        d.entities.add({ id: `asset:${f.id}`, name: f.name, position: Ce.Cartesian3.fromDegrees(lon, lat), point: { pixelSize: 9, color: col, outlineColor: Ce.Color.WHITE, outlineWidth: 1 }, label });
      } else if (g.type === "LineString" || g.type === "MultiLineString") {
        const lines = (g.type === "LineString" ? [g.coordinates] : g.coordinates) as [number, number][][];
        lines.forEach((ln, i) => v.entities.add({ id: `asset:${f.id}${i ? `:${i}` : ""}`, name: f.name, polyline: { positions: Ce.Cartesian3.fromDegreesArray(ln.flat()), width: 3, material: col } }));
        const mid = lines[0][Math.floor(lines[0].length / 2)];
        d.entities.add({ id: `asset:${f.id}:m`, name: f.name, position: Ce.Cartesian3.fromDegrees(mid[0], mid[1]), point: { pixelSize: 6, color: col }, label });
      } else {
        const polys = (g.type === "Polygon" ? [g.coordinates] : g.coordinates) as [number, number][][][];
        polys.forEach((pg, i) => v.entities.add({ id: `asset:${f.id}${i ? `:${i}` : ""}`, name: f.name, polygon: { hierarchy: new Ce.PolygonHierarchy(Ce.Cartesian3.fromDegreesArray(pg[0].flat()),
          pg.slice(1).map((h) => new Ce.PolygonHierarchy(Ce.Cartesian3.fromDegreesArray(h.flat())))), material: col.withAlpha(0.3), outline: true, outlineColor: col } }));
        const c = polys[0][0][0];
        d.entities.add({ id: `asset:${f.id}:m`, name: f.name, position: Ce.Cartesian3.fromDegrees(c[0], c[1]), point: { pixelSize: 6, color: col }, label });
      }
    }
    if (track && track.length > 1) {
      const pos = track.map((p) => Ce.Cartesian3.fromDegrees(p.longitude, p.latitude, p.altitude_km * 1000));
      v.entities.add({ name: "Propagated track (SGP4 estimate)", polyline: { positions: pos, width: 1.5, material: Ce.Color.fromCssColorString("#36c2d9").withAlpha(0.8) } });
      v.entities.add({ name: "Start of window", position: pos[0], point: { pixelSize: 8, color: Ce.Color.fromCssColorString("#36c2d9") },
        label: { text: `start ${track[0].time.slice(0, 16)}Z`, font: "10px sans-serif", fillColor: Ce.Color.WHITE, pixelOffset: new Ce.Cartesian2(8, 0), horizontalOrigin: Ce.HorizontalOrigin.LEFT } });
    }
    if (features.length || (track && track.length)) v.zoomTo(features.length ? [...v.entities.values, ...d.entities.values] : v.entities).catch(() => undefined);
  }, [ready, features, track]);

  return (
    <div className="relative overflow-hidden rounded-[var(--radius-md)] border border-line bg-[#07090c]" style={{ height }}>
        {/* eslint-disable-next-line @next/next/no-css-tags */}
        <link rel="stylesheet" href="/cesium/Widgets/widgets.css" precedence="default" />
      <div ref={el} className="absolute inset-0" />
      {!ready && !err && <div className="absolute inset-0 flex items-center justify-center text-xs text-muted"><Loader2 className="mr-2 size-4 animate-spin" />Loading map…</div>}
      {err && <div className="absolute inset-0 flex items-center justify-center p-4 text-center text-xs text-warn">{err}</div>}
      {ready && <BasemapPicker value={basemap} onChange={chooseBasemap} note={basemapNote} className="absolute right-2 top-12 z-10 w-56" />}
    </div>
  );
}
