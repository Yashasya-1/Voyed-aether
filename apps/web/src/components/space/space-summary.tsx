"use client";
import Link from "next/link";
import { useAether } from "@/lib/science";
import type { Envelope, KpData } from "@/lib/types";
import { DataState } from "@/components/system/states";
import { ScientificDetails, ScientificInfo } from "@/components/system/science";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { formatUtc } from "@/lib/utils";

interface Scales { current: { as_of: string; R: number | null; S: number | null; G: number | null; note: string }; provenance: { provider?: string; retrieved_at?: string; url?: string }; definitions: Record<string, string> }

const G_TEXT = ["Quiet — no geomagnetic storm.", "Minor geomagnetic storm (G1): weak power-grid fluctuations possible; aurora at high latitudes.",
  "Moderate geomagnetic storm (G2): high-latitude power systems may see voltage alarms; satellite drag increases.",
  "Strong geomagnetic storm (G3): voltage corrections may be required; surface charging on satellites; HF radio intermittent.",
  "Severe geomagnetic storm (G4): widespread voltage control problems possible; satellite tracking problems.",
  "Extreme geomagnetic storm (G5): grid collapse possible in places; extensive satellite and navigation disruption."];
const R_TEXT = ["No radio blackout.", "Minor HF radio degradation on the sunlit side (R1).", "Limited HF radio blackout on the sunlit side (R2).",
  "Wide-area HF radio blackout for about an hour (R3).", "HF radio blackout for one to two hours on most of the sunlit side (R4).", "Complete HF radio blackout on the sunlit side for hours (R5)."];
const S_TEXT = ["No solar radiation storm.", "Minor solar radiation storm (S1): minor HF impact at the poles.", "Moderate solar radiation storm (S2): elevated radiation risk on polar flights.",
  "Strong solar radiation storm (S3): satellite single-event upsets possible.", "Severe solar radiation storm (S4).", "Extreme solar radiation storm (S5)."];

function tone(level: number | null | undefined): "ok" | "warn" | "alert" | "neutral" {
  if (level == null) return "neutral";
  return level === 0 ? "ok" : level <= 2 ? "warn" : "alert";
}

/** Plain-language current space-weather state from the official NOAA SWPC scales, with the measurements behind it. */
export function SpaceSummary({ compact = false }: { compact?: boolean }) {
  const scales = useAether<Scales>("v1/space-weather/scales");
  const kp = useAether<Envelope<KpData>>(compact ? null : "v1/space-weather/kp");
  return (
    <Panel>
      <PanelHeader title="Space weather now" meta={<Badge tone="accent">official NOAA scales</Badge>}
        actions={<Link href="/space/space-weather" className="text-[11px] text-accent hover:underline">Details</Link>} />
      <PanelBody className="space-y-3">
        <DataState q={scales} loadingLines={3}>{(d) => {
          const c = d.current;
          const rows: [string, number | null, string[]][] = [["Geomagnetic", c.G, G_TEXT], ["Radio blackout", c.R, R_TEXT], ["Radiation storm", c.S, S_TEXT]];
          return (
            <div className="space-y-2">
              {rows.map(([label, lvl, text]) => (
                <div key={label} className="flex items-start gap-3 text-sm">
                  <Badge tone={tone(lvl)} className="mt-0.5 w-10 justify-center">{lvl == null ? "n/a" : `${label[0] === "G" ? "G" : label[0] === "R" ? "R" : "S"}${lvl}`}</Badge>
                  <div><div className="text-xs text-faint">{label}</div><div className="text-fg">{lvl == null ? "Not reported by NOAA SWPC." : text[Math.min(lvl, 5)]}</div></div>
                </div>
              ))}
              <p className="text-[11px] text-faint">NOAA SWPC, as of {formatUtc(c.as_of)}. General impacts are NOAA&apos;s published descriptions, not an assessment of your assets.</p>
            </div>
          );
        }}</DataState>
        {!compact && (
          <ScientificDetails title="Measurements behind this">
            <DataState q={kp} loadingLines={2}>{(e) => {
              const l = e.data?.summary.latest;
              return (
                <div className="space-y-2">
                  <p>Latest planetary Kp: <span className="num text-fg">{l ? l.kp.toFixed(2) : "—"}</span>{l && ` (${formatUtc(l.time_tag)})`}; 24-hour maximum{" "}
                    <span className="num text-fg">{e.data?.summary.max_24h?.kp.toFixed(2) ?? "—"}</span>.</p>
                  <ScientificInfo dataClass={e.data_class} source={`${e.provenance.provider} — ${e.provenance.source_name}`} method={e.methodology}
                    retrievedAt={formatUtc(e.provenance.retrieved_at)} limitations={e.limitations} />
                </div>
              );
            }}</DataState>
          </ScientificDetails>
        )}
      </PanelBody>
    </Panel>
  );
}
