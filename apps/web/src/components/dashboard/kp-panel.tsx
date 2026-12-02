import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { DataClassBadge, FreshnessBadge, ProvenanceLine, Unavailable, Warnings } from "@/components/data/indicators";
import type { Envelope, KpData } from "@/lib/types";
import { formatUtc } from "@/lib/utils";
import { KpChart } from "./kp-chart";

export function KpPanel({ env, message, detailed = false }: { env: Envelope<KpData> | null; message?: string; detailed?: boolean }) {
  const latest = env?.data?.summary.latest;
  return (
    <Panel>
      <PanelHeader title="Geomagnetic activity — planetary Kp"
        meta={env && <><DataClassBadge value={env.data_class} /><FreshnessBadge value={env.status} /></>} />
      <PanelBody className="space-y-3">
        {!env?.data ? (
          <Unavailable title="Kp index unavailable" message={env?.error ?? message} />
        ) : (
          <>
            <div className="grid grid-cols-3 gap-3">
              <Stat label="Latest Kp" value={latest ? latest.kp.toFixed(2) : "—"} sub={latest ? formatUtc(latest.time_tag) : undefined} />
              <Stat label="NOAA scale" value={latest?.g_scale ?? "None"} sub={latest?.label} tone={latest?.g_scale ? "warn" : undefined} />
              <Stat label="Max 24 h" value={env.data.summary.max_24h ? env.data.summary.max_24h.kp.toFixed(2) : "—"} sub={`${env.data.summary.storm_intervals_24h} storm interval(s)`} />
            </div>
            <KpChart series={env.data.series} height={detailed ? 260 : 150} />
            <Warnings items={env.warnings} />
            <ProvenanceLine p={env.provenance} validTime={env.valid_time} />
            {detailed && (
              <div className="grid gap-3 md:grid-cols-2">
                <div className="text-xs"><div className="label-caps mb-1">Methodology</div><p className="text-muted">{env.methodology}</p></div>
                <div className="text-xs"><div className="label-caps mb-1">Limitations</div><ul className="list-disc space-y-0.5 pl-4 text-muted">{env.limitations.map((l) => <li key={l}>{l}</li>)}</ul></div>
              </div>
            )}
          </>
        )}
      </PanelBody>
    </Panel>
  );
}

function Stat({ label, value, sub, tone }: { label: string; value: string; sub?: string; tone?: "warn" }) {
  return (
    <div className="rounded-[3px] border border-line bg-surface px-2.5 py-2">
      <div className="label-caps !text-[9.5px]">{label}</div>
      <div className={`num mt-0.5 text-xl ${tone === "warn" ? "text-warn" : "text-fg"}`}>{value}</div>
      {sub && <div className="truncate text-[10.5px] text-faint">{sub}</div>}
    </div>
  );
}
