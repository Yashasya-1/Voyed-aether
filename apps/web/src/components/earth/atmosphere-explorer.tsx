"use client";
import { useMemo, useState } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { SeriesChart } from "@/components/data/series-chart";
import { EnvelopePanel, pts } from "@/components/data/envelope-panel";
import { useAether, VARIABLE_LABEL, type SeriesEnvelope } from "@/lib/science";
import { formatUtc } from "@/lib/utils";

// Initial regional testing area: India. Coordinates are city centres (WGS84).
export const INDIA_PRESETS = [
  { name: "Jabalpur", lat: 23.1815, lon: 79.9864 }, { name: "New Delhi", lat: 28.6139, lon: 77.209 }, { name: "Mumbai", lat: 19.076, lon: 72.8777 },
  { name: "Chennai", lat: 13.0827, lon: 80.2707 }, { name: "Kolkata", lat: 22.5726, lon: 88.3639 }, { name: "Bengaluru", lat: 12.9716, lon: 77.5946 },
  { name: "Guwahati", lat: 26.1445, lon: 91.7362 }, { name: "Bhuj", lat: 23.242, lon: 69.6669 },
];
const CORE = ["air_temperature_2m", "precipitation", "wind_speed_10m", "pressure_msl"];
const OPTIONAL = ["relative_humidity_2m", "dew_point_2m", "wind_gusts_10m", "wind_direction_10m", "cloud_cover", "visibility", "shortwave_radiation", "cape", "soil_moisture_surface", "surface_temperature", "surface_pressure"];
const MODELS = [{ v: "best_match", l: "Best match (multi-model blend)" }, { v: "gfs", l: "NOAA GFS" }, { v: "ecmwf", l: "ECMWF IFS (open data)" }];

export function AtmosphereExplorer() {
  const [lat, setLat] = useState("23.1815");
  const [lon, setLon] = useState("79.9864");
  const [model, setModel] = useState("best_match");
  const [vars, setVars] = useState<string[]>(CORE);
  const [query, setQuery] = useState<string | null>(null);
  const valid = Math.abs(+lat) <= 90 && Math.abs(+lon) <= 180 && lat !== "" && lon !== "" && vars.length > 0;
  const q = useAether<SeriesEnvelope>(query);
  const run = () => setQuery(`v1/atmosphere/point?latitude=${+lat}&longitude=${+lon}&model=${model}&variables=${vars.join(",")}&past_days=2&forecast_days=3`);
  const toggle = (v: string) => setVars((s) => (s.includes(v) ? s.filter((x) => x !== v) : s.length >= 12 ? s : [...s, v]));
  const sel = "h-9 w-full rounded-[var(--radius-md)] border border-line-strong bg-surface px-2 text-sm";

  return (
    <div className="grid gap-3 xl:grid-cols-[340px_minmax(0,1fr)]">
      <Panel>
        <PanelHeader title="Location & variables" />
        <PanelBody className="space-y-3">
          <div className="flex flex-wrap gap-1">{INDIA_PRESETS.map((p) => (
            <button key={p.name} onClick={() => { setLat(String(p.lat)); setLon(String(p.lon)); }} className="rounded-[3px] border border-line-strong px-2 py-0.5 text-[11px] text-muted hover:text-fg">{p.name}</button>
          ))}</div>
          <div className="grid grid-cols-2 gap-2">
            <div className="space-y-1"><Label htmlFor="lat">Latitude °</Label><Input id="lat" value={lat} onChange={(e) => setLat(e.target.value)} inputMode="decimal" /></div>
            <div className="space-y-1"><Label htmlFor="lon">Longitude °</Label><Input id="lon" value={lon} onChange={(e) => setLon(e.target.value)} inputMode="decimal" /></div>
          </div>
          <div className="space-y-1"><Label htmlFor="model">Model</Label>
            <select id="model" value={model} onChange={(e) => setModel(e.target.value)} className={sel}>{MODELS.map((m) => <option key={m.v} value={m.v}>{m.l}</option>)}</select></div>
          <fieldset className="space-y-1"><legend className="text-xs text-muted">Variables</legend>
            {[...CORE, ...OPTIONAL].map((v) => (
              <label key={v} className="flex items-center gap-2 text-xs text-muted"><input type="checkbox" checked={vars.includes(v)} onChange={() => toggle(v)} className="accent-[var(--color-accent)]" />{VARIABLE_LABEL[v] ?? v}</label>
            ))}</fieldset>
          <Button onClick={run} disabled={!valid} className="w-full">Retrieve conditions</Button>
          <p className="text-[11px] text-faint">Past 2 days are model fields; later times are forecasts. Values are for the model grid cell, not a station.</p>
        </PanelBody>
      </Panel>
      {query ? <Results q={q} /> : <Panel><PanelBody><p className="text-sm text-muted">Choose a location in India (initial test region) or anywhere globally, then retrieve conditions.</p></PanelBody></Panel>}
    </div>
  );
}

function Results({ q }: { q: ReturnType<typeof useAether<SeriesEnvelope>> }) {
  return (
    <EnvelopePanel title="Atmospheric conditions" q={q}>
      {(env) => <Charts env={env} />}
    </EnvelopePanel>
  );
}

function Charts({ env }: { env: SeriesEnvelope }) {
  const vars = useMemo(() => Object.keys(env.data.series), [env]);
  const [now] = useState(() => Date.now());
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">{vars.slice(0, 8).map((v) => {
        const p = env.data.series[v].points.filter(([t, x]) => x != null && new Date(t).getTime() <= now);
        const last = p[p.length - 1];
        return (
          <div key={v} className="rounded-[3px] border border-line bg-surface px-2 py-1.5">
            <div className="label-caps truncate !text-[9.5px]">{VARIABLE_LABEL[v] ?? v}</div>
            <div className="num text-base">{last ? `${(+last[1]!).toFixed(1)} ${env.data.series[v].unit}` : "—"}</div>
            <div className="text-[10px] text-faint">{last ? `model value, ${formatUtc(last[0])}` : "no past value"}</div>
          </div>
        );
      })}</div>
      {vars.map((v) => (
        <div key={v}>
          <div className="mb-1 text-xs text-muted">{VARIABLE_LABEL[v] ?? v} <span className="text-faint">({env.data.series[v].unit})</span></div>
          <SeriesChart series={[{ name: v, points: pts(env, v) }]} unit={env.data.series[v].unit} height={130} nowLine ariaLabel={`${VARIABLE_LABEL[v] ?? v} model time series`} />
        </div>
      ))}
      <p className="text-[11px] text-faint">Dotted line marks the retrieval time: values to its right are forecasts.</p>
    </div>
  );
}
