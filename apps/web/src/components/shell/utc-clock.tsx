"use client";
import { useEffect, useState } from "react";

export function UtcClock() {
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => {
    const tick = () => setNow(new Date());
    const first = setTimeout(tick, 0);
    const t = setInterval(tick, 1000);
    return () => { clearTimeout(first); clearInterval(t); };
  }, []);
  const iso = now?.toISOString();
  return (
    <div className="flex items-baseline gap-2" aria-live="off">
      <span className="label-caps !text-[10px]">UTC</span>
      <time className="num text-sm text-fg" dateTime={iso}>{iso ? iso.slice(11, 19) : "--:--:--"}</time>
      <span className="num hidden text-xs text-faint sm:inline">{iso ? iso.slice(0, 10) : ""}</span>
    </div>
  );
}
