import { ModuleStatusBadge } from "@/components/data/indicators";
import type { NavItem } from "@/lib/navigation";
import { WorkspaceNav } from "./workspace-nav";

/** Every page: title → one-sentence purpose → primary actions → workspace tabs. Status chips appear only for pages
 *  that are not fully operational, so "partial" is visible without decorating every heading. */
export function PageHeader({ item, title, description, children, showStatus = true }: {
  item?: NavItem; title?: string; description?: React.ReactNode; children?: React.ReactNode; showStatus?: boolean;
}) {
  const desc = description ?? item?.summary;
  return (
    <div className="border-b border-line px-4 pt-5 lg:px-6">
      <div className="flex flex-wrap items-start justify-between gap-3 pb-3">
        <div className="min-w-0 max-w-3xl">
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight text-fg">{title ?? item?.label}</h1>
            {item && showStatus && item.status !== "operational" && <ModuleStatusBadge value={item.status} />}
          </div>
          {desc && <p className="mt-1 text-sm text-muted">{desc}</p>}
        </div>
        {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
      </div>
      <WorkspaceNav />
    </div>
  );
}
