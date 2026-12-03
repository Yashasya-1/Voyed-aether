"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { itemForPath, sectionForPath } from "@/lib/navigation";
import { cn } from "@/lib/utils";
import { useShell } from "./app-shell";

/** Contextual secondary navigation: the pages of the current workspace as tabs (role-filtered, planned pages hidden). */
export function WorkspaceNav() {
  const pathname = usePathname();
  const { sections } = useShell();
  const sec = sectionForPath(pathname);
  const mine = sections.find((s) => s.id === sec?.id);
  const tabs = mine?.items.filter((i) => !i.hidden) ?? [];
  if (tabs.length < 2) return null;
  const current = itemForPath(pathname)?.href;
  return (
    <nav aria-label={`${mine?.label} pages`} className="no-print -mb-px overflow-x-auto">
      <ul className="flex min-w-max gap-1">
        {tabs.map((t) => {
          const active = t.href === current;
          return (
            <li key={t.href}>
              <Link href={t.href} aria-current={active ? "page" : undefined}
                className={cn("inline-flex h-9 items-center border-b-2 px-2.5 text-[13px] transition-colors",
                  active ? "border-accent font-medium text-fg" : "border-transparent text-muted hover:border-line-strong hover:text-fg")}>
                {t.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
