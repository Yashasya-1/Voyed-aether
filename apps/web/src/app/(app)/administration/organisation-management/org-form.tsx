"use client";
import { useActionState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { createOrganisation } from "./actions";

export function OrgForm() {
  const [state, action, pending] = useActionState(createOrganisation, {});
  return (
    <form action={action} className="space-y-3">
      {state.error && <p role="alert" className="text-xs text-alert">{state.error}</p>}
      {state.ok && <p role="status" className="text-xs text-ok">{state.ok}</p>}
      <div className="space-y-1"><Label htmlFor="name">Name</Label><Input id="name" name="name" required /></div>
      <div className="space-y-1"><Label htmlFor="slug">Slug</Label><Input id="slug" name="slug" required pattern="[a-z0-9][a-z0-9-]{1,62}" /></div>
      <Button type="submit" disabled={pending}>{pending ? "Creating…" : "Create organisation"}</Button>
    </form>
  );
}
