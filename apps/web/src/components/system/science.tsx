"use client";
import { useState } from "react";
import { ChevronDown, FlaskConical, Info } from "lucide-react";
import { usePreferences } from "@/lib/preferences";
import { cn } from "@/lib/utils";

/**
 * Standard vs Research view (Phase 4.6). Standard view shows the conclusion, its confidence and limitations; the
 * scientific detail (methods, thresholds, raw evidence, provenance JSON) sits behind a disclosure. Research view
 * opens it by default. Nothing is hidden that changes the meaning of a result: limitations are always visible.
 */
export function ScientificDetails({ title = "Scientific details", children, className }: { title?: string; children: React.ReactNode; className?: string }) {
  const { view } = usePreferences();
  const [open, setOpen] = useState<boolean | null>(null);
  const isOpen = open ?? view === "research";
  return (
    <section className={cn("rounded-[var(--radius-md)] border border-line", className)}>
      <button type="button" onClick={() => setOpen(!isOpen)} aria-expanded={isOpen}
        className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs font-medium text-muted hover:text-fg">
        <FlaskConical className="size-3.5" aria-hidden />{title}
        <ChevronDown className={cn("ml-auto size-3.5 transition-transform", isOpen && "rotate-180")} aria-hidden />
      </button>
      {isOpen && <div className="border-t border-line p-3 text-xs">{children}</div>}
    </section>
  );
}

/** Compact transparency block: what kind of value this is, where it came from, how it was made, what it cannot say. */
export function ScientificInfo({ dataClass, source, method, retrievedAt, limitations, status }: {
  dataClass?: string | null; source?: string | null; method?: string | null; retrievedAt?: string | null; limitations?: string[] | null; status?: string | null;
}) {
  return (
    <div className="space-y-1.5 text-xs">
      <dl className="grid grid-cols-[110px_1fr] gap-x-3 gap-y-1">
        {dataClass && <><dt className="text-faint">Type of value</dt><dd className="text-fg">{dataClass.replaceAll("_", " ")}</dd></>}
        {source && <><dt className="text-faint">Source</dt><dd className="text-muted">{source}</dd></>}
        {method && <><dt className="text-faint">Method</dt><dd className="text-muted">{method}</dd></>}
        {status && <><dt className="text-faint">Status</dt><dd className="text-muted">{status}</dd></>}
        {retrievedAt && <><dt className="text-faint">Retrieved</dt><dd className="num text-muted">{retrievedAt}</dd></>}
      </dl>
      {limitations && limitations.length > 0 && (
        <div className="flex gap-2 rounded-[var(--radius-sm)] bg-warn/5 p-2 text-muted">
          <Info className="mt-0.5 size-3.5 shrink-0 text-warn" aria-hidden />
          <ul className="space-y-0.5">{limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
      )}
    </div>
  );
}

/** A large number with a label — Overview metrics and results summaries. */
export function Metric({ label, value, sub, tone, href }: { label: string; value: React.ReactNode; sub?: React.ReactNode; tone?: "ok" | "warn" | "alert"; href?: string }) {
  const body = (
    <>
      <div className="text-xs text-muted">{label}</div>
      <div className={cn("num mt-1 text-2xl font-semibold", tone === "alert" ? "text-alert" : tone === "warn" ? "text-warn" : tone === "ok" ? "text-ok" : "text-fg")}>{value}</div>
      {sub && <div className="mt-0.5 text-[11px] text-faint">{sub}</div>}
    </>
  );
  const cls = "block rounded-[var(--radius-md)] border border-line bg-panel p-3";
  return href ? <a href={href} className={cn(cls, "hover:border-line-strong")}>{body}</a> : <div className={cls}>{body}</div>;
}
