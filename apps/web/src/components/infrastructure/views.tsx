"use client";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Plus, Upload } from "lucide-react";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Unavailable } from "@/components/data/indicators";
import { useAether } from "@/lib/science";
import { formatUtc } from "@/lib/utils";
import { api, CLASS_LABEL, CLASS_TONE, unit, VAR_LABEL, type AlertRow, type AssetRow, type Catalogue, type GeoJSONGeometry } from "@/lib/infrastructure";

const AssetMap = dynamic(() => import("./asset-map"), { ssr: false });
const SELECT = "h-8 rounded-[var(--radius-md)] border border-line-strong bg-surface px-2 text-xs";
type List = { items: AssetRow[]; next_offset: number | null };

export function InfrastructureOverview() {
  const router = useRouter();
  const all = useAether<List>("v1/infrastructure/assets?limit=200&status=active");
  const alerts = useAether<{ items: AlertRow[] }>("v1/infrastructure/alerts?open_only=true&limit=200");
  const mon = useAether<{ configurations: any[]; executions: any[]; scheduler: { configured: boolean; note: string } }>("v1/infrastructure/monitoring");
  const [catFilter, setCatFilter] = useState("");
  const [box] = useState<[number, number, number, number]>([60, 0, 100, 40]);
  const map = useAether<{ features: { id: string; geometry: GeoJSONGeometry; properties: any }[] }>(`v1/infrastructure/assets/map?west=${box[0]}&south=${box[1]}&east=${box[2]}&north=${box[3]}`);
  const items = all.data?.items ?? [];
  const exceeded = useMemo(() => new Set((alerts.data?.items ?? []).filter((a) => a.classification === "threshold_exceeded").map((a) => a.asset_id)), [alerts.data]);
  const monitoredIds = new Set((mon.data?.configurations ?? []).map((c) => c.asset_id));
  const features = useMemo(() => (map.data?.features ?? []).filter((f) => !catFilter || f.properties.category === catFilter).map((f) => ({ id: f.id, name: f.properties.name, geometry: f.geometry,
    tone: exceeded.has(f.id) ? ("alert" as const) : ("normal" as const) })), [map.data, catFilter, exceeded]);
  const cats = Array.from(new Set(items.map((a) => a.category)));
  const stats: [string, string | number, string?][] = [
    ["Registered assets", items.length], ["Terrestrial", items.filter((a) => a.domain === "terrestrial").length], ["Orbital", items.filter((a) => a.domain === "orbital").length],
    ["Monitored", `${monitoredIds.size}`, mon.data ? `${(mon.data.configurations ?? []).filter((c) => c.status === "error").length} in error` : undefined],
    ["Active threshold exceedances", exceeded.size, "open alerts"], ["Open alerts", alerts.data?.items.length ?? "—"],
  ];
  return (
    <div className="space-y-3">
      {all.error && <Unavailable message={all.error} />}
      <div className="grid gap-2 sm:grid-cols-3 xl:grid-cols-6">
        {stats.map(([k, v, s]) => <Panel key={k}><PanelBody><p className="label-caps">{k}</p><p className="font-mono text-2xl">{v}</p>{s && <p className="text-[11px] text-faint">{s}</p>}</PanelBody></Panel>)}
      </div>
      <div className="grid gap-3 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Panel><PanelHeader title="Geographic distribution (your organisation only)" actions={
          <select aria-label="Filter by category" className={SELECT} value={catFilter} onChange={(e) => setCatFilter(e.target.value)}><option value="">All categories</option>{cats.map((c) => <option key={c}>{c}</option>)}</select>} />
          <PanelBody><AssetMap features={features} height={420} onSelect={(id) => router.push(`/infrastructure/assets/${id.split(":")[0]}`)} />
            <p className="mt-1 text-[11px] text-faint">Map extent 60–100°E, 0–40°N (bounded query). Red = open threshold-exceedance alert. Points cluster when zoomed out. Select an asset to open it. Spacecraft are listed under Orbital.</p></PanelBody></Panel>
        <div className="space-y-3">
          <Panel><PanelHeader title="Recent monitoring executions" actions={<Link className="text-xs text-accent" href="/infrastructure/monitoring">All</Link>} />
            <PanelBody className="space-y-1 text-xs">{(mon.data?.executions ?? []).slice(0, 8).map((e) => <p key={e.id}>{formatUtc(e.started_at)} · {items.find((a) => a.id === e.asset_id)?.name ?? e.asset_id.slice(0, 8)} ·{" "}
              {e.overall_class ? <Badge tone={CLASS_TONE[e.overall_class]}>{CLASS_LABEL[e.overall_class]}</Badge> : e.status}</p>)}
              {!mon.data?.executions?.length && <p className="text-muted">No executions yet.</p>}
              {mon.data && <p className="text-[11px] text-faint">{mon.data.scheduler.note}</p>}</PanelBody></Panel>
          <Panel><PanelHeader title="Assets without thresholds (exposure-only)" /><PanelBody className="text-xs text-muted">
            Assessments for assets with no configured thresholds or engineering parameters return exposure only. Open an asset → Thresholds to add limits with their source.</PanelBody></Panel>
          <Panel><PanelHeader title="Open alerts" actions={<Link className="text-xs text-accent" href="/infrastructure/alerts">All</Link>} />
            <PanelBody className="space-y-1 text-xs">{(alerts.data?.items ?? []).slice(0, 6).map((a) => <p key={a.id}><Badge tone={CLASS_TONE[a.classification ?? "insufficient_information"]}>{a.severity}</Badge> {a.title}</p>)}
              {!alerts.data?.items.length && <p className="text-muted">No open alerts.</p>}</PanelBody></Panel>
        </div>
      </div>
    </div>
  );
}

export function AssetList({ domain, canWrite, organisationId, initialGroup = "" }: { domain: "terrestrial" | "orbital"; canWrite: boolean; organisationId: string | null; initialGroup?: string }) {
  const cat = useAether<Catalogue>("v1/infrastructure/categories");
  const groups = useAether<{ items: { id: string; name: string }[] }>("v1/infrastructure/groups");
  const [f, setF] = useState({ q: "", category: "", status: "active", group: initialGroup, priority: "" });
  const [offset, setOffset] = useState(0);
  const qs = new URLSearchParams({ domain, status: f.status, limit: "50", offset: String(offset), ...(f.q ? { q: f.q } : {}), ...(f.category ? { category: f.category } : {}),
    ...(f.group ? { group_id: f.group } : {}), ...(f.priority ? { priority: f.priority } : {}) });
  const list = useAether<List>(`v1/infrastructure/assets?${qs}`);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <Input aria-label="Search name or identifier" placeholder="Search name or identifier" value={f.q} onChange={(e) => { setF({ ...f, q: e.target.value }); setOffset(0); }} className="h-8 max-w-xs" />
        <select aria-label="Category" className={SELECT} value={f.category} onChange={(e) => { setF({ ...f, category: e.target.value }); setOffset(0); }}>
          <option value="">All categories</option>{(cat.data?.types ?? []).filter((t) => t.domain === domain).map((t) => <option key={t.code} value={t.code}>{t.label}</option>)}</select>
        <select aria-label="Status" className={SELECT} value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}><option value="active">Active</option><option value="archived">Archived</option><option value="all">All</option></select>
        <select aria-label="Group" className={SELECT} value={f.group} onChange={(e) => setF({ ...f, group: e.target.value })}><option value="">All groups</option>{(groups.data?.items ?? []).map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}</select>
        <select aria-label="Monitoring priority" className={SELECT} value={f.priority} onChange={(e) => setF({ ...f, priority: e.target.value })}><option value="">Any priority</option>{[1, 2, 3, 4].map((n) => <option key={n}>{n}</option>)}</select>
        {canWrite && <Button size="sm" asChild className="ml-auto"><Link href="/infrastructure/new"><Plus />Register asset</Link></Button>}
      </div>
      {domain === "terrestrial" && canWrite && organisationId && <ImportPanel organisationId={organisationId} onDone={list.reload} />}
      <Panel>
        {!list.data ? <PanelBody>{list.loading ? <Loader2 className="size-4 animate-spin" /> : <Unavailable message={list.error} />}</PanelBody> : (
          <div className="overflow-x-auto"><table className="w-full text-xs"><thead className="text-left text-faint"><tr><th className="px-3 py-1.5">Name</th><th>Identifier</th><th>Category</th><th>Geometry</th><th>Status</th><th>Criticality</th><th>Priority</th><th>Updated</th></tr></thead>
            <tbody>{list.data.items.length === 0 ? <tr><td colSpan={8} className="px-3 py-3 text-muted">No assets match.</td></tr> : list.data.items.map((a) => (
              <tr key={a.id} className="border-t border-line hover:bg-panel-2"><td className="px-3 py-1.5"><Link className="text-accent" href={`/infrastructure/assets/${a.id}`}>{a.name}</Link></td><td>{a.asset_code ?? "—"}</td>
                <td>{a.category_label}</td><td>{a.geometry_kind ?? "—"}</td><td>{a.status} · {a.operational_status.replace("_", " ")}</td><td>{a.criticality ?? "—"}</td><td>{a.monitoring_priority}</td><td>{formatUtc(a.updated_at)}</td></tr>))}</tbody></table></div>)}
        <PanelBody className="flex justify-between text-xs"><Button size="sm" variant="ghost" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))}>Previous</Button>
          <Button size="sm" variant="ghost" disabled={!list.data?.next_offset} onClick={() => setOffset(list.data!.next_offset!)}>Next</Button></PanelBody>
      </Panel>
    </div>
  );
}

function ImportPanel({ organisationId, onDone }: { organisationId: string; onDone: () => void }) {
  const cat = useAether<Catalogue>("v1/infrastructure/categories");
  const [file, setFile] = useState<File | null>(null);
  const [def, setDef] = useState("");
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function run(dry: boolean) {
    if (!file) return;
    setBusy(true); setErr(null);
    const fd = new FormData();
    fd.set("file", file); fd.set("organisation_id", organisationId); fd.set("dry_run", String(dry)); if (def) fd.set("default_category", def);
    const r = await api<any>("POST", "v1/infrastructure/import", fd);
    setBusy(false);
    if (!r.ok) { setErr(r.error); return; }
    setRes(r.data);
    if (!dry) onDone();
  }
  return (
    <details className="rounded-[var(--radius-md)] border border-line bg-panel">
      <summary className="cursor-pointer px-3 py-2 text-xs"><Upload className="mr-1 inline size-3.5" />Import assets (CSV, GeoJSON, KML/KMZ, GeoPackage — ≤ 5 MB, ≤ 1,000 features)</summary>
      <div className="space-y-2 px-3 pb-3 text-xs">
        <p className="text-faint">CSV columns: name, category, latitude + longitude or wkt (EPSG:4326), optional asset_code, description, criticality (1–5), monitoring_priority (1–4). Invalid rows are reported, never repaired. Validate first, then import.</p>
        <div className="flex flex-wrap items-center gap-2">
          <input aria-label="Import file" type="file" accept=".csv,.geojson,.json,.kml,.kmz,.gpkg" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setRes(null); }} />
          <select aria-label="Default category" className={SELECT} value={def} onChange={(e) => setDef(e.target.value)}><option value="">Default category (if missing)</option>
            {(cat.data?.types ?? []).filter((t) => t.domain === "terrestrial").map((t) => <option key={t.code} value={t.code}>{t.label}</option>)}</select>
          <Button size="sm" variant="outline" onClick={() => run(true)} disabled={!file || busy}>Validate</Button>
          <Button size="sm" onClick={() => run(false)} disabled={!file || busy || !res || res.valid === 0}>{busy && <Loader2 className="animate-spin" />}Import {res?.valid ?? 0} valid</Button>
        </div>
        {err && <p className="text-alert" role="alert">{err}</p>}
        {res && <div><p>{res.format.toUpperCase()}: {res.valid} valid · {res.errors.length} error(s){res.created.length ? ` · ${res.created.length} created` : ""}{res.dry_run ? " (validation only)" : ""}</p>
          {res.errors.length > 0 && <ul className="max-h-32 overflow-auto text-alert">{res.errors.slice(0, 50).map((e: any, i: number) => <li key={i}>Row {e.row}{e.name ? ` (${e.name})` : ""}: {e.error}</li>)}</ul>}</div>}
      </div>
    </details>
  );
}

export function GroupsView({ canWrite, organisationId }: { canWrite: boolean; organisationId: string | null }) {
  const groups = useAether<{ items: { id: string; name: string; description: string | null; member_count: number }[] }>("v1/infrastructure/groups");
  const assets = useAether<List>("v1/infrastructure/assets?limit=200");
  const [name, setName] = useState("");
  const [sel, setSel] = useState<string | null>(null);
  const [pick, setPick] = useState<string[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  async function create() {
    const r = await api("POST", "v1/infrastructure/groups", { organisation_id: organisationId, name });
    setMsg(r.ok ? "Group created." : r.error); if (r.ok) { setName(""); groups.reload(); }
  }
  async function add() {
    const r = await api("POST", `v1/infrastructure/groups/${sel}/members`, pick);
    setMsg(r.ok ? `Added ${pick.length} asset(s).` : r.error); if (r.ok) { setPick([]); groups.reload(); }
  }
  return (
    <div className="grid gap-3 xl:grid-cols-2">
      <Panel><PanelHeader title="Asset groups" /><PanelBody className="space-y-2 text-xs">
        {(groups.data?.items ?? []).map((g) => <button key={g.id} onClick={() => setSel(g.id)} className={`block w-full rounded border px-2 py-1 text-left ${sel === g.id ? "border-accent" : "border-line"}`}>
          {g.name} <span className="text-faint">· {g.member_count} asset(s)</span> <Link className="ml-2 text-accent" href={`/infrastructure/terrestrial?group=${g.id}`}>view</Link></button>)}
        {!groups.data?.items.length && <p className="text-muted">No groups yet.</p>}
        {canWrite && organisationId && <div className="flex gap-1 border-t border-line pt-2"><Input aria-label="New group name" value={name} onChange={(e) => setName(e.target.value)} placeholder="New group name" className="h-8" />
          <Button size="sm" onClick={create} disabled={!name.trim()}>Create</Button></div>}
        {msg && <p role="status" className="text-muted">{msg}</p>}</PanelBody></Panel>
      {sel && canWrite && <Panel><PanelHeader title="Add assets to the selected group" actions={<Button size="sm" onClick={add} disabled={!pick.length}>Add {pick.length}</Button>} />
        <PanelBody className="max-h-96 space-y-1 overflow-auto text-xs">{(assets.data?.items ?? []).map((a) => <label key={a.id} className="flex items-center gap-2">
          <input type="checkbox" checked={pick.includes(a.id)} onChange={(e) => setPick(e.target.checked ? [...pick, a.id] : pick.filter((x) => x !== a.id))} />{a.name} <span className="text-faint">{a.category_label}</span></label>)}</PanelBody></Panel>}
    </div>
  );
}

export function MonitoringView() {
  const m = useAether<{ configurations: any[]; executions: any[]; scheduler: { configured: boolean; note: string } }>("v1/infrastructure/monitoring");
  if (!m.data) return <Unavailable message={m.error} />;
  return (
    <div className="space-y-3">
      <Panel><PanelBody className="text-xs"><Badge tone={m.data.scheduler.configured ? "ok" : "warn"}>{m.data.scheduler.configured ? "scheduler secret configured" : "no scheduler configured"}</Badge>
        <span className="ml-2 text-muted">{m.data.scheduler.note}</span></PanelBody></Panel>
      <Panel><PanelHeader title="Monitoring configurations" /><div className="overflow-x-auto"><table className="w-full text-xs"><thead className="text-left text-faint"><tr><th className="px-3 py-1.5">Asset</th><th>Status</th><th>Priority</th><th>Interval</th><th>Variables</th><th>Last success</th><th>Next due</th><th>Last error</th></tr></thead>
        <tbody>{m.data.configurations.map((c) => <tr key={c.id} className="border-t border-line"><td className="px-3 py-1"><Link className="text-accent" href={`/infrastructure/assets/${c.asset_id}`}>{c.infrastructure_assets?.name}</Link></td>
          <td><Badge tone={c.status === "error" ? "alert" : c.status === "active" ? "ok" : "neutral"}>{c.status}</Badge></td><td>{c.priority}</td><td>{c.interval_minutes} min</td>
          <td>{c.variables.map((v: string) => VAR_LABEL[v] ?? v).join(", ")}</td><td>{c.last_success_at ? formatUtc(c.last_success_at) : "never"}</td><td>{c.next_due_at ? formatUtc(c.next_due_at) : "—"}</td><td className="text-alert">{c.last_error ?? ""}</td></tr>)}</tbody></table></div></Panel>
      <Panel><PanelHeader title="Execution history" /><div className="max-h-96 overflow-auto"><table className="w-full text-xs"><tbody>{m.data.executions.map((e) => <tr key={e.id} className="border-t border-line"><td className="px-3 py-1">{formatUtc(e.started_at)}</td><td>{e.trigger}</td><td>{e.status}</td>
        <td>{e.overall_class ? <Badge tone={CLASS_TONE[e.overall_class]}>{CLASS_LABEL[e.overall_class]}</Badge> : "—"}</td><td>{e.exceedance_count} event(s)</td><td>{e.alerts_created} alert(s)</td><td className="text-alert">{e.error ?? ""}</td></tr>)}</tbody></table></div></Panel>
    </div>
  );
}

export function CompareView() {
  const assets = useAether<List>("v1/infrastructure/assets?limit=200");
  const [pick, setPick] = useState<string[]>([]);
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  async function run() {
    setErr(null);
    const r = await api<any>("POST", "v1/infrastructure/compare", { asset_ids: pick });
    if (!r.ok) { setErr(r.error); setRes(null); } else setRes(r.data);
  }
  const vars: string[] = res?.variables ?? [];
  return (
    <div className="grid gap-3 xl:grid-cols-[300px_minmax(0,1fr)]">
      <Panel><PanelHeader title="Select 2–6 assets" actions={<Button size="sm" onClick={run} disabled={pick.length < 2 || pick.length > 6}>Compare</Button>} />
        <PanelBody className="max-h-[520px] space-y-1 overflow-auto text-xs">{(assets.data?.items ?? []).map((a) => <label key={a.id} className="flex items-center gap-2">
          <input type="checkbox" checked={pick.includes(a.id)} onChange={(e) => setPick(e.target.checked ? [...pick, a.id] : pick.filter((x) => x !== a.id))} />{a.name} <span className="text-faint">{a.category_label}</span></label>)}</PanelBody></Panel>
      <Panel><PanelHeader title="Comparison (latest stored assessment per asset)" /><PanelBody className="space-y-2">
        {err && <Unavailable message={err} />}
        {!res && !err && <p className="text-xs text-muted">Select assets of the same domain. Run an exposure assessment on each first; comparisons never rank safety or compute composite scores.</p>}
        {res && (<div className="overflow-x-auto"><table className="w-full text-xs"><thead className="text-left text-faint"><tr><th className="py-1 pr-3">Metric</th>{res.assets.map((a: any) => <th key={a.asset.id} className="pr-3">{a.asset.name}</th>)}</tr></thead>
          <tbody>
            <Row label="Category" cells={res.assets.map((a: any) => a.asset.category_label)} />
            <Row label="Assessment time (UTC)" cells={res.assets.map((a: any) => (a.latest_exposure ? formatUtc(a.latest_exposure.created_at) : "no assessment"))} />
            <Row label="Threshold result" cells={res.assets.map((a: any) => (a.latest_exposure?.overall_class ? CLASS_LABEL[a.latest_exposure.overall_class] : "—"))} />
            {res.domain === "orbital" ? (<>
              <Row label="Orbit class" cells={res.assets.map((a: any) => a.latest_exposure?.summary?.orbit_class ?? "—")} />
              <Row label="Perigee (km)" cells={res.assets.map((a: any) => a.latest_exposure?.summary?.perigee_km?.toFixed?.(0) ?? "—")} />
              <Row label="Drag assessment" cells={res.assets.map((a: any) => a.latest_exposure?.summary?.drag_status ?? "—")} /></>) :
              vars.flatMap((v) => [
                <Row key={`${v}c`} label={`${VAR_LABEL[v] ?? v} — latest (${unit(res.assets.find((a: any) => a.latest_exposure?.summary?.[v])?.latest_exposure.summary[v].unit)})`} cells={res.assets.map((a: any) => fmt(a.latest_exposure?.summary?.[v]?.current_max))} />,
                <Row key={`${v}f`} label={`${VAR_LABEL[v] ?? v} — forecast max`} cells={res.assets.map((a: any) => fmt(a.latest_exposure?.summary?.[v]?.forecast_max))} />])}
            <Row label="Thresholds configured" cells={res.assets.map((a: any) => a.thresholds_configured)} />
            <Row label="Monitoring runs (exceeded)" cells={res.assets.map((a: any) => `${a.monitoring_history.executions} (${a.monitoring_history.exceeded})`)} />
            <Row label="Parameters known / unknown" cells={res.assets.map((a: any) => `${a.parameters_known} / ${a.parameters_unknown}`)} />
          </tbody></table><p className="mt-2 text-[11px] text-faint">{res.note}</p></div>)}
      </PanelBody></Panel>
    </div>
  );
}

const fmt = (v: unknown) => (typeof v === "number" ? v.toFixed(1) : "—");
function Row({ label, cells }: { label: string; cells: unknown[] }) {
  return <tr className="border-t border-line"><td className="py-1 pr-3 text-faint">{label}</td>{cells.map((c, i) => <td key={i} className="pr-3">{String(c)}</td>)}</tr>;
}
