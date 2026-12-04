/* High-resolution basemaps for every Cesium view (Phase 4.6.1).
 *
 * Tiles come from EOX::Maps (tiles.maps.eox.at, WMTS, Web Mercator, no key). Licences, checked Dec 2026:
 *   - Sentinel-2 cloudless 2018 onwards: CC BY-NC-SA 4.0 (non-commercial); commercial use needs an EOX licence.
 *   - OpenStreetMap-based layers (labels overlay, streets, terrain): © OpenStreetMap contributors, rendering © EOX.
 *   - Black Marble: NASA.
 * The attribution is always rendered on the map. The bundled Natural Earth II basemap is the offline fallback,
 * and it is used automatically when the tile service cannot be reached. */

export type BasemapId = "hybrid" | "satellite" | "streets" | "terrain" | "night" | "offline";

interface TileLayer { layer: string; ext: "jpg" | "png"; maxLevel: number }
export interface Basemap { id: BasemapId; label: string; hint: string; layers: TileLayer[]; attribution: string; attributionHtml: string }

const EOX = "https://tiles.maps.eox.at/wmts/1.0.0";
const S2 = "s2cloudless-2024_3857";
const S2_ATTR = 'Sentinel-2 cloudless 2024 — <a href="https://s2maps.eu" target="_blank" rel="noreferrer">s2maps.eu</a> by EOX IT Services GmbH (contains modified Copernicus Sentinel data 2024)';
const OSM_ATTR = '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors, rendering © <a href="https://maps.eox.at" target="_blank" rel="noreferrer">EOX</a>';
const strip = (html: string) => html.replace(/<[^>]+>/g, "");

const DEFS: Omit<Basemap, "attribution">[] = [
  { id: "hybrid", label: "Satellite + labels", hint: "10 m cloud-free imagery with place names, borders and roads", layers: [{ layer: S2, ext: "jpg", maxLevel: 15 }, { layer: "overlay_bright_3857", ext: "png", maxLevel: 18 }],
    attributionHtml: `${S2_ATTR} · ${OSM_ATTR}` },
  { id: "satellite", label: "Satellite", hint: "10 m cloud-free imagery only", layers: [{ layer: S2, ext: "jpg", maxLevel: 15 }], attributionHtml: S2_ATTR },
  { id: "streets", label: "Streets", hint: "Detailed street map, readable down to building blocks", layers: [{ layer: "osm_3857", ext: "jpg", maxLevel: 18 }], attributionHtml: OSM_ATTR },
  { id: "terrain", label: "Terrain", hint: "Shaded relief with rivers and place names", layers: [{ layer: "terrain-light_3857", ext: "jpg", maxLevel: 16 }], attributionHtml: OSM_ATTR },
  { id: "night", label: "Night lights", hint: "NASA Black Marble — where people and infrastructure are", layers: [{ layer: "blackmarble_3857", ext: "jpg", maxLevel: 8 }],
    attributionHtml: 'NASA Black Marble — <a href="https://earthobservatory.nasa.gov" target="_blank" rel="noreferrer">NASA Earth Observatory</a>, tiles © EOX' },
  { id: "offline", label: "Offline (low detail)", hint: "Bundled Natural Earth II; works without internet", layers: [], attributionHtml: "Natural Earth II (bundled with CesiumJS)" },
];
export const BASEMAPS: Basemap[] = DEFS.map((b) => ({ ...b, attribution: strip(b.attributionHtml) }));

export const DEFAULT_BASEMAP: BasemapId = "hybrid";
const KEY = "va-basemap";
export function storedBasemap(): BasemapId {
  try { const v = localStorage.getItem(KEY) as BasemapId | null; return v && BASEMAPS.some((b) => b.id === v) ? v : DEFAULT_BASEMAP; } catch { return DEFAULT_BASEMAP; }
}
let memory: BasemapId | null = null;   // used when storage is unavailable
export function storeBasemap(id: BasemapId) {
  memory = id;
  try { localStorage.setItem(KEY, id); } catch { /* storage unavailable: this page view only */ }
  window.dispatchEvent(new Event("va-basemap-change"));
}
export function subscribeBasemap(cb: () => void) {
  window.addEventListener("va-basemap-change", cb);
  window.addEventListener("storage", cb);
  return () => { window.removeEventListener("va-basemap-change", cb); window.removeEventListener("storage", cb); };
}
export function currentBasemap(): BasemapId { return memory ?? storedBasemap(); }

/** Render at device-pixel resolution with anti-aliasing, and refine tiles sooner: the main causes of a blurry globe. */
export function crispen(Cesium: any, viewer: any) {
  viewer.useBrowserRecommendedResolution = false;
  viewer.resolutionScale = Math.min(window.devicePixelRatio || 1, 2);
  viewer.scene.postProcessStages.fxaa.enabled = true;
  viewer.scene.globe.maximumScreenSpaceError = 1.5;
  viewer.scene.globe.tileCacheSize = 300;
  viewer.scene.globe.showGroundAtmosphere = true;
  viewer.scene.skyAtmosphere.show = true;
  void Cesium;
}

/** Replace the base imagery (always kept at the bottom of the layer stack, so data overlays stay on top). Resolves to the basemap
 *  actually shown. If the tile service fails repeatedly, it falls back to the bundled Natural Earth basemap and calls onFallback. */
export async function applyBasemap(Cesium: any, viewer: any, id: BasemapId, onFallback?: (reason: string) => void): Promise<BasemapId> {
  const layers = viewer.imageryLayers;
  const old: any[] = viewer.__vaBase ?? [];
  const def = BASEMAPS.find((b) => b.id === id) ?? BASEMAPS[0];
  const added: any[] = [];
  if (def.layers.length === 0) {
    const ne = await Cesium.TileMapServiceImageryProvider.fromUrl(Cesium.buildModuleUrl("Assets/Textures/NaturalEarthII"));
    added.push(new Cesium.ImageryLayer(ne));
  } else {
    let failures = 0, loaded = 0;
    let fellBack = false;
    for (const l of def.layers) {
      const provider = new Cesium.UrlTemplateImageryProvider({
        url: `${EOX}/${l.layer}/default/g/{z}/{y}/{x}.${l.ext}`,
        tilingScheme: new Cesium.WebMercatorTilingScheme(), maximumLevel: l.maxLevel, credit: new Cesium.Credit(def.attributionHtml, false),   // shown by BasemapPicker; also listed in Cesium's credits
      });
      // count successful tiles, so a few transient failures on a working connection never trigger the fallback
      const request = provider.requestImage.bind(provider);
      provider.requestImage = (x: number, y: number, level: number, req?: unknown) => {
        const p = request(x, y, level, req);
        p?.then?.(() => { loaded += 1; }, () => undefined);
        return p;
      };
      provider.errorEvent.addEventListener((e: { retry?: boolean }) => {
        failures += 1;
        if (e) e.retry = false;
        if (failures >= 12 && loaded === 0 && !fellBack) {   // nothing has loaded at all: the service is unreachable or blocked
          fellBack = true;
          applyBasemap(Cesium, viewer, "offline").then(() => onFallback?.("The high-resolution tile service could not be reached; showing the offline basemap."));
        }
      });
      const layer = new Cesium.ImageryLayer(provider);
      // Sentinel-2 mosaics look flat on screen; a small contrast/saturation lift improves legibility (display only, no data meaning)
      if (l.layer.startsWith("s2cloudless")) { layer.contrast = 1.08; layer.saturation = 1.1; layer.brightness = 1.02; }
      added.push(layer);
    }
  }
  added.forEach((l, i) => layers.add(l, i));
  for (const l of old) { try { layers.remove(l, true); } catch { /* already removed */ } }
  viewer.__vaBase = added;
  return def.id;
}
