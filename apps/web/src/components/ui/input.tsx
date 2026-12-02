import * as React from "react";
import { cn } from "@/lib/utils";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(({ className, type, ...props }, ref) => (
  <input
    type={type}
    ref={ref}
    className={cn(
      "flex h-9 w-full rounded-[var(--radius-md)] border border-line-strong bg-surface px-3 py-1 text-sm text-fg placeholder:text-faint",
      "focus-visible:outline-none focus-visible:border-accent focus-visible:ring-1 focus-visible:ring-accent disabled:opacity-50 aria-[invalid=true]:border-alert",
      className,
    )}
    {...props}
  />
));
Input.displayName = "Input";
