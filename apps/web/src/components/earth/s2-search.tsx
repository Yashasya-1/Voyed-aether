"use client";
import { useState } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { useAether } from "@/lib/science";
import { formatUtc } from "@/lib/utils";

interface Item { id: string; datetime: string; cloud_cover: number; epsg: number | string; platform: string; processing_baseline: string }

export function Sentinel2Search() {
  const [bbox, setBbox] = useState({ w: "79.90", s: "23.10", e: "80.05", n: "23.25" });
  const [start, setStart] = useState(() => new Date(Date.now() - 30 * 86400000).toISOString().slice(0, 10));
  const [end, setEnd] = useState(() => new Date().toISOString().slice(0, 10));
  const [cloud, setCloud] = useState("20");
  const [path, setPath] = useState<string | null>(null);
  const q = useAether<{ items: Item[]; provenance: { retrieved_at: string } }>(path);
  return (
    <Panel>
      <PanelHeader title="Sentinel-2 L2A scene search (Earth Search STAC)" meta={<Badge tone="accent">Satellite-derived</Badge>} />
      <PanelBody className="space-y-3">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {(["w", "s", "e", "n"] as const).map((k) => (
            <div key={k} className="space-y-1"><Label htmlFor={`bb-${k}`}>{{ w: "West °", s: "South °", e: "East °", n: "North °" }[k]}</Label>
              <Input id={`bb-${k}`} value={bbox[k]} onChange={(ev) => setBbox((b) => ({ ...b, [k]: ev.target.value }))} inputMode="decimal" /></div>
          ))}
          <div className="space-y-1"><Label htmlFor="s2-start">From</Label><Input id="s2-start" type="date" value={start} onChange={(e) => setStart(e.target.value)} /></div>
          <div className="space-y-1"><Label htmlFor="s2-end">To</Label><Input id="s2-end" type="date" value={end} onChange={(e) => setEnd(e.target.value)} /></div>
          <div className="space-y-1"><Label htmlFor="s2-cloud">Max cloud %</Label><Input id="s2-cloud" value={cloud} onChange={(e) => setCloud(e.target.value)} inputMode="decimal" /></div>
          <div className="flex items-end"><Button className="w-full" onClick={() => setPath(`v1/eo/sentinel2/search?west=${bbox.w}&south=${bbox.s}&east=${bbox.e}&north=${bbox.n}&start=${start}&end=${end}&max_cloud=${cloud}`)}>Search</Button></div>
        </div>
        {path && (!q.data ? (q.loading ? <p className="text-xs text-faint">Searching…</p> : <Unavailable message={q.error} />) : q.data.items.length === 0 ? <p className="text-xs text-faint">No scenes match.</p> : (
          <table className="w-full text-left text-xs"><thead className="text-faint"><tr><th className="py-1">Scene</th><th>Acquired</th><th>Cloud %</th><th>CRS</th><th>Baseline</th></tr></thead>
            <tbody className="num">{q.data.items.map((i) => <tr key={i.id} className="border-t border-line"><td className="py-1 font-sans">{i.id}</td><td>{formatUtc(i.datetime)}</td><td>{i.cloud_cover?.toFixed(1)}</td><td>{String(i.epsg)}</td><td>{i.processing_baseline}</td></tr>)}</tbody></table>
        ))}
        <p className="text-[11px] text-faint">Scene search only. To compute cloud-masked NDVI/NDWI for an area up to ~20 km × 20 km, submit a Sentinel-2 analysis in the Scientific Workspace. Contains modified Copernicus Sentinel data.</p>
      </PanelBody>
    </Panel>
  );
}
