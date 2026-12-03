"use client";
import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { inviteMember } from "./actions";

export function InviteForm({ orgs, defaultOrg }: { orgs: { id: string; name: string }[]; defaultOrg: string | null }) {
  const [state, action, pending] = useActionState(inviteMember, {});
  const sel = "h-9 w-full rounded-[var(--radius-md)] border border-line-strong bg-surface px-2 text-sm";
  return (
    <form action={action} className="space-y-3">
      {state.error && <p role="alert" className="text-xs text-alert">{state.error}</p>}
      {state.ok && <p role="status" className="text-xs text-ok">{state.ok}</p>}
      <div className="space-y-1"><Label htmlFor="email">Email</Label><Input id="email" name="email" type="email" required /></div>
      <div className="space-y-1"><Label htmlFor="full_name">Full name (optional)</Label><Input id="full_name" name="full_name" /></div>
      <div className="space-y-1"><Label htmlFor="organisation_id">Organisation</Label>
        <select id="organisation_id" name="organisation_id" defaultValue={defaultOrg ?? ""} className={sel}>{orgs.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</select></div>
      <div className="space-y-1"><Label htmlFor="role">Role</Label>
        <select id="role" name="role" defaultValue="viewer" className={sel}><option value="viewer">Viewer</option><option value="analyst">Researcher / analyst</option><option value="org_admin">Organisation administrator</option></select></div>
      <Button type="submit" disabled={pending}>{pending ? "Sending…" : "Send invitation"}</Button>
    </form>
  );
}
