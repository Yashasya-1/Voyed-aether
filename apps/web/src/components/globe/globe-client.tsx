"use client";
import dynamic from "next/dynamic";
import type { AssetGeo } from "@/lib/types";

const Globe = dynamic(() => import("./globe"), { ssr: false, loading: () => <div className="flex h-full min-h-[420px] items-center justify-center text-sm text-muted">Loading globe…</div> });

export function GlobeClient(props: { assets: AssetGeo[]; mode: "earth" | "space" }) {
  return <Globe {...props} />;
}
