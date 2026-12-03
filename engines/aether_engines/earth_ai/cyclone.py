"""AETHER-CYC-001 — tropical cyclone tracks, playback and infrastructure proximity.

Data: IBTrACS v04r01 (Knapp et al. 2010, *BAMS* 91; NOAA NCEI, public domain) CSV — best-track positions
and intensities from WMO agencies; for the North Indian Ocean the WMO agency is IMD (RSMC New Delhi),
whose winds are 3-minute sustained.

Scope
  * Historical track parsing, hourly interpolation (linear in time; longitude unwrapped across ±180°).
  * Closest approach to an asset geometry, time of closest approach, intensity at that time.
  * Inside-wind-radius test where 34/50/64-kt quadrant radii are present (USA_R34_* etc., nautical miles).
  * Official forecast tracks are ingested as supplied by the issuing agency and labelled "official";
    their uncertainty is shown only if the agency supplies it. Voyed generates no track or intensity
    forecasts and does not replace RSMC/IMD warnings.
"""

from __future__ import annotations

import csv
import io
import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from shapely.geometry.base import BaseGeometry

from ..geospatial import geo001

ENGINE = {"id": "AETHER-CYC-001", "version": "0.1.0"}
NM = 1852.0
IMD_SCALE_KT = ((120, "super cyclonic storm"), (90, "extremely severe cyclonic storm"), (64, "very severe cyclonic storm"),
                (48, "severe cyclonic storm"), (34, "cyclonic storm"), (28, "deep depression"), (17, "depression"))
QUADS = ("NE", "SE", "SW", "NW")


def imd_category(wind_kt: float | None) -> str | None:
    if wind_kt is None:
        return None
    return next((n for t, n in IMD_SCALE_KT if wind_kt >= t), "low pressure area / below depression")


def _f(v: str) -> float | None:
    v = (v or "").strip()
    if v in ("", " "):
        return None
    try:
        return float(v)
    except ValueError:
        return None


def parse_ibtracs(text: str, max_storms: int = 5000) -> dict[str, dict[str, Any]]:
    """Parse IBTrACS CSV text (header + units row). Returns SID → storm."""
    rd = csv.DictReader(io.StringIO(text))
    storms: dict[str, dict[str, Any]] = defaultdict(lambda: {"points": []})
    for i, row in enumerate(rd):
        if i == 0 and (row.get("SEASON", "").strip() == "Year" or not row.get("SID", "").strip()[:4].isdigit()):
            continue  # units row
        sid = row["SID"].strip()
        if sid not in storms and len(storms) >= max_storms:
            continue
        s = storms[sid]
        s.update(sid=sid, name=row.get("NAME", "").strip(), season=row.get("SEASON", "").strip(), basin=row.get("BASIN", "").strip())
        t = datetime.strptime(row["ISO_TIME"].strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
        p = {"time": t, "lat": _f(row.get("LAT", "")), "lon": _f(row.get("LON", "")), "wmo_wind_kt": _f(row.get("WMO_WIND", "")),
             "wmo_pres_hpa": _f(row.get("WMO_PRES", "")), "wmo_agency": row.get("WMO_AGENCY", "").strip(), "nature": row.get("NATURE", "").strip(),
             "track_type": row.get("TRACK_TYPE", "").strip(), "dist2land_km": _f(row.get("DIST2LAND", ""))}
        for r in ("R34", "R50", "R64"):
            p[r] = {q: _f(row.get(f"USA_{r}_{q}", "")) for q in QUADS}
        if p["lat"] is not None and p["lon"] is not None:
            s["points"].append(p)
    for s in storms.values():
        s["points"].sort(key=lambda p: p["time"])
        winds = [p["wmo_wind_kt"] for p in s["points"] if p["wmo_wind_kt"] is not None]
        s["peak_wmo_wind_kt"] = max(winds) if winds else None
        s["peak_imd_category"] = imd_category(s["peak_wmo_wind_kt"]) if s.get("basin") == "NI" else None
    return dict(storms)


def interpolate(points: list[dict[str, Any]], step: timedelta = timedelta(hours=1)) -> list[dict[str, Any]]:
    if len(points) < 2:
        return list(points)
    out = []
    for a, b in zip(points, points[1:], strict=False):
        dt = (b["time"] - a["time"]).total_seconds()
        if dt <= 0:
            continue
        dlon = b["lon"] - a["lon"]
        if dlon > 180:
            dlon -= 360
        elif dlon < -180:
            dlon += 360
        n = max(1, int(dt // step.total_seconds()))
        for k in range(n):
            f = k / n
            lon = a["lon"] + f * dlon
            lon = (lon + 180) % 360 - 180
            w = None if a["wmo_wind_kt"] is None or b["wmo_wind_kt"] is None else a["wmo_wind_kt"] + f * (b["wmo_wind_kt"] - a["wmo_wind_kt"])
            out.append({"time": a["time"] + timedelta(seconds=f * dt), "lat": a["lat"] + f * (b["lat"] - a["lat"]), "lon": lon,
                        "wmo_wind_kt": w, "interpolated": k > 0, "R34": a.get("R34") if k == 0 else None})
    last = dict(points[-1])
    last["interpolated"] = False
    out.append(last)
    return out


def _bearing(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def asset_proximity(storm: dict[str, Any], asset: BaseGeometry, radius_km: float = 300.0) -> dict[str, Any]:
    track = interpolate(storm["points"])
    best = None
    within = []
    for p in track:
        d = geo001.distance_to_geometry_m(p["lon"], p["lat"], asset) / 1000
        if best is None or d < best[0]:
            best = (d, p)
        if d <= radius_km:
            within.append(p["time"])
    out: dict[str, Any] = {"engine": ENGINE, "sid": storm["sid"], "name": storm.get("name"), "season": storm.get("season"), "radius_km": radius_km}
    if best is None:
        return out | {"status": "no_track"}
    d, p = best
    out |= {"status": "ok", "closest_approach_km": round(d, 1), "closest_time": p["time"].isoformat(),
            "wind_at_closest_kt": None if p["wmo_wind_kt"] is None else round(p["wmo_wind_kt"], 1),
            "imd_category_at_closest": imd_category(p["wmo_wind_kt"]) if storm.get("basin") == "NI" else None,
            "hours_within_radius": len(within), "first_within": within[0].isoformat() if within else None,
            "last_within": within[-1].isoformat() if within else None}
    # wind-radius test at the nearest *observed* fix with radii
    fixes = [q for q in storm["points"] if any(q.get("R34", {}).get(k) for k in QUADS)]
    if fixes:
        rp = asset.representative_point()
        f = min(fixes, key=lambda q: abs((q["time"] - p["time"]).total_seconds()))
        brg = _bearing(f["lon"], f["lat"], rp.x, rp.y)
        quad = QUADS[int(brg // 90)]
        dist_km = geo001.distance_m(f["lon"], f["lat"], rp.x, rp.y) / 1000
        radii = {r: (f[r][quad] * NM / 1000 if f[r][quad] else None) for r in ("R34", "R50", "R64")}
        out["wind_radii_check"] = {"fix_time": f["time"].isoformat(), "quadrant": quad, "distance_km": round(dist_km, 1),
                                   "radii_km": {k: None if v is None else round(v, 1) for k, v in radii.items()},
                                   "inside": {k: (None if v is None else dist_km <= v) for k, v in radii.items()},
                                   "source_note": "Quadrant wind radii from USA agencies (JTWC/NHC) in IBTrACS; IMD does not supply radii in IBTrACS."}
    else:
        out["wind_radii_check"] = {"status": "not_available", "reason": "no wind-radius data in this track"}
    out["interpretation"] = "Historical best-track proximity. Exposure is not damage; local winds also depend on terrain and storm asymmetry."
    return out


def official_forecast(track: list[dict[str, Any]], agency: str, issued: datetime, product: str, uncertainty: Any = None) -> dict[str, Any]:
    """Wrap an agency-issued forecast track. Positions are stored as supplied; no smoothing or extension."""
    if not agency or not product:
        raise ValueError("official forecasts must name the issuing agency and product")
    return {"kind": "official_forecast", "agency": agency, "product": product, "issued": issued.isoformat(),
            "points": [{**p, "time": p["time"].isoformat() if isinstance(p["time"], datetime) else p["time"],
                        "lead_h": round(((p["time"] if isinstance(p["time"], datetime) else datetime.fromisoformat(p["time"])) - issued).total_seconds() / 3600, 1)}
                       for p in track],
            "uncertainty": uncertainty if uncertainty is not None else {"status": "not supplied by the issuing agency — none shown"},
            "statement": "Official forecast as issued. Voyed does not modify, extend or replace official warnings."}
