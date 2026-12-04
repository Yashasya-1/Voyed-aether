"""Phase 4 Earth AI job handlers. Each handler: retrieves real data through aether_ingest adapters, runs a pure
engine from aether_engines.earth_ai, persists organisation-scoped results with the service role (the job
row itself was created under the caller's RLS, which proves permission for the organisation), and returns a
JSON-serialisable result with provenance, model version, uncertainty, limitations and an explanation.

Nothing here substitutes synthetic data: an unavailable upstream raises and the job fails with the reason.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from aether_engines.earth_ai import atmosphere as ATM
from aether_engines.earth_ai import change as CHG
from aether_engines.earth_ai import cyclone as CYC
from aether_engines.earth_ai import drought as DRT
from aether_engines.earth_ai import explain as EXPL
from aether_engines.earth_ai import flood as FLD
from aether_engines.earth_ai import fusion as FUS
from aether_engines.earth_ai import hazard_exposure as HX
from aether_engines.earth_ai import heatwave as HTW
from aether_engines.earth_ai import hydrology as HYD
from aether_engines.earth_ai import model_registry as MR
from aether_engines.earth_ai import s1_preprocessing as PP
from aether_engines.earth_ai import wildfire as FIR
from aether_engines.earth_observation import raster as R
from aether_engines.geospatial import geo001 as G
from aether_engines.thresholds import thr001 as T
from aether_ingest.model import BBox, GeoPoint
from shapely.geometry import box, mapping, shape

from . import ingest
from .config import get_settings
from .supabase_rest import SupabaseRest

log = logging.getLogger("aether.earth_ai")
MAX_PIXELS = 4_000_000
LIMITS = {"flood_bbox_deg2": 0.1, "dem_bbox_deg2": 0.05, "change_bbox_deg2": 0.04, "fire_bbox_deg2": 25.0, "assets_per_job": 500}


# ----------------------------------------------------------------------------- shared helpers
def _cache(job_id: str) -> Path:
    from .jobs import cache_dir
    d = cache_dir() / job_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def read_decimated(href: str, bbox: tuple[float, float, float, float], band: int = 1, max_pixels: int = MAX_PIXELS) -> tuple[R.Raster, float]:
    """Windowed COG read; if the window exceeds max_pixels it is read at reduced resolution (average overviews).
    Returns the raster and the effective pixel size (native units)."""
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import Window, from_bounds
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_TIMEOUT="60"), rasterio.open(href) as src:
        b = R.bbox_to_crs(bbox, src.crs.to_string())
        win = from_bounds(*b, transform=src.transform).round_offsets().round_lengths().intersection(Window(0, 0, src.width, src.height))
        f = max(1.0, math.sqrt(win.width * win.height / max_pixels))
        shape_out = (max(1, int(win.height / f)), max(1, int(win.width / f)))
        arr = src.read(band, window=win, out_shape=shape_out, resampling=Resampling.average if f > 1 else Resampling.nearest).astype("float32")
        if src.nodata is not None:
            arr[arr == src.nodata] = np.nan
        t = src.window_transform(win) * src.window_transform(win).scale(win.width / shape_out[1], win.height / shape_out[0])
        return R.Raster(arr, t, src.crs.to_string()), abs(src.transform.a) * f


# ---------------------------------------------------------------------------- model deployment (Phase 4.5)
_DEPLOY_CACHE: dict[str, tuple[float, dict | None]] = {}
DEPLOY_TTL_S = 60.0


async def active_deployment(engine: str) -> dict | None:
    """The model a super-admin activated for this engine (model_deployments), or None → built-in baseline.
    Cached for 60 s; a database without the Phase 4.5 table means 'no deployment'."""
    import time as _t
    hit = _DEPLOY_CACHE.get(engine)
    if hit and _t.monotonic() - hit[0] < DEPLOY_TTL_S:
        return hit[1]
    try:
        rows = await SupabaseRest(get_settings()).admin_select("model_deployments", {"select": "model_id,version,activated_at,decision_id",
                                                                                     "engine": f"eq.{engine}", "active": "is.true", "limit": "1"})
        dep = rows[0] if rows else None
    except Exception:  # noqa: BLE001 — table absent (database not upgraded) or Supabase briefly unreachable: baseline
        dep = None
    _DEPLOY_CACHE[engine] = (_t.monotonic(), dep)
    return dep


def model_registry() -> MR.Registry:
    return MR.Registry(MR.DEFAULT_REGISTRY)


async def _signed(pc, collection: str, href: str) -> str:
    tok = await pc.token(collection)
    return f"{href}{'&' if '?' in href else '?'}{tok}"


async def org_assets(rest: SupabaseRest, org: str, bbox: tuple[float, float, float, float] | None = None, asset_ids: list[str] | None = None) -> list[dict]:
    params = {"select": "id,name,category,geometry_geojson,latitude,longitude", "organisation_id": f"eq.{org}", "archived_at": "is.null",
              "limit": str(LIMITS["assets_per_job"])}
    if asset_ids:
        params["id"] = f"in.({','.join(asset_ids)})"
    rows = await rest.admin_select("infrastructure_assets_v3", params)
    out = []
    area = box(*bbox) if bbox else None
    for r in rows:
        g = r.get("geometry_geojson")
        if not g:
            continue
        geom = G.parse_geometry(g)
        if area is None or geom.intersects(area) or geom.distance(area) < 0.1:
            out.append({**r, "geom": geom})
    return out


async def store_hazard(rest: SupabaseRest, job: dict, hazard_type: str, kind: str, engine: dict, summary: dict, provenance: dict, limitations: list[str],
                       features: list[dict] | None = None, cls: str = "", observed_at: str | None = None, issued_at: str | None = None,
                       valid: tuple[str | None, str | None] = (None, None), model: tuple[str | None, str | None] = (None, None)) -> str | None:
    rows = await rest.admin_insert("hazard_events", {
        "organisation_id": job["organisation_id"], "job_id": job["id"], "hazard_type": hazard_type, "hazard_kind": kind, "engine": engine["id"],
        "model_id": model[0], "model_version": model[1] or engine["version"], "observed_at": observed_at, "issued_at": issued_at,
        "valid_from": valid[0], "valid_to": valid[1], "summary": json.loads(json.dumps(summary, default=str)),
        "provenance": json.loads(json.dumps(provenance, default=str)), "limitations": limitations[:20]})
    eid = rows[0]["id"] if rows else None
    for f in (features or [])[:2000]:
        g = shape(f["geometry"])
        await rest.admin_insert("hazard_geometries", {"event_id": eid, "organisation_id": job["organisation_id"], "class": f.get("properties", {}).get("class", cls),
                                                      "geom": f"SRID=4326;{g.wkt}", "area_km2": round(G.area_m2(g) / 1e6, 6) if g.geom_type in ("Polygon", "MultiPolygon") else None,
                                                      "properties": f.get("properties", {})})
    return eid


async def store_exposure(rest: SupabaseRest, job: dict, rows: list[dict], hazard_event_id: str | None) -> int:
    n = 0
    for e in rows:
        status = e.get("status") if e.get("status") in ("intersects", "within_radius", "not_exposed", "no_hazard_geometry") else e.get("overall")
        if status not in ("intersects", "within_radius", "not_exposed", "no_hazard_geometry", "threshold_exceeded", "approaching_limits",
                          "within_limits", "insufficient_information"):
            continue
        await rest.admin_insert("infrastructure_exposure_predictions", {
            "organisation_id": job["organisation_id"], "asset_id": e["asset_id"], "job_id": job["id"], "hazard_event_id": hazard_event_id,
            "hazard_type": e.get("hazard_type") or "forecast_conditions", "exposure_status": status, "overlap": e.get("overlap") or {},
            "distance_m": e.get("distance_m"), "potential_arrival_time": e.get("potential_arrival_time"),
            "exposure_duration_minutes": e.get("expected_exposure_duration_minutes"), "uncertainty": e.get("uncertainty") or {"type": "none"},
            "evidence": json.loads(json.dumps({k: e[k] for k in e if k in ("results", "method", "source", "observed_at", "near_radius_m")}, default=str))})
        n += 1
    return n


def _png_classes(cls: np.ndarray, path: Path) -> None:
    pal = {0: (0, 0, 0, 0), 1: (220, 38, 38, 210), 2: (37, 99, 235, 200), 3: (14, 165, 233, 200), 255: (100, 116, 139, 90)}
    rgba = np.zeros(cls.shape + (4,), np.uint8)
    for k, c in pal.items():
        rgba[cls == k] = c
    R.write_png(rgba, str(path))


# ============================================================================ FLD-001
async def flood_detection(p: dict, job: dict) -> dict:
    """Sentinel-1 RTC (Planetary Computer) post-event scene, optional pre-event scene (same relative orbit),
    JRC Global Surface Water occurrence as the permanent-water reference."""
    bbox = tuple(p["bbox"])
    event = date.fromisoformat(p["event_date"])
    pc = ingest.adapters()["planetary-computer"]
    post = await pc.search("sentinel-1-rtc", BBox(*bbox), event, event + timedelta(days=int(p.get("post_days", 6))), 10)
    if not post["items"]:
        return {"status": "no_scene", "message": "No Sentinel-1 RTC acquisition covers the area in the post-event window.", "provenance": post["provenance"]}
    post_item = post["items"][0]
    pre_items = (await pc.search("sentinel-1-rtc", BBox(*bbox), event - timedelta(days=int(p.get("pre_days", 24))), event - timedelta(days=1), 20))["items"]
    pre_item = next((i for i in reversed(pre_items) if i["relative_orbit"] == post_item["relative_orbit"]), None)
    band = p.get("band", "VH").lower()

    async def load(item):
        href = await _signed(pc, "sentinel-1-rtc", item["assets"][band])
        r, eff = await asyncio.to_thread(read_decimated, href, bbox)
        db = FLD.linear_to_db(r.data)
        return R.Raster(db, r.transform, r.crs), eff
    post_r, eff = await load(post_item)
    pre_db = None
    if pre_item:
        pre_r, _ = await load(pre_item)
        pre_db = R.align_to(pre_r, post_r, "bilinear").data
    perm = None
    jrc_note = "JRC surface water not used"
    try:
        jrc = (await pc.search("jrc-gsw", BBox(*bbox), event, event, 4))["items"]
        if jrc and "occurrence" in jrc[0]["assets"]:
            jr, _ = await asyncio.to_thread(read_decimated, await _signed(pc, "jrc-gsw", jrc[0]["assets"]["occurrence"]), bbox)
            occ = R.align_to(jr, post_r, "nearest").data
            perm = occ >= float(p.get("permanent_occurrence_pct", 75))
            jrc_note = f"JRC GSW occurrence ≥ {p.get('permanent_occurrence_pct', 75)} % treated as permanent water"
    except Exception as exc:  # noqa: BLE001 — optional reference; absence is reported
        jrc_note = f"JRC surface water unavailable: {type(exc).__name__}"
    key = "vh_db" if band == "vh" else "vv_db"
    baseline_id = "fld001-sar-splitbased-otsu-vh" if p.get("method", "otsu") == "otsu" else "fld001-sar-ki-vh-lee"
    model_info: dict[str, Any] = {"baseline": baseline_id, "active_deployment": None, "applied": baseline_id, "not_applied_reasons": [],
                                  "input": {"source": "s1-rtc-pc-gamma0-linear/1", "effective_pixel_spacing_m": round(eff, 1)}}
    dep = await active_deployment(FLD.ENGINE["id"])
    model_water = None
    if dep:
        model_info["active_deployment"] = f"{dep['model_id']}@{dep['version']}"
        card = model_registry().cards.get(f"{dep['model_id']}@{dep['version']}")
        reasons = [] if card else ["the activated model is not in this API build's registry"]
        if card:
            reasons += PP.check_compatibility(card.input_schema, PP.InputDescriptor("s1-rtc-pc-gamma0-linear/1", ("VV", "VH"), eff))
        if not reasons:
            try:
                other = "vv" if band == "vh" else "vh"
                o_r, _ = await asyncio.to_thread(read_decimated, await _signed(pc, "sentinel-1-rtc", post_item["assets"][other]), bbox)
                vv = PP.standardise(o_r.data if other == "vv" else post_r.data, "s1-grd-gee-sigma0-db/1")    # already dB here
                vh = PP.standardise(post_r.data if other == "vv" else o_r.data, "s1-grd-gee-sigma0-db/1")
                model_water = await asyncio.to_thread(_apply_flood_model, card, vv, vh, perm)
            except Exception as exc:  # noqa: BLE001 — never silently fall through: the reason is reported
                reasons.append(f"model could not be applied: {type(exc).__name__}: {str(exc)[:160]}")
        if reasons:
            model_info["not_applied_reasons"] = reasons
        else:
            model_info["applied"] = card.key
    res = await asyncio.to_thread(FLD.detect_sar, FLD.SarInput(**{key: post_r.data}, acquired=post_item["datetime"]),
                                  FLD.SarInput(**{key: pre_db}, acquired=pre_item["datetime"]) if pre_db is not None else None,
                                  band.upper(), p.get("method", "otsu"), True, True, None, perm if pre_db is None else None)
    prov = {"post_scene": {k: post_item[k] for k in ("id", "datetime", "relative_orbit", "orbit_state", "platform")},
            "pre_scene": {k: pre_item[k] for k in ("id", "datetime", "relative_orbit")} if pre_item else None, "permanent_water": jrc_note,
            "search": post["provenance"], "effective_resolution_m": round(eff, 1)}
    if model_water is not None:
        # learned model replaces the threshold water/non-water decision; permanence still from JRC (no change detection)
        cls_m = np.full(model_water.shape, FLD.CLASS_EXCLUDED, np.uint8)
        valid = np.isfinite(post_r.data)
        cls_m[valid & ~model_water] = FLD.CLASS_NOT_WATER
        if perm is not None:
            cls_m[valid & model_water & ~perm] = FLD.CLASS_FLOOD
            cls_m[valid & model_water & perm] = FLD.CLASS_PERMANENT
        else:
            cls_m[valid & model_water] = FLD.CLASS_WATER_UNKNOWN
        res = {**{k: v for k, v in res.items() if k != "classes"}, "status": "ok", "classes": cls_m, "method": f"learned model {model_info['applied']}",
               "threshold_db": None, "change_detection": {"applied": False, "reason": "learned model path: change detection not applied"}}
        res.setdefault("bimodality", None)
        for k in ("exclusions", "threshold_sensitivity_pixels", "uncertainty", "band", "split_based"):
            res.setdefault(k, None)
        pre_db = None
    prov["model"] = model_info
    if res["status"] != "ok":
        return {"status": "abstained", "reason": res["reason"], "provenance": prov, "engine": FLD.ENGINE, "model": model_info,
                "explanation": EXPL.explain("flood_detection", res)}
    cls = res.pop("classes")
    r4326 = R.reproject(R.Raster(cls.astype("float32"), post_r.transform, post_r.crs), "EPSG:4326", resampling="nearest")
    cls4326 = np.where(np.isfinite(r4326.data), r4326.data, 255).astype(np.uint8)
    areas = FLD.pixel_area_m2(r4326.transform, cls4326.shape, True)
    summary = FLD.area_summary(cls4326, areas)
    flood_mask = cls4326 == FLD.CLASS_FLOOD if (pre_db is not None or perm is not None) else np.isin(cls4326, (FLD.CLASS_WATER_UNKNOWN,))
    hazard_type = "flood" if (pre_db is not None or perm is not None) else "surface_water"
    fc = FLD.polygons(flood_mask, r4326.transform, "EPSG:4326", min_pixels=max(4, int(2000 / max(eff, 1) ** 2 * 10)))
    for f in fc["features"]:
        f["properties"]["class"] = hazard_type
    out = _cache(job["id"])
    R.write_geotiff(R.Raster(cls4326.astype("float32"), r4326.transform, "EPSG:4326"), str(out / "flood_classes.tif"), "FLD-001 classes")
    _png_classes(cls4326, out / "flood_classes.png")
    rest = SupabaseRest(get_settings())
    limits = list(FLD.LIMITATIONS) + ([] if pre_db is not None else ["No pre-event image from the same orbit was found: change detection not applied."])
    eid = await store_hazard(rest, job, hazard_type, "observed", FLD.ENGINE, {"areas": summary, "threshold_db": res["threshold_db"]}, prov, limits,
                             fc["features"], observed_at=post_item["datetime"],
                             model=(model_info["applied"].split("@")[0], model_info["applied"].split("@")[1]) if "@" in model_info["applied"]
                             else ("fld001-sar-splitbased-otsu-vh" if res.get("split_based") else "fld001-sar-otsu-vh-lee", None))
    assets = await org_assets(rest, job["organisation_id"], bbox)
    hz = {"hazard_type": hazard_type, "features": fc, "observed_at": post_item["datetime"], "source": "Sentinel-1 RTC (Planetary Computer)",
          "method": res["method"], "kind": "observed"}
    exposure = [HX.footprint_exposure(a["id"], a["name"], a["geom"], hz) for a in assets]
    n_exp = await store_exposure(rest, job, exposure, eid)
    result = {"status": "ok", "engine": FLD.ENGINE, "hazard_type": hazard_type, "hazard_event_id": eid, "observed_at": post_item["datetime"],
              "method": res["method"] if model_water is not None else f"{res['method']} threshold on Lee-filtered {res['band']} ({'split-based' if res.get('split_based') else 'global'})",
              "model": model_info,
              "threshold_db": res["threshold_db"], "bimodality": res["bimodality"], "change_detection": res["change_detection"],
              "exclusions": res["exclusions"], "areas": summary, "threshold_sensitivity_pixels": res["threshold_sensitivity_pixels"],
              "uncertainty": res["uncertainty"], "polygons": fc, "exposure": exposure, "exposure_records": n_exp, "provenance": prov,
              "files": ["flood_classes.tif", "flood_classes.png"], "bounds_lonlat": list(r4326.bounds()), "limitations": limits,
              "notes": [f"Effective resolution ≈ {eff:.0f} m."]}
    result["explanation"] = EXPL.explain("flood_detection", result, sources=[{"provider": "ESA Copernicus via Planetary Computer", "dataset": "Sentinel-1 RTC",
                                                                              "kind": "satellite_derived", "time": post_item["datetime"]}], exposure=exposure)
    return result


def _apply_flood_model(card: MR.ModelCard, vv_db: np.ndarray, vh_db: np.ndarray, perm: np.ndarray | None) -> np.ndarray:
    """Features exactly as declared by the model's input schema (s1-flood-features/1 [+jrc]); probability ≥ 0.5."""
    m = MR.load_artefact(card)
    f = FLD.sar_features(vv_db, vh_db)
    fs = str(card.input_schema.get("feature_set", ""))
    if "jrc" in fs:
        f = np.concatenate([f, (perm if perm is not None else np.zeros(vv_db.shape, bool)).astype(np.float32)[..., None]], axis=-1)
    if "terrain" in fs or "all" in fs:
        raise MR.UnsafeArtefact("terrain features are not available in the operational flood path")
    X = f.reshape(-1, f.shape[-1])
    ok = np.all(np.isfinite(X), axis=1)
    out = np.zeros(len(X), bool)
    if ok.any():
        pr = np.asarray(m.predict_proba(X[ok]))
        out[ok] = (pr[:, 1] if pr.ndim == 2 else pr) >= 0.5
    return out.reshape(vv_db.shape)


# ============================================================================ FLD-002
async def flood_susceptibility(p: dict, job: dict) -> dict:
    bbox = tuple(p["bbox"])
    pc = ingest.adapters()["planetary-computer"]
    items = (await pc.search("cop-dem-glo-30", BBox(*bbox), date.today(), date.today(), 4))["items"]
    if not items:
        return {"status": "no_data", "message": "No Copernicus DEM tile covers the area."}
    dem_r, eff = await asyncio.to_thread(read_decimated, await _signed(pc, "cop-dem-glo-30", items[0]["assets"]["data"]), bbox, 1, 1_000_000)
    lat = 0.5 * (bbox[1] + bbox[3])
    dx, dy = G.geographic_cell_size_m(abs(dem_r.transform.a), abs(dem_r.transform.e), lat)
    res = await asyncio.to_thread(HYD.analyse_dem, dem_r.data, dx, dy, float(p.get("stream_threshold_km2", 1.0)))
    cls = res["screening_class"]
    fc = FLD.polygons(cls == 3, dem_r.transform, "EPSG:4326", min_pixels=9)
    for f in fc["features"]:
        f["properties"]["class"] = "high_relative_susceptibility"
    out = _cache(job["id"])
    R.write_geotiff(R.Raster(res["hand_m"].astype("float32"), dem_r.transform, dem_r.crs), str(out / "hand_m.tif"), "HAND (m)")
    R.write_png(R.colorize(np.clip(res["hand_m"] / 30.0 * 2 - 1, -1, 1).astype("float32"), "ndwi"), str(out / "hand.png"))
    rest = SupabaseRest(get_settings())
    summary = {"class_fraction": {res["screening_legend"][k]: float((cls == k).mean()) for k in res["screening_legend"]},
               "stream_threshold_km2": res["stream_threshold_km2"], "dem_cells": int(cls.size), "cell_size_m": [round(dx, 1), round(dy, 1)]}
    eid = await store_hazard(rest, job, "flood_susceptibility", "static_susceptibility", HYD.ENGINE, summary,
                             {"dem": "Copernicus DEM GLO-30 via Planetary Computer", "tile": items[0]["id"]}, res["limitations"], fc["features"],
                             model=("fld002-hand-screening", None))
    assets = await org_assets(rest, job["organisation_id"], bbox)
    hz = {"hazard_type": "flood_susceptibility", "features": fc, "source": "Copernicus DEM GLO-30", "method": "HAND ≤ 5 m", "kind": "static_susceptibility"}
    exposure = [HX.footprint_exposure(a["id"], a["name"], a["geom"], hz, near_radius_m=500) for a in assets]
    await store_exposure(rest, job, exposure, eid)
    result = {"status": "ok", "engine": HYD.ENGINE, "category": "static_susceptibility", "hazard_event_id": eid, "summary": summary,
              "interpretation": res["interpretation"], "legend": res["screening_legend"], "polygons": fc, "exposure": exposure,
              "files": ["hand_m.tif", "hand.png"], "bounds_lonlat": list(dem_r.bounds()), "limitations": res["limitations"],
              "uncertainty": "Screening classes are uncalibrated; DEM vertical error is comparable to the class breaks.",
              "not_a_forecast": True}
    result["explanation"] = EXPL.explain("flood_susceptibility", result, exposure=exposure)
    return result


async def river_discharge(p: dict, job: dict) -> dict:
    pt = GeoPoint(p["latitude"], p["longitude"])
    gl = ingest.adapters()["glofas-open-meteo"]
    fc = await gl.discharge(pt, int(p.get("forecast_days", 30)), True)
    clim = await gl.climatology(pt)
    members: dict[str, list[float]] = {}
    for i, day in enumerate(fc["time"]):
        members[day] = [v[i] for k, v in fc["members"].items() if k != "river_discharge" and v and v[i] is not None] or \
                       ([fc["members"]["river_discharge"][i]] if fc["members"].get("river_discharge") else [])
    ctx = HYD.discharge_context(members, clim["values"])
    ctx["provenance"] = {"forecast": fc["provenance"], "climatology": clim["provenance"], "grid": fc["grid"]}
    ctx["explanation"] = EXPL.explain("flood_susceptibility", {**ctx, "method": "GloFAS ensemble vs. GloFAS reanalysis climatology"})
    return ctx


# ============================================================================ ATM-001 (+ forecast exposure)
ATM_KEYS = ["temperature_2m", "relative_humidity_2m", "precipitation", "pressure_msl", "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m",
            "cape", "convective_inhibition", "wind_speed_500hPa", "wind_direction_500hPa"]
THR_VAR = {"temperature_2m": "air_temperature_2m", "precipitation": "precipitation", "wind_speed_10m": "wind_speed_10m",
           "wind_gusts_10m": "wind_gusts_10m", "relative_humidity_2m": "relative_humidity_2m", "pressure_msl": "pressure_msl"}


async def atmospheric_forecast(p: dict, job: dict) -> dict:
    rest = SupabaseRest(get_settings())
    asset = None
    if p.get("asset_id"):
        rows = await org_assets(rest, job["organisation_id"], asset_ids=[p["asset_id"]])
        if not rows:
            raise LookupError("asset not found in this organisation")
        asset = rows[0]
        rp = asset["geom"].representative_point()
        lat, lon = rp.y, rp.x
    else:
        lat, lon = p["latitude"], p["longitude"]
    om = ingest.adapters()["open-meteo"]
    f = await om.fields(GeoPoint(lat, lon), ATM_KEYS, past_days=1, forecast_days=int(p.get("forecast_days", 3)), model=p.get("model", "gfs"))
    vals = f["values"]
    rows_ = [{"time": t, "cape": _v(vals, "cape", i), "cin": _v(vals, "convective_inhibition", i), "wind_speed_10m": _v(vals, "wind_speed_10m", i),
              "wind_direction_10m": _v(vals, "wind_direction_10m", i), "wind_speed_500hPa": _v(vals, "wind_speed_500hPa", i),
              "wind_direction_500hPa": _v(vals, "wind_direction_500hPa", i), "pressure_msl": _v(vals, "pressure_msl", i),
              "precipitation": _v(vals, "precipitation", i)} for i, t in enumerate(f["time"])]
    retrieved = f["retrieved_at"]
    ind = ATM.indicators(rows_, issue_time=retrieved)
    result: dict[str, Any] = {"status": "ok", "engine": ATM.ENGINE, "location": {"latitude": lat, "longitude": lon, "grid": f["grid"]},
                              "model": f["underlying"], "issue_time_basis": "retrieval time — the model run (initialisation) time is not reported by the endpoint; lead times are measured from retrieval",
                              "retrieved_at": retrieved.isoformat(), "indicators": ind, "missing_fields": f["missing"],
                              "post_processing": {"status": "not_applied", "reason": "No post-processing model is validated for this location (see Model Registry: atm001-mos-t2m is blocked)."},
                              "series": {k: [[t.isoformat(), v] for t, v in zip(f["time"], vals[k], strict=False)] for k in vals},
                              "uncertainty": {"type": "none", "note": "Single deterministic NWP run: no calibrated uncertainty. Skill decreases with lead time."},
                              "provenance": f["provenance"], "limitations": ["Grid-cell values from a global model (≈ 13–25 km), not point observations.",
                                                                             "Convective indicators describe the environment, not storms.",
                                                                             "Evaluated against 4 Indian airport stations (Apr–Aug 2025): raw GFS 2 m temperature error ≈ 2.3–2.8 °C and relative humidity ≈ 17–19 % (mean absolute), larger than simply repeating yesterday's observation. Treat point values as indicative."]}
    if asset is not None:
        th_rows = await rest.admin_select("operational_thresholds", {"select": "*", "asset_id": f"eq.{asset['id']}", "enabled": "eq.true"})
        from .infra_service import thresholds_from_rows
        ths = thresholds_from_rows(th_rows)
        series = {THR_VAR[k]: T.SeriesInput(THR_VAR[k], _unit(k), [T.Point(t, v, "forecast" if t > retrieved else "model_output") for t, v in zip(f["time"], vals[k], strict=False)],
                                            source=f["underlying"], max_age_hours=6) for k in vals if k in THR_VAR}
        fe = HX.forecast_exposure(asset["id"], asset["name"], ths, series, retrieved, retrieved)
        result["forecast_exposure"] = fe
        await store_exposure(rest, job, [{**fe, "hazard_type": "forecast_conditions"}], None)
        for k in ("temperature_2m", "precipitation", "wind_gusts_10m"):
            if k in vals:
                vv = [(t, v) for t, v in zip(f["time"], vals[k], strict=False) if v is not None and t > retrieved]
                if vv:
                    t_max, v_max = max(vv, key=lambda x: x[1])
                    await rest.admin_insert("forecast_records", {
                        "organisation_id": job["organisation_id"], "job_id": job["id"], "asset_id": asset["id"], "issue_time": retrieved.isoformat(),
                        "valid_time": t_max.isoformat(), "variable": f"max_{k}", "unit": _unit(k), "model_id": p.get("model", "gfs"),
                        "model_version": f["underlying"][:80], "coverage": f"SRID=4326;POINT({lon} {lat})", "value": v_max,
                        "input_sources": [f["provenance"]], "limitations": ["issue time = retrieval time (run time not reported)"]})
    result["explanation"] = EXPL.explain("atmospheric", result, sources=[{"provider": "Open-Meteo", "dataset": f["underlying"], "kind": "forecast",
                                                                         "time": retrieved.isoformat()}],
                                         exposure=[result["forecast_exposure"]] if asset is not None else None)
    return result


def _v(vals: dict, k: str, i: int):
    a = vals.get(k)
    return None if a is None else a[i]


def _unit(k: str) -> str:
    from aether_ingest.adapters.atmosphere import CANON_UNITS  # same unit vocabulary as Phase 3 thresholds
    return CANON_UNITS.get(THR_VAR.get(k, k), "")


# ============================================================================ HTW-001
async def heatwave(p: dict, job: dict) -> dict:
    pt = GeoPoint(p["latitude"], p["longitude"])
    power = ingest.adapters()["nasa-power"]
    hist = await power.daily(pt, ["air_temperature_2m_max"], date(1991, 1, 1), date(2020, 12, 31))
    recent = await power.daily(pt, ["air_temperature_2m_max", "relative_humidity_2m"], date.today() - timedelta(days=30), date.today() - timedelta(days=3))
    om = ingest.adapters()["open-meteo"]
    fc = await om.fields(pt, ["temperature_2m", "relative_humidity_2m"], 0, int(p.get("forecast_days", 7)), "best_match")
    by_day: dict[date, list] = {}
    for t, v in zip(fc["time"], fc["values"].get("temperature_2m", []), strict=False):
        if v is not None:
            by_day.setdefault(t.date(), []).append(v)
    today = date.today()
    fdays = [(d, max(v)) for d, v in sorted(by_day.items()) if len(v) >= 20 and d >= today]
    obs = [(o.time.date(), o.value) for o in recent.series("air_temperature_2m_max")]
    res = HTW.analyse(obs + fdays, [(o.time.date(), o.value) for o in hist.series("air_temperature_2m_max")], p.get("region", "plains"),
                      forecast_from=today, normal_source="NASA POWER (MERRA-2) 1991–2020")
    res["provenance"] = {"history": hist.provenance.to_dict(), "recent": recent.provenance.to_dict(), "forecast": fc["provenance"]}
    res["status"] = "ok"
    res["uncertainty"] = "Forecast Tmax from a deterministic blend; normals from reanalysis (not IMD station normals)."
    if res["imd_runs"] or res["percentile_events"]:
        await store_hazard(SupabaseRest(get_settings()), job, "extreme_heat", "forecast" if any(d.get("kind") == "forecast" for d in res["days"]) else "observed",
                           HTW.ENGINE, {"imd_runs": res["imd_runs"], "percentile_events": res["percentile_events"]}, res["provenance"], res["limitations"],
                           [{"type": "Feature", "geometry": mapping(G.buffer(G.parse_geometry({"type": "Point", "coordinates": [pt.longitude, pt.latitude]}), 5000)),
                             "properties": {"class": "location_evaluated"}}], issued_at=fc["retrieved_at"].isoformat())
    res["explanation"] = EXPL.explain("heatwave", res)
    return res


# ============================================================================ FIR-001
async def wildfire(p: dict, job: dict) -> dict:
    bbox = tuple(p["bbox"])
    out: dict[str, Any] = {"status": "ok", "engine": FIR.ENGINE}
    fa = ingest.adapters()["nasa-firms"]
    if fa.missing_credentials():
        out["detections"] = {"status": "unavailable", "reason": "FIRMS_MAP_KEY not configured on the server"}
        clusters, events = [], []
    else:
        b = await fa.area(BBox(*bbox), int(p.get("days", 3)), p.get("source", "VIIRS_SNPP_NRT"))
        dets = [{"latitude": o.location.latitude, "longitude": o.location.longitude, "time": o.time, "frp": (o.extra or {}).get("frp_MW"),
                 "satellite": o.platform} for o in b.observations]
        clusters = FIR.cluster_detections(dets)
        events = FIR.track_events(clusters)
        out["detections"] = {"count": len(dets), "clusters": clusters[:500], "events": events[:200], "provenance": b.provenance.to_dict()}
    c = ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
    om = ingest.adapters()["open-meteo"]
    w = await om.fields(GeoPoint(c[1], c[0]), ["temperature_2m", "relative_humidity_2m", "wind_speed_10m", "precipitation"], 60, 3, "best_match", "kmh")
    days = _noon_inputs(w, c[0])
    out["fire_weather"] = FIR.fwi_series(days, c[1])
    out["fire_weather"]["inputs"] = "Open-Meteo best-match model fields at local solar noon (60-day spin-up from model past days); not station observations"
    rest = SupabaseRest(get_settings())
    assets = await org_assets(rest, job["organisation_id"], bbox)
    pts = [(cl["centroid"][0], cl["centroid"][1], {"n_detections": cl["n_detections"], "last": cl["last"]}) for cl in clusters]
    exposure = [HX.point_hazard_proximity(a["id"], a["name"], a["geom"], pts, float(p.get("radius_m", 10_000)), "wildfire") for a in assets] if pts else []
    if clusters:
        feats = [{"type": "Feature", "geometry": mapping(box(*cl["bbox"]).buffer(0.002)), "properties": {"class": "thermal_anomaly_cluster", **{k: cl[k] for k in ("n_detections", "first", "last")}}}
                 for cl in clusters[:500]]
        eid = await store_hazard(rest, job, "wildfire", "observed", FIR.ENGINE, {"clusters": len(clusters), "events": len(events)},
                                 out["detections"].get("provenance", {}), ["Thermal anomalies are not confirmed wildfires."], feats)
        await store_exposure(rest, job, [{**e, "status": "within_radius" if e["exposed"] else "not_exposed"} for e in exposure], eid)
    out["exposure"] = exposure
    out["uncertainty"] = "Detections have commission/omission errors (cloud, small/short fires); FWI has no probability."
    out["limitations"] = ["FIRMS points are satellite thermal detections, not confirmed wildfires.", "No fire-spread prediction is made."]
    out["explanation"] = EXPL.explain("wildfire", out, exposure=[{**e, "status": "within radius"} for e in exposure])
    return out


def _noon_inputs(w: dict, lon: float) -> list[dict]:
    off = round(lon / 15)
    days: dict[date, dict] = {}
    for i, t in enumerate(w["time"]):
        lt = t + timedelta(hours=off)
        d = days.setdefault(lt.date(), {"rain": 0.0, "n": 0})
        pr = w["values"].get("precipitation", [None] * len(w["time"]))[i]
        if pr is not None:
            d["rain"] += pr
            d["n"] += 1
        if lt.hour == 12:
            d.update(temp=w["values"]["temperature_2m"][i], rh=w["values"]["relative_humidity_2m"][i], ws=w["values"]["wind_speed_10m"][i])
    return [{"date": d.isoformat(), "temp": v.get("temp"), "rh": v.get("rh"), "ws": v.get("ws"), "rain": v["rain"] if v["n"] >= 20 else None}
            for d, v in sorted(days.items())]


# ============================================================================ DRT-001
async def drought(p: dict, job: dict) -> dict:
    pt = GeoPoint(p["latitude"], p["longitude"])
    power = ingest.adapters()["nasa-power"]
    end = date.today().replace(day=1) - timedelta(days=1)
    b = await power.daily(pt, ["precipitation", "air_temperature_2m_max", "air_temperature_2m_min"], date(1981, 1, 1), end)
    months: dict[tuple[int, int], dict[str, list]] = {}
    for var in ("precipitation", "air_temperature_2m_max", "air_temperature_2m_min"):
        for o in b.series(var):
            months.setdefault((o.time.year, o.time.month), {}).setdefault(var, []).append(o.value)
    keys = sorted(months)
    prec, bal = [], []
    for y, m in keys:
        d = months[(y, m)]
        pr = d.get("precipitation", [])
        ok = len(pr) >= 25 and all(v is not None for v in pr)
        prec.append(float(sum(pr)) if ok else np.nan)
        tx, tn = d.get("air_temperature_2m_max", []), d.get("air_temperature_2m_min", [])
        if ok and len(tx) >= 25 and len(tn) >= 25:
            doy = date(y, m, 15).timetuple().tm_yday
            pet = len(pr) * DRT.hargreaves_pet_mm_day(float(np.mean(tn)), float(np.mean(tx)), pt.latitude, doy)
            bal.append(prec[-1] - pet)
        else:
            bal.append(np.nan)
    scale = int(p.get("scale", 3))
    spi = DRT.spi(prec, keys[0][0], keys[0][1], scale)
    spei = DRT.spei(bal, keys[0][0], keys[0][1], scale)
    tail = 24
    res = {"status": "ok", "engine": DRT.ENGINE, "scale_months": scale, "drought_type": DRT.drought_type(scale),
           "months": [f"{y}-{m:02d}" for y, m in keys][-tail:],
           "spi": {k: (v[-tail:] if isinstance(v, list) else v) for k, v in spi.items() if k != "fit"},
           "spei": {k: (v[-tail:] if isinstance(v, list) else v) for k, v in spei.items() if k != "fit"},
           "provenance": b.provenance.to_dict(), "uncertainty": "Index values depend on the precipitation product and reference period; no probability.",
           "limitations": ["NASA POWER precipitation (MERRA-2/IMERG blend) is a gridded product, not gauge data.",
                           "Hargreaves PET is an approximation; SPEI is sensitive to the PET method."]}
    latest = next((v for v in reversed(spi.get("values", [])) if v is not None), None) if spi.get("status") == "ok" else None
    if latest is not None and latest <= -1.0:
        await store_hazard(SupabaseRest(get_settings()), job, "drought", "observed", DRT.ENGINE, {"latest_spi": latest, "category": DRT.category(latest)},
                           res["provenance"], res["limitations"], [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [pt.longitude, pt.latitude]},
                                                                     "properties": {"class": DRT.category(latest)}}])
    res["explanation"] = EXPL.explain("drought", {**res, "index": f"SPI-{scale}"})
    return res


# ============================================================================ CYC-001
async def cyclone(p: dict, job: dict) -> dict:
    ib = ingest.adapters()["ibtracs"]
    data = await ib.csv(p.get("subset", "NI"))
    storms = await asyncio.to_thread(CYC.parse_ibtracs, data["text"])
    sel = [s for s in storms.values() if (not p.get("season") or s["season"] == str(p["season"])) and (not p.get("name") or s["name"].upper() == p["name"].upper())]
    sel = sorted(sel, key=lambda s: s["points"][0]["time"] if s["points"] else datetime.min.replace(tzinfo=UTC))[-int(p.get("max_storms", 20)):]
    rest = SupabaseRest(get_settings())
    assets = await org_assets(rest, job["organisation_id"])
    prox = [CYC.asset_proximity(s, a["geom"], float(p.get("radius_km", 300))) | {"asset_id": a["id"], "asset_name": a["name"]} for s in sel for a in assets[:50]]
    prox = [x for x in prox if x.get("closest_approach_km") is not None and x["closest_approach_km"] <= float(p.get("radius_km", 300))]
    tracks = [{"sid": s["sid"], "name": s["name"], "season": s["season"], "peak_wmo_wind_kt": s["peak_wmo_wind_kt"], "peak_imd_category": s["peak_imd_category"],
               "points": [{"time": q["time"].isoformat(), "lat": q["lat"], "lon": q["lon"], "wind_kt": q["wmo_wind_kt"], "pres_hpa": q["wmo_pres_hpa"]} for q in s["points"]]}
              for s in sel]
    for s in tracks:
        if len(s["points"]) >= 2:
            await store_hazard(rest, job, "tropical_cyclone", "historical", CYC.ENGINE, {k: s[k] for k in ("sid", "name", "season", "peak_wmo_wind_kt")},
                               data["provenance"], ["Best-track data; positions between fixes are interpolated."],
                               [{"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[q["lon"], q["lat"]] for q in s["points"]]},
                                 "properties": {"class": "best_track", "sid": s["sid"]}}],
                               valid=(s["points"][0]["time"], s["points"][-1]["time"]))
    res = {"status": "ok", "engine": CYC.ENGINE, "tracks": tracks, "asset_proximity": prox, "provenance": data["provenance"],
           "official_forecasts": {"status": "not ingested", "reason": "No machine-readable official forecast feed for RSMC New Delhi was verified; see IMD bulletins."},
           "statement": "Historical best tracks from IBTrACS. Voyed issues no cyclone forecasts and does not replace official warnings.",
           "uncertainty": "Best-track position/intensity uncertainty is not provided in IBTrACS for IMD tracks.",
           "limitations": ["Closest-approach distance to the track is not a wind estimate at the asset."]}
    res["explanation"] = EXPL.explain("cyclone", res)
    return res


# ============================================================================ CHG-001
async def change_detection(p: dict, job: dict) -> dict:
    bbox = tuple(p["bbox"])
    es = ingest.adapters()["earth-search-s2"]

    async def scene(start: str, end: str):
        s = await es.search(BBox(*bbox), date.fromisoformat(start), date.fromisoformat(end), float(p.get("max_cloud", 20)), 5)
        return (s["items"][0], s["provenance"]) if s["items"] else (None, s["provenance"])
    b_item, b_prov = await scene(p["before_start"], p["before_end"])
    a_item, a_prov = await scene(p["after_start"], p["after_end"])
    if not b_item or not a_item:
        return {"status": "no_scene", "message": "No Sentinel-2 L2A scene under the cloud limit for one of the periods.", "provenance": {"before": b_prov, "after": a_prov}}

    def idx(item):
        a = item["assets"]
        red = R.read_window(a["red"]["href"], bbox, scale=a["red"]["scale"], offset=a["red"]["offset"])
        nir = R.read_window(a["nir"]["href"], bbox, scale=a["nir"]["scale"], offset=a["nir"]["offset"])
        scl = R.align_to(R.read_window(a["scl"]["href"], bbox), red, "nearest").data
        return R.ndvi(nir.data, red.data), ~R.scl_valid_mask(scl), red
    nb, mb, ref = await asyncio.to_thread(idx, b_item)
    na, ma, ref2 = await asyncio.to_thread(idx, a_item)
    if na.shape != nb.shape:
        na = R.align_to(R.Raster(na, ref2.transform, ref2.crs), ref, "bilinear").data
        ma = R.align_to(R.Raster(ma.astype("float32"), ref2.transform, ref2.crs), ref, "nearest").data > 0.5
    bd, ad = datetime.fromisoformat(b_item["datetime"].replace("Z", "+00:00")).date(), datetime.fromisoformat(a_item["datetime"].replace("Z", "+00:00")).date()
    res = CHG.index_difference(nb, na, bd, ad, float(p.get("k_sigma", 2.0)), mb | ma, "NDVI")
    if res["status"] != "ok":
        return res | {"engine": CHG.ENGINE}
    out = _cache(job["id"])
    R.write_png(R.colorize(np.clip(res["difference"], -1, 1).astype("float32"), "ndvi"), str(out / "ndvi_difference.png"))
    result = {"status": "ok", "engine": CHG.ENGINE, "method": res["method"], "before": {"scene": b_item["id"], "date": bd.isoformat()},
              "after": {"scene": a_item["id"], "date": ad.isoformat()}, "season": res["season"], "valid_fraction": res["valid_fraction"],
              "decrease_fraction": res["decrease_fraction"], "increase_fraction": res["increase_fraction"], "statement": res["statement"],
              "confounders": res["confounders"], "uncertainty": res["uncertainty"], "files": ["ndvi_difference.png"],
              "provenance": {"before": b_prov, "after": a_prov}, "limitations": [res["statement"]]}
    result["explanation"] = EXPL.explain("change", result)
    return result


# ============================================================================ FUS-001
async def data_fusion(p: dict, job: dict) -> dict:
    """Aligns Sentinel-1 water (FLD-001), GFS precipitation (Open-Meteo, coarse) and Copernicus DEM terrain onto one grid."""
    bbox = tuple(p["bbox"])
    target = datetime.fromisoformat(p["target_time"]).astimezone(UTC)
    res_deg = float(p.get("resolution_deg", 0.001))
    grid = FUS.Grid(bbox[0], bbox[1], bbox[2], bbox[3], res_deg)
    pc = ingest.adapters()["planetary-computer"]
    layers: dict[str, list[FUS.Layer]] = {}
    s1 = (await pc.search("sentinel-1-rtc", BBox(*bbox), (target - timedelta(days=6)).date(), (target + timedelta(days=6)).date(), 10))["items"]
    for it in s1[:4]:
        r, eff = await asyncio.to_thread(read_decimated, await _signed(pc, "sentinel-1-rtc", it["assets"]["vh"]), bbox, 1, 2_000_000)
        db = FLD.linear_to_db(r.data)
        th = FLD.otsu(FLD.lee_filter(db))
        if th is None:
            continue
        water = (FLD.lee_filter(db) <= th).astype("float32")
        water[~np.isfinite(db)] = np.nan
        layers.setdefault("s1_water", []).append(FUS.Layer("s1_water", water, r.transform, r.crs, eff, datetime.fromisoformat(it["datetime"].replace("Z", "+00:00")),
                                                           "satellite_derived", {"scene": it["id"], "method": "Otsu on Lee VH"}, "binary"))
    dem = (await pc.search("cop-dem-glo-30", BBox(*bbox), date.today(), date.today(), 2))["items"]
    if dem:
        r, eff = await asyncio.to_thread(read_decimated, await _signed(pc, "cop-dem-glo-30", dem[0]["assets"]["data"]), bbox, 1, 1_000_000)
        layers["elevation"] = [FUS.Layer("elevation", r.data, r.transform, r.crs, 30.0 * max(1, eff / abs(r.transform.a)) if r.crs == "EPSG:4326" else eff,
                                         None, "static", {"tile": dem[0]["id"]})]
    om = ingest.adapters()["open-meteo"]
    la = [round(bbox[1] + (bbox[3] - bbox[1]) * f, 4) for f in (0.25, 0.75)]
    lo = [round(bbox[0] + (bbox[2] - bbox[0]) * f, 4) for f in (0.25, 0.75)]
    lats, lons = [la[0], la[0], la[1], la[1]], [lo[0], lo[1], lo[0], lo[1]]   # Open-Meteo pairs coordinates positionally
    g = await om.grid(lats, lons, "precipitation")
    pts = g.get("points") or []
    if pts:
        vals = np.array([[np.nan, np.nan], [np.nan, np.nan]], dtype="float32")
        for q in pts:
            i = 0 if q["latitude"] >= (bbox[1] + bbox[3]) / 2 else 1
            j = 0 if q["longitude"] <= (bbox[0] + bbox[2]) / 2 else 1
            vals[i, j] = q.get("value") if q.get("value") is not None else np.nan
        from rasterio.transform import from_origin
        layers["precipitation"] = [FUS.Layer("precipitation", vals, from_origin(bbox[0], bbox[3], (bbox[2] - bbox[0]) / 2, (bbox[3] - bbox[1]) / 2),
                                             "EPSG:4326", 13_000, datetime.now(UTC), "forecast", {"source": "Open-Meteo GFS", "note": "coarse NWP grid"})]
    st = await asyncio.to_thread(FUS.feature_stack, layers, grid, target, timedelta(hours=float(p.get("tolerance_h", 144))))
    stack = st.pop("stack")
    st["status"] = "ok"
    st["layer_statistics"] = {v: {"mean": float(np.nanmean(stack[..., i])) if np.isfinite(stack[..., i]).any() else None,
                                  "valid_fraction": float(np.isfinite(stack[..., i]).mean())} for i, v in enumerate(st["variables"])}
    st["uncertainty"] = "Alignment preserves native resolution; no fused probability is produced."
    st["limitations"] = ["Precipitation is a model forecast field (≈13 km); replicated, not downscaled.", "S1 water uses an uncalibrated threshold."]
    st["explanation"] = EXPL.explain("fusion", st)
    return st


HANDLERS: dict[str, Callable[[dict, dict], Awaitable[dict]]] = {
    "flood_detection": flood_detection, "flood_susceptibility": flood_susceptibility, "river_discharge": river_discharge,
    "atmospheric_forecast": atmospheric_forecast, "heatwave": heatwave, "wildfire": wildfire, "drought": drought, "cyclone": cyclone,
    "change_detection": change_detection, "data_fusion": data_fusion,
}
DATASETS = {"flood_detection": ["planetary-computer"], "flood_susceptibility": ["planetary-computer"], "river_discharge": ["glofas-open-meteo"],
            "atmospheric_forecast": ["open-meteo"], "heatwave": ["nasa-power", "open-meteo"], "wildfire": ["nasa-firms", "open-meteo"],
            "drought": ["nasa-power"], "cyclone": ["ibtracs"], "change_detection": ["earth-search-s2"], "data_fusion": ["planetary-computer", "open-meteo"]}
_ = (math, shape)
