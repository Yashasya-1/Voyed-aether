"""Phase 4 Earth AI API (/v1/earth-ai): engines, model registry, datasets, experiments, analyses (jobs),
hazard events, forecasts, exposure predictions, case studies, saved configurations and exports.

Reads of organisation data use the caller's token (RLS decides). Jobs are created under RLS; engines write
results with the service role. Every request body is validated with explicit geographic/temporal limits.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from aether_engines.earth_ai import catalogue
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, model_validator

from .. import earth_ai_service as svc
from .. import jobs
from ..config import Settings, get_settings
from ..errors import ConfigurationError, forbidden
from ..security import CurrentUser, get_current_user, require_super_admin
from ..supabase_rest import SupabaseRest

router = APIRouter(prefix="/v1/earth-ai", tags=["earth-ai"])
UUID = r"^[0-9a-fA-F-]{36}$"

ENGINES = [
    {"id": "AETHER-FLD-001", "name": "Flood detection", "job_type": "flood_detection", "priority": 1, "scientific_status": "evaluated", "operational_status": "available_baseline", "status": "implemented",
     "evidence": "Sen1Floods11 (446 chips, 11 events, GRD radar format): leave-one-event-out flood IoU 0.27 for the production split-based baseline (over-maps water about 2.6×) vs 0.47 for the best learned model (better in all 11 events, but still over-maps 1.6×). The learned model is not compatible with the terrain-corrected (RTC) radar the API reads; the RTC evaluation failed on a script error and must be re-run. Not deployed.",
     "inputs": ["Sentinel-1 RTC (Planetary Computer)", "JRC Global Surface Water"], "limits": {"bbox_deg2": svc.LIMITS["flood_bbox_deg2"], "post_days": 12, "pre_days": 48}},
    {"id": "AETHER-FLD-002", "name": "Flood susceptibility (static) and river-discharge context", "job_type": "flood_susceptibility", "priority": 2,
     "scientific_status": "not_validated", "operational_status": "available", "status": "implemented (screening)", "evidence": "Software tests only", "inputs": ["Copernicus DEM GLO-30", "GloFAS via Open-Meteo"],
     "limits": {"bbox_deg2": svc.LIMITS["dem_bbox_deg2"]}},
    {"id": "AETHER-ATM-001", "name": "Extreme weather indicators and forecast exposure", "job_type": "atmospheric_forecast", "priority": 1,
     "scientific_status": "evaluated", "operational_status": "available", "status": "implemented (raw model indicators); no post-processing deployed", "evidence": "Real-data evaluation, 4 Indian stations, Apr–Aug 2025: raw GFS was less accurate than 24-hour persistence for temperature and humidity at every lead. Statistical correction (MOS) removed most of the error relative to raw GFS but did not reliably beat persistence. For wind it did, but it was no better than station climatology and was worse on strong winds. No post-processed forecast is issued.",
     "inputs": ["Open-Meteo GFS/ECMWF/best-match"], "limits": {"forecast_days": 7}},
    {"id": "AETHER-HTW-001", "name": "Heatwave intelligence", "job_type": "heatwave", "priority": 3, "scientific_status": "evaluated", "operational_status": "available", "status": "implemented", "evidence": "Compared with IMD-declared 2024 heatwave spells at 7 quality-checked stations: every spell with station data was flagged on at least one day (7/7), 6/7 as a run of ≥ 2 days; day-level detection 41 %, false-alarm ratio 36 %. Conservative because hourly reports under-read the daily maximum. Not fully independent of IMD.",
     "inputs": ["NASA POWER 1991–2020", "Open-Meteo forecast"], "limits": {"forecast_days": 10}},
    {"id": "AETHER-FIR-001", "name": "Wildfire intelligence", "job_type": "wildfire", "priority": 3, "scientific_status": "validation_pending", "operational_status": "requires_key", "status": "implemented", "evidence": "Comparison of MODIS active fires with MODIS burned area (Uttarakhand 2024) failed on a data-access error (HTTP 403) in the first live run; fixed, re-run pending. Requires a NASA FIRMS key on the server.",
     "inputs": ["NASA FIRMS (key required)", "Open-Meteo"], "limits": {"bbox_deg2": svc.LIMITS["fire_bbox_deg2"], "days": 10}},
    {"id": "AETHER-DRT-001", "name": "Drought intelligence", "job_type": "drought", "priority": 3, "scientific_status": "not_validated", "operational_status": "available", "status": "implemented (SPI/SPEI); VCI/TCI not wired to data",
     "evidence": "Software tests", "inputs": ["NASA POWER 1981–present"], "limits": {"scale_months": [1, 24]}},
    {"id": "AETHER-CYC-001", "name": "Cyclone intelligence", "job_type": "cyclone", "priority": 3, "scientific_status": "not_validated", "operational_status": "available", "status": "implemented (historical tracks); official forecast feed not integrated",
     "evidence": "Software tests", "inputs": ["IBTrACS v04r01"], "limits": {"max_storms": 50}},
    {"id": "AETHER-CHG-001", "name": "Environmental change detection", "job_type": "change_detection", "priority": 3, "scientific_status": "not_validated", "operational_status": "experimental", "status": "experimental",
     "evidence": "Software tests", "inputs": ["Sentinel-2 L2A (Earth Search)"], "limits": {"bbox_deg2": svc.LIMITS["change_bbox_deg2"]}},
    {"id": "AETHER-FUS-001", "name": "Multimodal data fusion", "job_type": "data_fusion", "priority": 1, "scientific_status": "not_validated", "operational_status": "available", "status": "implemented", "evidence": "Software tests",
     "inputs": ["Sentinel-1 RTC", "Copernicus DEM", "Open-Meteo GFS"], "limits": {"bbox_deg2": 0.05}},
    {"id": "AETHER-PRD-001", "name": "Probabilistic forecasting framework", "job_type": None, "priority": 1, "scientific_status": "not_validated", "operational_status": "framework_only", "status": "implemented (framework); no calibrated probabilities issued",
     "evidence": "Software tests", "inputs": [], "limits": {}},
]

CASE_STUDIES = [
    {"id": "kerala-2018", "name": "Kerala floods, August 2018", "hazard": "flood", "region": [74.8, 8.2, 77.5, 12.8], "dates": ["2018-08-08", "2018-08-26"],
     "data_availability": {"sentinel-1": "available (S1A/B, Aug 2018) via Planetary Computer RTC", "reference": "Copernicus EMS EMSR296 rapid-mapping products (manual comparison)"},
     "status": "ready to run (flood_detection, event_date 2018-08-17)", "notes": "Pre-event scenes from late July 2018 on the same orbit are needed for change detection."},
    {"id": "spain-2019", "name": "Spain (Valencia/Murcia) DANA floods, September 2019", "hazard": "flood", "region": [-0.79, 38.08, -0.73, 38.13],
     "dates": ["2019-09-12", "2019-09-18"], "data_availability": {"sentinel-1": "Sen1Floods11 chip Spain_7370579", "reference": "Sen1Floods11 hand label (independent)"},
     "status": "executed — real-data evaluation in experiments/runs (*_fld001_sample)", "notes": "Single 5 × 5 km chip."},
    {"id": "assam-2022", "name": "Assam floods, June 2022", "hazard": "flood", "region": [90.5, 25.8, 92.5, 27.0], "dates": ["2022-06-14", "2022-06-25"],
     "data_availability": {"sentinel-1": "S1A only (S1B failed Dec 2021) — 12-day revisit", "glofas": "Brahmaputra discharge via Open-Meteo Flood API"},
     "status": "ready to run (flood_detection + river_discharge)", "notes": "Cloud cover makes optical comparison unlikely."},
    {"id": "pakistan-2022", "name": "Pakistan floods, August–September 2022", "hazard": "flood", "region": [67.5, 26.0, 69.0, 28.0], "dates": ["2022-08-25", "2022-09-10"],
     "data_availability": {"sentinel-1": "available", "reference": "UNOSAT/Copernicus products (manual)"}, "status": "ready to run", "notes": ""},
    {"id": "amphan-2020", "name": "Cyclone Amphan, May 2020", "hazard": "tropical_cyclone", "region": [85.0, 10.0, 92.0, 25.0], "dates": ["2020-05-16", "2020-05-21"],
     "data_availability": {"ibtracs": "IBTrACS NI (IMD best track)"}, "status": "ready to run (cyclone, season 2020, name AMPHAN)", "notes": ""},
    {"id": "biparjoy-2023", "name": "Cyclone Biparjoy, June 2023", "hazard": "tropical_cyclone", "region": [62.0, 12.0, 72.0, 25.0], "dates": ["2023-06-06", "2023-06-17"],
     "data_availability": {"ibtracs": "IBTrACS NI"}, "status": "ready to run (cyclone, season 2023, name BIPARJOY)", "notes": ""},
    {"id": "india-heat-2024", "name": "North-west India heatwave, May–June 2024", "hazard": "extreme_heat", "region": [70.0, 24.0, 80.0, 32.0], "dates": ["2024-05-15", "2024-06-19"],
     "data_availability": {"temperature": "NASA POWER/ERA5 (reanalysis); IMD station records not ingested"}, "status": "partially supported (heatwave job evaluates recent/forecast periods only)",
     "notes": "Historical heatwave reconstruction needs a date-range option (Phase 5)."},
]


# ----------------------------------------------------------------------------- request models
def _bbox_ok(b: list[float], max_area: float) -> list[float]:
    w, s, e, n = b
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        raise ValueError("bbox must be [west, south, east, north] in degrees")
    if (e - w) * (n - s) > max_area:
        raise ValueError(f"area exceeds the {max_area} square-degree limit for this engine")
    return b


class _Point(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class FloodDetection(BaseModel):
    type: Literal["flood_detection"]
    bbox: list[float] = Field(min_length=4, max_length=4)
    event_date: date
    post_days: int = Field(6, ge=1, le=12)
    pre_days: int = Field(24, ge=6, le=48)
    band: Literal["VH", "VV"] = "VH"
    method: Literal["otsu", "ki"] = "otsu"
    permanent_occurrence_pct: float = Field(75, ge=10, le=100)

    @model_validator(mode="after")
    def _v(self):
        _bbox_ok(self.bbox, svc.LIMITS["flood_bbox_deg2"])
        if self.event_date < date(2014, 10, 1) or self.event_date > date.today():
            raise ValueError("event_date must be between 2014-10-01 (Sentinel-1 RTC archive) and today")
        return self


class FloodSusceptibility(BaseModel):
    type: Literal["flood_susceptibility"]
    bbox: list[float] = Field(min_length=4, max_length=4)
    stream_threshold_km2: float = Field(1.0, ge=0.1, le=50)

    @model_validator(mode="after")
    def _v(self):
        _bbox_ok(self.bbox, svc.LIMITS["dem_bbox_deg2"])
        return self


class RiverDischarge(_Point):
    type: Literal["river_discharge"]
    forecast_days: int = Field(30, ge=1, le=30)


class AtmosphericForecast(BaseModel):
    type: Literal["atmospheric_forecast"]
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    asset_id: str | None = Field(None, pattern=UUID)
    forecast_days: int = Field(3, ge=1, le=7)
    model: Literal["gfs", "ecmwf", "best_match"] = "gfs"

    @model_validator(mode="after")
    def _v(self):
        if self.asset_id is None and (self.latitude is None or self.longitude is None):
            raise ValueError("give an asset_id or a latitude/longitude")
        return self


class Heatwave(_Point):
    type: Literal["heatwave"]
    region: Literal["plains", "coastal", "hills"] = "plains"
    forecast_days: int = Field(7, ge=1, le=10)


class Wildfire(BaseModel):
    type: Literal["wildfire"]
    bbox: list[float] = Field(min_length=4, max_length=4)
    days: int = Field(3, ge=1, le=10)
    source: Literal["VIIRS_SNPP_NRT", "VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT", "MODIS_NRT"] = "VIIRS_SNPP_NRT"
    radius_m: float = Field(10_000, gt=0, le=100_000)

    @model_validator(mode="after")
    def _v(self):
        _bbox_ok(self.bbox, svc.LIMITS["fire_bbox_deg2"])
        return self


class Drought(_Point):
    type: Literal["drought"]
    scale: int = Field(3, ge=1, le=24)


class Cyclone(BaseModel):
    type: Literal["cyclone"]
    subset: Literal["NI", "ACTIVE", "last3years"] = "NI"
    season: int | None = Field(None, ge=1850, le=2100)
    name: str | None = Field(None, max_length=40, pattern=r"^[A-Za-z' -]+$")
    radius_km: float = Field(300, gt=0, le=1000)
    max_storms: int = Field(20, ge=1, le=50)


class ChangeDetection(BaseModel):
    type: Literal["change_detection"]
    bbox: list[float] = Field(min_length=4, max_length=4)
    before_start: date
    before_end: date
    after_start: date
    after_end: date
    max_cloud: float = Field(20, ge=0, le=100)
    k_sigma: float = Field(2.0, ge=1.0, le=5.0)

    @model_validator(mode="after")
    def _v(self):
        _bbox_ok(self.bbox, svc.LIMITS["change_bbox_deg2"])
        for a, b in ((self.before_start, self.before_end), (self.after_start, self.after_end)):
            if b < a or (b - a).days > 90:
                raise ValueError("each search window must be 0–90 days")
        if self.after_start <= self.before_end:
            raise ValueError("the 'after' window must start after the 'before' window ends")
        return self


class DataFusion(BaseModel):
    type: Literal["data_fusion"]
    bbox: list[float] = Field(min_length=4, max_length=4)
    target_time: datetime
    resolution_deg: float = Field(0.001, ge=0.0002, le=0.05)
    tolerance_h: float = Field(144, gt=0, le=480)

    @model_validator(mode="after")
    def _v(self):
        _bbox_ok(self.bbox, 0.05)
        w, s, e, n = self.bbox
        if (e - w) / self.resolution_deg * (n - s) / self.resolution_deg > 2_000_000:
            raise ValueError("grid would exceed 2,000,000 cells; increase resolution_deg")
        return self


EarthRequest = Annotated[FloodDetection | FloodSusceptibility | RiverDischarge | AtmosphericForecast | Heatwave | Wildfire | Drought | Cyclone |
                         ChangeDetection | DataFusion, Field(discriminator="type")]


class Submission(BaseModel):
    organisation_id: str = Field(pattern=UUID)
    title: str | None = Field(None, max_length=200)
    request: EarthRequest


class Configuration(BaseModel):
    organisation_id: str = Field(pattern=UUID)
    name: str = Field(min_length=1, max_length=120)
    engine: str = Field(max_length=40, pattern=r"^[a-z_]+$")
    config: dict

    @model_validator(mode="after")
    def _v(self):
        if len(json.dumps(self.config)) > 60_000:
            raise ValueError("configuration too large")
        return self


# ----------------------------------------------------------------------------- catalogue endpoints
@router.get("/engines")
async def engines(user: CurrentUser = Depends(get_current_user)):
    return {"engines": ENGINES, "limits": svc.LIMITS,
            "statement": "Statuses are evidence-based; see the Model Registry for per-model validation scope. No engine certifies safety or replaces official warnings."}


@router.get("/models")
async def models(user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    try:
        rows = await rest.select(user.token, "model_versions", {"select": "id,model_id,version,status,validation_metrics,geographic_validation_scope,"
                                                                "temporal_validation_scope,computational_requirements,known_limitations,evidence,hyperparameters,"
                                                                "updated_at,scientific_models(name,engine,objective,algorithm,references_,phase)",
                                                                "order": "model_id"})
        source = "database"
    except Exception:  # noqa: BLE001 — catalogue falls back to the code-defined registry if the table is not migrated yet
        rows, source = [c.to_dict() for c in catalogue.MODELS], "code (database not migrated to Phase 4)"
    return {"source": source, "models": rows}


@router.get("/models/{model_id}/evaluations")
async def evaluations(model_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    if not re.fullmatch(r"[a-z0-9-]{2,80}", model_id):
        raise HTTPException(404, detail={"code": "not_found", "message": "Model not found"})
    rest = SupabaseRest(settings)
    vers = await rest.select(user.token, "model_versions", {"select": "id,version,status", "model_id": f"eq.{model_id}"})
    if not vers:
        raise HTTPException(404, detail={"code": "not_found", "message": "Model not found"})
    ev = await rest.select(user.token, "model_evaluations", {"select": "metric,value,baseline,baseline_value,split,lead_time,geographic_scope,temporal_scope,real_data,"
                                                             "n_samples,interval_95,notes,evaluated_at,model_version_id,experiment_id",
                                                             "model_version_id": f"in.({','.join(v['id'] for v in vers)})", "order": "evaluated_at.desc"})
    return {"model_id": model_id, "versions": vers, "evaluations": ev}


@router.get("/datasets")
async def datasets(user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    return {"datasets": await rest.select(user.token, "training_datasets", {"select": "*", "order": "id"}),
            "versions": await rest.select(user.token, "dataset_versions", {"select": "id,dataset_id,version,n_files,total_bytes,temporal_start,temporal_end,"
                                                                          "label_definition,quality_notes,created_at", "order": "created_at.desc"})}


@router.get("/experiments")
async def experiments(user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    return {"experiments": await SupabaseRest(settings).select(user.token, "scientific_experiments",
                                                               {"select": "id,name,engine,status,real_data,seed,summary,resources,hardware,run_path,started_at",
                                                                "order": "started_at.desc", "limit": "100"})}


@router.get("/case-studies")
async def case_studies(user: CurrentUser = Depends(get_current_user)):
    return {"case_studies": CASE_STUDIES,
            "rule": "Historical forecast experiments use only information available at the issue time; reanalysis is never presented as an operational forecast."}


# ----------------------------------------------------------------------------- analyses
def _service(settings: Settings) -> SupabaseRest:
    rest = SupabaseRest(settings)
    if not rest.has_service_key():
        raise ConfigurationError(["SUPABASE_SERVICE_ROLE_KEY"], "Earth AI analyses (engines write results with the server's service role)")
    return rest


@router.post("/analyses", status_code=202)
async def submit(body: Submission, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    if not (user.is_super_admin or user.org_role(body.organisation_id) in ("org_admin", "analyst")):
        raise forbidden("Your role in this organisation cannot run analyses.")
    rest = _service(settings)
    if await jobs.active_count(rest, user.token, user.id) >= settings.max_active_jobs_per_user:
        raise HTTPException(429, detail={"code": "too_many_active_jobs", "message": f"At most {settings.max_active_jobs_per_user} active analyses per user."})
    if body.request.type == "atmospheric_forecast" and body.request.asset_id:
        if not await rest.select_one(user.token, "infrastructure_assets", {"select": "id", "id": f"eq.{body.request.asset_id}",
                                                                           "organisation_id": f"eq.{body.organisation_id}"}):
            raise HTTPException(404, detail={"code": "not_found", "message": "Asset not found"})
    params = body.request.model_dump(mode="json")
    row = {"organisation_id": body.organisation_id, "user_id": user.id, "job_type": body.request.type, "input_parameters": params,
           "selected_datasets": svc.DATASETS[body.request.type], "title": body.title}
    job = await jobs.insert_job(rest, user.token, row)
    jobs.submit(job, user.id)
    return {"job": job, "message": "Queued. Earth AI analyses run in the API process with bounded memory and a time limit; interrupted jobs are retried once."}


@router.post("/analyses/{job_id}/cancel")
async def cancel(job_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    if not re.fullmatch(UUID, job_id):
        raise HTTPException(404, detail={"code": "not_found", "message": "Analysis not found"})
    try:
        row = await SupabaseRest(settings).rpc(user.token, "cancel_analysis_job", {"job": job_id})
    except Exception as exc:  # noqa: BLE001 — map database errors (not found / not cancellable) to HTTP
        msg = str(exc)
        if "already" in msg:
            raise HTTPException(409, detail={"code": "not_cancellable", "message": "The analysis has already finished."}) from exc
        raise HTTPException(404, detail={"code": "not_found", "message": "Analysis not found"}) from exc
    return {"job": row, "in_process_task_cancelled": jobs.cancel_local(job_id)}


# ----------------------------------------------------------------------------- hazards, forecasts, exposure
@router.get("/hazard-events")
async def hazard_events(organisation_id: str | None = Query(None, pattern=UUID), hazard_type: str | None = Query(None, pattern=r"^[a-z_]{2,40}$"),
                        limit: int = Query(50, ge=1, le=200), user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    params = {"select": "id,organisation_id,job_id,hazard_type,hazard_kind,engine,model_id,model_version,observed_at,issued_at,valid_from,valid_to,summary,created_at",
              "order": "created_at.desc", "limit": str(limit)}
    if organisation_id:
        params["organisation_id"] = f"eq.{organisation_id}"
    if hazard_type:
        params["hazard_type"] = f"eq.{hazard_type}"
    return {"items": await SupabaseRest(settings).select(user.token, "hazard_events", params)}


async def _event(event_id: str, user: CurrentUser, settings: Settings) -> tuple[dict, list[dict]]:
    if not re.fullmatch(UUID, event_id):
        raise HTTPException(404, detail={"code": "not_found", "message": "Hazard event not found"})
    rest = SupabaseRest(settings)
    ev = await rest.select_one(user.token, "hazard_events", {"select": "*", "id": f"eq.{event_id}"})
    if not ev:
        raise HTTPException(404, detail={"code": "not_found", "message": "Hazard event not found"})
    geoms = await rest.select(user.token, "hazard_geometries", {"select": "id,class,area_km2,properties,geom", "event_id": f"eq.{event_id}", "limit": "2000"})
    return ev, geoms


@router.get("/hazard-events/{event_id}")
async def hazard_event(event_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    ev, geoms = await _event(event_id, user, settings)
    return {"event": ev, "geometries": geoms}


@router.get("/hazard-events/{event_id}/export")
async def hazard_export(event_id: str, format: Literal["geojson", "csv"] = "geojson", user: CurrentUser = Depends(get_current_user),
                        settings: Settings = Depends(get_settings)):
    ev, geoms = await _event(event_id, user, settings)
    from shapely import wkb
    feats = []
    for g in geoms:
        geom = g["geom"]
        try:
            gj = json.loads(geom) if isinstance(geom, str) and geom.strip().startswith("{") else (geom if isinstance(geom, dict) else wkb.loads(bytes.fromhex(geom)).__geo_interface__)
        except Exception:  # noqa: BLE001
            gj = None
        feats.append({"type": "Feature", "geometry": gj, "properties": {"class": g["class"], "area_km2": g["area_km2"], **(g.get("properties") or {})}})
    meta = {k: ev.get(k) for k in ("hazard_type", "hazard_kind", "engine", "model_version", "observed_at", "issued_at", "limitations")}
    if format == "geojson":
        body = json.dumps({"type": "FeatureCollection", "features": feats, "properties": meta}, default=str)
        return PlainTextResponse(body, media_type="application/geo+json", headers={"Content-Disposition": f'attachment; filename="hazard-{event_id[:8]}.geojson"'})
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["class", "area_km2", "hazard_type", "hazard_kind", "engine", "observed_at"])
    for f in feats:
        w.writerow([f["properties"]["class"], f["properties"]["area_km2"], meta["hazard_type"], meta["hazard_kind"], meta["engine"], meta["observed_at"]])
    return PlainTextResponse(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="hazard-{event_id[:8]}.csv"'})


@router.get("/assets/{asset_id}/hazards")
async def asset_hazards(asset_id: str, days: int = Query(30, ge=1, le=365), user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    if not re.fullmatch(UUID, asset_id):
        raise HTTPException(404, detail={"code": "not_found", "message": "Asset not found"})
    rest = SupabaseRest(settings)
    if not await rest.select_one(user.token, "infrastructure_assets", {"select": "id", "id": f"eq.{asset_id}"}):
        raise HTTPException(404, detail={"code": "not_found", "message": "Asset not found"})
    since = (datetime.now(UTC) - timedelta(days=days)).isoformat()
    hz = await rest.rpc(user.token, "hazards_for_asset", {"asset": asset_id, "since": since})
    ex = await rest.select(user.token, "infrastructure_exposure_predictions", {"select": "*", "asset_id": f"eq.{asset_id}", "order": "created_at.desc", "limit": "50"})
    fc = await rest.select(user.token, "forecast_records", {"select": "*", "asset_id": f"eq.{asset_id}", "order": "valid_time.desc", "limit": "50"})
    return {"hazards": hz, "exposure_predictions": ex, "forecast_records": fc,
            "disclaimer": "Exposure indicates coincidence with a hazard; it does not establish damage or failure (Phase 6)."}


# ----------------------------------------------------------------------------- saved configurations
@router.get("/configurations")
async def configurations(user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    return {"items": await SupabaseRest(settings).select(user.token, "analysis_configurations", {"select": "*", "order": "updated_at.desc", "limit": "100"})}


@router.post("/configurations", status_code=201)
async def save_configuration(body: Configuration, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    if not (user.is_super_admin or user.org_role(body.organisation_id) in ("org_admin", "analyst")):
        raise forbidden("Your role cannot save configurations in this organisation.")
    try:
        rows = await SupabaseRest(settings).insert(user.token, "analysis_configurations", body.model_dump() | {"created_by": user.id})
    except Exception as exc:  # noqa: BLE001
        if "duplicate" in str(exc) or "23505" in str(exc):
            raise HTTPException(409, detail={"code": "duplicate", "message": "A configuration with this name already exists."}) from exc
        raise
    return rows[0]


@router.delete("/configurations/{config_id}")
async def delete_configuration(config_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    if not re.fullmatch(UUID, config_id):
        raise HTTPException(404, detail={"code": "not_found", "message": "Configuration not found"})
    rows = await SupabaseRest(settings).delete(user.token, "analysis_configurations", {"id": f"eq.{config_id}"})
    if not rows:
        raise HTTPException(404, detail={"code": "not_found", "message": "Configuration not found"})
    return {"deleted": config_id}


# ============================================================================= model deployment (Phase 4.5)
class Activation(BaseModel):
    model_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,80}$")
    version: str = Field(pattern=r"^[0-9][0-9A-Za-z.+-]{0,40}$")
    reason: str = Field(min_length=10, max_length=500)


class Rollback(BaseModel):
    reason: str = Field(min_length=10, max_length=500)


ENGINE_IDS = re.compile(r"^AETHER-[A-Z]{3}-\d{3}$")


@router.get("/deployments")
async def deployments(user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    """Which model each engine runs (active and historical). An engine with no active deployment runs its built-in baseline."""
    rest = SupabaseRest(settings)
    try:
        rows = await rest.select(user.token, "model_deployments", {"select": "*", "order": "activated_at.desc", "limit": "200"})
        decisions = await rest.select(user.token, "model_promotion_decisions", {"select": "id,model_id,version,decision,rule,evidence,decided_at",
                                                                               "order": "decided_at.desc", "limit": "200"})
    except HTTPException as exc:
        if exc.status_code == 404:
            return {"status": "not_available", "message": "The database has not been upgraded to Phase 4.5 (model_deployments missing).",
                    "deployments": [], "decisions": []}
        raise
    return {"status": "ok", "deployments": rows, "decisions": decisions,
            "note": "Activation requires a recorded 'promoted' decision whose pre-registered criteria all passed."}


@router.post("/deployments/{engine}/activate")
async def activate(engine: str, body: Activation, user: CurrentUser = Depends(require_super_admin), settings: Settings = Depends(get_settings)):
    if not ENGINE_IDS.match(engine):
        raise HTTPException(400, detail={"code": "invalid_engine", "message": "unknown engine identifier"})
    r = await SupabaseRest(settings).rpc(user.token, "activate_model", {"eng": engine, "mid": body.model_id, "ver": body.version, "why": body.reason})
    svc._DEPLOY_CACHE.pop(engine, None)
    return {"deployment": r}


@router.post("/deployments/{engine}/rollback")
async def rollback(engine: str, body: Rollback, user: CurrentUser = Depends(require_super_admin), settings: Settings = Depends(get_settings)):
    if not ENGINE_IDS.match(engine):
        raise HTTPException(400, detail={"code": "invalid_engine", "message": "unknown engine identifier"})
    r = await SupabaseRest(settings).rpc(user.token, "rollback_model", {"eng": engine, "why": body.reason})
    svc._DEPLOY_CACHE.pop(engine, None)
    return r
