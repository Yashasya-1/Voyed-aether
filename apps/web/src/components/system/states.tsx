"use client";
import type { LucideIcon } from "lucide-react";
import { AlertTriangle, Ban, CheckCircle2, CircleDashed, CloudOff, Hourglass, Inbox, Loader2, PauseCircle, PowerOff, RotateCw, SearchX, XCircle } from "lucide-react";
import Link from "next/link";
import { cn } from "@/lib/utils";
import type { Fetched, FailureKind } from "@/lib/science";

/* One vocabulary for every state in the application (Phase 4.5 + 4.6). Each state says what is happening and
   offers a next action. None of them ever substitutes data. */

export function LoadingState({ label = "Loading", lines = 3, className }: { label?: string; lines?: number; className?: string }) {
  return (
    <div className={cn("space-y-2", className)} role="status" aria-live="polite" aria-busy="true">
      <span className="sr-only">{label}…</span>
      {Array.from({ length: lines }, (_, i) => <div key={i} className="skeleton h-3.5" style={{ width: `${92 - i * 17}%` }} />)}
    </div>
  );
}

export function EmptyState({ icon: Icon = Inbox, title, children, action }: { icon?: LucideIcon; title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-2 py-6 text-sm">
      <Icon className="size-5 text-faint" aria-hidden />
      <p className="font-medium text-fg">{title}</p>
      {children && <div className="max-w-prose text-muted">{children}</div>}
      {action && <div className="pt-1">{action}</div>}
    </div>
  );
}

const FAILURE: Record<FailureKind, { icon: LucideIcon; title: string; explain: string }> = {
  backend_starting: { icon: Hourglass, title: "The analysis service is starting",
    explain: "The research deployment sleeps when idle and takes up to about a minute to wake. This page retries automatically." },
  backend_unavailable: { icon: PowerOff, title: "The analysis service is not responding",
    explain: "It did not answer within two minutes. It may be redeploying or out of service. Try again shortly." },
  unauthorised: { icon: Ban, title: "Your session has expired", explain: "Sign in again to continue." },
  forbidden: { icon: Ban, title: "You do not have access", explain: "Your role in this organisation does not allow this. Ask an organisation administrator." },
  not_found: { icon: SearchX, title: "Not found", explain: "It does not exist, or it belongs to an organisation you are not a member of." },
  invalid: { icon: AlertTriangle, title: "The request was not accepted", explain: "Check the inputs below and try again." },
  provider_unavailable: { icon: CloudOff, title: "The data provider is unavailable",
    explain: "The upstream scientific source did not return valid data. Nothing has been substituted." },
  error: { icon: XCircle, title: "Something went wrong", explain: "The request failed. The details are below." },
};

export function ErrorState({ kind, message, retryIn, onRetry, compact }: { kind: FailureKind | null; message?: string | null; retryIn?: number | null; onRetry?: () => void; compact?: boolean }) {
  const f = FAILURE[kind ?? "error"];
  const Icon = f.icon;
  return (
    <div role={kind === "backend_starting" ? "status" : "alert"} aria-live="polite" className={cn("flex items-start gap-3 text-sm", compact ? "py-1" : "py-4")}>
      <Icon className={cn("mt-0.5 size-4 shrink-0", kind === "backend_starting" ? "text-info animate-pulse" : "text-warn")} aria-hidden />
      <div className="min-w-0 space-y-1">
        <p className="font-medium text-fg">{f.title}</p>
        {!compact && <p className="text-muted">{f.explain}</p>}
        {message && kind !== "backend_starting" && <p className="text-xs text-faint">Details: {message}</p>}
        <div className="flex items-center gap-3 pt-1 text-xs">
          {retryIn != null && <span className="num text-faint">Retrying in {retryIn}s</span>}
          {onRetry && kind !== "unauthorised" && <button onClick={onRetry} className="inline-flex items-center gap-1 text-accent hover:underline"><RotateCw className="size-3" />Retry now</button>}
          {kind === "unauthorised" && <Link href="/login" className="text-accent hover:underline">Sign in</Link>}
        </div>
      </div>
    </div>
  );
}

/** Render loading / error / empty / data for a useAether() result. */
export function DataState<T>({ q, empty, isEmpty, loadingLines, children }: {
  q: Fetched<T>; empty?: React.ReactNode; isEmpty?: (d: T) => boolean; loadingLines?: number; children: (d: T) => React.ReactNode;
}) {
  if (q.data === null && (q.loading && q.kind === null)) return <LoadingState lines={loadingLines} />;
  if (q.data === null) return <ErrorState kind={q.kind} message={q.error} retryIn={q.retryIn} onRetry={q.reload} />;
  if (isEmpty?.(q.data)) return <>{empty ?? <EmptyState title="Nothing here yet" />}</>;
  return <>{children(q.data)}</>;
}

/* ---------------------------------------------------------------- analysis job states */
export type JobStatus = "queued" | "processing" | "completed" | "failed" | "cancelled";
export const JOB_STATE: Record<string, { icon: LucideIcon; label: string; tone: string; explain: string }> = {
  queued: { icon: CircleDashed, label: "Queued", tone: "text-info",
    explain: "Waiting for the analysis worker. If the service was asleep, it starts when the service wakes." },
  processing: { icon: Loader2, label: "Running", tone: "text-info", explain: "Retrieving data and computing. Results appear here when finished." },
  completed: { icon: CheckCircle2, label: "Completed", tone: "text-ok", explain: "Finished. A completed analysis can still report that it abstained or found no data — read the result." },
  failed: { icon: XCircle, label: "Failed", tone: "text-alert", explain: "The analysis did not produce a result. The reason is shown; nothing was substituted." },
  interrupted: { icon: PauseCircle, label: "Interrupted", tone: "text-warn",
    explain: "The service restarted while this ran and the retry limit was reached. No partial result was kept. Run it again." },
  retrying: { icon: RotateCw, label: "Retrying", tone: "text-warn", explain: "The service restarted during the first attempt; the analysis is being run again from the start." },
  cancelled: { icon: Ban, label: "Cancelled", tone: "text-faint", explain: "Stopped on request." },
};

export function jobDisplayState(job: { status: string; error?: unknown; attempts?: number | null }): keyof typeof JOB_STATE {
  const err = job.error as { type?: string } | string | null | undefined;
  if (job.status === "failed" && ((typeof err === "object" && err?.type === "Interrupted") || (typeof err === "string" && err.startsWith("Interrupted")))) return "interrupted";
  if ((job.status === "queued" || job.status === "processing") && (job.attempts ?? 0) > 1) return "retrying";
  return job.status in JOB_STATE ? job.status : "failed";
}

export function JobStateBadge({ job, withText }: { job: { status: string; error?: unknown; attempts?: number | null }; withText?: boolean }) {
  const s = JOB_STATE[jobDisplayState(job)];
  const Icon = s.icon;
  return (
    <span className="inline-flex items-center gap-1.5 text-xs">
      <Icon className={cn("size-3.5", s.tone, jobDisplayState(job) === "processing" && "animate-spin")} aria-hidden />
      <span className={s.tone}>{s.label}</span>
      {withText && <span className="text-muted">— {s.explain}</span>}
    </span>
  );
}
