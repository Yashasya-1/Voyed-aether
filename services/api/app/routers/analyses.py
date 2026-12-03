"""Analysis workspace API: submit bounded jobs, monitor, inspect, download, save.

Visibility is decided by Postgres RLS: every read uses the caller's own token.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from .. import jobs
from ..config import Settings, get_settings
from ..errors import ConfigurationError, forbidden
from ..security import CurrentUser, get_current_user
from ..supabase_rest import SupabaseRest

router = APIRouter(prefix="/v1/analyses", tags=["analyses"])
ENV_VARS = ("air_temperature_2m", "air_temperature_2m_max", "air_temperature_2m_min", "precipitation", "wind_speed_10m_max", "surface_pressure",
            "relative_humidity_2m", "shortwave_radiation")


class AtmosphericPoint(BaseModel):
    type: Literal["atmospheric_point"]
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    location_name: str | None = Field(None, max_length=120)
    start: date
    end: date
    variables: list[str] = Field(min_length=1, max_length=6)
    reference_start_year: int = Field(1991, ge=1981, le=2024)
    reference_end_year: int = Field(2020, ge=1990, le=2025)

    @field_validator("variables")
    @classmethod
    def _vars(cls, v):
        bad = [x for x in v if x not in ENV_VARS]
        if bad:
            raise ValueError(f"unsupported variables {bad}; allowed {list(ENV_VARS)}")
        return v

    @model_validator(mode="after")
    def _period(self):
        if self.end < self.start or (self.end - self.start).days > 366:
            raise ValueError("analysis period must be 1–367 days")
        if self.end > date.today():
            raise ValueError("NASA POWER provides past data only; end must not be in the future")
        if not 10 <= self.reference_end_year - self.reference_start_year + 1 <= 45:
            raise ValueError("reference period must span 10–45 years")
        return self


class SpaceWeatherHistory(BaseModel):
    type: Literal["space_weather_history"]
    start: datetime
    end: datetime

    @model_validator(mode="after")
    def _period(self):
        if self.end <= self.start or self.end - self.start > timedelta(days=31):
            raise ValueError("period must be positive and at most 31 days")
        return self


class Sentinel2Indices(BaseModel):
    type: Literal["sentinel2_indices"]
    bbox: list[float] = Field(min_length=4, max_length=4)
    start: date
    end: date
    max_cloud: float = Field(20, ge=0, le=100)

    @model_validator(mode="after")
    def _limits(self):
        w, s, e, n = self.bbox
        if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
            raise ValueError("bbox must be [west, south, east, north]")
        if (e - w) * (n - s) > 0.04:
            raise ValueError("Sentinel-2 processing area is limited to 0.04 square degrees (~20 km × 20 km) to bound memory")
        if self.end < self.start or (self.end - self.start).days > 120:
            raise ValueError("period must be 0–120 days")
        return self


class Submission(BaseModel):
    organisation_id: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")
    title: str | None = Field(None, max_length=200)
    request: Annotated[AtmosphericPoint | SpaceWeatherHistory | Sentinel2Indices, Field(discriminator="type")]


def _rest(settings: Settings) -> SupabaseRest:
    rest = SupabaseRest(settings)
    if not rest.has_service_key():
        raise ConfigurationError(["SUPABASE_SERVICE_ROLE_KEY"], "Analysis execution (engines write results with the server's service role)")
    return rest


@router.post("", status_code=202)
async def submit(body: Submission, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    if not (user.is_super_admin or user.org_role(body.organisation_id) in ("org_admin", "analyst")):
        raise forbidden("Your role in this organisation cannot run analyses.")
    rest = _rest(settings)
    if await jobs.active_count(rest, user.token, user.id) >= settings.max_active_jobs_per_user:
        raise HTTPException(429, detail={"code": "too_many_active_jobs", "message": f"At most {settings.max_active_jobs_per_user} active analyses per user."})
    params = body.request.model_dump(mode="json")
    row = {"organisation_id": body.organisation_id, "user_id": user.id, "job_type": body.request.type, "input_parameters": params,
           "selected_datasets": {"atmospheric_point": ["nasa-power"], "space_weather_history": ["gfz-kp", "wdc-kyoto-dst"],
                                 "sentinel2_indices": ["earth-search-s2"]}[body.request.type], "title": body.title}
    job = await jobs.insert_job(rest, user.token, row)   # RLS: analyses.run in this org, status queued; 409 if duplicate
    jobs.submit(job, user.id)
    return {"job": job, "message": "Queued. Analyses run while the API process is running; if it restarts, the job is retried once, then fails explicitly."}


@router.get("")
async def list_jobs(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=10_000), saved: bool | None = None,
                    user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    params = {"select": "*",   # includes Phase 4.5 attempts/checkpoint when the database has them
              "order": "queued_at.desc", "limit": str(limit), "offset": str(offset)}
    if saved is not None:
        params["saved"] = f"eq.{str(saved).lower()}"
    rows = await SupabaseRest(settings).select(user.token, "analysis_jobs", params)
    return {"items": rows, "limit": limit, "offset": offset, "next_offset": offset + limit if len(rows) == limit else None}


async def _job(job_id: str, user: CurrentUser, settings: Settings) -> dict:
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", job_id):
        raise HTTPException(404, detail={"code": "not_found", "message": "Analysis not found"})
    job = await SupabaseRest(settings).select_one(user.token, "analysis_jobs", {"select": "*", "id": f"eq.{job_id}"})
    if not job:  # not visible under RLS = not found (no existence leak)
        raise HTTPException(404, detail={"code": "not_found", "message": "Analysis not found"})
    return job


@router.get("/{job_id}")
async def get_job(job_id: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    job = await _job(job_id, user, settings)
    res = await SupabaseRest(settings).select(user.token, "analysis_results", {"select": "result,data_class,provenance,created_at", "job_id": f"eq.{job_id}"})
    return {"job": job, "results": res}


@router.get("/{job_id}/download")
async def download(job_id: str, format: Literal["csv", "json"] = "csv", user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    await _job(job_id, user, settings)
    res = await SupabaseRest(settings).select(user.token, "analysis_results", {"select": "result", "job_id": f"eq.{job_id}"})
    if not res:
        raise HTTPException(409, detail={"code": "no_results", "message": "This analysis has no results yet."})
    if format == "json":
        import json
        return PlainTextResponse(json.dumps(res[0]["result"], indent=2, default=str), media_type="application/json",
                                 headers={"Content-Disposition": f'attachment; filename="voyed-aether-{job_id[:8]}.json"'})
    return PlainTextResponse(jobs.results_csv(res[0]["result"]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="voyed-aether-{job_id[:8]}.csv"'})


@router.get("/{job_id}/files/{name}")
async def job_file(job_id: str, name: str, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    await _job(job_id, user, settings)  # authorisation via RLS first
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{1,160}\.(png|tif|json)", name):
        raise HTTPException(404, detail={"code": "not_found", "message": "File not found"})
    path = (jobs.cache_dir() / job_id / name).resolve()
    if jobs.cache_dir().resolve() not in path.parents or not path.exists():
        raise HTTPException(410, detail={"code": "expired", "message": "File is no longer in the processing cache; re-run the analysis."})
    media = {"png": "image/png", "tif": "image/tiff", "json": "application/json"}[name.rsplit(".", 1)[1]]
    return FileResponse(path, media_type=media, filename=name)


class Update(BaseModel):
    title: str | None = Field(None, max_length=200)
    saved: bool | None = None


@router.patch("/{job_id}")
async def update(job_id: str, body: Update, user: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    await _job(job_id, user, settings)
    row = body.model_dump(exclude_none=True)
    if not row:
        raise HTTPException(422, detail={"code": "invalid_request", "message": "nothing to update"})
    rows = await SupabaseRest(settings).patch(user.token, "analysis_jobs", {"id": f"eq.{job_id}"}, row)
    if not rows:
        raise forbidden("Your role cannot modify this analysis.")
    return rows[0]


_ = (UTC, datetime)
