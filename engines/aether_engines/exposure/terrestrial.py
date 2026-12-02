"""AETHER-EXP-E01 — terrestrial environmental exposure engine (v0.1.0).

Associates gridded model output, forecasts, reanalysis and satellite detections with a registered asset geometry.
Pure computation: inputs are already-retrieved series (with provenance) so the engine is testable offline and the
API decides what to fetch.

Extended assets (lines, polygons) are sampled at several points (AETHER-GEO-001 `sample_points`); results report the
spatial maximum/minimum/mean across sampling points and which point drove the extreme. Sampling points that resolve
to the same model grid cell are de-duplicated — they carry no independent information.

Value kinds are never mixed silently: 'current' and 'past' use model analysis / past hours (kind model_output) or
reanalysis; 'forecast' uses forecast values only; direct observations (e.g. FIRMS detections) are reported separately.
No value is interpolated between grid cells; each sampling point takes its nearest grid cell's value (stated).
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from statistics import mean
from typing import Any

from shapely.geometry.base import BaseGeometry

from ..geospatial import geo001
from ..thresholds.thr001 import Point as TPoint
from ..thresholds.thr001 import SeriesInput

ENGINE = {"id": "AETHER-EXP-E01", "version": "0.1.0"}
PAST_KINDS = {"model_output", "reanalysis", "direct_observation", "satellite_derived"}
LIMITATIONS = [
    "Atmospheric values are numerical-model grid-cell values (analysis/past hours or forecasts), not station measurements; "
    "local effects (urban heat, terrain channelling, coastal breezes) below the grid resolution are not represented.",
    "Each sampling point takes the nearest model grid cell's value; no spatial interpolation is applied.",
    "FIRMS detections are satellite thermal anomalies (not confirmed fires); absence of detections can be due to cloud or overpass timing.",
    "Exposure describes environmental conditions at the asset; it is not a statement about damage, failure or safety.",
]


@dataclass
class SampleSeries:
    longitude: float
    latitude: float
    grid_longitude: float | None
    grid_latitude: float | None
    values: dict[str, list[tuple[datetime, float | None, str]]]   # variable → [(time, value, kind)]
    units: dict[str, str]
    source: str
    resolution: str = ""
    warnings: list[str] = field(default_factory=list)


def _grid_key(s: SampleSeries) -> tuple:
    if s.grid_latitude is None:
        return (round(s.latitude, 4), round(s.longitude, 4))
    return (round(s.grid_latitude, 4), round(s.grid_longitude, 4))


def dedupe_grid_cells(samples: Sequence[SampleSeries]) -> tuple[list[SampleSeries], int]:
    seen, out = set(), []
    for s in samples:
        k = _grid_key(s)
        if k not in seen:
            seen.add(k)
            out.append(s)
    return out, len(samples) - len(out)


def _stats(vals: list[float]) -> dict[str, float] | None:
    if not vals:
        return None
    return {"min": min(vals), "max": max(vals), "mean": mean(vals)}


def _variable_summary(var: str, samples: Sequence[SampleSeries], now: datetime) -> dict[str, Any]:
    unit = next((s.units.get(var) for s in samples if var in s.units), None)
    per_point, current_vals, past_all, fc_all = [], [], [], []
    missing_points = 0
    total_vals = missing_vals = 0
    for i, s in enumerate(samples):
        series = s.values.get(var) or []
        if not series:
            missing_points += 1
            continue
        total_vals += len(series)
        missing_vals += sum(1 for _, v, _ in series if v is None)
        past = [(t, v) for t, v, k in series if k in PAST_KINDS and v is not None and t <= now]
        fc = [(t, v) for t, v, k in series if k == "forecast" and v is not None]
        cur = past[-1] if past else None
        if cur:
            current_vals.append((cur[1], i, cur[0]))
        past_all += [(v, i, t) for t, v in past]
        fc_all += [(v, i, t) for t, v in fc]
        per_point.append({"point": i, "current": cur[1] if cur else None, "current_time": cur[0].isoformat() if cur else None,
                          "past_max": max((v for _, v in past), default=None), "forecast_max": max((v for _, v in fc), default=None),
                          "forecast_min": min((v for _, v in fc), default=None)})

    def ext(rows, fn):
        if not rows:
            return None
        v, i, t = fn(rows, key=lambda r: r[0])
        return {"value": v, "point": i, "time": t.isoformat()}

    out = {"variable": var, "unit": unit, "points_with_data": len(samples) - missing_points, "points_total": len(samples),
           "missing_value_pct": round(100 * missing_vals / total_vals, 2) if total_vals else None,
           "current": {"spatial": _stats([v for v, _, _ in current_vals]),
                       "valid_time": max((t for _, _, t in current_vals), default=None),
                       "kind": "model_output (latest analysis/past hour)"} if current_vals else None,
           "past": {"max": ext(past_all, max), "min": ext(past_all, min), "mean": mean(v for v, _, _ in past_all) if past_all else None,
                    "n": len(past_all)} if past_all else None,
           "forecast": {"max": ext(fc_all, max), "min": ext(fc_all, min),
                        "lead_time_of_max_h": round((max(fc_all, key=lambda r: r[0])[2] - now).total_seconds() / 3600, 1) if fc_all else None,
                        "horizon_end": max(t for _, _, t in fc_all).isoformat() if fc_all else None,
                        "kind": "forecast"} if fc_all else None,
           "per_point": per_point}
    if out["current"] and out["current"]["valid_time"]:
        out["current"]["valid_time"] = out["current"]["valid_time"].isoformat()
    return out


def worst_case_series(var: str, samples: Sequence[SampleSeries], how: str, max_age_hours: float | None = 6.0) -> SeriesInput:
    """Collapse sampling points into one series per timestamp (max for 'above' limits, min for 'below') for THR-001,
    keeping the kind of each value. This is the spatially worst-case exposure across the asset."""
    by_t: dict[tuple[datetime, str], list[float]] = {}
    unit, source = "", ""
    for s in samples:
        unit = s.units.get(var, unit)
        source = s.source or source
        for t, v, k in s.values.get(var) or []:
            if v is not None:
                by_t.setdefault((t, k), []).append(v)
    agg = max if how == "max" else min
    pts = [TPoint(t, agg(vs), k) for (t, k), vs in sorted(by_t.items())]
    return SeriesInput(var, unit, pts, source=source, max_age_hours=max_age_hours)


# ----------------------------------------------------------------------------- historical climate
def historical_summary(var: str, daily: list[tuple[datetime, float | None]], unit: str, source: str,
                       exceed_above: float | None = None) -> dict[str, Any]:
    """Statistics of a historical daily series (e.g. NASA POWER/ERA5): extremes, percentiles, exceedance days, trend."""
    from ..atmospheric import stats
    vals = [(t, v) for t, v in daily if v is not None]
    if not vals:
        return {"variable": var, "note": "no historical values"}
    xs = sorted(v for _, v in vals)

    def pct(p):
        k = (len(xs) - 1) * p
        lo, hi = math.floor(k), math.ceil(k)
        return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)
    years = sorted({t.year for t, _ in vals})
    out = {"variable": var, "unit": unit, "source": source, "period": [vals[0][0].date().isoformat(), vals[-1][0].date().isoformat()],
           "n_days": len(vals), "max": {"value": max(vals, key=lambda r: r[1])[1], "date": max(vals, key=lambda r: r[1])[0].date().isoformat()},
           "min": {"value": min(vals, key=lambda r: r[1])[1], "date": min(vals, key=lambda r: r[1])[0].date().isoformat()},
           "mean": mean(xs), "p95": pct(0.95), "p99": pct(0.99), "missing_days": sum(1 for _, v in daily if v is None)}
    if exceed_above is not None:
        out["days_above"] = {"limit": exceed_above, "days": sum(1 for _, v in vals if v > exceed_above)}
    if len(years) >= 10:
        annual = {}
        for t, v in vals:
            annual.setdefault(t.year, []).append(v)
        from datetime import date as _date
        series = [(y, mean(a)) for y, a in sorted(annual.items()) if len(a) >= 330]
        if len(series) >= 10:
            tr = stats.trend([_date(y, 7, 1) for y, _ in series], [m for _, m in series])
            out["trend"] = {"theil_sen_per_decade": tr.get("slope_per_decade"), "ci95": tr.get("slope_ci95"), "kendall_p": tr.get("p_value"),
                            "years": len(series), "method": "Theil–Sen on annual means (≥ 330 days/yr); Kendall tau test"}
        else:
            out["trend"] = {"note": f"only {len(series)} complete year(s); trend requires ≥ 10"}
    else:
        out["trend"] = {"note": f"only {len(years)} year(s) of data; trend requires ≥ 10 complete years"}
    return out


# ----------------------------------------------------------------------------- airport wind components
def runway_wind_components(speed_ms: float, direction_from_deg: float, runway_true_heading_deg: float) -> dict[str, float]:
    """Headwind (+) / tailwind (−) and crosswind components for a runway direction.
    Wind direction is meteorological (direction the wind blows FROM, degrees true); runway heading is the TRUE heading
    of the direction of travel. Crosswind positive = from the right."""
    if speed_ms < 0:
        raise ValueError("wind speed must be ≥ 0")
    ang = math.radians((direction_from_deg - runway_true_heading_deg + 540) % 360 - 180)
    return {"headwind_ms": speed_ms * math.cos(ang), "crosswind_ms": speed_ms * math.sin(ang),
            "relative_angle_deg": math.degrees(ang)}


def runway_crosswind_summary(runways: list[dict], speed: list[tuple[datetime, float | None, str]],
                             direction: list[tuple[datetime, float | None, str]], gusts: list[tuple[datetime, float | None, str]] | None = None) -> list[dict]:
    """Illustrative per-runway-direction component extremes over a series. Not an operational assessment."""
    d_by = {(t, k): v for t, v, k in direction if v is not None}
    g_by = {(t, k): v for t, v, k in (gusts or []) if v is not None}
    out = []
    for rw in runways:
        for hd in (rw["true_heading_deg"], (rw["true_heading_deg"] + 180) % 360):
            maxx = {"crosswind": None, "tailwind": None, "gust_crosswind": None}
            for t, v, k in speed:
                if v is None or (t, k) not in d_by:
                    continue
                c = runway_wind_components(v, d_by[(t, k)], hd)
                cw, tw = abs(c["crosswind_ms"]), max(0.0, -c["headwind_ms"])
                if maxx["crosswind"] is None or cw > maxx["crosswind"]["value"]:
                    maxx["crosswind"] = {"value": round(cw, 2), "time": t.isoformat(), "kind": k}
                if maxx["tailwind"] is None or tw > maxx["tailwind"]["value"]:
                    maxx["tailwind"] = {"value": round(tw, 2), "time": t.isoformat(), "kind": k}
                if (t, k) in g_by:
                    gc = abs(runway_wind_components(g_by[(t, k)], d_by[(t, k)], hd)["crosswind_ms"])
                    if maxx["gust_crosswind"] is None or gc > maxx["gust_crosswind"]["value"]:
                        maxx["gust_crosswind"] = {"value": round(gc, 2), "time": t.isoformat(), "kind": k}
            out.append({"runway": rw.get("designator"), "direction_true_deg": hd, **maxx})
    return out


# ----------------------------------------------------------------------------- main assessment
def assess(asset: dict[str, Any], geometry: BaseGeometry, samples: Sequence[SampleSeries], variables: Sequence[str],
           sampling: str, fires: Sequence[tuple[float, float, dict]] | None = None, fire_radius_m: float = 25_000,
           fire_source: str | None = None, hazards: Sequence[dict] | None = None, now: datetime | None = None,
           history: dict[str, dict] | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    uniq, dup = dedupe_grid_cells(samples)
    out: dict[str, Any] = {
        "engine": ENGINE, "assessed_at": now.isoformat(), "asset": {"id": asset.get("id"), "name": asset.get("name"), "category": asset.get("category")},
        "geometry": geo001.measure(geometry), "sampling": {"description": sampling, "points_requested": len(samples),
                                                          "distinct_grid_cells": len(uniq), "duplicates_removed": dup,
                                                          "points": [{"longitude": s.longitude, "latitude": s.latitude, "grid_longitude": s.grid_longitude,
                                                                      "grid_latitude": s.grid_latitude} for s in uniq]},
        "variables": {}, "sources": sorted({s.source for s in samples if s.source}), "resolution": sorted({s.resolution for s in samples if s.resolution}),
        "warnings": sorted({w for s in samples for w in s.warnings}), "limitations": list(LIMITATIONS),
    }
    missing = []
    for var in variables:
        if var == "fire_proximity":
            continue
        summ = _variable_summary(var, uniq, now)
        if summ["points_with_data"] == 0:
            missing.append(var)
        out["variables"][var] = summ
    out["missing_variables"] = missing
    if fires is not None:
        near = geo001.proximity(geometry, list(fires), fire_radius_m)
        out["fire_proximity"] = {"radius_m": fire_radius_m, "detections_within_radius": len(near),
                                 "nearest_distance_m": near[0]["distance_m"] if near else None, "nearest": near[:10],
                                 "source": fire_source, "kind": "satellite_derived (thermal anomaly)"}
    elif "fire_proximity" in variables:
        out["fire_proximity"] = {"note": "fire detections not available (FIRMS key not configured or source unreachable)"}
        missing.append("fire_proximity")
    if hazards:
        out["hazard_overlap"] = []
        for h in hazards:
            hg = geo001.parse_geometry(h["geometry"])
            ov = geo001.overlap(geometry, hg)
            ov["distance_m"] = 0.0 if ov["intersects"] else round(min(geo001.distance_to_geometry_m(x, y, hg) for x, y in geo001.sample_points(geometry, 2_000, 50)), 1)
            out["hazard_overlap"].append({"hazard_id": h.get("id"), "hazard_type": h.get("type"), "source": h.get("source"), **ov})
    if history:
        out["historical"] = history
    out["data_quality"] = {"variables_requested": len([v for v in variables if v != "fire_proximity"]),
                           "variables_with_data": len([v for v in out["variables"].values() if v["points_with_data"]]),
                           "max_missing_value_pct": max((v["missing_value_pct"] or 0 for v in out["variables"].values()), default=None)}
    return out
