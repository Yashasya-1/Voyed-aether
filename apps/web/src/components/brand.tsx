import { cn } from "@/lib/utils";

/** Voyed mark: an original geometric orbit glyph (no third-party artwork). */
export function VoyedMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("h-7 w-7", className)} aria-hidden="true">
      <circle cx="16" cy="16" r="6.2" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <ellipse cx="16" cy="16" rx="14" ry="5.2" fill="none" stroke="var(--color-cyan)" strokeWidth="1.2" transform="rotate(-28 16 16)" />
      <circle cx="27.4" cy="10" r="1.7" fill="var(--color-cyan)" />
    </svg>
  );
}

export function VoyedWordmark({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5 text-fg">
      <VoyedMark />
      {!compact && (
        <div className="leading-none">
          <div className="text-[13px] font-semibold tracking-[0.22em]">VOYED</div>
          <div className="mt-1 text-[10px] font-medium tracking-[0.32em] text-muted">AETHER</div>
        </div>
      )}
    </div>
  );
}
