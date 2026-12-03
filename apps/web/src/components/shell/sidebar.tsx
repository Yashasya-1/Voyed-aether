"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useSyncExternalStore } from "react";
import { ChevronsLeft, ChevronsRight, X } from "lucide-react";
import { VoyedWordmark } from "@/components/brand";
import { cn } from "@/lib/utils";
import { sectionForPath, type NavSection } from "@/lib/navigation";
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

/** Primary navigation: the nine workspaces only. Pages inside a workspace are tabs (WorkspaceNav), not sidebar items. */
export function Sidebar({ sections, mobileOpen, onCloseMobile, orgSwitcher, account }: {
  sections: NavSection[]; mobileOpen: boolean; onCloseMobile: () => void; orgSwitcher?: React.ReactNode; account?: React.ReactNode;
}) {
  const pathname = usePathname();
  const collapsed = useSyncExternalStore(subscribe, readCollapsed, () => false);
  const current = sectionForPath(pathname)?.id;
  const toggle = () => {
    try { localStorage.setItem(STORAGE_KEY, collapsed ? "0" : "1"); } catch { /* ignore */ }
    window.dispatchEvent(new Event(EVENT));
  };
  useEffect(() => { onCloseMobile(); }, [pathname]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <>
      {mobileOpen && <div className="fixed inset-0 z-40 bg-black/50 lg:hidden" onClick={onCloseMobile} aria-hidden="true" />}
      <nav
        aria-label="Primary"
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex flex-col border-r border-line bg-sidebar transition-[width,transform] duration-150",
          collapsed ? "lg:w-[var(--sidebar-w-collapsed)]" : "lg:w-[var(--sidebar-w)]",
          "w-[260px] lg:sticky lg:top-0 lg:h-dvh lg:translate-x-0",
          mobileOpen ? "translate-x-0 shadow-[var(--shadow-pop)]" : "-translate-x-full",
        )}
      >
        <div className="flex h-[var(--topbar-h)] shrink-0 items-center justify-between px-3">
          <Link href="/overview" className="rounded-md"><VoyedWordmark compact={collapsed} /><span className="sr-only">Voyed Aether — go to Overview</span></Link>
          <button onClick={onCloseMobile} className="rounded-md p-1 text-muted hover:text-fg lg:hidden" aria-label="Close navigation"><X className="size-5" /></button>
        </div>
        {orgSwitcher && !collapsed && <div className="px-3 pb-2">{orgSwitcher}</div>}
        <ul className="flex-1 space-y-0.5 overflow-y-auto px-2 py-2">
          {sections.map((s) => {
            const Icon = ICONS[s.icon] ?? ICONS.Activity;
            const active = s.id === current;
            return (
              <li key={s.id}>
                <Link
                  href={s.href}
                  title={collapsed ? s.label : undefined}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "group relative flex h-9 items-center gap-3 rounded-md px-2.5 text-[13px] text-muted transition-colors hover:bg-panel-2 hover:text-fg",
                    active && "bg-panel-2 font-medium text-fg",
                    collapsed && "justify-center px-0",
                  )}
                >
                  {active && <span aria-hidden className="absolute inset-y-2 -left-2 w-[3px] rounded-r bg-accent" />}
                  <Icon className={cn("size-[18px] shrink-0", active ? "text-accent" : "text-faint group-hover:text-muted")} aria-hidden />
                  {!collapsed && <span className="flex-1 truncate">{s.label}</span>}
                  {!collapsed && <span className="num text-[10px] text-faint" aria-hidden>{s.number}</span>}
                </Link>
              </li>
            );
          })}
        </ul>
        <div className="space-y-1 border-t border-line p-2">
          {account && !collapsed && account}
          <button onClick={toggle} className="hidden h-8 w-full items-center justify-center gap-2 rounded-md text-xs text-faint hover:bg-panel-2 hover:text-fg lg:flex"
            aria-label={collapsed ? "Expand navigation" : "Collapse navigation"} aria-expanded={!collapsed}>
            {collapsed ? <ChevronsRight className="size-4" /> : <><ChevronsLeft className="size-4" /> Collapse</>}
          </button>
        </div>
      </nav>
    </>
  );
}
