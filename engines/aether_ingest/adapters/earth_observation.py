"""Earth-observation adapters: NASA FIRMS active fires and Sentinel-2 L2A via Earth Search (STAC).

FIRMS area API: https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{SOURCE}/{west,south,east,north}/{DAY_RANGE}
Earth Search (verified 2026-12-02): root https://earth-search.aws.element84.com/v1, collection sentinel-2-l2a,
  assets red/green/nir (uint16, scale 0.0001) and scl (scene classification, 20 m).
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, date, datetime, timedelta

from ..model import BBox, DataBundle, GeoPoint, Observation, ObservationKind
from ..net import ValidationFailed
from .base import Adapter, SourceInfo

FIRMS = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
FIRMS_SOURCES = ("VIIRS_SNPP_NRT", "VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT", "MODIS_NRT")


class FirmsAdapter(Adapter):
    info = SourceInfo(
        source_id="nasa-firms", name="FIRMS active fire detections", provider="NASA LANCE / FIRMS",
        dataset="VIIRS 375 m and MODIS 1 km active fire / thermal anomaly detections (NRT)",
        underlying_system="Satellite thermal-anomaly retrievals from VIIRS (Suomi NPP, NOAA-20/21) and MODIS (Terra/Aqua) — not ground-confirmed fires",
        licence="NASA open data; cite FIRMS", attribution="NASA FIRMS (doi:10.5067/FIRMS/VIIRS/VNP14IMGT_NRT.002)",
        commercial_use="Permitted with citation", domains=("firms.modaps.eosdis.nasa.gov",), docs_url="https://firms.modaps.eosdis.nasa.gov/api/",
        update_frequency="per satellite overpass", latency="~3 h (NRT)", resolution="375 m (VIIRS) / 1 km (MODIS)", formats=("csv",),
        variables=("active_fire",), requires=("FIRMS_MAP_KEY",), registration="Free MAP_KEY requested by email from FIRMS",
        notes="Rate limit per MAP_KEY (transactions per 10 minutes). Day range 1–10.",
    )

    async def area(self, bbox: BBox, days: int = 1, source: str = "VIIRS_SNPP_NRT") -> DataBundle:
        self.require_credentials()
        if source not in FIRMS_SOURCES:
            raise ValueError(f"source must be one of {FIRMS_SOURCES}")
        if not 1 <= days <= 10:
            raise ValueError("days must be 1–10")
        if bbox.area_deg2 > 400:
            raise ValueError("bbox too large for FIRMS area query (max 400 square degrees)")
        key = self.ctx.credentials["FIRMS_MAP_KEY"]
        area = f"{bbox.west},{bbox.south},{bbox.east},{bbox.north}"
        url = f"{FIRMS}/{key}/{source}/{area}/{days}"
        text, retrieved, cached, stale = await self.http.request(self.info.source_id, url, ttl_s=900, parse="text")
        if text.lstrip().lower().startswith(("invalid", "error")):
            raise ValidationFailed(text.strip()[:200])
        obs, rejected = [], 0
        for row in csv.DictReader(io.StringIO(text)):
            try:
                hhmm = str(row["acq_time"]).zfill(4)
                t = datetime.strptime(f"{row['acq_date']} {hhmm}", "%Y-%m-%d %H%M").replace(tzinfo=UTC)
                frp = row.get("frp")
                obs.append(Observation(self.info.source_id, "active_fire", float(frp) if frp not in (None, "") else None, "MW", t,
                                       ObservationKind.SATELLITE_DERIVED, location=GeoPoint(float(row["latitude"]), float(row["longitude"])),
                                       platform=f"{row.get('satellite', '?')} {row.get('instrument', source)}", quality=str(row.get("confidence")),
                                       extra={"frp_MW": frp, "daynight": row.get("daynight"), "bright_ti4_K": row.get("bright_ti4") or row.get("brightness")}))
            except (KeyError, ValueError):
                rejected += 1
        b = DataBundle(obs, self.provenance(url, retrieved, cached, dataset=f"FIRMS {source}"), rejected_records=rejected, stale_after_hours=24)
        b.warnings.append("Detections are satellite thermal anomalies (may include industrial heat sources); value is fire radiative power (MW).")
        return b


STAC = "https://earth-search.aws.element84.com/v1"


class EarthSearchAdapter(Adapter):
    info = SourceInfo(
        source_id="earth-search-s2", name="Sentinel-2 L2A (Earth Search STAC)", provider="Element 84 Earth Search on AWS Open Data",
        dataset="sentinel-2-l2a (Cloud-Optimised GeoTIFF)", underlying_system="ESA Copernicus Sentinel-2A/B/C MSI, Level-2A surface reflectance (Sen2Cor)",
        licence="Copernicus Sentinel data — free, full and open (Sentinel Data Legal Notice); attribution required",
        attribution="Contains modified Copernicus Sentinel data [year]", commercial_use="Permitted with attribution",
        domains=("earth-search.aws.element84.com", "sentinel-cogs.s3.us-west-2.amazonaws.com"),
        docs_url="https://element84.com/earth-search/", update_frequency="revisit ~5 days", latency="hours to a day",
        resolution="10 m (red/green/NIR), 20 m (SCL)", formats=("cog",), variables=("reflectance",),
        probe_url=f"{STAC}/collections/sentinel-2-l2a",
    )

    async def search(self, bbox: BBox, start: date, end: date, max_cloud: float = 20.0, limit: int = 5) -> dict:
        if bbox.area_deg2 > 4:
            raise ValueError("bbox too large for scene search (max 4 square degrees)")
        if (end - start) > timedelta(days=120) or end < start:
            raise ValueError("period must be 0–120 days")
        body = {"collections": ["sentinel-2-l2a"], "bbox": bbox.as_list(), "datetime": f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z",
                "limit": max(1, min(limit, 20)), "query": {"eo:cloud_cover": {"lt": max_cloud}}, "sortby": [{"field": "properties.eo:cloud_cover", "direction": "asc"}]}
        payload, retrieved, cached, _ = await self.http.request(self.info.source_id, f"{STAC}/search", method="POST", json_body=body, ttl_s=3600)
        feats = payload.get("features") if isinstance(payload, dict) else None
        if feats is None:
            raise ValidationFailed("STAC search returned no feature collection")
        items = []
        for f in feats:
            props, assets = f.get("properties", {}), f.get("assets", {})

            def asset(name, assets=assets):
                a = assets.get(name) or {}
                rb = (a.get("raster:bands") or [{}])[0]
                return {"href": a.get("href"), "scale": rb.get("scale", 0.0001 if name != "scl" else None), "offset": rb.get("offset", 0.0),
                        "nodata": rb.get("nodata", 0)}
            items.append({"id": f.get("id"), "datetime": props.get("datetime"), "cloud_cover": props.get("eo:cloud_cover"),
                          "epsg": props.get("proj:epsg") or props.get("proj:code"), "bbox": f.get("bbox"), "platform": props.get("platform"),
                          "processing_baseline": props.get("s2:processing_baseline"),
                          "assets": {n: asset(n) for n in ("red", "green", "nir", "scl")}})
        return {"items": items, "provenance": self.provenance(f"{STAC}/search", retrieved, cached).to_dict()}


_ = (date, datetime)
