"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { Bell, ChevronDown, ChevronRight, LogOut, Menu, Plus, Search, SlidersHorizontal, UserRound } from "lucide-react";
import { itemForPath, sectionForPath, type NavSection } from "@/lib/navigation";
import { cn } from "@/lib/utils";
import { BackendStatus } from "./backend-status";
import { CommandPalette } from "./command-palette";
import { Sidebar } from "./sidebar";
import { UtcClock } from "./utc-clock";

export interface ShellUser {
  name: string; email: string | null; roleLabel: string; canAnalyse: boolean; canRegister: boolean;
  orgs: { id: string; name: string }[]; activeOrgId: string | null; openAlerts: number | null;
}

const ShellContext = createContext<{ sections: NavSection[]; user: ShellUser | null }>({ sections: [], user: null });
/** Role-filtered navigation and user summary for client components inside the shell. */
export function useShell() { return useContext(ShellContext); }

export function AppShell({ sections, user, orgSwitchAction, children }: {
  sections: NavSection[]; user: ShellUser; orgSwitchAction: (f: FormData) => Promise<void>; children: React.ReactNode;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const closeMobile = useCallback(() => setMobileOpen(false), []);
  const activeOrg = user.orgs.find((o) => o.id === user.activeOrgId) ?? user.orgs[0];

  const orgSwitcher = user.orgs.length > 1 ? (
    <form action={orgSwitchAction} className="flex items-center gap-1">
      <label className="sr-only" htmlFor="org-switch">Organisation</label>
      <select id="org-switch" name="organisation_id" defaultValue={activeOrg?.id ?? ""} onChange={(e) => e.currentTarget.form?.requestSubmit()}
        className="h-8 w-full min-w-0 rounded-md border border-line bg-panel px-2 text-xs text-fg">
        {user.orgs.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
      </select>
      <noscript><button className="h-8 rounded-md border border-line px-2 text-xs">Switch</button></noscript>
    </form>
  ) : activeOrg ? <div className="truncate rounded-md border border-line px-2 py-1.5 text-xs text-muted" title="Organisation">{activeOrg.name}</div> : null;

  return (
    <ShellContext.Provider value={{ sections, user }}>
    <div className="flex min-h-dvh">
      <Sidebar sections={sections} mobileOpen={mobileOpen} onCloseMobile={closeMobile} orgSwitcher={orgSwitcher} />
      <div className="flex min-w-0 flex-1 flex-col">
        <header data-shell="topbar" className="sticky top-0 z-30 flex h-[var(--topbar-h)] shrink-0 items-center gap-2 border-b border-line bg-bg/95 px-3 backdrop-blur-sm lg:px-5">
          <button className="rounded-md p-1.5 text-muted hover:text-fg lg:hidden" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu className="size-5" /></button>
          <Breadcrumbs />
          <div className="ml-auto flex items-center gap-1.5">
            <button onClick={() => setSearchOpen(true)} className="flex h-8 items-center gap-2 rounded-md border border-line bg-panel px-2.5 text-xs text-faint hover:border-line-strong hover:text-muted"
              aria-keyshortcuts="Control+K Meta+K">
              <Search className="size-3.5" aria-hidden /><span className="sr-only lg:not-sr-only">Search</span>
              <kbd className="num hidden rounded border border-line px-1 text-[10px] lg:inline">Ctrl K</kbd>
            </button>
            <BackendStatus />
            <span className="hidden xl:inline"><UtcClock /></span>
            <PrimaryAction user={user} />
            <Link href="/alerts" className="relative rounded-md p-1.5 text-muted hover:bg-panel-2 hover:text-fg"
              aria-label={user.openAlerts ? `Alerts: ${user.openAlerts} unacknowledged` : "Alerts"}>
              <Bell className="size-[18px]" />
              {!!user.openAlerts && <span className="num absolute -right-0.5 -top-0.5 min-w-4 rounded-full bg-warn px-1 text-center text-[10px] font-semibold leading-4 text-black" aria-hidden>
                {user.openAlerts > 99 ? "99+" : user.openAlerts}</span>}
            </Link>
            <UserMenu user={user} />
          </div>
        </header>
        <main id="main" tabIndex={-1} className="min-w-0 flex-1 outline-none">{children}</main>
      </div>
      <CommandPalette sections={sections} canAnalyse={user.canAnalyse} open={searchOpen} onOpenChange={setSearchOpen} />
    </div>
    </ShellContext.Provider>
  );
}

function Breadcrumbs() {
  const pathname = usePathname();
  const s = sectionForPath(pathname);
  const i = itemForPath(pathname);
  if (!s) return null;
  const leaf = i && i.href !== s.href ? i.label : ({ assets: "Asset", analysis: "Result", reports: "Report" } as Record<string, string>)[pathname.match(/\/(assets|analysis|reports)\/[0-9a-f-]{8,}/)?.[1] ?? ""] ?? null;
  return (
    <nav aria-label="Breadcrumb" className="min-w-0">
      <ol className="flex min-w-0 items-center gap-1 text-[13px]">
        <li className="truncate"><Link href={s.href} className={cn("hover:text-fg", leaf ? "text-muted" : "font-medium text-fg")} aria-current={leaf ? undefined : "page"}>{s.label}</Link></li>
        {leaf && <><ChevronRight className="size-3.5 shrink-0 text-faint" aria-hidden /><li className="truncate font-medium text-fg" aria-current="page">{leaf}</li></>}
      </ol>
    </nav>
  );
}

function PrimaryAction({ user }: { user: ShellUser }) {
  const pathname = usePathname();
  const register = pathname.startsWith("/infrastructure") && user.canRegister;
  if (register) return <Link href="/infrastructure/new" className="hidden h-8 items-center gap-1.5 rounded-md bg-accent-strong px-3 text-xs font-medium text-accent-fg hover:bg-accent-strong/90 sm:inline-flex"><Plus className="size-3.5" />Register asset</Link>;
  if (!user.canAnalyse || pathname.startsWith("/analysis/new")) return null;
  return <Link href="/analysis/new" className="hidden h-8 items-center gap-1.5 rounded-md bg-accent-strong px-3 text-xs font-medium text-accent-fg hover:bg-accent-strong/90 sm:inline-flex"><Plus className="size-3.5" />New analysis</Link>;
}

function UserMenu({ user }: { user: ShellUser }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const pathname = usePathname();
  const [shownFor, setShownFor] = useState(pathname);
  if (shownFor !== pathname) { setShownFor(pathname); setOpen(false); }   // close on navigation (derived, not an effect)
  useEffect(() => {
    if (!open) return;
    const off = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", off);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", off); document.removeEventListener("keydown", esc); };
  }, [open]);
  const initials = user.name.split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("") || "U";
  return (
    <div ref={ref} className="relative">
      <button onClick={() => setOpen((v) => !v)} aria-haspopup="menu" aria-expanded={open} aria-label={`Account menu for ${user.name}`}
        className="flex h-8 items-center gap-1 rounded-md pl-1 pr-1.5 text-muted hover:bg-panel-2 hover:text-fg">
        <span className="flex size-6 items-center justify-center rounded-full bg-panel-2 text-[10px] font-semibold text-fg" aria-hidden>{initials}</span>
        <ChevronDown className="size-3.5" aria-hidden />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-10 z-50 w-64 overflow-hidden rounded-lg border border-line-strong bg-panel text-sm shadow-[var(--shadow-pop)]">
          <div className="border-b border-line px-3 py-2.5">
            <div className="truncate font-medium text-fg">{user.name}</div>
            <div className="truncate text-xs text-muted">{user.email}</div>
            <div className="mt-1 text-xs text-faint">{user.roleLabel}</div>
          </div>
          <Link role="menuitem" href="/settings" className="flex items-center gap-2 px-3 py-2 text-muted hover:bg-panel-2 hover:text-fg"><UserRound className="size-4" />Account</Link>
          <Link role="menuitem" href="/settings/preferences" className="flex items-center gap-2 px-3 py-2 text-muted hover:bg-panel-2 hover:text-fg"><SlidersHorizontal className="size-4" />Preferences</Link>
          <form action="/auth/signout" method="post" className="border-t border-line">
            <button role="menuitem" className="flex w-full items-center gap-2 px-3 py-2 text-left text-muted hover:bg-panel-2 hover:text-fg" aria-label="Sign out"><LogOut className="size-4" />Sign out</button>
          </form>
        </div>
      )}
    </div>
  );
}
