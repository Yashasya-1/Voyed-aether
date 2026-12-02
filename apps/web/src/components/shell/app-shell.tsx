"use client";
import { useCallback, useState } from "react";
import { Menu } from "lucide-react";
import type { NavSection } from "@/lib/navigation";
import { Sidebar } from "./sidebar";

export function AppShell({ sections, topbar, children }: { sections: NavSection[]; topbar: React.ReactNode; children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const close = useCallback(() => setOpen(false), []);
  return (
    <div className="flex min-h-dvh">
      <Sidebar sections={sections} mobileOpen={open} onCloseMobile={close} />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-3 border-b border-line bg-bg/95 px-3 backdrop-blur lg:px-5">
          <button className="text-muted lg:hidden" onClick={() => setOpen(true)} aria-label="Open navigation"><Menu className="size-5" /></button>
          {topbar}
        </header>
        <main className="min-w-0 flex-1">{children}</main>
      </div>
    </div>
  );
}
