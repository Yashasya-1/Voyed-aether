"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useSyncExternalStore } from "react";
import { ChevronsLeft, ChevronsRight, X } from "lucide-react";
import { VoyedWordmark } from "@/components/brand";
import { cn } from "@/lib/utils";
import type { NavSection } from "@/lib/navigation";
import { ICONS } from "./icons";

const STORAGE_KEY = "va-sidebar-collapsed";
const EVENT = "va-sidebar-change";

// Collapsed state lives in localStorage (an external store); storage may be unavailable.
function readCollapsed(): boolean {
  try { return localStorage.getItem(STORAGE_KEY) === "1"; } catch { return false; }
}
function subscribe(cb: () => void) {
  window.addEventListener(EVENT, cb);
  window.addEventListener("storage", cb);
  return () => { window.removeEventListener(EVENT, cb); window.removeEventListener("storage", cb); };
}
const STATUS_DOT: Record<string, string> = { operational: "bg-ok", partial: "bg-warn", planned: "bg-line-strong" };

export function Sidebar({ sections, mobileOpen, onCloseMobile }: { sections: NavSection[]; mobileOpen: boolean; onCloseMobile: () => void }) {
  const pathname = usePathname();
  const collapsed = useSyncExternalStore(subscribe, readCollapsed, () => false);
  const toggle = () => {
    try { localStorage.setItem(STORAGE_KEY, collapsed ? "0" : "1"); } catch { /* ignore */ }
    window.dispatchEvent(new Event(EVENT));
  };
  useEffect(() => { onCloseMobile(); }, [pathname]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <>
      {mobileOpen && <div className="fixed inset-0 z-40 bg-black/60 lg:hidden" onClick={onCloseMobile} aria-hidden="true" />}
      <nav
        aria-label="Primary"
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex flex-col border-r border-line bg-surface transition-[width,transform] duration-150",
          collapsed ? "lg:w-[60px]" : "lg:w-[248px]",
          "w-[264px] lg:sticky lg:top-0 lg:h-dvh lg:translate-x-0",
          mobileOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-line px-3">
          <Link href="/dashboard" aria-label="Voyed Aether — Mission Control"><VoyedWordmark compact={collapsed} /></Link>
          <button onClick={onCloseMobile} className="text-muted lg:hidden" aria-label="Close navigation"><X className="size-5" /></button>
        </div>
        <div className="flex-1 overflow-y-auto py-2">
          {sections.map((s) => (
            <div key={s.id} className="mb-1">
              {!collapsed && <div className="label-caps px-4 pb-1 pt-3 !text-[10px] !text-faint">{s.label}</div>}
              {collapsed && <div className="mx-3 my-2 border-t border-line" />}
              <ul>
                {s.items.map((i) => {
                  const Icon = ICONS[i.icon] ?? ICONS.Activity;
                  const active = pathname === i.href || pathname.startsWith(i.href + "/");
                  return (
                    <li key={i.href + i.slug}>
                      <Link
                        href={i.href}
                        title={collapsed ? `${i.label} — ${i.status}` : undefined}
                        aria-current={active ? "page" : undefined}
                        className={cn(
                          "group relative mx-2 flex items-center gap-2.5 rounded-[3px] px-2 py-1.5 text-[13px] text-muted hover:bg-panel-2 hover:text-fg",
                          active && "bg-panel-2 text-fg before:absolute before:inset-y-1 before:-left-2 before:w-0.5 before:bg-accent",
                          collapsed && "justify-center",
                        )}
                      >
                        <Icon className={cn("size-4 shrink-0", active ? "text-accent" : "text-faint group-hover:text-muted")} />
                        {!collapsed && <span className="flex-1 truncate">{i.label}</span>}
                        {!collapsed && <span className={cn("size-1.5 rounded-full", STATUS_DOT[i.status])} title={i.status} />}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
        <div className="hidden border-t border-line p-2 lg:block">
          <button onClick={toggle} className="flex w-full items-center justify-center gap-2 rounded-[3px] py-1.5 text-xs text-faint hover:bg-panel-2 hover:text-fg"
            aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}>
            {collapsed ? <ChevronsRight className="size-4" /> : <><ChevronsLeft className="size-4" /> Collapse</>}
          </button>
          {!collapsed && (
            <div className="mt-2 flex items-center gap-3 px-2 text-[10px] text-faint">
              <span className="flex items-center gap-1"><span className="size-1.5 rounded-full bg-warn" />Partial</span>
              <span className="flex items-center gap-1"><span className="size-1.5 rounded-full bg-line-strong" />Planned</span>
            </div>
          )}
        </div>
      </nav>
    </>
  );
}
