"use client";
import { useState } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { useAether } from "@/lib/science";
import { formatUtc } from "@/lib/utils";

interface Fires { status: string; count: number; detections: { latitude: number; longitude: number; time: string; frp_MW: number | null; confidence: string; platform: string }[];
  provenance: { retrieved_at: string }; warnings: string[] }

const REGIONS = [{ n: "Central India", b: "76,18,84,26" }, { n: "North-east India", b: "89,22,97,29" }, { n: "Punjab–Haryana", b: "73,28,78,32" }, { n: "Western Ghats", b: "73,8,78,16" }];

export function FiresPanel() {
  const [path, setPath] = useState<string | null>(null);
  const q = useAether<Fires>(path);
  return (
    <Panel>
      <PanelHeader title="Active fire detections — NASA FIRMS (VIIRS S-NPP NRT, last 24 h)" meta={<Badge tone="accent">Satellite-derived</Badge>} />
      <PanelBody className="space-y-3">
        <div className="flex flex-wrap gap-2">{REGIONS.map((r) => {
          const [w, s, e, n] = r.b.split(",");
          return <Button key={r.n} variant="secondary" size="sm" onClick={() => setPath(`v1/eo/fires?west=${w}&south=${s}&east=${e}&north=${n}&days=1`)}>{r.n}</Button>;
        })}</div>
        {path && (!q.data ? (q.loading ? <p className="text-xs text-faint">Retrieving…</p> : <Unavailable title="Fire detections unavailable" message={q.error} />) : (
          <>
            <p className="text-xs text-muted"><span className="num text-fg">{q.data.count}</span> detections · retrieved {formatUtc(q.data.provenance.retrieved_at)}</p>
            <table className="w-full text-left text-xs"><thead className="text-faint"><tr><th className="py-1">Lat</th><th>Lon</th><th>Time</th><th>FRP MW</th><th>Conf.</th><th>Sensor</th></tr></thead>
              <tbody className="num">{q.data.detections.slice(0, 50).map((d, i) => <tr key={i} className="border-t border-line"><td className="py-0.5">{d.latitude.toFixed(3)}</td><td>{d.longitude.toFixed(3)}</td><td>{formatUtc(d.time)}</td><td>{d.frp_MW ?? "—"}</td><td>{d.confidence}</td><td className="font-sans">{d.platform}</td></tr>)}</tbody></table>
            {q.data.warnings.map((w) => <p key={w} className="text-[11px] text-faint">{w}</p>)}
          </>
        ))}
        <p className="text-[11px] text-faint">Requires a free FIRMS MAP_KEY on the server. Without it, no fire data is displayed. Detections are thermal anomalies, not confirmed fires.</p>
      </PanelBody>
    </Panel>
  );
}
