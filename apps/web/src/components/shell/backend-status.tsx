"use client";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

type State = "checking" | "online" | "starting" | "offline";
const LABEL: Record<State, string> = { checking: "Checking service", online: "Service online", starting: "Service starting", offline: "Service unavailable" };
const DETAIL: Record<State, string> = {
  checking: "Checking whether the analysis service is reachable.",
  online: "The analysis service answered its health check.",
  starting: "The analysis service is waking up (it sleeps when idle on the research deployment). Pages retry automatically.",
  offline: "The analysis service has not answered for two minutes. Data from it is unavailable; nothing is substituted.",
};

/** Polls the API liveness endpoint through the bridge. Shape + text carry the state (not colour alone). */
export function BackendStatus() {
  const [state, setState] = useState<State>("checking");
  const [secs, setSecs] = useState<number | null>(null);
  useEffect(() => {
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    let firstFail: number | null = null;
    const probe = async () => {
      const ctl = new AbortController();
      const to = setTimeout(() => ctl.abort(), 12000);
      let ok = false;
      try { ok = (await fetch("/api/aether/health", { cache: "no-store", signal: ctl.signal })).ok; } catch { ok = false; }
      clearTimeout(to);
      if (stop) return;
      if (ok) { firstFail = null; setState("online"); setSecs(null); timer = setTimeout(probe, 60000); return; }
      firstFail ??= Date.now();
      setSecs(Math.round((Date.now() - firstFail) / 1000));
      setState(Date.now() - firstFail > 120000 ? "offline" : "starting");
      timer = setTimeout(probe, 6000);
    };
    probe();
    return () => { stop = true; clearTimeout(timer); };
  }, []);
  return (
    <span className="hidden items-center gap-1.5 rounded-md px-2 py-1 text-xs text-muted md:inline-flex" role="status" aria-live="polite" title={DETAIL[state]}>
      <span aria-hidden className={cn("inline-block size-2",
        state === "online" && "rounded-full bg-ok",
        state === "starting" && "animate-pulse rounded-full border-2 border-info",
        state === "checking" && "rounded-full border border-faint",
        state === "offline" && "rotate-45 rounded-[1px] bg-alert")} />
      <span>{LABEL[state]}{state === "starting" && secs != null ? ` · ${secs}s` : ""}</span>
    </span>
  );
}
