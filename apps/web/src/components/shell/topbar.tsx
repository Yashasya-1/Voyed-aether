import { LogOut } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { ROLE_LABEL } from "@/lib/roles";
import type { SessionContext } from "@/lib/session";
import { UtcClock } from "./utc-clock";
import { setActiveOrganisation } from "./actions";

export function Topbar({ ctx }: { ctx: SessionContext }) {
  const orgs = ctx.memberships;
  return (
    <div className="flex flex-1 items-center justify-between gap-3">
      <UtcClock />
      <div className="flex min-w-0 items-center gap-3">
        {orgs.length > 1 ? (
          <form action={setActiveOrganisation} className="hidden md:block">
            <label className="sr-only" htmlFor="org">Active organisation</label>
            <select id="org" name="organisation_id" defaultValue={ctx.activeOrgId ?? ""}
              className="h-8 max-w-56 rounded-[3px] border border-line-strong bg-surface px-2 text-xs text-fg">
              {orgs.map((m) => <option key={m.organisation_id} value={m.organisation_id}>{m.organisations?.name ?? m.organisation_id}</option>)}
            </select>
            <button className="ml-1 h-8 rounded-[3px] border border-line-strong px-2 text-xs text-muted hover:text-fg">Switch</button>
          </form>
        ) : orgs[0] ? (
          <span className="hidden max-w-56 truncate text-xs text-muted md:inline">{orgs[0].organisations?.name}</span>
        ) : null}
        {ctx.role && <Badge tone={ctx.role === "super_admin" ? "cyan" : "neutral"} className="hidden sm:inline-flex">{ROLE_LABEL[ctx.role]}</Badge>}
        <span className="hidden max-w-48 truncate text-xs text-muted lg:inline" title={ctx.email ?? ""}>{ctx.fullName ?? ctx.email}</span>
        <form action="/auth/signout" method="post">
          <button className="flex h-8 items-center gap-1.5 rounded-[3px] border border-line-strong px-2.5 text-xs text-muted hover:border-alert/50 hover:text-fg" aria-label="Sign out">
            <LogOut className="size-3.5" /><span className="hidden sm:inline">Sign out</span>
          </button>
        </form>
      </div>
    </div>
  );
}
