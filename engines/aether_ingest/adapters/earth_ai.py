"""Phase 4 adapters: Microsoft Planetary Computer STAC (Sentinel-1 RTC, JRC surface water, Copernicus DEM,
ESA WorldCover), GloFAS river discharge via the Open-Meteo Flood API, and NOAA NCEI IBTrACS.

Planetary Computer assets are Azure Blob URLs that require a short-lived SAS token from the public token
endpoint (no account). Tokens are appended only when a file is opened and are never stored in provenance.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from ..model import BBox, GeoPoint
from ..net import ValidationFailed
from .base import Adapter, SourceInfo

PC_STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
PC_TOKEN = "https://planetarycomputer.microsoft.com/api/sas/v1/token/{collection}"  # noqa: S105 — public endpoint URL, not a secret
PC_COLLECTIONS = {
    "sentinel-1-rtc": "Sentinel-1 radiometrically terrain-corrected backscatter (gamma0, linear power; VV/VH; 10 m)",
    "jrc-gsw": "JRC Global Surface Water 1984–2021 (occurrence %, 30 m)",
    "cop-dem-glo-30": "Copernicus DEM GLO-30 (30 m)",
    "esa-worldcover": "ESA WorldCover 10 m land cover",
}
FLOOD_API = "https://flood-api.open-meteo.com/v1/flood"
IBTRACS = "https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.{subset}.list.v04r01.csv"
IBTRACS_SUBSETS = ("NI", "ACTIVE", "last3years")


class PlanetaryComputerAdapter(Adapter):
    info = SourceInfo(
        source_id="planetary-computer", name="Microsoft Planetary Computer (STAC)", provider="Microsoft",
        dataset="sentinel-1-rtc, jrc-gsw, cop-dem-glo-30, esa-worldcover", underlying_system="ESA Sentinel-1 (RTC by Catalyst), EC JRC GSW, Copernicus DEM, ESA WorldCover",
        licence="Per dataset: Copernicus Sentinel data (free, attribution); JRC GSW (CC BY 4.0); Copernicus DEM GLO-30 (free incl. commercial, licence terms); WorldCover CC BY 4.0",
        attribution="Contains modified Copernicus Sentinel data; JRC Global Surface Water (Pekel et al. 2016); Copernicus DEM © DLR/Airbus; ESA WorldCover",
        commercial_use="Data permit commercial use with attribution (check each); Planetary Computer terms of use apply to the service",
        domains=("planetarycomputer.microsoft.com", "sentinel1euwestrtc.blob.core.windows.net", "ai4edataeuwest.blob.core.windows.net",
                 "elevationeuwest.blob.core.windows.net", "esawc.blob.core.windows.net"),
        docs_url="https://planetarycomputer.microsoft.com/docs/", update_frequency="Sentinel-1: per acquisition (6–12 days)", latency="hours to days",
        resolution="10–30 m", formats=("cog",), variables=("vv", "vh", "occurrence", "elevation", "landcover"), probe_url=f"{PC_STAC}/collections/sentinel-1-rtc",
        notes="Anonymous SAS tokens are rate-limited; large or frequent requests may receive HTTP 429.",
    )

    async def token(self, collection: str) -> str:
        if collection not in PC_COLLECTIONS:
            raise ValueError(f"collection must be one of {list(PC_COLLECTIONS)}")
        payload, *_ = await self.http.request(self.info.source_id, PC_TOKEN.format(collection=collection), ttl_s=1800)
        tok = payload.get("token") if isinstance(payload, dict) else None
        if not tok:
            raise ValidationFailed("token endpoint returned no token")
        return tok

    async def search(self, collection: str, bbox: BBox, start: date, end: date, limit: int = 10, query: dict | None = None) -> dict[str, Any]:
        if collection not in PC_COLLECTIONS:
            raise ValueError(f"collection must be one of {list(PC_COLLECTIONS)}")
        if bbox.area_deg2 > 4:
            raise ValueError("bbox too large for scene search (max 4 square degrees)")
        body: dict[str, Any] = {"collections": [collection], "bbox": bbox.as_list(), "limit": max(1, min(limit, 50))}
        if collection == "sentinel-1-rtc":
            body["datetime"] = f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z"
            body["sortby"] = [{"field": "properties.datetime", "direction": "asc"}]
        if query:
            body["query"] = query
        payload, retrieved, cached, _ = await self.http.request(self.info.source_id, f"{PC_STAC}/search", method="POST", json_body=body, ttl_s=900)
        feats = payload.get("features") if isinstance(payload, dict) else None
        if feats is None:
            raise ValidationFailed("STAC search returned no feature collection")
        items = [{"id": f.get("id"), "datetime": f.get("properties", {}).get("datetime"), "bbox": f.get("bbox"),
                  "orbit_state": f.get("properties", {}).get("sat:orbit_state"), "relative_orbit": f.get("properties", {}).get("sat:relative_orbit"),
                  "platform": f.get("properties", {}).get("platform"), "epsg": f.get("properties", {}).get("proj:epsg") or f.get("properties", {}).get("proj:code"),
                  "assets": {k: v.get("href") for k, v in (f.get("assets") or {}).items() if v.get("href", "").startswith("https://")}} for f in feats]
        return {"items": items, "provenance": self.provenance(f"{PC_STAC}/search", retrieved, cached, dataset=collection).to_dict()}


class GlofasAdapter(Adapter):
    info = SourceInfo(
        source_id="glofas-open-meteo", name="GloFAS river discharge (Open-Meteo Flood API)", provider="Open-Meteo.com / Copernicus EMS",
        dataset="GloFAS v4 river discharge: reanalysis (1984–) and 30-day ensemble forecast (51 members)",
        underlying_system="Copernicus Emergency Management Service — Global Flood Awareness System (LISFLOOD hydrological model)",
        licence="Data CC BY 4.0 (Copernicus); Open-Meteo free API non-commercial", attribution="Copernicus Emergency Management Service — GloFAS; data via Open-Meteo.com",
        commercial_use="NOT permitted on the free API", domains=("flood-api.open-meteo.com",), docs_url="https://open-meteo.com/en/docs/flood-api",
        update_frequency="daily", latency="~1 day", resolution="≈5 km river network", formats=("json",), variables=("river_discharge",),
        probe_url=f"{FLOOD_API}?latitude=26.2&longitude=91.7&daily=river_discharge&forecast_days=1",
        notes="Values are model-simulated discharge at the nearest river pixel, not gauge observations.",
    )

    async def discharge(self, point: GeoPoint, forecast_days: int = 30, ensemble: bool = True) -> dict[str, Any]:
        if not 1 <= forecast_days <= 210:
            raise ValueError("forecast_days 1–210")
        params = {"latitude": point.latitude, "longitude": point.longitude, "daily": "river_discharge", "forecast_days": forecast_days}
        if ensemble:
            params["ensemble"] = "true"
        payload, retrieved, cached, _ = await self.http.request(self.info.source_id, FLOOD_API, params=params, ttl_s=3600)
        daily = payload.get("daily") if isinstance(payload, dict) else None
        if not daily or "time" not in daily:
            raise ValidationFailed(payload.get("reason") if isinstance(payload, dict) else "no daily block")
        members = {k: v for k, v in daily.items() if k.startswith("river_discharge")}
        return {"time": daily["time"], "members": members, "grid": [payload.get("latitude"), payload.get("longitude")],
                "provenance": self.provenance(FLOOD_API, retrieved, cached).to_dict()}

    async def climatology(self, point: GeoPoint, start: date = date(1984, 1, 1), end: date | None = None) -> dict[str, Any]:
        end = end or (datetime.now(UTC).date() - timedelta(days=60))
        params = {"latitude": point.latitude, "longitude": point.longitude, "daily": "river_discharge", "start_date": start.isoformat(), "end_date": end.isoformat()}
        payload, retrieved, cached, _ = await self.http.request(self.info.source_id, FLOOD_API, params=params, ttl_s=7 * 86400)
        daily = payload.get("daily") if isinstance(payload, dict) else None
        if not daily or "river_discharge" not in daily:
            raise ValidationFailed("no discharge climatology returned")
        return {"time": daily["time"], "values": daily["river_discharge"], "provenance": self.provenance(FLOOD_API, retrieved, cached).to_dict()}


class IbtracsAdapter(Adapter):
    info = SourceInfo(
        source_id="ibtracs", name="IBTrACS tropical cyclone best tracks", provider="NOAA NCEI",
        dataset="International Best Track Archive for Climate Stewardship v04r01 (CSV)", underlying_system="WMO RSMC/TCWC best tracks (IMD for the North Indian Ocean) merged by NCEI",
        licence="Public domain (NOAA)", attribution="Knapp et al. (2010) BAMS 91; NOAA NCEI IBTrACS v04r01", commercial_use="Permitted",
        domains=("www.ncei.noaa.gov",), docs_url="https://www.ncei.noaa.gov/products/international-best-track-archive", update_frequency="weekly (provisional), annual (final)",
        latency="days (ACTIVE/last3years provisional)", resolution="3–6-hourly fixes", formats=("csv",), variables=("track", "wind", "pressure", "wind_radii"),
        probe_url=IBTRACS.format(subset="ACTIVE"),
    )

    async def csv(self, subset: str = "NI") -> dict[str, Any]:
        if subset not in IBTRACS_SUBSETS:
            raise ValueError(f"subset must be one of {IBTRACS_SUBSETS}")
        url = IBTRACS.format(subset=subset)
        text, retrieved, cached, _ = await self.http.request(self.info.source_id, url, parse="text", ttl_s=6 * 3600)
        if not text.startswith("SID"):
            raise ValidationFailed("unexpected IBTrACS content")
        return {"text": text, "provenance": self.provenance(url, retrieved, cached).to_dict()}
