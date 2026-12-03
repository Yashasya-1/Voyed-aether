"""Phase 3 infrastructure intelligence API (/v1/infrastructure).

Every read and write uses the caller's Supabase token, so PostgreSQL RLS enforces organisation isolation (an asset of
another organisation is indistinguishable from a non-existent one: 404). Only engine outputs are written with the
service role, after the caller's access to the asset was verified.
"""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from aether_engines.exposure import orbital as EXPS
from aether_engines.exposure import terrestrial as EXPE
from aether_engines.geospatial import geo001 as G
from aether_engines.geospatial import geo_io
from aether_engines.infrastructure import classification as C
from aether_engines.orbital_mechanics import propagation as orb
from aether_engines.thresholds import thr001 as T
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator, model_validator
from shapely.geometry import mapping

from .. import infra_service as S
from .. import ingest
from ..config import Settings, get_settings
from ..errors import forbidden
from ..science import call
from ..security import CurrentUser, get_current_user
from ..supabase_rest import SupabaseRest

router = APIRouter(prefix="/v1/infrastructure", tags=["infrastructure"])
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
WRITERS = ("org_admin", "analyst")
VARIABLES = ("air_temperature_2m", "surface_temperature", "pressure_msl", "relative_humidity_2m", "precipitation", "wind_speed_10m",
             "wind_direction_10m", "wind_gusts_10m", "cloud_cover", "visibility", "shortwave_radiation", "soil_moisture_surface")
UNITS = {"air_temperature_2m": "degC", "surface_temperature": "degC", "pressure_msl": "hPa", "relative_humidity_2m": "%", "precipitation": "mm",
         "wind_speed_10m": "m/s", "wind_direction_10m": "deg", "wind_gusts_10m": "m/s", "cloud_cover": "%", "visibility": "m",
         "shortwave_radiation": "W/m2", "soil_moisture_surface": "m3/m3"}


def _uuid(v: str, what: str = "Asset") -> str:
    if not UUID_RE.match(v or ""):
        raise HTTPException(404, detail={"code": "not_found", "message": f"{what} not found"})
    return v


def _not_found(what: str = "Asset") -> HTTPException:
    return HTTPException(404, detail={"code": "not_found", "message": f"{what} not found"})


def _require_writer(user: CurrentUser, org_id: str) -> None:
    if user.is_super_admin:
        return
    if user.org_role(org_id) not in WRITERS:
        raise forbidden("Your role cannot modify infrastructure in this organisation.")


async def _asset(rest: SupabaseRest, user: CurrentUser, asset_id: str) -> dict:
    try:
        return await S.load_asset(rest, user.token, _uuid(asset_id))
    except S.NotFound:
        raise _not_found() from None


def _geom_ewkt(geom_json: dict | None, bbox: list[float] | None) -> tuple[str | None, str | None, Any]:
    try:
        if bbox is not None:
            if len(bbox) != 4:
                raise G.GeometryError("bbox must be [west, south, east, north]")
            g = G.bbox_geometry(*bbox)
            return f"SRID=4326;{g.wkt}", "bbox", g
        if geom_json is None:
            return None, None, None
        g = G.parse_geometry(geom_json)
        return f"SRID=4326;{g.wkt}", G.geometry_kind(g), g
    except G.GeometryError as exc:
        raise HTTPException(422, detail={"code": "invalid_geometry", "message": str(exc)}) from None


# ============================================================================= models
class ParameterIn(BaseModel):
    key: str = Field(pattern=r"^[a-z0-9_]{1,64}$")
    value: Any = None
    unit: str | None = Field(None, max_length=32)
    provenance: str
    source_reference: str | None = Field(None, max_length=1000)
    uncertainty: str | None = Field(None, max_length=500)


class ThresholdIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    variable: str
    operator: Literal["above", "below"]
    limit_value: float
    unit: str
    approach_margin: float | None = Field(None, ge=0)
    min_duration_minutes: float = Field(0, ge=0, le=10080)
    condition_group: str | None = Field(None, max_length=60)
    applies_to: Literal["observed", "forecast", "both"] = "both"
    source_type: Literal["manufacturer_specification", "operator_defined", "engineering_standard", "research_assumption"]
    source_reference: str = Field(min_length=1, max_length=1000)
    enabled: bool = True

    @model_validator(mode="after")
    def _var(self):
        if self.variable not in UNITS:
            raise ValueError(f"variable must be one of {sorted(UNITS)}")
        if self.unit != UNITS[self.variable]:
            raise ValueError(f"{self.variable} thresholds must be in {UNITS[self.variable]}")
        if not self.source_reference.strip():
            raise ValueError("source_reference must cite the datasheet, procedure, standard or stated assumption")
        return self


class MonitoringIn(BaseModel):
    variables: list[str] = Field(default_factory=list, max_length=12)
    interval_minutes: int = Field(360, ge=60, le=10080)
    alert_min_class: Literal["threshold_exceeded", "approaching_limits"] = "threshold_exceeded"
    cooldown_minutes: int = Field(360, ge=0, le=10080)
    priority: int = Field(3, ge=1, le=4)
    status: Literal["active", "paused"] = "active"

    @field_validator("variables")
    @classmethod
    def _vars(cls, v):
        bad = [x for x in v if x not in VARIABLES and x != "fire_proximity"]
        if bad:
            raise ValueError(f"unsupported monitoring variables {bad}")
        return v

    def row(self) -> dict:
        return {"variables": self.variables, "interval_minutes": self.interval_minutes, "priority": self.priority, "status": self.status,
                "sources": ["open-meteo"] + (["nasa-firms"] if "fire_proximity" in self.variables else []),
                "alert_preferences": {"min_class": self.alert_min_class, "cooldown_minutes": self.cooldown_minutes}}


class SpacecraftIn(BaseModel):
    norad_id: int | None = Field(None, gt=0, lt=1_000_000_000)
    tle: list[str] | None = Field(None, min_length=2, max_length=2, description="Two-line element set for manually registered spacecraft")
    international_designator: str | None = Field(None, max_length=20)
    operator_name: str | None = Field(None, max_length=200)
    mission_type: str | None = Field(None, max_length=120)
    launch_date: date | None = None
    operational_status: Literal["operational", "partially_operational", "non_operational", "decayed", "unknown"] = "unknown"


class AssetIn(BaseModel):
    organisation_id: str = Field(pattern=UUID_RE.pattern)
    name: str = Field(min_length=1, max_length=200)
    category: str
    geometry: dict | None = None
    bbox: list[float] | None = None
    asset_code: str | None = Field(None, max_length=64)
    description: str | None = Field(None, max_length=4000)
    operational_status: Literal["operational", "under_construction", "planned", "standby", "decommissioned", "unknown"] = "unknown"
    construction_date: date | None = None
    criticality: int | None = Field(None, ge=1, le=5)
    monitoring_priority: int = Field(3, ge=1, le=4)
    responsible_person: str | None = Field(None, max_length=200)
    elevation_m: float | None = Field(None, ge=-500, le=9000)
    parameters: list[ParameterIn] = Field(default_factory=list, max_length=200)
    thresholds: list[ThresholdIn] = Field(default_factory=list, max_length=50)
    monitoring: MonitoringIn | None = None
    spacecraft: SpacecraftIn | None = None


class AssetPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    geometry: dict | None = None
    bbox: list[float] | None = None
    asset_code: str | None = Field(None, max_length=64)
    description: str | None = Field(None, max_length=4000)
    operational_status: Literal["operational", "under_construction", "planned", "standby", "decommissioned", "unknown"] | None = None
    construction_date: date | None = None
    criticality: int | None = Field(None, ge=1, le=5)
    monitoring_priority: int | None = Field(None, ge=1, le=4)
    responsible_person: str | None = Field(None, max_length=200)
    elevation_m: float | None = Field(None, ge=-500, le=9000)


def _validated_params(category: str, params: list[ParameterIn]) -> list[dict]:
    out, errs = [], []
    for p in params:
        try:
            out.append(C.validate_parameter(category, p.key, p.value, p.unit, p.provenance, p.source_reference) | {"uncertainty": p.uncertainty})
        except C.ParameterError as exc:
            errs.append({"key": p.key, "error": str(exc)})
    if errs:
        raise HTTPException(422, detail={"code": "invalid_parameters", "message": "One or more engineering parameters are invalid.", "errors": errs})
    if len({p["key"] for p in out}) != len(out):
        raise HTTPException(422, detail={"code": "invalid_parameters", "message": "duplicate parameter keys"})
    return out


async def _catalogue_elements(norad_id: int) -> tuple[dict, dict]:
    recs, prov, _ = await call(ingest.adapters()["celestrak-gp"].by_norad(norad_id))
    if not recs:
        raise HTTPException(404, detail={"code": "not_in_catalogue", "message": f"NORAD {norad_id} has no current element set on CelesTrak (decayed, classified or unknown)."})
    return recs[0], prov


def _element_set(omm: dict, source: str) -> tuple[dict, dict]:
    objs, errs = orb.objects_from_omm([omm])
    if not objs:
        raise HTTPException(422, detail={"code": "invalid_elements", "message": f"element set could not be parsed: {errs}"})
    p = orb.orbital_parameters(objs[0])
    cls = EXPS.classify_orbit(p["perigee_altitude_km"], p["apogee_altitude_km"], p["period_min"], p["eccentricity"], p["inclination_deg"])
    return ({"norad_id": p["norad_id"], "epoch": objs[0].epoch.isoformat(), "omm": omm, "source": source, "inclination_deg": p["inclination_deg"],
             "eccentricity": p["eccentricity"], "period_min": p["period_min"], "perigee_km": p["perigee_altitude_km"],
             "apogee_km": p["apogee_altitude_km"]}, p | {"classification": cls})


def _tle_to_omm(lines: list[str], name: str) -> dict:
    from sgp4.api import Satrec
    from sgp4.exporter import export_omm
    l1, l2 = (x.strip() for x in lines)
    if not (l1.startswith("1 ") and l2.startswith("2 ") and len(l1) == 69 and len(l2) == 69):
        raise HTTPException(422, detail={"code": "invalid_elements", "message": "TLE lines must be two 69-character lines starting with '1 ' and '2 '"})
    for line in (l1, l2):
        chk = sum(int(c) if c.isdigit() else (1 if c == "-" else 0) for c in line[:68]) % 10
        if str(chk) != line[68]:
            raise HTTPException(422, detail={"code": "invalid_elements", "message": "TLE checksum mismatch"})
    return export_omm(Satrec.twoline2rv(l1, l2), name)


# ============================================================================= catalogue
@router.get("/categories")
async def categories(user: CurrentUser = Depends(get_current_user)):
    return {"groups": {k: v[1] for k, v in C.GROUPS.items()}, "types": C.catalogue(), "provenance": C.PROVENANCE,
            "threshold_variables": UNITS, "threshold_sources": list(T.SOURCE_TYPES)}


# ============================================================================= assets
@router.get("/assets")
async def list_assets(domain: Literal["terrestrial", "orbital"] | None = None, category: str | None = Query(None, max_length=64),
                      status: Literal["active", "archived", "all"] = "active", q: str | None = Query(None, max_length=80),
                      group_id: str | None = None, priority: int | None = Query(None, ge=1, le=4),
                      limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0, le=100_000),
                      user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    params: dict[str, str] = {"select": "id,organisation_id,name,asset_code,category,category_label,group_code,domain,status,operational_status,"
                                        "criticality,monitoring_priority,latitude,longitude,geometry_kind,updated_at",
                              "order": "name.asc", "limit": str(limit), "offset": str(offset)}
    if domain:
        params["domain"] = f"eq.{domain}"
    if category:
        params["category"] = f"eq.{category}"
    if status != "all":
        params["status"] = f"eq.{status}"
    if priority:
        params["monitoring_priority"] = f"eq.{priority}"
    if q:
        safe = re.sub(r"[^\w\s\-.]", "", q)[:80]
        params["or"] = f"(name.ilike.*{safe}*,asset_code.ilike.*{safe}*)"
    if group_id:
        members = await rest.select(user.token, "asset_group_members", {"select": "asset_id", "group_id": f"eq.{_uuid(group_id, 'Group')}"})
        ids = [m["asset_id"] for m in members] or ["00000000-0000-0000-0000-000000000000"]
        params["id"] = f"in.({','.join(ids)})"
    rows = await rest.select(user.token, "infrastructure_assets_v3", params)
    return {"items": rows, "limit": limit, "offset": offset, "next_offset": offset + limit if len(rows) == limit else None}


@router.get("/assets/map")
async def assets_map(west: float = Query(..., ge=-180, le=180), south: float = Query(..., ge=-90, le=90), east: float = Query(..., ge=-180, le=180),
                     north: float = Query(..., ge=-90, le=90), user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    # Phase 4.6 fix: the limit was 400 deg², smaller than the 40° × 40° India view the Infrastructure overview requests, so its
    # map always failed with 422. assets_in_bbox is an indexed query over the caller's own assets (RLS), so 3600 deg² is safe.
    if west >= east or south >= north or (east - west) * (north - south) > 3600:
        raise HTTPException(422, detail={"code": "invalid_bbox", "message": "bbox must be ordered and ≤ 3600 square degrees"})
    rows = await SupabaseRest(settings).rpc(user.token, "assets_in_bbox", {"west": west, "south": south, "east": east, "north": north})
    feats = [{"type": "Feature", "id": r["id"], "geometry": r["geometry_geojson"],
              "properties": {k: r[k] for k in ("name", "category", "category_label", "group_code", "status", "operational_status", "monitoring_priority")}}
             for r in rows if r.get("status") == "active"]
    return {"type": "FeatureCollection", "features": feats[:2000], "truncated": len(feats) > 2000}


@router.post("/assets", status_code=201)
async def create_asset(body: AssetIn, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    _require_writer(user, body.organisation_id)
    try:
        t = C.get_type(body.category)
    except KeyError:
        raise HTTPException(422, detail={"code": "invalid_category", "message": f"unknown category {body.category}"}) from None
    if t.code != body.category and body.category in C.LEGACY_MAP:
        raise HTTPException(422, detail={"code": "deprecated_category", "message": f"category '{body.category}' is superseded by '{t.code}'"})
    params = _validated_params(t.code, body.parameters)
    asset: dict[str, Any] = {k: v for k, v in body.model_dump(mode="json", exclude={"parameters", "thresholds", "monitoring", "spacecraft", "geometry", "bbox"}).items()}
    spacecraft = element_set = None
    if t.domain == "orbital":
        if body.geometry or body.bbox:
            raise HTTPException(422, detail={"code": "invalid_geometry", "message": "spacecraft have no fixed geographic geometry"})
        sc = body.spacecraft or SpacecraftIn()
        if sc.norad_id:
            omm, _prov = await _catalogue_elements(sc.norad_id)
            element_set, orbit = _element_set(omm, "celestrak")
            source = "celestrak"
        elif sc.tle:
            element_set, orbit = _element_set(_tle_to_omm(sc.tle, body.name), "user_supplied")
            source = "manual"
        else:
            raise HTTPException(422, detail={"code": "missing_elements", "message": "spacecraft need a NORAD ID (catalogue lookup) or a two-line element set"})
        spacecraft = sc.model_dump(mode="json", exclude={"tle"}) | {"orbit_class": orbit["classification"]["class"], "catalogue_source": source,
                                                                   "norad_id": sc.norad_id or element_set["norad_id"]}
        if not spacecraft.get("international_designator") and element_set["omm"].get("OBJECT_ID"):
            spacecraft["international_designator"] = element_set["omm"]["OBJECT_ID"]
        asset["geometry_kind"] = "orbit"
    else:
        ewkt, kind, g = _geom_ewkt(body.geometry, body.bbox)
        if ewkt is None:
            raise HTTPException(422, detail={"code": "missing_geometry", "message": "terrestrial assets need a point, line, polygon or bounding box"})
        if kind not in t.geometry_kinds and not (kind == "multipolygon" and "polygon" in t.geometry_kinds):
            raise HTTPException(422, detail={"code": "invalid_geometry", "message": f"{t.label} supports geometry kinds {list(t.geometry_kinds)}, not {kind}"})
        asset["geometry_ewkt"], asset["geometry_kind"] = ewkt, kind
    rest = SupabaseRest(settings)
    try:
        aid = await rest.rpc(user.token, "register_asset", {
            "asset": asset, "parameters": params, "spacecraft": spacecraft, "element_set": element_set,
            "thresholds": [x.model_dump() for x in body.thresholds], "monitoring": body.monitoring.row() if body.monitoring else None})
    except HTTPException as exc:
        if exc.status_code == 409:
            raise HTTPException(409, detail={"code": "duplicate", "message": "An asset with this asset code or NORAD catalogue number already exists in "
                                                                             "this organisation."}) from None
        if exc.status_code == 403:
            raise forbidden("Your role cannot register assets in this organisation.") from None
        raise
    out = await S.load_asset(rest, user.token, aid)
    missing = sorted({p.key for p in t.schema() if p.section in ("engineering", "spacecraft")} - {p["key"] for p in params if p["provenance"] != "unknown"})
    out["registration_report"] = {"parameters_recorded": len(params), "engineering_parameters_missing": missing,
                                  "analyses_unavailable": _unavailable(t, params, body.thresholds)}
    return out


def _unavailable(t: C.InfraType, params: list[dict], thresholds: list) -> list[str]:
    have = {p["key"] for p in params if p["provenance"] != "unknown"}
    out = []
    if not thresholds:
        out.append("Threshold evaluation: no operational thresholds configured (exposure-only assessment).")
    out.append("Vulnerability / failure assessment: no validated fragility information (exposure-only; risk engine is Phase 6).")
    if t.domain == "orbital" and not {"mass_kg", "cross_section_m2", "drag_coefficient"} <= have:
        out.append("Drag force and decay rate: needs mass, cross-sectional area and drag coefficient with provenance.")
    if t.code == "airport" and "runways" not in have:
        out.append("Runway headwind/crosswind components: needs runway true headings.")
    if t.code == "wind_farm" and "hub_height_m" not in have:
        out.append("Hub-height wind context: needs hub height (10 m model winds cannot be compared with cut-out speeds directly).")
    if t.code == "solar_farm" and "module_temp_coefficient_pct_per_c" not in have:
        out.append("Temperature derating context: needs module temperature coefficient.")
    return out


@router.get("/assets/{asset_id}")
async def get_asset(asset_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    ch = await S.load_children(rest, user.token, asset_id)
    groups = await rest.select(user.token, "asset_group_members", {"select": "group_id,asset_groups(name)", "asset_id": f"eq.{asset_id}"})
    latest = await rest.select(user.token, "exposure_records", {"select": "id,mode,engine,engine_version,summary,overall_class,created_at",
                                                                "asset_id": f"eq.{asset_id}", "order": "created_at.desc", "limit": "10"})
    t = C.get_type(a["category"])
    schema = [p.__dict__ | {"options": list(p.options)} for p in t.schema()]
    return {"asset": a, **ch, "groups": groups, "recent_exposure": latest, "type": {"code": t.code, "label": t.label, "group": t.group,
            "domain": t.domain, "functional": t.functional, "exposure_variables": list(t.exposure_variables), "schema": schema},
            "limitations": ["Static asset profile combined with environmental data — a foundation for a digital representation, "
                            "not a validated engineering digital twin.", T.DISCLAIMER]}


@router.patch("/assets/{asset_id}")
async def patch_asset(asset_id: str, body: AssetPatch, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    _require_writer(user, a["organisation_id"])
    row = body.model_dump(mode="json", exclude_unset=True, exclude={"geometry", "bbox"})
    if body.geometry is not None or body.bbox is not None:
        if a["domain"] == "orbital":
            raise HTTPException(422, detail={"code": "invalid_geometry", "message": "spacecraft have no fixed geometry"})
        ewkt, kind, _ = _geom_ewkt(body.geometry, body.bbox)
        t = C.get_type(a["category"])
        if kind not in t.geometry_kinds and not (kind == "multipolygon" and "polygon" in t.geometry_kinds):
            raise HTTPException(422, detail={"code": "invalid_geometry", "message": f"{t.label} supports {list(t.geometry_kinds)}"})
        row |= {"geometry": ewkt, "geometry_kind": kind}
    if not row:
        raise HTTPException(422, detail={"code": "invalid_request", "message": "nothing to update"})
    row["updated_by"] = user.id
    rows = await rest.patch(user.token, "infrastructure_assets", {"id": f"eq.{asset_id}"}, row)
    if not rows:
        raise forbidden("Your role cannot modify this asset.")
    return await S.load_asset(rest, user.token, asset_id)


@router.post("/assets/{asset_id}/archive")
async def archive_asset(asset_id: str, restore: bool = False, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    _require_writer(user, a["organisation_id"])
    row = {"status": "active", "archived_at": None} if restore else {"status": "archived", "archived_at": datetime.now(UTC).isoformat()}
    rows = await rest.patch(user.token, "infrastructure_assets", {"id": f"eq.{asset_id}"}, row | {"updated_by": user.id})
    if not rows:
        raise forbidden("Your role cannot archive this asset.")
    return {"id": asset_id, "status": rows[0]["status"]}


@router.put("/assets/{asset_id}/parameters")
async def put_parameters(asset_id: str, body: list[ParameterIn], user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    if len(body) > 200:
        raise HTTPException(422, detail={"code": "too_many", "message": "at most 200 parameters per request"})
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    _require_writer(user, a["organisation_id"])
    params = _validated_params(a["category"], body)
    rows = [p | {"asset_id": asset_id, "organisation_id": a["organisation_id"], "recorded_by": user.id} for p in params]
    return {"items": await rest.upsert(user.token, "asset_parameters", rows, "asset_id,key") if rows else []}


@router.delete("/assets/{asset_id}/parameters/{key}")
async def delete_parameter(asset_id: str, key: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    if not re.fullmatch(r"[a-z0-9_]{1,64}", key):
        raise _not_found("Parameter")
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    _require_writer(user, a["organisation_id"])
    rows = await rest.delete(user.token, "asset_parameters", {"asset_id": f"eq.{asset_id}", "key": f"eq.{key}"})
    if not rows:
        raise _not_found("Parameter")
    return {"deleted": key}


@router.get("/assets/{asset_id}/history")
async def asset_history(asset_id: str, limit: int = Query(100, ge=1, le=500), user: CurrentUser = Depends(get_current_user),
                        settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    await _asset(rest, user, asset_id)
    rows = await rest.select(user.token, "asset_audit_log", {"select": "id,action,table_name,record_id,changes,actor_id,created_at",
                                                             "asset_id": f"eq.{asset_id}", "order": "created_at.desc", "limit": str(limit)})
    execs = await rest.select(user.token, "monitoring_executions", {"select": "id,trigger,status,started_at,finished_at,overall_class,exceedance_count,alerts_created,error",
                                                                     "asset_id": f"eq.{asset_id}", "order": "started_at.desc", "limit": "50"})
    return {"audit": rows, "monitoring_executions": execs}


@router.get("/assets/{asset_id}/export")
async def export_asset(asset_id: str, format: Literal["geojson", "json", "csv"] = "geojson", user: CurrentUser = Depends(get_current_user),
                       settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    ch = await S.load_children(rest, user.token, asset_id)
    fn = f"voyed-aether-asset-{asset_id[:8]}"
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["asset_id", "asset_name", "section", "key", "value", "unit", "provenance", "source_reference", "uncertainty"])
        for p in ch["parameters"]:
            v = p["value_num"] if p["value_num"] is not None else (json.dumps(p["value_json"]) if p["value_json"] is not None else p["value_text"])
            w.writerow([a["id"], a["name"], p["section"], p["key"], v, p.get("unit"), p["provenance"], p.get("source_reference"), p.get("uncertainty")])
        return PlainTextResponse(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{fn}.csv"'})
    props = {k: v for k, v in a.items() if k != "geometry_geojson"} | {"parameters": ch["parameters"], "thresholds": ch["thresholds"],
                                                                     "spacecraft": ch["spacecraft"], "monitoring": ch["monitoring"]}
    body = {"type": "Feature", "id": a["id"], "geometry": a.get("geometry_geojson"), "properties": props} if format == "geojson" else props | {"geometry": a.get("geometry_geojson")}
    return PlainTextResponse(json.dumps(body, indent=2, default=str), media_type="application/geo+json" if format == "geojson" else "application/json",
                             headers={"Content-Disposition": f'attachment; filename="{fn}.{"geojson" if format == "geojson" else "json"}"'})


# ============================================================================= import
@router.post("/import")
async def import_assets(file: UploadFile = File(...), organisation_id: str = Form(...), default_category: str | None = Form(None),
                        dry_run: bool = Form(True), user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    _uuid(organisation_id, "Organisation")
    _require_writer(user, organisation_id)
    data = await file.read(geo_io.LIMITS["max_bytes"] + 1)
    try:
        fmt, recs, errs = geo_io.read_any(file.filename or "", data)
    except geo_io.ImportFileError as exc:
        raise HTTPException(422, detail={"code": "invalid_file", "message": str(exc)}) from None
    if len(recs) > settings.import_max_features:
        raise HTTPException(422, detail={"code": "invalid_file", "message": f"more than {settings.import_max_features} features"})
    ready = []
    for r in recs:
        cat = r["category"] or default_category
        try:
            t = C.get_type(cat or "")
        except KeyError:
            errs.append({"row": r["row"], "name": r["name"], "error": f"unknown or missing category {cat!r}"})
            continue
        if t.domain == "orbital":
            errs.append({"row": r["row"], "name": r["name"], "error": "spacecraft cannot be imported from geographic files; register by NORAD ID"})
            continue
        if r["geometry"] is None:
            errs.append({"row": r["row"], "name": r["name"], "error": "no geometry"})
            continue
        g = G.parse_geometry(r["geometry"])
        kind = G.geometry_kind(g)
        if kind not in t.geometry_kinds and not (kind == "multipolygon" and "polygon" in t.geometry_kinds):
            errs.append({"row": r["row"], "name": r["name"], "error": f"{t.label} does not accept {kind} geometry"})
            continue
        pr = r["properties"]
        asset = {"organisation_id": organisation_id, "name": r["name"], "category": t.code, "geometry_ewkt": f"SRID=4326;{g.wkt}", "geometry_kind": kind,
                 "asset_code": str(pr.get("asset_code") or "")[:64] or None, "description": str(pr.get("description") or "")[:4000] or None}
        for k, lo, hi in (("criticality", 1, 5), ("monitoring_priority", 1, 4)):
            if pr.get(k) not in (None, ""):
                try:
                    v = int(float(pr[k]))
                    if lo <= v <= hi:
                        asset[k] = v
                    else:
                        raise ValueError
                except (TypeError, ValueError):
                    errs.append({"row": r["row"], "name": r["name"], "error": f"{k} must be an integer {lo}–{hi}"})
                    break
        else:
            ready.append((r, asset))
    created = []
    if not dry_run:
        rest = SupabaseRest(settings)
        for r, asset in ready:
            try:
                aid = await rest.rpc(user.token, "register_asset", {"asset": asset})
                created.append({"row": r["row"], "name": r["name"], "id": aid})
            except HTTPException as exc:
                errs.append({"row": r["row"], "name": r["name"], "error": (exc.detail or {}).get("message", "database error")})
    return {"format": fmt, "dry_run": dry_run, "valid": len(ready), "created": created, "errors": sorted(errs, key=lambda e: e["row"]),
            "limits": geo_io.LIMITS | {"max_features": settings.import_max_features},
            "note": "Rows are validated individually; invalid rows are reported and never repaired. Engineering parameters are not imported "
                    "from geographic files — add them with provenance on each asset."}


# ============================================================================= groups
class GroupIn(BaseModel):
    organisation_id: str = Field(pattern=UUID_RE.pattern)
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(None, max_length=2000)


@router.get("/groups")
async def list_groups(user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rows = await SupabaseRest(settings).select(user.token, "asset_groups", {"select": "id,organisation_id,name,description,created_at,asset_group_members(asset_id)", "order": "name"})
    return {"items": [r | {"member_count": len(r.pop("asset_group_members") or [])} for r in rows]}


@router.post("/groups", status_code=201)
async def create_group(body: GroupIn, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    _require_writer(user, body.organisation_id)
    rows = await SupabaseRest(settings).insert(user.token, "asset_groups", body.model_dump() | {"created_by": user.id})
    return rows[0]


@router.post("/groups/{group_id}/members")
async def add_members(group_id: str, asset_ids: list[str], user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    g = await rest.select_one(user.token, "asset_groups", {"select": "id,organisation_id", "id": f"eq.{_uuid(group_id, 'Group')}"})
    if not g:
        raise _not_found("Group")
    _require_writer(user, g["organisation_id"])
    if not 1 <= len(asset_ids) <= 500:
        raise HTTPException(422, detail={"code": "invalid_request", "message": "1–500 asset ids"})
    rows = [{"group_id": group_id, "asset_id": _uuid(a), "organisation_id": g["organisation_id"]} for a in asset_ids]
    return {"items": await rest.upsert(user.token, "asset_group_members", rows, "group_id,asset_id")}


@router.delete("/groups/{group_id}/members/{asset_id}")
async def remove_member(group_id: str, asset_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rows = await SupabaseRest(settings).delete(user.token, "asset_group_members", {"group_id": f"eq.{_uuid(group_id, 'Group')}", "asset_id": f"eq.{_uuid(asset_id)}"})
    if not rows:
        raise _not_found("Membership")
    return {"removed": asset_id}


# ============================================================================= spacecraft
@router.get("/spacecraft/lookup/{norad_id}")
async def spacecraft_lookup(norad_id: int, user: CurrentUser = Depends(get_current_user)):
    if not 0 < norad_id < 1_000_000_000:
        raise HTTPException(422, detail={"code": "invalid_request", "message": "invalid NORAD ID"})
    omm, prov = await _catalogue_elements(norad_id)
    es, orbit = _element_set(omm, "celestrak")
    return {"norad_id": norad_id, "object_name": omm.get("OBJECT_NAME"), "international_designator": omm.get("OBJECT_ID"), "orbit": orbit,
            "element_set": es, "provenance": prov,
            "note": "Public catalogue data provides orbital elements only. Mass, area, drag coefficient and other engineering "
                    "parameters are NOT available from the catalogue and are never inferred."}


@router.post("/assets/{asset_id}/elements/refresh")
async def refresh_elements(asset_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    _require_writer(user, a["organisation_id"])
    sc = await rest.select_one(user.token, "satellite_profiles", {"select": "norad_id,catalogue_source", "asset_id": f"eq.{asset_id}"})
    if not sc or not sc.get("norad_id"):
        raise HTTPException(422, detail={"code": "no_norad", "message": "this asset has no NORAD catalogue number"})
    omm, _ = await _catalogue_elements(sc["norad_id"])
    es, orbit = _element_set(omm, "celestrak")
    rows = await rest.upsert(user.token, "orbital_element_sets", [es | {"asset_id": asset_id, "organisation_id": a["organisation_id"]}], "asset_id,epoch")
    await rest.patch(user.token, "satellite_profiles", {"asset_id": f"eq.{asset_id}"}, {"orbit_class": orbit["classification"]["class"]})
    return {"element_set": rows[0] if rows else es, "orbit": orbit}


# ============================================================================= exposure
class ExposureIn(BaseModel):
    mode: Literal["current_forecast", "historical", "orbital"] = "current_forecast"
    past_days: int = Field(2, ge=0, le=7)
    forecast_days: int = Field(3, ge=1, le=7)
    model: Literal["best_match", "gfs", "ecmwf"] = "best_match"
    include_fires: bool = True
    fire_radius_km: float = Field(25, gt=0, le=200)
    start_year: int | None = Field(None, ge=1981)
    end_year: int | None = None
    start: datetime | None = None
    hours: int = Field(24, ge=1, le=168)
    step_s: int = Field(300, ge=60, le=3600)
    drivers: dict[str, float] | None = None
    save: bool = True

    @model_validator(mode="after")
    def _window(self):
        if self.mode == "orbital" and self.hours * 3600 / self.step_s > 2000:
            raise ValueError(f"orbital window would need {int(self.hours * 3600 / self.step_s)} samples; at most 2000 (increase step_s or shorten hours)")
        return self

    @field_validator("drivers")
    @classmethod
    def _drv(cls, v):
        if v is not None and set(v) - {"f107", "f107a", "ap"}:
            raise ValueError("drivers accepts f107, f107a and ap only")
        return v


@router.post("/assets/{asset_id}/exposure")
async def exposure(asset_id: str, body: ExposureIn, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    ch = await S.load_children(rest, user.token, asset_id)
    if a["domain"] == "orbital" or body.mode == "orbital":
        if a["domain"] != "orbital":
            raise HTTPException(422, detail={"code": "invalid_mode", "message": "orbital mode applies to spacecraft only"})
        start = (body.start or datetime.now(UTC)).astimezone(UTC)
        drivers = None
        if body.drivers:
            drivers = body.drivers | {"source": "user-supplied scenario values (not observations)"}
        res = await call(S.orbital_exposure(a, ch, start, start + timedelta(hours=body.hours), body.step_s, drivers))
        engine = EXPS.ENGINE
        mode = "orbital"
    elif body.mode == "historical":
        y1 = body.start_year or 1991
        y2 = body.end_year or min(2020, datetime.now(UTC).year - 1)
        res = await call(S.historical_exposure(a, ch, y1, y2))
        engine, mode = EXPE.ENGINE, "historical"
    else:
        res = await call(S.terrestrial_exposure(a, ch, past_days=body.past_days, forecast_days=body.forecast_days, model=body.model,
                                                include_fires=body.include_fires, fire_radius_km=body.fire_radius_km))
        engine, mode = EXPE.ENGINE, "current_forecast"
    rec = await S.store_exposure(rest, a, mode, res, engine, user.id) if body.save else None
    return res | {"record_id": rec, "stored": rec is not None}


@router.get("/assets/{asset_id}/exposure")
async def exposure_history(asset_id: str, limit: int = Query(20, ge=1, le=100), user: CurrentUser = Depends(get_current_user),
                           settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    await _asset(rest, user, asset_id)
    return {"items": await rest.select(user.token, "exposure_records", {"select": "id,mode,engine,engine_version,summary,overall_class,sources,created_at",
                                                                         "asset_id": f"eq.{asset_id}", "order": "created_at.desc", "limit": str(limit)})}


@router.get("/exposure/{record_id}")
async def exposure_record(record_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    row = await SupabaseRest(settings).select_one(user.token, "exposure_records", {"select": "*", "id": f"eq.{_uuid(record_id, 'Record')}"})
    if not row:
        raise _not_found("Record")
    return row


# ============================================================================= thresholds
@router.get("/assets/{asset_id}/thresholds")
async def list_thresholds(asset_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    await _asset(rest, user, asset_id)
    return {"items": await rest.select(user.token, "operational_thresholds", {"select": "*", "asset_id": f"eq.{asset_id}", "order": "created_at"})}


@router.post("/assets/{asset_id}/thresholds", status_code=201)
async def add_threshold(asset_id: str, body: ThresholdIn, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    _require_writer(user, a["organisation_id"])
    rows = await rest.insert(user.token, "operational_thresholds", body.model_dump() | {"asset_id": asset_id, "organisation_id": a["organisation_id"], "created_by": user.id})
    return rows[0]


@router.patch("/thresholds/{threshold_id}")
async def update_threshold(threshold_id: str, body: ThresholdIn, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rows = await SupabaseRest(settings).patch(user.token, "operational_thresholds", {"id": f"eq.{_uuid(threshold_id, 'Threshold')}"}, body.model_dump())
    if not rows:
        raise _not_found("Threshold")
    return rows[0]


@router.delete("/thresholds/{threshold_id}")
async def delete_threshold(threshold_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rows = await SupabaseRest(settings).delete(user.token, "operational_thresholds", {"id": f"eq.{_uuid(threshold_id, 'Threshold')}"})
    if not rows:
        raise _not_found("Threshold")
    return {"deleted": threshold_id}


# ============================================================================= monitoring
@router.put("/assets/{asset_id}/monitoring")
async def put_monitoring(asset_id: str, body: MonitoringIn, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    _require_writer(user, a["organisation_id"])
    existing = await rest.select_one(user.token, "monitoring_configurations", {"select": "id", "asset_id": f"eq.{asset_id}"})
    if existing:
        rows = await rest.patch(user.token, "monitoring_configurations", {"id": f"eq.{existing['id']}"}, body.row())
    else:
        rows = await rest.insert(user.token, "monitoring_configurations", body.row() | {"asset_id": asset_id, "organisation_id": a["organisation_id"],
                                                                                         "created_by": user.id, "next_due_at": datetime.now(UTC).isoformat()})
    return rows[0]


@router.post("/assets/{asset_id}/monitoring/run")
async def run_monitoring(asset_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    a = await _asset(rest, user, asset_id)
    if not (user.is_super_admin or user.org_role(a["organisation_id"]) in WRITERS):
        raise forbidden("Your role cannot run monitoring for this asset.")
    if not rest.has_service_key():
        raise HTTPException(503, detail={"code": "not_configured", "message": "Monitoring needs SUPABASE_SERVICE_ROLE_KEY on the API to record executions and alerts."})
    ch = await S.load_children(rest, user.token, asset_id)
    try:
        r = await call(S.run_monitoring(rest, a, ch, "manual", user.id))
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "invalid_request", "message": str(exc)}) from None
    return {k: v for k, v in r.items() if k != "result"} | {"explanation": r["result"]["explanation"], "thresholds": r["result"]["thresholds"]}


@router.get("/monitoring")
async def monitoring_overview(user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rest = SupabaseRest(settings)
    cfgs = await rest.select(user.token, "monitoring_configurations", {"select": "*,infrastructure_assets(name,category,status)", "order": "priority,next_due_at"})
    execs = await rest.select(user.token, "monitoring_executions", {"select": "id,asset_id,trigger,status,started_at,finished_at,overall_class,exceedance_count,alerts_created,error",
                                                                     "order": "started_at.desc", "limit": "50"})
    return {"configurations": cfgs, "executions": execs, "scheduler": {
        "configured": bool(settings.monitoring_cron_secret),
        "note": "Scheduled evaluation runs only when an external scheduler calls POST /v1/infrastructure/monitoring/run-due. "
                "Without one, monitoring is manual/on-demand. Continuous (24/7) monitoring is not claimed."}}


@router.post("/monitoring/run-due")
async def monitoring_run_due(x_aether_cron_secret: str | None = Header(None), settings: Settings = Depends(get_settings)):
    import hmac
    secret = settings.monitoring_cron_secret.get_secret_value() if settings.monitoring_cron_secret else None
    if not secret or not x_aether_cron_secret or not hmac.compare_digest(secret, x_aether_cron_secret):
        raise HTTPException(401, detail={"code": "unauthorised", "message": "invalid or missing scheduler secret"})
    return await S.run_due(SupabaseRest(settings), settings.monitoring_batch_size)


# ============================================================================= alerts
@router.get("/alerts")
async def list_alerts(open_only: bool = True, asset_id: str | None = None, limit: int = Query(50, ge=1, le=200),
                      user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    params = {"select": "id,organisation_id,asset_id,severity,title,body,source,data_class,classification,occurrences,raised_at,last_seen_at,"
                        "acknowledged_at,acknowledged_by,threshold_id,infrastructure_assets(name,category)",
              "order": "raised_at.desc", "limit": str(limit)}
    if open_only:
        params["acknowledged_at"] = "is.null"
    if asset_id:
        params["asset_id"] = f"eq.{_uuid(asset_id)}"
    return {"items": await SupabaseRest(settings).select(user.token, "alerts", params)}


@router.post("/alerts/{alert_id}/acknowledge")
async def acknowledge(alert_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    rows = await SupabaseRest(settings).patch(user.token, "alerts", {"id": f"eq.{_uuid(alert_id, 'Alert')}", "acknowledged_at": "is.null"},
                                              {"acknowledged_at": datetime.now(UTC).isoformat(), "acknowledged_by": user.id})
    if not rows:
        raise HTTPException(404, detail={"code": "not_found", "message": "Alert not found, already acknowledged, or your role cannot acknowledge alerts."})
    return rows[0]


# ============================================================================= compare
class CompareIn(BaseModel):
    asset_ids: list[str] = Field(min_length=2, max_length=6)


@router.post("/compare")
async def compare(body: CompareIn, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    """Side-by-side comparison from each asset's most recent stored exposure record (same units; timestamps shown).
    No ranking or composite score is produced."""
    rest = SupabaseRest(settings)
    rows, domains = [], set()
    for aid in body.asset_ids:
        a = await _asset(rest, user, aid)
        domains.add(a["domain"])
        rec = await rest.select_one(user.token, "exposure_records", {"select": "id,mode,summary,overall_class,created_at,sources", "asset_id": f"eq.{aid}",
                                                                     "mode": "in.(current_forecast,monitoring,orbital)", "order": "created_at.desc"})
        thr = await rest.select(user.token, "operational_thresholds", {"select": "id", "asset_id": f"eq.{aid}"})
        execs = await rest.select(user.token, "monitoring_executions", {"select": "overall_class,started_at", "asset_id": f"eq.{aid}",
                                                                        "order": "started_at.desc", "limit": "20"})
        params = await rest.select(user.token, "asset_parameters", {"select": "key,provenance", "asset_id": f"eq.{aid}"})
        rows.append({"asset": {k: a[k] for k in ("id", "name", "category", "category_label", "domain", "latitude", "longitude")},
                     "latest_exposure": rec, "thresholds_configured": len(thr),
                     "monitoring_history": {"executions": len(execs), "exceeded": sum(1 for e in execs if e["overall_class"] == "threshold_exceeded")},
                     "parameters_known": sum(1 for p in params if p["provenance"] != "unknown"),
                     "parameters_unknown": sum(1 for p in params if p["provenance"] == "unknown")})
    if len(domains) > 1:
        raise HTTPException(422, detail={"code": "mixed_domains", "message": "compare terrestrial assets with terrestrial, spacecraft with spacecraft"})
    variables = sorted({k for r in rows for k, v in ((r["latest_exposure"] or {}).get("summary") or {}).items() if isinstance(v, dict) and "unit" in v})
    return {"domain": domains.pop(), "assets": rows, "variables": variables,
            "note": "Values come from each asset's latest stored assessment; check the timestamps — assessments made at different times "
                    "are not simultaneous. No safety ranking or composite score is produced.",
            "missing_assessment": [r["asset"]["id"] for r in rows if not r["latest_exposure"]]}


_ = (mapping, date)
