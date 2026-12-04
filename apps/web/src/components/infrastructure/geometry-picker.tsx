"use client";
import { useEffect, useRef, useState } from "react";
import { applyBasemap, crispen, currentBasemap, storeBasemap, type BasemapId } from "@/components/globe/basemaps";
import { BasemapPicker, useBasemap } from "@/components/globe/basemap-picker";
import { Loader2, Search, Undo2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { webglAvailable } from "@/components/globe/globe";
import type { GeoJSONGeometry } from "@/lib/infrastructure";
import { api } from "@/lib/infrastructure";

type CesiumNS = typeof import("cesium");
export type DrawMode = "point" | "line" | "polygon" | "bbox";
interface GeoResult { name: string; admin1?: string; country?: string; latitude: number; longitude: number }

export function toGeometry(mode: DrawMode, pts: [number, number][]): { geometry?: GeoJSONGeometry; bbox?: number[]; error?: string } {
  if (mode === "point") return pts.length ? { geometry: { type: "Point", coordinates: pts[pts.length - 1] } } : { error: "Click the globe to place the point." };
  if (mode === "line") return pts.length >= 2 ? { geometry: { type: "LineString", coordinates: pts } } : { error: "A line needs at least 2 vertices." };
  if (mode === "polygon") return pts.length >= 3 ? { geometry: { type: "Polygon", coordinates: [[...pts, pts[0]]] } } : { error: "A polygon needs at least 3 vertices." };
  if (pts.length < 2) return { error: "Click two opposite corners for the bounding box." };
  const [a, b] = pts.slice(-2);
  return { bbox: [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])] };
}

/** Interactive geometry capture on the 3D globe (Natural Earth basemap, no Cesium ion). Coordinates are WGS-84 lon/lat. */
export default function GeometryPicker({ modes, onChange, initial }: { modes: DrawMode[]; onChange: (g: { geometry?: GeoJSONGeometry; bbox?: number[]; error?: string }) => void;
  initial?: { lon: number; lat: number } }) {
  const el = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<any>(null);
  const cesium = useRef<CesiumNS | null>(null);
  const [ready, setReady] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const basemap = useBasemap();
  const [basemapNote, setBasemapNote] = useState<string | null>(null);
  function chooseBasemap(id: BasemapId) {
    storeBasemap(id); setBasemapNote(null);
    const Cm = cesium.current, vw = viewerRef.current;
    if (Cm && vw) applyBasemap(Cm, vw, id, setBasemapNote);
  }
  const [mode, setMode] = useState<DrawMode>(modes[0]);
  const [pts, setPts] = useState<[number, number][]>([]);
  const modeRef = useRef(mode);
  const [manual, setManual] = useState("");
  const [q, setQ] = useState("");
  const [results, setResults] = useState<GeoResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchMsg, setSearchMsg] = useState<string | null>(null);
  useEffect(() => { modeRef.current = mode; }, [mode]);

  useEffect(() => {
    let destroyed = false;
    (async () => {
      try {
        if (!webglAvailable()) throw new Error("WebGL is not available — enter coordinates manually below.");
        (window as unknown as { CESIUM_BASE_URL: string }).CESIUM_BASE_URL = "/cesium/";
        const C = await import("cesium");
        if (destroyed || !el.current) return;
        cesium.current = C;
        const v = new C.Viewer(el.current, { baseLayer: false, terrainProvider: new C.EllipsoidTerrainProvider(), baseLayerPicker: false,
          geocoder: false, homeButton: false, sceneModePicker: true, navigationHelpButton: false, animation: false, timeline: false, fullscreenButton: false,
          infoBox: false, selectionIndicator: false });
        v.scene.backgroundColor = C.Color.fromCssColorString("#07090c");
        crispen(C, v);
        await applyBasemap(C, v, currentBasemap(), setBasemapNote);
        if (destroyed) return;
        const h = new C.ScreenSpaceEventHandler(v.scene.canvas);
        h.setInputAction((e: { position: unknown }) => {
          const cart = v.camera.pickEllipsoid(e.position as never, v.scene.globe.ellipsoid);
          if (!cart) return;
          const c = C.Cartographic.fromCartesian(cart);
          const p: [number, number] = [Number(C.Math.toDegrees(c.longitude).toFixed(6)), Number(C.Math.toDegrees(c.latitude).toFixed(6))];
          setPts((old) => (modeRef.current === "point" ? [p] : modeRef.current === "bbox" ? [...old.slice(-1), p] : [...old, p].slice(0, 500)));
        }, C.ScreenSpaceEventType.LEFT_CLICK);
        v.camera.setView({ destination: C.Cartesian3.fromDegrees(initial?.lon ?? 79, initial?.lat ?? 22, initial ? 60_000 : 6_000_000) });
        viewerRef.current = v;
        setReady(true);
      } catch (e) { if (!destroyed) setErr(e instanceof Error ? e.message : "Globe failed to load."); }
    })();
    return () => { destroyed = true; try { viewerRef.current?.destroy(); } catch { /* noop */ } viewerRef.current = null; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { onChange(toGeometry(mode, pts)); }, [mode, pts]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const C = cesium.current, v = viewerRef.current;
    if (!ready || !C || !v) return;
    v.entities.removeAll();
    const col = C.Color.fromCssColorString("#f5b14c");
    for (const [lon, lat] of pts) v.entities.add({ position: C.Cartesian3.fromDegrees(lon, lat), point: { pixelSize: 7, color: col, outlineColor: C.Color.BLACK, outlineWidth: 1 } });
    if (mode === "line" && pts.length >= 2) v.entities.add({ polyline: { positions: C.Cartesian3.fromDegreesArray(pts.flat()), width: 3, material: col } });
    if (mode === "polygon" && pts.length >= 3) v.entities.add({ polygon: { hierarchy: C.Cartesian3.fromDegreesArray(pts.flat()), material: col.withAlpha(0.3), outline: true, outlineColor: col } });
    if (mode === "bbox" && pts.length === 2) {
      const [w, s, e, n] = toGeometry("bbox", pts).bbox!;
      v.entities.add({ rectangle: { coordinates: C.Rectangle.fromDegrees(w, s, e, n), material: col.withAlpha(0.25), outline: true, outlineColor: col } });
    }
  }, [ready, pts, mode]);

  function fly(lon: number, lat: number, height = 40_000) {
    const C = cesium.current, v = viewerRef.current;
    if (C && v) v.camera.flyTo({ destination: C.Cartesian3.fromDegrees(lon, lat, height), duration: 1.2 });
  }

  async function search(e: React.FormEvent) {
    e.preventDefault();
    if (q.trim().length < 2) return;
    setSearching(true); setSearchMsg(null);
    const r = await api<{ results: GeoResult[] }>("GET", `v1/geocode?q=${encodeURIComponent(q.trim())}`);
    setSearching(false);
    if (!r.ok) { setSearchMsg(r.error); return; }
    setResults(r.data?.results ?? []);
    if (!r.data?.results?.length) setSearchMsg("No matching places.");
  }

  function addManual(e: React.FormEvent) {
    e.preventDefault();
    const m = manual.trim().match(/^(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)$/);
    if (!m) { setSearchMsg("Enter 'latitude, longitude' in decimal degrees."); return; }
    const lat = Number(m[1]), lon = Number(m[2]);
    if (Math.abs(lat) > 90 || Math.abs(lon) > 180) { setSearchMsg("Latitude must be within ±90 and longitude within ±180."); return; }
    setSearchMsg(null);
    setPts((old) => (mode === "point" ? [[lon, lat]] : mode === "bbox" ? [...old.slice(-1), [lon, lat]] : [...old, [lon, lat]]));
    fly(lon, lat);
    setManual("");
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Geometry type">
        {modes.map((m) => (
          <Button key={m} type="button" size="sm" variant={m === mode ? "default" : "outline"} onClick={() => { setMode(m); setPts([]); }}>{m === "bbox" ? "Bounding box" : m[0].toUpperCase() + m.slice(1)}</Button>
        ))}
        <span className="ml-auto flex gap-1">
          <Button type="button" size="sm" variant="ghost" onClick={() => setPts((p) => p.slice(0, -1))} disabled={!pts.length} aria-label="Undo last vertex"><Undo2 className="size-3.5" /></Button>
          <Button type="button" size="sm" variant="ghost" onClick={() => setPts([])} disabled={!pts.length} aria-label="Clear geometry"><X className="size-3.5" /></Button>
        </span>
      </div>
      <div className="relative h-[340px] overflow-hidden rounded-[var(--radius-md)] border border-line bg-[#07090c]">
        {/* eslint-disable-next-line @next/next/no-css-tags */}
        <link rel="stylesheet" href="/cesium/Widgets/widgets.css" precedence="default" />
        <div ref={el} className="absolute inset-0" />
        {!ready && !err && <div className="absolute inset-0 flex items-center justify-center text-xs text-muted"><Loader2 className="mr-2 size-4 animate-spin" />Loading globe…</div>}
        {err && <div className="absolute inset-0 flex items-center justify-center p-4 text-center text-xs text-warn">{err}</div>}
      {ready && <BasemapPicker value={basemap} onChange={chooseBasemap} note={basemapNote} className="absolute right-2 top-12 z-10 w-56" />}
        {ready && <BasemapPicker value={basemap} onChange={chooseBasemap} note={basemapNote} className="absolute right-2 top-12 z-10 w-56" />}
        <p className="pointer-events-none absolute bottom-1 left-2 rounded bg-black/60 px-1.5 py-0.5 text-[10px] text-muted">
          {mode === "point" ? "Click to place the point" : mode === "bbox" ? "Click two opposite corners" : "Click to add vertices"} · {pts.length} vertex{pts.length === 1 ? "" : "es"}
        </p>
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        <form onSubmit={search} className="flex gap-1">
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search a place (GeoNames)" aria-label="Search a place" />
          <Button type="submit" size="sm" variant="outline" disabled={searching} aria-label="Search">{searching ? <Loader2 className="size-3.5 animate-spin" /> : <Search className="size-3.5" />}</Button>
        </form>
        <form onSubmit={addManual} className="flex gap-1">
          <Input value={manual} onChange={(e) => setManual(e.target.value)} placeholder="Add vertex: lat, lon (e.g. 27.54, 71.92)" aria-label="Add a vertex by coordinates" />
          <Button type="submit" size="sm" variant="outline">Add</Button>
        </form>
      </div>
      {searchMsg && <p className="text-xs text-warn" role="status">{searchMsg}</p>}
      {results.length > 0 && (
        <ul className="max-h-28 overflow-auto rounded border border-line text-xs">
          {results.map((r, i) => (
            <li key={i}><button type="button" className="w-full px-2 py-1 text-left hover:bg-surface" onClick={() => { fly(r.longitude, r.latitude); setResults([]); }}>
              {r.name}{r.admin1 ? `, ${r.admin1}` : ""}{r.country ? `, ${r.country}` : ""} <span className="text-faint">({r.latitude.toFixed(3)}, {r.longitude.toFixed(3)})</span></button></li>
          ))}
        </ul>
      )}
      {pts.length > 0 && <p className="font-mono text-[11px] text-faint">{pts.slice(-4).map(([lon, lat]) => `${lat.toFixed(5)}, ${lon.toFixed(5)}`).join(" · ")}{pts.length > 4 ? " …" : ""}</p>}
    </div>
  );
}
