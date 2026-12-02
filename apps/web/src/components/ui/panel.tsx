import * as React from "react";
import { cn } from "@/lib/utils";

/** Dense, square-edged panel — the basic unit of the mission-control layout. */
export function Panel({ className, ...props }: React.HTMLAttributes<HTMLElement>) {
  return <section className={cn("rounded-[var(--radius-md)] border border-line bg-panel", className)} {...props} />;
}

export function PanelHeader({ title, meta, actions, className }: { title: React.ReactNode; meta?: React.ReactNode; actions?: React.ReactNode; className?: string }) {
  return (
    <header className={cn("flex items-center justify-between gap-3 border-b border-line px-3 py-2", className)}>
      <div className="flex min-w-0 items-center gap-2">
        <h2 className="label-caps truncate">{title}</h2>
        {meta}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </header>
  );
}

export function PanelBody({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("p-3", className)} {...props} />;
}
