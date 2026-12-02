"""Phase 2 science endpoints: space weather, solar imagery, atmosphere, Earth observation, orbital catalogue, sources."""

from __future__ import annotations

import time
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from aether_engines.orbital_mechanics import propagation as orb
from aether_engines.space_weather import sw001
from aether_ingest.adapters.space_assets import AIA_CHANNELS
from aether_ingest.model import BBox, GeoPoint
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from .. import ingest
from ..config import Settings, get_settings
from ..errors import forbidden
from ..science import call
from ..security import CurrentUser, get_current_user, require_super_admin

router = APIRouter(prefix="/v1", tags=["science"])
A = ingest.adapters  # late-bound accessor


def _series(b, var):
    return [(o.time, o.value) for o in b.series(var)]


# =========================================================== space weather
SW_LIMITS = ["Solar wind and IMF are measured at L1, ~1 h upstream of Earth.",
             "Real-time products are provisional and can be revised by NOAA.",
             "G, S and R scales measure different phenomena and are not interchangeable."]


@router.get("/space-weather/solar-wind")
async def solar_wind(hours: int = Query(24, ge=1, le=168), _: CurrentUser = Depends(get_current_user)):
    b = await call(A()["noaa-swpc"].solar_wind(hours))
    return ingest.bundle_response(b, limitations=SW_LIMITS, max_points=1500)


@router.get("/space-weather/imf")
async def imf(hours: int = Query(24, ge=1, le=168), _: CurrentUser = Depends(get_current_user)):
    b = await call(A()["noaa-swpc"].imf(hours))
    return ingest.bundle_response(b, limitations=SW_LIMITS + ["Bz is given in GSM coordinates (geoeffective orientation)."], max_points=1500)


@router.get("/space-weather/xray")
async def xray(days: int = Query(1, ge=1, le=7), _: CurrentUser = Depends(get_current_user)):
    b = await call(A()["noaa-swpc"].xray(days))
    return ingest.bundle_response(b, limitations=["R-scale uses the 0.1–0.8 nm channel; electron contamination flags are passed through."], max_points=2000)


@router.get("/space-weather/protons")
async def protons(_: CurrentUser = Depends(get_current_user)):
    b = await call(A()["noaa-swpc"].protons())
    return ingest.bundle_response(b, limitations=["≥10 MeV integral flux from the primary GOES satellite (geostationary)."])


@router.get("/space-weather/kp-forecast")
async def kp_forecast(_: CurrentUser = Depends(get_current_user)):
    b = await call(A()["noaa-swpc"].kp_forecast())
    return ingest.bundle_response(b, limitations=["Predicted values are SWPC forecaster products, not measurements."])


@router.get("/space-weather/flares")
async def flares(_: CurrentUser = Depends(get_current_user)):
    events, prov = await call(A()["noaa-swpc"].flares())
    return {"events": events, "provenance": prov}


@router.get("/space-weather/alerts")
async def alerts(limit: int = Query(30, ge=1, le=100), _: CurrentUser = Depends(get_current_user)):
    items, prov = await call(A()["noaa-swpc"].alerts(limit))
    return {"alerts": items, "provenance": prov}


@router.get("/space-weather/scales")
async def scales(_: CurrentUser = Depends(get_current_user)):
    cur, prov = await call(A()["noaa-swpc"].scales())
    return {"current": cur, "provenance": prov,
            "definitions": {"R": "Radio blackouts — GOES 0.1–0.8 nm X-ray peak: R1 M1 (1e-5 W/m²) … R5 X20 (2e-3 W/m²)",
                            "S": "Solar radiation storms — GOES ≥10 MeV protons: S1 10 pfu … S5 1e5 pfu",
                            "G": "Geomagnetic storms — Kp: G1 Kp 5 … G5 Kp 9"}}


@router.get("/space-weather/history/kp")
async def history_kp(start: datetime, end: datetime, definitive_only: bool = False, _: CurrentUser = Depends(get_current_user)):
    b = await call(A()["gfz-kp"].kp(start.astimezone(UTC), end.astimezone(UTC), definitive_only))
    return ingest.bundle_response(b, limitations=["GFZ Kp: definitive values are the official index; 'now' values are nowcasts."])


@router.get("/space-weather/dst")
async def dst(year: int = Query(..., ge=1957, le=2100), month: int = Query(..., ge=1, le=12), _: CurrentUser = Depends(get_current_user)):
    b = await call(A()["wdc-kyoto-dst"].month(year, month))
    return ingest.bundle_response(b, limitations=["Hourly values are for the hour starting at the timestamp.",
                                                  "Final, provisional and real-time Dst differ; the status is reported per value."])


@router.get("/space-weather/assessment")
async def assessment(_: CurrentUser = Depends(get_current_user)):
    """AETHER-SW-001 on the latest available real-time data. Inputs that fail are listed as missing, never filled."""
    a = A()["noaa-swpc"]
    inputs, errors = {}, {}
    for name, coro in (("kp", a.kp()), ("protons", a.protons()), ("wind", a.solar_wind(24)), ("mag", a.imf(24))):
        try:
            inputs[name] = await coro
        except Exception as exc:  # noqa: BLE001 — each input reported independently
            errors[name] = str(exc)[:200]
    flares_list, alerts_list = None, None
    try:
        flares_list, _p = await a.flares()
    except Exception as exc:  # noqa: BLE001
        errors["flares"] = str(exc)[:200]
    try:
        alerts_list, _p = await a.alerts(20)
    except Exception as exc:  # noqa: BLE001
        errors["alerts"] = str(exc)[:200]
    res = sw001.analyse(
        kp=_series(inputs["kp"], "kp_index") if "kp" in inputs else (), kp_source="noaa-swpc (estimated Kp)",
        official_flares=flares_list, xray_source="noaa-swpc",
        protons=_series(inputs["protons"], "proton_flux_ge10mev") if "protons" in inputs else (), protons_source="noaa-swpc GOES",
        speed=_series(inputs["wind"], "solar_wind_speed") if "wind" in inputs else (), speed_source="noaa-swpc L1",
        bz=_series(inputs["mag"], "imf_bz_gsm") if "mag" in inputs else (), bz_source="noaa-swpc L1", alerts=alerts_list)
    res["input_errors"] = errors
    res["generated_at"] = datetime.now(UTC).isoformat()
    return res


# =========================================================== solar imagery
@router.get("/solar/channels")
async def solar_channels(_: CurrentUser = Depends(get_current_user)):
    return {"channels": [{"code": k, "instrument": v[0], "emission": v[1], "characteristic_temperature": v[2], "physical_significance": v[3]}
                         for k, v in AIA_CHANNELS.items()],
            "note": "Image appearance alone does not determine flare or CME properties; use X-ray flux and official event lists."}


@router.get("/solar/latest/{channel}/meta")
async def solar_meta(channel: str, size: int = Query(512), _: CurrentUser = Depends(get_current_user)):
    _img, meta = await call(A()["nasa-sdo"].latest(channel, size))
    return meta


@router.get("/solar/latest/{channel}.jpg")
async def solar_image(channel: str, size: int = Query(512), _: CurrentUser = Depends(get_current_user)):
    img, meta = await call(A()["nasa-sdo"].latest(channel, size))
    return Response(img, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=300", "X-Image-File-Time": meta["image_file_time"] or "",
                                                            "X-Attribution": "NASA/SDO and the AIA, EVE, and HMI science teams"})


# =========================================================== atmosphere
ATMOS_VARS = ("air_temperature_2m", "surface_temperature", "pressure_msl", "surface_pressure", "relative_humidity_2m", "dew_point_2m", "precipitation",
              "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m", "cloud_cover", "visibility", "shortwave_radiation", "cape", "soil_moisture_surface")
ATMOS_LIMITS = ["Values are model / reanalysis grid-cell values, not station measurements.",
                "Variables a source does not provide are listed under missing_variables, never estimated."]


def _vars(variables: str, allowed) -> list[str]:
    vs = [v.strip() for v in variables.split(",") if v.strip()]
    if not 1 <= len(vs) <= 12:
        raise HTTPException(422, detail={"code": "invalid_request", "message": "request 1–12 variables"})
    bad = [v for v in vs if v not in allowed]
    if bad:
        raise HTTPException(422, detail={"code": "invalid_request", "message": f"unsupported variables: {bad}", "allowed": list(allowed)})
    return vs


@router.get("/atmosphere/point")
async def atmosphere_point(latitude: float = Query(..., ge=-90, le=90), longitude: float = Query(..., ge=-180, le=180),
                           variables: str = "air_temperature_2m,precipitation,wind_speed_10m,pressure_msl",
                           provider: Literal["open-meteo", "nasa-power"] = "open-meteo", model: Literal["best_match", "gfs", "ecmwf"] = "best_match",
                           past_days: int = Query(1, ge=0, le=7), forecast_days: int = Query(3, ge=1, le=16),
                           start: date | None = None, end: date | None = None, _: CurrentUser = Depends(get_current_user)):
    pt = GeoPoint(latitude, longitude)
    if provider == "open-meteo":
        vs = _vars(variables, ATMOS_VARS)
        if start and end:
            b = await call(A()["open-meteo"].archive_hourly(pt, vs, start, end))
        else:
            b = await call(A()["open-meteo"].forecast(pt, vs, past_days, forecast_days, model))
        return ingest.bundle_response(b, limitations=ATMOS_LIMITS + ["Free Open-Meteo API is licensed for non-commercial use only."], max_points=3000)
    from aether_ingest.adapters.atmosphere import POWER_PARAMS
    vs = _vars(variables, tuple(POWER_PARAMS))
    end = end or (date.today() - timedelta(days=7))
    start = start or (end - timedelta(days=30))
    if (end - start).days > 3660:
        raise HTTPException(422, detail={"code": "invalid_request", "message": "NASA POWER point requests via this endpoint are limited to 10 years"})
    b = await call(A()["nasa-power"].daily(pt, vs, start, end))
    return ingest.bundle_response(b, limitations=ATMOS_LIMITS + ["NASA POWER daily values lag real time by several days."], max_points=4000)


@router.get("/atmosphere/grid")
async def atmosphere_grid(west: float, south: float, east: float, north: float, variable: str = "air_temperature_2m",
                          n: int = Query(8, ge=2, le=10), model: Literal["best_match", "gfs", "ecmwf"] = "best_match",
                          _: CurrentUser = Depends(get_current_user)):
    """Current model values sampled on an n×n lattice (≤100 points) for a globe layer. Points, not an interpolated field."""
    bbox = await call(_bbox(west, south, east, north))
    if bbox.area_deg2 > 2500:
        raise HTTPException(422, detail={"code": "invalid_request", "message": "bbox too large (max 2500 square degrees)"})
    if variable not in ATMOS_VARS:
        raise HTTPException(422, detail={"code": "invalid_request", "message": f"variable must be one of {ATMOS_VARS}"})
    lats = [south + (north - south) * (i + 0.5) / n for i in range(n)]
    lons = [west + (east - west) * (j + 0.5) / n for j in range(n)]
    la, lo = zip(*[(a, b) for a in lats for b in lons], strict=True)
    res = await call(A()["open-meteo"].grid(list(la), list(lo), variable, model))
    res["spacing_deg"] = [round((north - south) / n, 3), round((east - west) / n, 3)]
    res["limitations"] = ["Sparse sample points of model output; no spatial interpolation is performed.", "Non-commercial Open-Meteo licence."]
    return res


async def _bbox(w, s, e, n) -> BBox:
    return BBox(w, s, e, n)


# =========================================================== Earth observation
@router.get("/eo/fires")
async def fires(west: float, south: float, east: float, north: float, days: int = Query(1, ge=1, le=5),
                source: Literal["VIIRS_SNPP_NRT", "VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT", "MODIS_NRT"] = "VIIRS_SNPP_NRT",
                _: CurrentUser = Depends(get_current_user)):
    bbox = await call(_bbox(west, south, east, north))
    b = await call(A()["nasa-firms"].area(bbox, days, source))
    pts = [{"latitude": o.location.latitude, "longitude": o.location.longitude, "time": o.time.isoformat(), "frp_MW": o.value,
            "confidence": o.quality, "platform": o.platform} for o in b.observations]
    return {"status": b.freshness()["status"], "kind": "satellite_derived", "detections": pts[:5000], "count": len(pts),
            "provenance": b.provenance.to_dict(), "warnings": b.warnings}


@router.get("/eo/sentinel2/search")
async def s2_search(west: float, south: float, east: float, north: float, start: date, end: date, max_cloud: float = Query(20, ge=0, le=100),
                    _: CurrentUser = Depends(get_current_user)):
    bbox = await call(_bbox(west, south, east, north))
    return await call(A()["earth-search-s2"].search(bbox, start, end, max_cloud))


# =========================================================== orbital catalogue
@router.get("/orbital/catalogue/search")
async def catalogue_search(q: str = Query(..., min_length=1, max_length=40), _: CurrentUser = Depends(get_current_user)):
    cel = A()["celestrak-gp"]
    recs, prov, stale = await call(cel.by_norad(int(q)) if q.isdigit() else cel.search_name(q))
    objs, errors = orb.objects_from_omm(recs[:25])
    return {"results": [orb.orbital_parameters(o) | {"object_id": o.raw.get("OBJECT_ID"),
                                                     "element_age_days": round(orb.element_age_days(o, datetime.now(UTC)), 3)} for o in objs],
            "truncated": len(recs) > 25, "rejected": errors, "provenance": prov, "stale_error": stale}


@router.get("/orbital/objects/{norad_id}")
async def orbital_object(norad_id: int, minutes: int = Query(95, ge=10, le=360), step_s: int = Query(60, ge=10, le=600),
                         _: CurrentUser = Depends(get_current_user)):
    recs, prov, stale = await call(A()["celestrak-gp"].by_norad(norad_id))
    objs, errors = orb.objects_from_omm(recs[:1])
    if not objs:
        raise HTTPException(404, detail={"code": "not_found", "message": f"No valid element set for NORAD {norad_id}", "errors": errors})
    o = objs[0]
    now = datetime.now(UTC)
    track = orb.ground_track(o, now - timedelta(minutes=minutes // 3), minutes, step_s)
    cur = orb.propagate(o, [now])
    age = orb.element_age_days(o, now)
    return {"object": orb.orbital_parameters(o), "propagated_at": now.isoformat(), "data_class": "derived",
            "current": None if not cur else {"latitude_deg": cur[0].latitude_deg, "longitude_deg": cur[0].longitude_deg, "altitude_km": cur[0].altitude_km,
                                             "speed_km_s": cur[0].speed_km_s},
            "element_age_days": round(age, 3), "stale_elements": age > orb.STALE_AFTER_DAYS,
            "track": [[s.time.isoformat(), round(s.latitude_deg, 4), round(s.longitude_deg, 4), round(s.altitude_km, 2)] for s in track],
            "provenance": prov, "methodology": orb.METHODOLOGY, "limitations": list(orb.LIMITATIONS)}


# =========================================================== data sources
_last_refresh: dict[str, float] = {}


@router.get("/sources")
async def sources(_: CurrentUser = Depends(get_current_user)):
    http = ingest.http_client()
    return {"sources": ingest.source_status(), "not_integrated": ingest.not_integrated(), "cache": http.cache_stats(),
            "note": "A source is 'operational' only after this server has recorded a successful retrieval in the last 24 h."}


@router.post("/sources/{source_id}/refresh")
async def refresh_source(source_id: str, user: CurrentUser = Depends(require_super_admin), settings: Settings = Depends(get_settings)):
    """Bounded manual refresh: one cheap probe request, rate-limited per source."""
    if source_id not in ingest.ADAPTERS:
        raise HTTPException(404, detail={"code": "not_found", "message": "unknown source"})
    wait = _last_refresh.get(source_id, 0) + settings.manual_refresh_cooldown_s - time.monotonic()
    if wait > 0:
        raise HTTPException(429, detail={"code": "cooldown", "message": f"Refresh available again in {int(wait)} s"}, headers={"Retry-After": str(int(wait) + 1)})
    a = A()[source_id]
    if a.missing_credentials():
        raise HTTPException(503, detail={"code": "credentials_missing", "missing": a.missing_credentials(),
                                         "message": f"{source_id} cannot be refreshed: server credentials not configured"})
    _last_refresh[source_id] = time.monotonic()
    url = a.info.probe_url
    if not url:
        raise HTTPException(422, detail={"code": "no_probe", "message": "This source requires credentials or has no cheap probe URL"})
    try:
        await ingest.http_client().request(source_id, url, ttl_s=0, parse="raw", serve_stale=False)
        ok, err = True, None
    except Exception as exc:  # noqa: BLE001
        ok, err = False, str(exc)[:300]
    return {"source_id": source_id, "ok": ok, "error": err, "status": next(s for s in ingest.source_status() if s["source_id"] == source_id)}


@router.get("/sources/limits")
async def limits(_: CurrentUser = Depends(get_current_user), s: Settings = Depends(get_settings)):
    return {"max_concurrent_jobs": s.max_concurrent_jobs, "max_active_jobs_per_user": s.max_active_jobs_per_user, "job_timeout_s": s.job_timeout_s,
            "raster_cache_max_mb": s.raster_cache_max_mb, "http_cache_max_mb": s.http_cache_max_mb, "rate_limit_per_minute": s.rate_limit_per_minute}


_ = forbidden


# =========================================================== geocoding (place-name search for the globe)
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"


@router.get("/geocode")
async def geocode(q: str = Query(..., min_length=2, max_length=60), _: CurrentUser = Depends(get_current_user)):
    """Place-name search via the Open-Meteo geocoding API (GeoNames-based; CC BY 4.0; non-commercial free tier)."""
    payload, retrieved, _cached, _stale = await call(ingest.http_client().request("open-meteo", GEOCODE_URL, params={"name": q, "count": 8, "format": "json"}, ttl_s=86400))
    results = [{"name": r.get("name"), "admin1": r.get("admin1"), "country": r.get("country"), "latitude": r.get("latitude"), "longitude": r.get("longitude"),
                "elevation_m": r.get("elevation"), "population": r.get("population")} for r in (payload or {}).get("results", []) or []]
    return {"results": results, "provenance": {"provider": "Open-Meteo geocoding (GeoNames)", "url": GEOCODE_URL, "retrieved_at": retrieved.isoformat(),
                                               "licence": "CC BY 4.0; free API non-commercial"}}
