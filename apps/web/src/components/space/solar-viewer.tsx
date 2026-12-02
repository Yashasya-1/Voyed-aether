"use client";
import { useState } from "react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { useAether } from "@/lib/science";
import { ageLabel, formatUtc } from "@/lib/utils";

interface Channel { code: string; instrument: string; emission: string; characteristic_temperature: string; physical_significance: string }
interface Meta { channel: string; instrument: string; image_file_time: string | null; time_note: string; provenance: { retrieved_at: string; url: string; attribution: string; licence: string }; stale_error: string | null }

const DEFAULT = ["0171", "0193", "0211", "0304", "0131", "0094", "HMIB", "HMIIC"];

export function SolarViewer() {
  const ch = useAether<{ channels: Channel[]; note: string }>("v1/solar/channels");
  const [code, setCode] = useState("0171");
  const meta = useAether<Meta>(`v1/solar/latest/${code}/meta?size=512`);
  const [imgError, setImgError] = useState(false);
  const channels = (ch.data?.channels ?? []).filter((c) => DEFAULT.includes(c.code));
  const sel = ch.data?.channels.find((c) => c.code === code);
  return (
    <Panel>
      <PanelHeader title="Latest solar imagery — NASA SDO" meta={<Badge tone="accent">Direct observation</Badge>} />
      <PanelBody className="grid gap-4 lg:grid-cols-[minmax(0,512px)_1fr]">
        <div>
          <div className="mb-2 flex flex-wrap gap-1" role="tablist" aria-label="Wavelength">
            {channels.map((c) => (
              <button key={c.code} role="tab" aria-selected={c.code === code} onClick={() => { setCode(c.code); setImgError(false); }}
                className={`rounded-[3px] border px-2 py-1 text-[11px] ${c.code === code ? "border-accent bg-accent/10 text-fg" : "border-line-strong text-muted hover:text-fg"}`}>
                {c.instrument.replace("AIA ", "")}
              </button>
            ))}
          </div>
          <div className="relative aspect-square w-full overflow-hidden rounded-[3px] border border-line bg-black">
            {imgError ? <div className="absolute inset-0 flex items-center justify-center p-6"><Unavailable title="Image unavailable" message={meta.error ?? "The SDO image could not be retrieved."} /></div> : (
              // eslint-disable-next-line @next/next/no-img-element
              <img key={code} src={`/api/aether/v1/solar/latest/${code}.jpg?size=512`} alt={`Latest SDO ${sel?.instrument ?? code} full-disk image`} className="h-full w-full object-contain" onError={() => setImgError(true)} />
            )}
          </div>
        </div>
        <div className="space-y-3 text-xs">
          {sel && (
            <dl className="grid grid-cols-[130px_1fr] gap-y-1">
              <dt className="text-faint">Instrument</dt><dd>{sel.instrument}</dd>
              <dt className="text-faint">Emission</dt><dd>{sel.emission}</dd>
              <dt className="text-faint">Characteristic T</dt><dd>{sel.characteristic_temperature}</dd>
              <dt className="text-faint">Shows</dt><dd>{sel.physical_significance}</dd>
              <dt className="text-faint">Image file time</dt><dd className="num">{meta.data?.image_file_time ? `${formatUtc(meta.data.image_file_time)} (${ageLabel(meta.data.image_file_time)})` : meta.error ? "unavailable" : "…"}</dd>
            </dl>
          )}
          {meta.data && <p className="text-[11px] text-faint">{meta.data.time_note}</p>}
          <p className="text-[11px] text-faint">{ch.data?.note}</p>
          <p className="text-[11px] text-faint">Browse JPEGs are processed for display and are not calibrated science data. Credit: NASA/SDO and the AIA, EVE, and HMI science teams.</p>
          <details><summary className="cursor-pointer text-faint">All wavelengths</summary>
            <ul className="mt-1 space-y-1">{(ch.data?.channels ?? []).map((c) => <li key={c.code}><span className="text-fg">{c.instrument}</span> — {c.emission}, {c.characteristic_temperature}: <span className="text-muted">{c.physical_significance}</span></li>)}</ul>
          </details>
        </div>
      </PanelBody>
    </Panel>
  );
}
