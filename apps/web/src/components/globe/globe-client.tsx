"use client";
import dynamic from "next/dynamic";
import type { GlobeProps } from "./globe";

const Globe = dynamic(() => import("./globe"), { ssr: false, loading: () => <div className="flex h-full min-h-[420px] items-center justify-center text-sm text-muted">Loading globe…</div> });

export function GlobeClient(props: GlobeProps) {
  return <Globe {...props} />;
}
