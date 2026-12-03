"use client";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Boxes, Building2, CornerDownLeft, FlaskConical, Orbit, Search, X } from "lucide-react";
import type { NavSection } from "@/lib/navigation";
import { cn } from "@/lib/utils";
import { ICONS } from "./icons";

type Result = { id: string; group: string; label: string; hint?: string; href: string; icon: React.ComponentType<{ className?: string }> };

const GROUP_ORDER = ["Actions", "Pages", "Assets", "Analyses", "Satellites", "Models"];

/** Global search (Ctrl/Cmd+K). Pages and actions are local; assets, analyses, satellites and models are fetched through
 *  the authenticated bridge, so results are exactly what the user's organisation and role allow (RLS). */
export function CommandPalette({ sections, canAnalyse, open, onOpenChange }: {
  sections: NavSection[]; canAnalyse: boolean; open: boolean; onOpenChange: (v: boolean) => void;
}) {
  const opener = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); onOpenChange(!open); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onOpenChange]);

  useEffect(() => {
    if (open) opener.current = document.activeElement as HTMLElement;
    else opener.current?.focus?.();
  }, [open]);

  if (!open) return null;
  return <PaletteDialog sections={sections} canAnalyse={canAnalyse} onClose={() => onOpenChange(false)} />;
}

function PaletteDialog({ sections, canAnalyse, onClose }: { sections: NavSection[]; canAnalyse: boolean; onClose: () => void }) {
  const router = useRouter();
  const [q, setQ] = useState("");
  const [remote, setRemote] = useState<{ term: string; items: Result[] }>({ term: "", items: [] });
  const [busy, setBusy] = useState(false);
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => { input.current?.focus(); }, []);

  const local = useMemo<Result[]>(() => {
    const actions: Result[] = [
      ...(canAnalyse ? [{ id: "a-new", group: "Actions", label: "Start a new analysis", href: "/analysis/new", icon: FlaskConical },
        { id: "a-reg", group: "Actions", label: "Register an asset", href: "/infrastructure/new", icon: Building2 }] : []),
      { id: "a-alerts", group: "Actions", label: "Review alerts", href: "/alerts", icon: ICONS.Bell },
      { id: "a-reports", group: "Actions", label: "Open reports", href: "/reports", icon: ICONS.FileText },
      { id: "a-sat", group: "Actions", label: "Search a satellite", href: "/space/orbital-monitoring", icon: Orbit },
    ];
    const pages: Result[] = sections.flatMap((s) => s.items.filter((i) => !i.hidden).map((i) => ({
      id: `p-${i.href}`, group: "Pages", label: i.label === s.label || i.href === s.href ? `${s.label}${i.label !== s.label ? ` — ${i.label}` : ""}` : `${i.label}`,
      hint: `${s.label} · ${[...(i.keywords ?? [])].join(" ")}`, href: i.href, icon: ICONS[i.icon] ?? ICONS.Activity,
    })));
    return [...actions, ...pages];
  }, [sections, canAnalyse]);

  useEffect(() => {
    const term = q.trim();
    if (term.length < 2) return;
    const ctl = new AbortController();
    const t = setTimeout(async () => {
      setBusy(true);
      const get = async (path: string) => {
        try { const r = await fetch(`/api/aether/${path}`, { signal: ctl.signal, cache: "no-store" }); return r.ok ? await r.json() : null; } catch { return null; }
      };
      const enc = encodeURIComponent(term);
      const [assets, jobs, sats, models] = await Promise.all([
        get(`v1/infrastructure/assets?q=${enc}&limit=6&status=all`), get("v1/analyses?limit=50"),
        /^\d+$/.test(term) || term.length >= 3 ? get(`v1/orbital/catalogue/search?q=${enc}`) : null, get("v1/earth-ai/models"),
      ]);
      if (ctl.signal.aborted) return;
      const low = term.toLowerCase();
      const out: Result[] = [];
      for (const a of assets?.items ?? []) out.push({ id: `as-${a.id}`, group: "Assets", label: a.name, hint: `${a.category_label ?? a.category}${a.asset_code ? ` · ${a.asset_code}` : ""}`, href: `/infrastructure/assets/${a.id}`, icon: Building2 });
      for (const j of (jobs?.items ?? []).filter((j: { title?: string; job_type: string }) => `${j.title ?? ""} ${j.job_type}`.toLowerCase().includes(low)).slice(0, 5))
        out.push({ id: `j-${j.id}`, group: "Analyses", label: j.title || j.job_type.replaceAll("_", " "), hint: `${j.status} · ${String(j.queued_at).slice(0, 16).replace("T", " ")} UTC`, href: `/analysis/${j.id}`, icon: FlaskConical });
      for (const s of (sats?.results ?? []).slice(0, 5)) out.push({ id: `s-${s.norad_id}`, group: "Satellites", label: s.name ?? `NORAD ${s.norad_id}`, hint: `NORAD ${s.norad_id}`, href: `/space/orbital-monitoring?norad=${s.norad_id}`, icon: Orbit });
      const ml = (models?.models ?? []) as { model_id: string; version?: string; name?: string; scientific_models?: { name?: string } }[];
      for (const m of ml.filter((m) => `${m.model_id} ${m.scientific_models?.name ?? m.name ?? ""}`.toLowerCase().includes(low)).slice(0, 5))
        out.push({ id: `m-${m.model_id}-${m.version ?? ""}`, group: "Models", label: m.scientific_models?.name ?? m.name ?? m.model_id, hint: `${m.model_id}${m.version ? `@${m.version}` : ""}`,
          href: `/research/model-registry?model=${m.model_id}`, icon: Boxes });
      setRemote({ term, items: out });
      setActive(0);
      setBusy(false);
    }, 220);
    return () => { ctl.abort(); clearTimeout(t); };
  }, [q]);
  const remoteItems = useMemo(() => (q.trim().length >= 2 && remote.term === q.trim() ? remote.items : []), [q, remote]);

  const results = useMemo(() => {
    const low = q.trim().toLowerCase();
    const loc = low ? local.filter((r) => `${r.label} ${r.hint ?? ""}`.toLowerCase().includes(low)) : local.filter((r) => r.group === "Actions" || r.id.startsWith("p-/") && r.href.split("/").length === 2);
    return [...loc, ...remoteItems].sort((a, b) => GROUP_ORDER.indexOf(a.group) - GROUP_ORDER.indexOf(b.group)).slice(0, 30);
  }, [q, local, remoteItems]);

  const go = useCallback((r?: Result) => { if (!r) return; onClose(); router.push(r.href); }, [router, onClose]);
  return (
    <div className="fixed inset-0 z-[80] flex items-start justify-center bg-black/50 p-4 pt-[12vh]" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div role="dialog" aria-modal="true" aria-label="Search and commands" className="w-full max-w-xl overflow-hidden rounded-lg border border-line-strong bg-panel shadow-[var(--shadow-pop)]"
        onKeyDown={(e) => {
          if (e.key === "Escape") { e.preventDefault(); onClose(); }
          else if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, results.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
          else if (e.key === "Enter") { e.preventDefault(); go(results[active]); }
          else if (e.key === "Tab") { e.preventDefault(); input.current?.focus(); }   // focus stays in the dialog
        }}>
        <div className="flex items-center gap-2 border-b border-line px-3">
          <Search className="size-4 text-faint" aria-hidden />
          <input ref={input} value={q} onChange={(e) => { setQ(e.target.value); setActive(0); }} placeholder="Search pages, assets, analyses, satellites, models…"
            role="combobox" aria-expanded="true" aria-controls="cmdk-list" aria-activedescendant={results[active] ? `cmdk-${results[active].id}` : undefined}
            aria-label="Search" className="h-12 flex-1 bg-transparent text-sm text-fg outline-none placeholder:text-faint" />
          {busy && <span className="text-xs text-faint" role="status">Searching…</span>}
          <button onClick={onClose} className="rounded p-1 text-faint hover:text-fg" aria-label="Close search"><X className="size-4" /></button>
        </div>
        <ul id="cmdk-list" role="listbox" aria-label="Results" className="max-h-[52vh] overflow-y-auto py-1">
          {results.length === 0 && <li className="px-4 py-6 text-sm text-muted">{q.trim().length < 2 ? "Type at least two characters." : "No matches you have access to."}</li>}
          {results.map((r, i) => {
            const header = i === 0 || results[i - 1].group !== r.group ? r.group : null;
            const Icon = r.icon;
            return (
              <li key={r.id} role="presentation">
                {header && <div className="label-caps px-4 pb-1 pt-3">{header}</div>}
                <div id={`cmdk-${r.id}`} role="option" aria-selected={i === active} onMouseEnter={() => setActive(i)} onClick={() => go(r)}
                  className={cn("mx-1 flex cursor-pointer items-center gap-3 rounded-md px-3 py-2 text-sm", i === active ? "bg-panel-2 text-fg" : "text-muted")}>
                  <Icon className="size-4 shrink-0 text-faint" aria-hidden />
                  <span className="min-w-0 flex-1 truncate">{r.label}</span>
                  {r.hint && <span className="hidden max-w-[45%] truncate text-xs text-faint sm:inline">{r.hint.replace(/·\s*$/, "")}</span>}
                  {i === active && <CornerDownLeft className="size-3.5 text-faint" aria-hidden />}
                </div>
              </li>
            );
          })}
        </ul>
        <div className="flex items-center gap-4 border-t border-line px-3 py-2 text-[11px] text-faint">
          <span><kbd className="num">↑↓</kbd> move</span><span><kbd className="num">Enter</kbd> open</span><span><kbd className="num">Esc</kbd> close</span>
          <span className="ml-auto">Results respect your organisation and role.</span>
        </div>
      </div>
    </div>
  );
}
