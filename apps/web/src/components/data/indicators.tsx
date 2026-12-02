import { Badge } from "@/components/ui/badge";
import { DATA_CLASS_META, FRESHNESS_META, MODULE_STATUS_META } from "@/lib/data-class";
import type { DataClass, Freshness, Provenance } from "@/lib/types";
import type { ModuleStatus } from "@/lib/navigation";
import { ageLabel, formatUtc } from "@/lib/utils";

export function DataClassBadge({ value }: { value: DataClass }) {
  const m = DATA_CLASS_META[value];
  return <Badge tone={m.tone} title={m.description}>{m.label}</Badge>;
}

export function FreshnessBadge({ value }: { value: Freshness }) {
  const m = FRESHNESS_META[value];
  return <Badge tone={m.tone}>{m.label}</Badge>;
}

export function ModuleStatusBadge({ value }: { value: ModuleStatus }) {
  const m = MODULE_STATUS_META[value];
  return <Badge tone={m.tone}>{m.label}</Badge>;
}

export function ProvenanceLine({ p, validTime }: { p: Provenance; validTime?: string | null }) {
  return (
    <p className="text-[11px] leading-relaxed text-faint">
      Source:{" "}
      <a href={p.url} target="_blank" rel="noreferrer noopener" className="text-muted underline decoration-line-strong underline-offset-2 hover:text-fg">
        {p.provider}
      </a>
      {validTime && <> · valid {formatUtc(validTime)}</>}
      {p.retrieved_at && <> · retrieved {ageLabel(p.retrieved_at)}</>}
      {p.attribution && <> · {p.attribution}</>}
    </p>
  );
}

export function Unavailable({ title = "Data unavailable", message }: { title?: string; message?: string | null }) {
  return (
    <div className="rounded-[var(--radius-sm)] border border-alert/30 bg-alert/5 px-3 py-2 text-xs">
      <div className="font-semibold text-alert">{title}</div>
      {message && <div className="mt-0.5 text-muted">{message}</div>}
      <div className="mt-1 text-faint">No values are shown in place of missing data.</div>
    </div>
  );
}

export function NotImplemented({ phase, children }: { phase: number; children?: React.ReactNode }) {
  return (
    <div className="rounded-[var(--radius-sm)] border border-dashed border-line-strong px-3 py-2 text-xs text-muted">
      <span className="font-semibold text-fg">Not yet implemented</span> — scheduled for Phase {phase}. {children}
    </div>
  );
}

export function Warnings({ items }: { items: string[] }) {
  if (!items?.length) return null;
  return (
    <ul className="space-y-1 rounded-[var(--radius-sm)] border border-warn/30 bg-warn/5 px-3 py-2 text-[11px] text-warn">
      {items.map((w, i) => <li key={i}>⚠ {w}</li>)}
    </ul>
  );
}
