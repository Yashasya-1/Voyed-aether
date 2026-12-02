"""Space weather endpoints backed by verified NOAA SWPC products."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from aether_engines.space_weather import kp as kp_engine
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from ..provenance import Envelope, Provenance
from ..security import CurrentUser, get_current_user
from ..upstream import UpstreamError, upstream

router = APIRouter(prefix="/v1/space-weather", tags=["space-weather"])

KP_URL = "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json"
KP_TTL_S = 15 * 60            # SWPC updates the product a few times per 3-hour interval
KP_STALE_AFTER = timedelta(hours=6)  # newest 3-h interval should begin < ~6 h ago

KP_PROVENANCE = dict(
    source_id="noaa-swpc-kp", source_name="Planetary K-index", provider="NOAA Space Weather Prediction Center",
    url=KP_URL, licence="US Government work (public domain in the US)",
    attribution="Data: NOAA SWPC. Provisional real-time Kp estimate.",
)


@router.get("/kp", response_model=Envelope[dict])
async def planetary_kp(_: CurrentUser = Depends(get_current_user)):
    try:
        fetched = await upstream.get_json("swpc:kp", KP_URL, KP_TTL_S)
    except UpstreamError as exc:
        env = Envelope[dict](status="unavailable", data_class="observed", provenance=Provenance(**KP_PROVENANCE),
                             error=f"NOAA SWPC Kp product could not be retrieved: {exc}",
                             limitations=list(kp_engine.LIMITATIONS))
        return JSONResponse(env.model_dump(mode="json"), status_code=503)

    warnings: list[str] = []
    try:
        parsed = kp_engine.parse_swpc_kp(fetched.payload)
    except ValueError as exc:
        env = Envelope[dict](status="unavailable", data_class="observed", provenance=Provenance(**KP_PROVENANCE, retrieved_at=fetched.retrieved_at),
                             error=f"Upstream payload failed validation: {exc}")
        return JSONResponse(env.model_dump(mode="json"), status_code=502)

    if parsed.rejected:
        warnings.append(f"{parsed.rejected} upstream row(s) failed validation and were excluded (not repaired).")
    status = "fresh"
    if fetched.stale:
        status = "stale"
        warnings.append(f"Upstream refresh failed ({fetched.error}); showing last successful retrieval from "
                        f"{fetched.retrieved_at.isoformat()}.")
    latest_time = parsed.records[-1].time_tag if parsed.records else None
    if latest_time is None:
        status = "unavailable"
    elif datetime.now(UTC) - latest_time > KP_STALE_AFTER:
        status = "stale"
        warnings.append(f"Most recent Kp interval begins {latest_time.isoformat()}, older than {KP_STALE_AFTER}.")

    data = {
        "series": [{"time_tag": r.time_tag.isoformat(), "kp": r.kp, "g_scale": r.g_scale, "station_count": r.station_count}
                   for r in parsed.records],
        "summary": kp_engine.summarise_kp(parsed.records),
        "interval_hours": 3,
    }
    return Envelope[dict](
        status=status, data_class="observed", data=data, valid_time=latest_time,
        provenance=Provenance(**KP_PROVENANCE, retrieved_at=fetched.retrieved_at),
        methodology=kp_engine.METHODOLOGY, model={"id": "kp-noaa-gscale", "version": "0.1.0"},
        limitations=list(kp_engine.LIMITATIONS), warnings=warnings,
    )
