"use client";
import { useActionState } from "react";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { createAsset, type AssetFormState } from "./actions";

export function AssetForm({ categories, orgs, defaultOrg }: { categories: { code: string; label: string; domain: string }[]; orgs: { id: string; name: string }[]; defaultOrg: string | null }) {
  const [state, action, pending] = useActionState<AssetFormState, FormData>(createAsset, {});
  const sel = "h-9 w-full rounded-[var(--radius-md)] border border-line-strong bg-surface px-2 text-sm";
  return (
    <form action={action} className="grid gap-3 sm:grid-cols-2">
      {state.error && <p role="alert" className="sm:col-span-2 rounded border border-alert/40 bg-alert/10 px-3 py-2 text-xs text-alert">{state.error}</p>}
      {state.ok && <p role="status" className="sm:col-span-2 rounded border border-ok/40 bg-ok/10 px-3 py-2 text-xs text-ok">{state.ok}</p>}
      {orgs.length > 1 && (
        <div className="space-y-1 sm:col-span-2"><Label htmlFor="organisation_id">Organisation</Label>
          <select id="organisation_id" name="organisation_id" defaultValue={defaultOrg ?? ""} className={sel}>{orgs.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</select></div>
      )}
      {orgs.length === 1 && <input type="hidden" name="organisation_id" value={orgs[0].id} />}
      <div className="space-y-1"><Label htmlFor="name">Asset name</Label><Input id="name" name="name" required maxLength={200} /></div>
      <div className="space-y-1"><Label htmlFor="category">Category</Label>
        <select id="category" name="category" required className={sel} defaultValue="">
          <option value="" disabled>Select…</option>
          {["terrestrial", "orbital"].map((d) => (
            <optgroup key={d} label={d === "terrestrial" ? "Terrestrial" : "Orbital"}>{categories.filter((c) => c.domain === d).map((c) => <option key={c.code} value={c.code}>{c.label}</option>)}</optgroup>
          ))}
        </select></div>
      <div className="space-y-1"><Label htmlFor="latitude">Latitude (° WGS84)</Label><Input id="latitude" name="latitude" inputMode="decimal" placeholder="e.g. 23.1815" /></div>
      <div className="space-y-1"><Label htmlFor="longitude">Longitude (° WGS84)</Label><Input id="longitude" name="longitude" inputMode="decimal" placeholder="e.g. 79.9864" /></div>
      <div className="space-y-1"><Label htmlFor="elevation_m">Elevation (m)</Label><Input id="elevation_m" name="elevation_m" inputMode="decimal" /></div>
      <div className="space-y-1"><Label htmlFor="criticality">Criticality (1–5)</Label><Input id="criticality" name="criticality" type="number" min={1} max={5} /></div>
      <div className="space-y-1 sm:col-span-2"><Label htmlFor="description">Description</Label><Input id="description" name="description" maxLength={1000} /></div>
      <div className="sm:col-span-2"><Button type="submit" disabled={pending}>{pending ? <><Loader2 className="animate-spin" /> Saving…</> : "Register asset"}</Button>
        <span className="ml-3 text-[11px] text-faint">Orbital assets need no coordinates; satellite profiles arrive in Phase 3.</span></div>
    </form>
  );
}
