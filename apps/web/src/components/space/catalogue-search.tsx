"use client";
import { useState } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { useAether } from "@/lib/science";
import { formatUtc } from "@/lib/utils";

interface Result { norad_id: number; name: string; epoch: string; inclination_deg: number; eccentricity: number; period_min: number; semi_major_axis_km: number;
  apogee_altitude_km: number; perigee_altitude_km: number; regime: string; frame_note: string; element_age_days: number; object_id: string }

export function CatalogueSearch() {
  const [q, setQ] = useState("");
  const [path, setPath] = useState<string | null>(null);
  const r = useAether<{ results: Result[]; truncated: boolean; provenance: { retrieved_at: string } }>(path);
  return (
    <Panel>
      <PanelHeader title="Satellite catalogue search (CelesTrak GP)" meta={<Badge tone="cyan">Derived parameters</Badge>} />
      <PanelBody className="space-y-3">
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (q.trim()) setPath(`v1/orbital/catalogue/search?q=${encodeURIComponent(q.trim())}`); }}>
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="NORAD ID (e.g. 25544) or name (e.g. CARTOSAT)" aria-label="NORAD ID or satellite name" className="max-w-md" />
          <Button type="submit">Search</Button>
        </form>
        {path && (!r.data ? (r.loading ? <p className="text-xs text-faint">Searching…</p> : <Unavailable message={r.error} />) : r.data.results.length === 0 ? <p className="text-xs text-faint">No matching objects.</p> : (
          <>
            <div className="overflow-x-auto"><table className="w-full min-w-[820px] text-left text-xs">
              <thead className="text-faint"><tr>{["Object", "NORAD", "Epoch", "Age d", "Incl °", "Ecc", "Period min", "Perigee km", "Apogee km", "Regime"].map((h) => <th key={h} className="py-1 pr-3 font-medium">{h}</th>)}</tr></thead>
              <tbody className="num">{r.data.results.map((o) => (
                <tr key={o.norad_id} className="border-t border-line"><td className="py-1 pr-3 font-sans text-fg">{o.name}</td><td>{o.norad_id}</td><td>{formatUtc(o.epoch)}</td>
                  <td className={o.element_age_days > 7 ? "text-warn" : ""}>{o.element_age_days.toFixed(2)}</td><td>{o.inclination_deg.toFixed(2)}</td><td>{o.eccentricity.toFixed(5)}</td>
                  <td>{o.period_min.toFixed(2)}</td><td>{o.perigee_altitude_km.toFixed(0)}</td><td>{o.apogee_altitude_km.toFixed(0)}</td><td className="font-sans">{o.regime}</td></tr>
              ))}</tbody>
            </table></div>
            {r.data.truncated && <p className="text-[11px] text-warn">Showing the first 25 matches.</p>}
            <p className="text-[11px] text-faint">{r.data.results[0]?.frame_note} Altitudes are from mean (Brouwer) elements, not tracking measurements. Element sets older than 7 days are highlighted. Add a NORAD ID on the Mission Control globe to plot its propagated track.</p>
          </>
        ))}
      </PanelBody>
    </Panel>
  );
}
