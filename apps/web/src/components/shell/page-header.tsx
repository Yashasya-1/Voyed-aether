import { ModuleStatusBadge } from "@/components/data/indicators";
import type { NavItem } from "@/lib/navigation";

export function PageHeader({ item, title, children }: { item?: NavItem; title?: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3 border-b border-line px-4 py-4 lg:px-6">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold tracking-tight">{title ?? item?.label}</h1>
          {item && <ModuleStatusBadge value={item.status} />}
        </div>
        {item && <p className="mt-1 max-w-3xl text-sm text-muted">{item.summary}</p>}
      </div>
      {children}
    </div>
  );
}
