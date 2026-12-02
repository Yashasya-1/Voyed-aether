import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva("inline-flex items-center gap-1 rounded-[3px] border px-1.5 py-px text-[10.5px] font-semibold uppercase tracking-wide", {
  variants: {
    tone: {
      neutral: "border-line-strong text-muted",
      ok: "border-ok/40 text-ok bg-ok/10",
      warn: "border-warn/40 text-warn bg-warn/10",
      alert: "border-alert/40 text-alert bg-alert/10",
      accent: "border-accent/40 text-accent bg-accent/10",
      cyan: "border-cyan/40 text-cyan bg-cyan/10",
      violet: "border-forecast/40 text-forecast bg-forecast/10",
    },
  },
  defaultVariants: { tone: "neutral" },
});

export function Badge({ className, tone, ...props }: React.HTMLAttributes<HTMLSpanElement> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}
