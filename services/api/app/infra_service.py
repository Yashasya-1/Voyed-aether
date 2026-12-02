"""Phase 3 infrastructure intelligence services: exposure (EXP-E01 / EXP-S01), thresholds (THR-001), explanation,
monitoring with alert deduplication and cooldown.

Authorisation model
* Every user-initiated operation first reads the asset with the caller's token (RLS). If it is not visible, the caller
  gets 404 and nothing is computed.
* Computed records (exposure_records, monitoring_executions, threshold_exceedance_events, alerts) are written with the
  service role, which users cannot do themselves (RLS tests Q10, Q11).
* Scheduled monitoring has no user; it runs only with the shared cron secret and reads with the service role.
"""
from __future__ import annotations

import logging
import math
from datetime import UTC, date, datetime, timedelta
from typing import Any

from aether_engines.exposure import orbital as EXPS
from aether_engines.exposure import terrestrial as EXPE
from aether_engines.geospatial import geo001 as G
from aether_engines.infrastructure import classification as C
from aether_engines.infrastructure import explanation as X
from aether_engines.infrastructure import vulnerability as V
from aether_engines.orbital_mechanics import propagation as orb
from aether_engines.thresholds import thr001 as T
from aether_ingest.adapters.atmosphere import OM_HOURLY
from aether_ingest.adapters.indices import gfz_index
from aether_ingest.model import BBox, GeoPoint
from aether_ingest.net import IngestError, MissingCredentials

from . import ingest
from .supabase_rest import SupabaseRest

log = logging.getLogger("aether.infra")
ASSET_SELECT = "*"
MAX_SAMPLE_POINTS = 25
HOW = {"above": "max", "below": "min"}
POWER_DAILY = {"air_temperature_2m": "air_temperature_2m_max", "precipitation": "precipitation", "wind_speed_10m": "wind_speed_10m_max",
               "relative_humidity_2m": "relative_humidity_2m", "shortwave_radiation": "shortwave_radiation", "pressure_msl": "surface_pressure"}


class NotFound(Exception):
    pass


# ----------------------------------------------------------------------------- loading (caller's token → RLS)
async def load_asset(rest: SupabaseRest, token: str | None, asset_id: str, *, service: bool = False) -> dict[str, Any]:
    params = {"select": ASSET_SELECT, "id": f"eq.{asset_id}", "limit": "1"}
    rows = await (rest.admin_select("infrastructure_assets_v3", params) if service else rest.select(token or "", "infrastructure_assets_v3", params))
    if not rows:
        raise NotFound(asset_id)
    return rows[0]


async def load_children(rest: SupabaseRest, token: str | None, asset_id: str, *, service: bool = False) -> dict[str, list]:
    sel = rest.admin_select if service else (lambda t, p: rest.select(token or "", t, p))
    f = {"asset_id": f"eq.{asset_id}"}
    return {
        "parameters": await sel("asset_parameters", {"select": "*", **f, "order": "section,key"}),
        "thresholds": await sel("operational_thresholds", {"select": "*", **f, "order": "created_at"}),
        "spacecraft": await sel("satellite_profiles", {"select": "*", **f}),
        "element_sets": await sel("orbital_element_sets", {"select": "*", **f, "order": "epoch.desc", "limit": "5"}),
        "monitoring": await sel("monitoring_configurations", {"select": "*", **f}),
        "vulnerability": await sel("vulnerability_parameters", {"select": "*", **f}),
    }


def asset_geometry(asset: dict[str, Any]):
    g = asset.get("geometry_geojson")
    if not g:
        return None
    return G.parse_geometry(g)


def thresholds_from_rows(rows: list[dict]) -> list[T.Threshold]:
    out = []
    for r in rows:
        if not r.get("enabled", True):
            continue
        out.append(T.Threshold(id=r["id"], name=r["name"], variable=r["variable"], operator=r["operator"], limit=float(r["limit_value"]),
                               unit=r["unit"], source_type=r["source_type"], source_reference=r["source_reference"],
                               approach_margin=r.get("approach_margin"), min_duration_minutes=float(r.get("min_duration_minutes") or 0),
                               condition_group=r.get("condition_group"), applies_to=r.get("applies_to") or "both"))
    return out


def _param_map(params: list[dict]) -> dict[str, dict]:
    out = {}
    for p in params:
        v = p.get("value_num") if p.get("value_num") is not None else (p.get("value_json") if p.get("value_json") is not None else p.get("value_text"))
        out[p["key"]] = {"value": v, "unit": p.get("unit"), "provenance": p.get("provenance"), "source_reference": p.get("source_reference")}
    return out


# ----------------------------------------------------------------------------- terrestrial exposure
def _bundle_to_sample(b, lon: float, lat: float) -> EXPE.SampleSeries:
    vals: dict[str, list] = {}
    units: dict[str, str] = {}
    glat = glon = None
    for o in b.observations:
        vals.setdefault(o.variable, []).append((o.time, o.value, str(o.kind)))
        units[o.variable] = o.unit
        if o.location is not None and glat is None:
            glat, glon = o.location.latitude, o.location.longitude
    return EXPE.SampleSeries(lon, lat, glon, glat, vals, units, b.provenance.underlying_system or b.provenance.dataset,
                             "Open-Meteo model grid (GFS 0.11–0.25°, best-match up to ~1–11 km regional models)", list(b.warnings))


async def terrestrial_exposure(asset: dict, children: dict, *, past_days: int = 2, forecast_days: int = 3, model: str = "best_match",
                               include_fires: bool = True, fire_radius_km: float = 25.0, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    geom = asset_geometry(asset)
    if geom is None:
        raise ValueError("this asset has no geographic location; add a point, line or polygon first")
    t = C.get_type(asset["category"])
    variables = [v for v in t.exposure_variables if v in OM_HOURLY]
    ths = thresholds_from_rows(children["thresholds"])
    variables += [x.variable for x in ths if x.variable in OM_HOURLY and x.variable not in variables]
    if "airport" == t.code:
        variables += [v for v in ("wind_direction_10m", "wind_speed_10m", "wind_gusts_10m", "visibility") if v not in variables]
    pts = G.sample_points(geom, spacing_m=5_000 if geom.geom_type != "Point" else 1, max_points=MAX_SAMPLE_POINTS)
    sampling = G.sampling_description(geom, pts)
    om = ingest.adapters()["open-meteo"]
    bundles = await om.forecast_multi([GeoPoint(lat, lon) for lon, lat in pts], variables, past_days, forecast_days, model)
    samples = [_bundle_to_sample(b, lon, lat) for b, (lon, lat) in zip(bundles, pts, strict=True)]
    fires, fire_src, fire_note = None, None, None
    if include_fires and "fire_proximity" in t.exposure_variables:
        minx, miny, maxx, maxy = geom.bounds
        pad_lat = fire_radius_km / 111.0
        pad_lon = fire_radius_km / (111.0 * max(0.2, math.cos(math.radians((miny + maxy) / 2))))
        try:
            fb = await ingest.adapters()["nasa-firms"].area(BBox(max(-180, minx - pad_lon), max(-90, miny - pad_lat), min(180, maxx + pad_lon), min(90, maxy + pad_lat)), days=2)
            fires = [(o.location.longitude, o.location.latitude, {"time": o.time.isoformat(), "frp_MW": o.value, "confidence": o.quality,
                                                                  "platform": o.platform}) for o in fb.observations if o.location]
            fire_src = f"{fb.provenance.provider} — {fb.provenance.dataset} (last 48 h)"
        except MissingCredentials:
            fire_note = "FIRMS_MAP_KEY not configured on the server"
        except IngestError as exc:
            fire_note = f"FIRMS unavailable: {exc}"
    exp = EXPE.assess({"id": asset["id"], "name": asset["name"], "category": t.code}, geom, samples, variables + (["fire_proximity"] if "fire_proximity" in t.exposure_variables else []),
                      sampling, fires=fires, fire_radius_m=fire_radius_km * 1000, fire_source=fire_src, now=now)
    if fire_note:
        exp["fire_proximity"] = {"note": fire_note}
    exp["terrain"] = await _terrain(om, geom, pts)
    exp["model"] = model
    exp["value_kinds"] = {"model_output": "model analysis / past hours (not measurements)", "forecast": "numerical weather prediction",
                          "satellite_derived": "FIRMS thermal anomalies"}
    exp["series"] = {}
    for v in variables:
        wc = EXPE.worst_case_series(v, samples, "min" if v == "visibility" else "max", None)
        exp["series"][v] = {"unit": wc.unit, "aggregation": "spatial minimum across sampling points" if v == "visibility" else "spatial maximum across sampling points",
                            "points": [[p.time.isoformat(), p.value, p.kind] for p in wc.points][:480]}
    series = {x.variable: EXPE.worst_case_series(x.variable, samples, HOW[x.operator], max_age_hours=3.0) for x in ths}
    thr = T.evaluate(ths, series, now=now)
    params = _param_map(children["parameters"])
    if t.code == "airport" and params.get("runways", {}).get("value"):
        s0 = samples[0]
        exp["runway_components"] = {"runways": EXPE.runway_crosswind_summary(params["runways"]["value"], s0.values.get("wind_speed_10m", []),
                                                                             s0.values.get("wind_direction_10m", []), s0.values.get("wind_gusts_10m", [])),
                                    "source": f"runway headings: {params['runways']['provenance']} ({params['runways'].get('source_reference') or 'no reference'})",
                                    "note": "Illustrative components from 10 m model winds at the representative point. Not an operational "
                                            "crosswind assessment, landing or take-off clearance."}
    elif t.code == "airport":
        exp["runway_components"] = {"note": "Runway true headings not recorded — headwind/crosswind components cannot be computed."}
    worst = {}
    for var, s in exp["variables"].items():
        m = (s.get("forecast") or {}).get("max") or (s.get("past") or {}).get("max")
        if m:
            worst[var] = (m["value"], s["unit"])
    vul = V.evaluate(children.get("vulnerability", []), worst)
    explanation = X.explain_terrestrial({"name": asset["name"], "category": t.code}, exp, thr, children["parameters"], vul)
    return {"exposure": exp, "thresholds": thr, "vulnerability": vul, "explanation": explanation}


async def historical_exposure(asset: dict, children: dict, start_year: int, end_year: int) -> dict[str, Any]:
    geom = asset_geometry(asset)
    if geom is None:
        raise ValueError("this asset has no geographic location")
    if not (1981 <= start_year <= end_year <= datetime.now(UTC).year - 1) or end_year - start_year > 44:
        raise ValueError("historical period must lie within 1981 – last full year and span ≤ 45 years")
    t = C.get_type(asset["category"])
    vars_ = []
    for v in t.exposure_variables:
        if v in POWER_DAILY and POWER_DAILY[v] not in vars_:
            vars_.append(POWER_DAILY[v])
    vars_ = vars_[:5]
    rp = geom.representative_point()
    power = ingest.adapters()["nasa-power"]
    b = await power.daily(GeoPoint(rp.y, rp.x), vars_, date(start_year, 1, 1), date(end_year, 12, 31))
    ths = {x.variable: x for x in thresholds_from_rows(children["thresholds"]) if x.operator == "above"}
    inv = {v: k for k, v in POWER_DAILY.items()}
    out = {}
    for v in vars_:
        series = [(o.time, o.value) for o in b.series(v)]
        th = ths.get(inv.get(v, ""))
        unit = next((o.unit for o in b.series(v)), "")
        out[v] = EXPE.historical_summary(v, series, unit, b.provenance.underlying_system or "NASA POWER",
                                         exceed_above=th.limit if th and th.unit == unit else None)
    return {"mode": "historical", "asset": {"id": asset["id"], "name": asset["name"]}, "location": [rp.x, rp.y],
            "sampling": "representative point of the asset geometry (single NASA POWER 0.5° × 0.625° cell)",
            "variables": out, "sources": [b.provenance.provider], "missing_variables": b.missing_variables,
            "limitations": ["NASA POWER daily values are MERRA-2 reanalysis / CERES satellite-derived, ~50 km grid; not station data.",
                            "Exceedance-day counts use the daily maximum for hourly thresholds (stated per variable)."],
            "kind": "reanalysis"}


# ----------------------------------------------------------------------------- orbital
async def drivers_from_gfz(at: datetime) -> dict[str, Any]:
    gfz = ingest.adapters()["gfz-kp"]
    day = at.replace(hour=0, minute=0, second=0, microsecond=0)
    f = await gfz_index(gfz, day - timedelta(days=41), day + timedelta(days=41), "Fobs")
    ap = await gfz_index(gfz, day - timedelta(days=1), day + timedelta(days=1), "Ap")
    fv = [v for t, v in f if v is not None]
    prev = [v for t, v in f if v is not None and t.date() == (day - timedelta(days=1)).date()]
    apv = [v for t, v in ap if v is not None and t.date() == day.date()]
    if len(fv) < 60 or not prev or not apv:
        raise ValueError("GFZ did not return enough F10.7/Ap values for this date (81-day window needed)")
    return {"f107": prev[0], "f107a": sum(fv) / len(fv), "ap": apv[0], "source": "GFZ Potsdam (F10.7 observed, Ap daily)",
            "note": "f107 = previous day observed flux; f107a = mean of available days in the centred 81-day window."}


async def orbital_exposure(asset: dict, children: dict, start: datetime, end: datetime, step_s: int, drivers: dict | None,
                           now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    es = children["element_sets"]
    if not es:
        raise ValueError("no orbital element set recorded for this spacecraft; refresh from the catalogue or add one")
    objs, errs = orb.objects_from_omm([es[0]["omm"]])
    if not objs:
        raise ValueError(f"stored element set could not be parsed: {errs}")
    if (end - start) > timedelta(days=7) or step_s < 60:
        raise ValueError("orbital window ≤ 7 days and step ≥ 60 s")
    driver_info = drivers
    if driver_info is None:
        try:
            driver_info = await drivers_from_gfz(start)
        except (IngestError, ValueError) as exc:
            driver_info = None
            log.info("drivers unavailable: %s", exc)
    indices: dict[str, list] = {}
    try:
        kb = await ingest.adapters()["gfz-kp"].kp(start - timedelta(hours=3), end + timedelta(hours=3))
        indices["kp"] = [(o.time, o.value) for o in kb.observations]
    except (IngestError, ValueError):
        pass
    params = _param_map(children["parameters"])
    sc = {k: params[k] for k in ("mass_kg", "cross_section_m2", "drag_coefficient") if k in params}
    exp = EXPS.assess(objs[0], start, end, step_s, spacecraft=sc, drivers=driver_info, indices=indices or None, now=now)
    exp["element_set"] = {"epoch": es[0]["epoch"], "source": es[0]["source"], "retrieved_at": es[0].get("retrieved_at")}
    if len(exp["timeline"]) > 600:
        exp["timeline"] = exp["timeline"][:: math.ceil(len(exp["timeline"]) / 600)]
    exp["space_weather_sources"] = ["GFZ Kp (definitive/nowcast)"] if indices else []
    return {"exposure": exp, "explanation": X.explain_orbital({"name": asset["name"]}, exp)}


async def _terrain(om, geom, pts: list[tuple[float, float]]) -> dict[str, Any]:
    """Elevation at the sampling points (Copernicus DEM GLO-90) and, for lines, the mean absolute gradient between
    consecutive points — a coarse slope estimate at sampling spacing, not a site survey. Failure is reported, never filled."""
    try:
        e = await om.elevation([GeoPoint(lat, lon) for lon, lat in pts])
    except (IngestError, ValueError) as exc:
        return {"note": f"terrain elevation unavailable: {exc}"}
    z = e["elevation_m"]
    zs = [v for v in z if v is not None]
    out: dict[str, Any] = {"points": [{"longitude": lon, "latitude": lat, "elevation_m": v} for (lon, lat), v in zip(pts, z, strict=True)],
                           "min_m": min(zs) if zs else None, "max_m": max(zs) if zs else None, "relief_m": (max(zs) - min(zs)) if zs else None,
                           "dataset": e["dataset"], "resolution": e["resolution"], "attribution": e["attribution"]}
    if geom.geom_type in ("LineString", "MultiLineString") and len(pts) >= 2:
        grads = []
        for (a, za), (b, zb) in zip(zip(pts, z, strict=True), zip(pts[1:], z[1:], strict=True), strict=False):
            d = G.distance_m(a[0], a[1], b[0], b[1])
            if za is not None and zb is not None and d > 0:
                grads.append(abs(zb - za) / d * 100)
        if grads:
            out["mean_abs_gradient_pct"] = sum(grads) / len(grads)
            out["max_abs_gradient_pct"] = max(grads)
            out["gradient_method"] = "elevation difference / geodesic distance between consecutive sampling points (coarse; local slopes can be much steeper)"
    out["surface_water"] = "not integrated — nearby water bodies are recorded as user parameters (see PHASE_3_GEOSPATIAL_ENGINE.md §5)"
    return out


# ----------------------------------------------------------------------------- storing results (service role)
def _summary(result: dict) -> dict:
    exp = result.get("exposure", {})
    out = {"overall": (result.get("thresholds") or {}).get("overall")}
    for var, s in (exp.get("variables") or {}).items():
        out[var] = {"unit": s.get("unit"), "current_max": ((s.get("current") or {}).get("spatial") or {}).get("max"),
                    "forecast_max": ((s.get("forecast") or {}).get("max") or {}).get("value")}
    if "orbit" in exp:
        out["orbit_class"] = exp["orbit"]["classification"]["class"]
        out["perigee_km"] = exp["orbit"]["perigee_altitude_km"]
        out["drag_status"] = exp.get("drag", {}).get("status")
    return out


def _compact(result: dict, mode: str) -> dict:
    """Bound stored size (Supabase free tier: 500 MB). Monitoring records keep summary, thresholds and explanation only;
    user-initiated records keep the hourly series but drop per-point detail. Timelines are capped at 600 samples upstream."""
    import copy
    r = copy.deepcopy(result)
    exp = r.get("exposure") or {}
    for v in (exp.get("variables") or {}).values():
        v.pop("per_point", None)
    if mode == "monitoring":
        exp.pop("series", None)
        (exp.get("terrain") or {}).pop("points", None)
    return r


async def store_exposure(rest: SupabaseRest, asset: dict, mode: str, result: dict, engine: dict, user_id: str | None) -> str | None:
    if not rest.has_service_key():
        return None
    result = _compact(result, mode)
    rows = await rest.admin_insert("exposure_records", {
        "asset_id": asset["id"], "organisation_id": asset["organisation_id"], "engine": engine["id"], "engine_version": engine["version"],
        "mode": mode, "summary": _summary(result), "result": result, "sources": (result.get("exposure") or result).get("sources", []) or [],
        "overall_class": (result.get("thresholds") or {}).get("overall"), "created_by": user_id})
    return rows[0]["id"] if rows else None


# ----------------------------------------------------------------------------- monitoring
SEVERITY = {"threshold_exceeded": "warning", "approaching_limits": "advisory"}


async def raise_alerts(rest: SupabaseRest, asset: dict, config: dict | None, thr: dict, execution_id: str | None, now: datetime) -> dict[str, int]:
    prefs = (config or {}).get("alert_preferences") or {}
    min_class = prefs.get("min_class", "threshold_exceeded")
    cooldown = timedelta(minutes=int(prefs.get("cooldown_minutes", 360)))
    created = updated = suppressed = 0
    for r in thr.get("results", []):
        if T.CLASS_ORDER[r["classification"]] < T.CLASS_ORDER[min_class] or r["classification"] == "insufficient_information":
            continue
        key = f"{asset['id']}:{'+'.join(sorted(r['threshold_ids']))}:{r['data_part']}:{r['classification']}"
        prev = await rest.admin_select("alerts", {"select": "id,acknowledged_at,raised_at,last_seen_at,occurrences", "organisation_id": f"eq.{asset['organisation_id']}",
                                                  "dedup_key": f"eq.{key}", "order": "raised_at.desc", "limit": "1"})
        if prev and prev[0]["acknowledged_at"] is None:
            await rest.admin_patch("alerts", {"id": f"eq.{prev[0]['id']}"}, {"occurrences": (prev[0].get("occurrences") or 1) + 1,
                                                                         "last_seen_at": now.isoformat(), "execution_id": execution_id,
                                                                         "details": {"latest": r}})
            updated += 1
            continue
        if prev and prev[0]["acknowledged_at"] and now - datetime.fromisoformat(prev[0]["acknowledged_at"].replace("Z", "+00:00")) < cooldown:
            suppressed += 1
            continue
        part = "forecast" if r["data_part"] == "forecast" else "model analysis"
        when = f" (first at {r['first_exceedance']}, lead {r['lead_time_hours']} h)" if r.get("lead_time_hours") is not None else ""
        await rest.admin_insert("alerts", {
            "organisation_id": asset["organisation_id"], "asset_id": asset["id"], "severity": SEVERITY[r["classification"]],
            "title": f"{asset['name']}: {r['name']} — {r['classification'].replace('_', ' ')} ({part})",
            "body": f"{r['reason']}{when}. Worst value {r.get('worst_value')} vs configured limit. {T.DISCLAIMER}",
            "source": "AETHER-THR-001 / AETHER-EXP-E01", "data_class": "forecast" if r["data_part"] == "forecast" else "derived",
            "threshold_id": r["threshold_ids"][0] if len(r["threshold_ids"]) == 1 else None, "execution_id": execution_id,
            "dedup_key": key, "classification": r["classification"], "last_seen_at": now.isoformat(), "details": {"result": r}})
        created += 1
    return {"created": created, "updated": updated, "suppressed": suppressed}


async def run_monitoring(rest: SupabaseRest, asset: dict, children: dict, trigger: str, requested_by: str | None,
                         now: datetime | None = None) -> dict[str, Any]:
    """Evaluate one asset now: exposure → thresholds → exceedance events → deduplicated alerts. Recorded even on failure."""
    now = now or datetime.now(UTC)
    if not rest.has_service_key():
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is required to record monitoring executions and alerts")
    config = children["monitoring"][0] if children["monitoring"] else None
    ex = (await rest.admin_insert("monitoring_executions", {"configuration_id": config["id"] if config else None, "asset_id": asset["id"],
                                                            "organisation_id": asset["organisation_id"], "trigger": trigger, "status": "running",
                                                            "started_at": now.isoformat(), "requested_by": requested_by}))[0]
    try:
        if asset.get("domain") == "orbital":
            raise ValueError("threshold monitoring of spacecraft requires operator-defined drag/space-weather thresholds; "
                             "use the orbital exposure assessment (monitoring of orbital assets is planned for Phase 5)")
        res = await terrestrial_exposure(asset, children, past_days=1, forecast_days=3, now=now)
        thr = res["thresholds"]
        events = 0
        for r in thr["results"]:
            if r["classification"] in ("threshold_exceeded", "approaching_limits"):
                lim = r["details"].get("limits", [{}])[0]
                await rest.admin_insert("threshold_exceedance_events", {
                    "threshold_id": r["threshold_ids"][0] if len(r["threshold_ids"]) == 1 else None, "asset_id": asset["id"],
                    "organisation_id": asset["organisation_id"], "execution_id": ex["id"], "classification": r["classification"],
                    "data_part": r["data_part"], "worst_value": r.get("worst_value"), "limit_value": lim.get("limit"), "unit": lim.get("unit"),
                    "first_exceedance": r.get("first_exceedance"), "duration_minutes": r.get("exceedance_duration_minutes"),
                    "lead_time_hours": r.get("lead_time_hours"), "details": r})
                events += 1
        alerts = await raise_alerts(rest, asset, config, thr, ex["id"], now)
        rec_id = await store_exposure(rest, asset, "monitoring", res, EXPE.ENGINE, requested_by)
        await rest.admin_patch("monitoring_executions", {"id": f"eq.{ex['id']}"}, {
            "status": "completed", "finished_at": datetime.now(UTC).isoformat(), "overall_class": thr["overall"], "exceedance_count": events,
            "alerts_created": alerts["created"], "summary": {"alerts": alerts, "exposure_record": rec_id, "overall": thr["overall"]}})
        if config:
            await rest.admin_patch("monitoring_configurations", {"id": f"eq.{config['id']}"}, {
                "last_evaluated_at": now.isoformat(), "last_success_at": now.isoformat(), "last_error": None,
                "next_due_at": (now + timedelta(minutes=config["interval_minutes"])).isoformat(),
                "status": "active" if config["status"] == "error" else config["status"]})
        return {"execution_id": ex["id"], "status": "completed", "overall": thr["overall"], "exceedance_events": events, "alerts": alerts,
                "result": res}
    except Exception as exc:  # noqa: BLE001 — failures are recorded, then re-raised to the caller
        msg = f"{type(exc).__name__}: {exc}"[:500]
        await rest.admin_patch("monitoring_executions", {"id": f"eq.{ex['id']}"}, {"status": "failed", "finished_at": datetime.now(UTC).isoformat(), "error": msg})
        if config:
            await rest.admin_patch("monitoring_configurations", {"id": f"eq.{config['id']}"}, {
                "last_evaluated_at": now.isoformat(), "last_error": msg, "status": "error" if config["status"] == "active" else config["status"],
                "next_due_at": (now + timedelta(minutes=config["interval_minutes"])).isoformat()})
        raise


async def run_due(rest: SupabaseRest, limit: int, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    cfgs = await rest.admin_select("monitoring_configurations", {"select": "*", "status": "in.(active,error)", "next_due_at": f"lte.{now.isoformat()}",
                                                                 "order": "priority.asc,next_due_at.asc", "limit": str(limit)})
    done = []
    for c in cfgs:
        try:
            asset = await load_asset(rest, None, c["asset_id"], service=True)
            if asset.get("status") != "active":
                continue
            children = await load_children(rest, None, c["asset_id"], service=True)
            r = await run_monitoring(rest, asset, children, "scheduled", None, now)
            done.append({"asset_id": c["asset_id"], "status": "completed", "overall": r["overall"], "alerts": r["alerts"]})
        except Exception as exc:  # noqa: BLE001 — one asset's failure must not stop the batch
            done.append({"asset_id": c["asset_id"], "status": "failed", "error": f"{type(exc).__name__}: {exc}"[:300]})
    return {"evaluated": len(done), "results": done, "note": "Runs only when an external scheduler calls this endpoint; "
            "Voyed Aether does not run a background scheduler on free hosting."}
