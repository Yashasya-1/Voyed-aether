"""Orbital endpoints: CelesTrak GP element sets propagated with SGP4.

Results are `derived` data (propagated estimates), never labelled as tracking
measurements. CelesTrak asks users not to re-download unchanged data, so
element sets are cached for two hours.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

from aether_engines.orbital_mechanics import propagation as orb
from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from ..provenance import Envelope, Provenance
from ..security import CurrentUser, get_current_user
from ..upstream import UpstreamError, upstream

router = APIRouter(prefix="/v1/orbital", tags=["orbital"])

GP_URL = "https://celestrak.org/NORAD/elements/gp.php"
GP_TTL_S = 2 * 3600
MAX_OBJECTS = 40
# Small curated groups only; never the full catalogue on free-tier hardware.
Group = Literal["stations", "visual", "weather", "noaa", "goes", "gps-ops", "galileo", "science", "resource"]


def _prov(group: str, retrieved_at=None) -> Provenance:
    return Provenance(source_id="celestrak-gp", source_name=f"CelesTrak GP data — group '{group}'", provider="CelesTrak",
                      url=f"{GP_URL}?GROUP={group}&FORMAT=json", retrieved_at=retrieved_at,
                      licence="Free use; see CelesTrak usage policy",
                      attribution="Element sets: CelesTrak (from 18th/19th Space Defense Squadron data).")


async def _load(group: str):
    fetched = await upstream.get_json(f"celestrak:{group}", GP_URL, GP_TTL_S, params={"GROUP": group, "FORMAT": "json"})
    if not isinstance(fetched.payload, list):
        raise UpstreamError("CelesTrak response was not a JSON array (group may be invalid).")
    objs, errors = orb.objects_from_omm(fetched.payload[:MAX_OBJECTS])
    return fetched, objs, errors


def _unavailable(group: str, exc: Exception) -> JSONResponse:
    env = Envelope[dict](status="unavailable", data_class="derived", provenance=_prov(group),
                         error=f"CelesTrak element sets could not be retrieved: {exc}", limitations=list(orb.LIMITATIONS))
    return JSONResponse(env.model_dump(mode="json"), status_code=503)


def _warnings(fetched, objs, errors, now) -> tuple[str, list[str]]:
    warnings = [f"Rejected element set: {e}" for e in errors[:5]]
    status = "fresh"
    if fetched.stale:
        status = "stale"
        warnings.append(f"CelesTrak refresh failed ({fetched.error}); using element sets retrieved {fetched.retrieved_at.isoformat()}.")
    old = [o.name for o in objs if orb.element_age_days(o, now) > orb.STALE_AFTER_DAYS]
    if old:
        warnings.append(f"{len(old)} object(s) have element sets older than {orb.STALE_AFTER_DAYS:g} days.")
    return status, warnings


@router.get("/positions", response_model=Envelope[dict])
async def positions(group: Group = "stations", _: CurrentUser = Depends(get_current_user)):
    try:
        fetched, objs, errors = await _load(group)
    except UpstreamError as exc:
        return _unavailable(group, exc)
    now = datetime.now(UTC)
    items = []
    for o in objs:
        st = orb.propagate(o, [now])
        if not st:
            errors.append(f"{o.name}: SGP4 propagation failed")
            continue
        s = st[0]
        items.append({"norad_id": o.norad_id, "name": o.name, "latitude_deg": round(s.latitude_deg, 4),
                      "longitude_deg": round(s.longitude_deg, 4), "altitude_km": round(s.altitude_km, 2),
                      "speed_km_s": round(s.speed_km_s, 3), "inclination_deg": round(o.inclination_deg, 3),
                      "element_epoch": o.epoch.isoformat(), "element_age_days": round(orb.element_age_days(o, now), 3)})
    status, warnings = _warnings(fetched, objs, errors, now)
    return Envelope[dict](status=status, data_class="derived", data={"group": group, "computed_at": now.isoformat(), "objects": items},
                          valid_time=now, provenance=_prov(group, fetched.retrieved_at), methodology=orb.METHODOLOGY,
                          model={"id": "sgp4-propagation", "version": "0.1.0"}, limitations=list(orb.LIMITATIONS), warnings=warnings)


@router.get("/tracks", response_model=Envelope[dict])
async def tracks(group: Group = "stations", minutes_before: int = Query(45, ge=0, le=180),
                 minutes_after: int = Query(95, ge=1, le=360), step_s: int = Query(60, ge=10, le=600),
                 limit: int = Query(12, ge=1, le=MAX_OBJECTS), _: CurrentUser = Depends(get_current_user)):
    try:
        fetched, objs, errors = await _load(group)
    except UpstreamError as exc:
        return _unavailable(group, exc)
    now = datetime.now(UTC)
    start = now - timedelta(minutes=minutes_before)
    out = []
    for o in objs[:limit]:
        tr = orb.ground_track(o, start, minutes_before + minutes_after, step_s)
        out.append({"norad_id": o.norad_id, "name": o.name, "element_epoch": o.epoch.isoformat(),
                    "samples": [[s.time.isoformat(), round(s.latitude_deg, 4), round(s.longitude_deg, 4), round(s.altitude_km, 2)] for s in tr]})
    status, warnings = _warnings(fetched, objs, errors, now)
    return Envelope[dict](status=status, data_class="derived",
                          data={"group": group, "start": start.isoformat(), "step_s": step_s, "sample_format": ["time", "lat_deg", "lon_deg", "alt_km"], "objects": out},
                          valid_time=now, provenance=_prov(group, fetched.retrieved_at), methodology=orb.METHODOLOGY,
                          model={"id": "sgp4-propagation", "version": "0.1.0"}, limitations=list(orb.LIMITATIONS), warnings=warnings)
