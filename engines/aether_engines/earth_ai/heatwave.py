"""AETHER-HTW-001 — extreme temperature and heatwave analysis.

Definitions implemented
  * IMD (India Meteorological Department) heat-wave criteria for a station (IMD FAQ / Weather Services):
      considered only when Tmax ≥ 40 °C (plains), ≥ 37 °C (coastal), ≥ 30 °C (hills);
      departure-based: heat wave 4.5–6.4 °C above normal, severe > 6.4 °C;
      absolute (plains): heat wave Tmax ≥ 45 °C, severe ≥ 47 °C;
      coastal: departure ≥ 4.5 °C with Tmax ≥ 37 °C.
    IMD *declares* a heat wave when criteria hold at ≥ 2 stations of a meteorological sub-division on ≥ 2
    consecutive days; this module evaluates a single location and reports the ≥ 2-day persistence only.
  * Percentile definition (Perkins & Alexander 2013, *J. Climate* 26): ≥ 3 consecutive days with Tmax above
    the calendar-day 90th percentile of a reference period (15-day centred window).
  * Heat index: US NWS Rothfusz (1990) regression with NWS adjustments; Steadman simple formula below 80 °F.
  * Wet-bulb temperature: Stull (2011, *J. Appl. Meteor. Climatol.* 50) — valid for RH 5–99 %, T −20…50 °C.
A universal threshold is never applied; the region type must be stated (plains / coastal / hills / other).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any

import numpy as np

ENGINE = {"id": "AETHER-HTW-001", "version": "0.1.0"}
IMD = {"plains": {"min_tmax": 40.0, "abs_hw": 45.0, "abs_severe": 47.0},
       "coastal": {"min_tmax": 37.0, "abs_hw": None, "abs_severe": None},
       "hills": {"min_tmax": 30.0, "abs_hw": None, "abs_severe": None}}
ASSET_RELEVANCE = ("solar_farm", "thermal_power_station", "substation", "data_centre", "railway_line", "industrial_facility", "agricultural_facility")


def heat_index_c(t_c: float, rh: float) -> float:
    t = t_c * 9 / 5 + 32
    simple = 0.5 * (t + 61.0 + (t - 68.0) * 1.2 + rh * 0.094)
    if (simple + t) / 2 < 80:
        hi = simple
    else:
        hi = (-42.379 + 2.04901523 * t + 10.14333127 * rh - 0.22475541 * t * rh - 6.83783e-3 * t * t - 5.481717e-2 * rh * rh
              + 1.22874e-3 * t * t * rh + 8.5282e-4 * t * rh * rh - 1.99e-6 * t * t * rh * rh)
        if rh < 13 and 80 <= t <= 112:
            hi -= ((13 - rh) / 4) * math.sqrt((17 - abs(t - 95)) / 17)
        elif rh > 85 and 80 <= t <= 87:
            hi += ((rh - 85) / 10) * ((87 - t) / 5)
    return (hi - 32) * 5 / 9


def wet_bulb_stull_c(t_c: float, rh: float) -> dict[str, Any]:
    tw = (t_c * math.atan(0.151977 * math.sqrt(rh + 8.313659)) + math.atan(t_c + rh) - math.atan(rh - 1.676331)
          + 0.00391838 * rh ** 1.5 * math.atan(0.023101 * rh) - 4.686035)
    return {"value_c": tw, "within_validity": 5 <= rh <= 99 and -20 <= t_c <= 50, "method": "Stull (2011)", "typical_error_c": "−1 to +0.65 within validity range"}


def imd_classify(tmax: float, normal: float | None, region: str) -> dict[str, Any]:
    if region not in IMD:
        return {"status": "not_applicable", "reason": f"IMD criteria implemented for {list(IMD)}; region '{region}' needs its own definition"}
    c = IMD[region]
    if tmax < c["min_tmax"]:
        return {"status": "ok", "class": "none", "reason": f"Tmax below the {c['min_tmax']} °C minimum for {region}"}
    dep = None if normal is None else tmax - normal
    cls = "none"
    basis = []
    if c["abs_severe"] is not None and tmax >= c["abs_severe"]:
        cls, basis = "severe_heat_wave", [f"Tmax ≥ {c['abs_severe']} °C"]
    elif c["abs_hw"] is not None and tmax >= c["abs_hw"]:
        cls, basis = "heat_wave", [f"Tmax ≥ {c['abs_hw']} °C"]
    if dep is not None:
        if dep > 6.4:
            cls, basis = "severe_heat_wave", basis + [f"departure {dep:.1f} °C > 6.4 °C"]
        elif dep >= 4.5 and cls == "none":
            cls, basis = "heat_wave", basis + [f"departure {dep:.1f} °C ≥ 4.5 °C"]
    elif cls == "none":
        return {"status": "insufficient_information", "reason": "no climatological normal available for the departure criterion"}
    return {"status": "ok", "class": cls, "departure_c": dep, "basis": basis}


def calendar_percentile(history: Sequence[tuple[date, float | None]], target: date, q: float = 90, window: int = 7) -> dict[str, Any]:
    vals, years = [], set()
    for d, v in history:
        if v is None:
            continue
        diff = abs((d.timetuple().tm_yday - target.timetuple().tm_yday + 183) % 366 - 183)
        if diff <= window:
            vals.append(v)
            years.add(d.year)
    if len(years) < 20:
        return {"value": None, "reason": f"reference spans {len(years)} years; ≥ 20 required"}
    return {"value": float(np.percentile(vals, q)), "n": len(vals), "years": len(years)}


def analyse(daily: Sequence[tuple[date, float | None]], history: Sequence[tuple[date, float | None]], region: str,
            rh_mean: dict[date, float] | None = None, forecast_from: date | None = None, normal_source: str = "model reanalysis") -> dict[str, Any]:
    """daily: Tmax series (observed and/or forecast); history: ≥ 20-year Tmax reference. Days on/after
    ``forecast_from`` are labelled forecast with lead days."""
    days, events, cur = [], [], []
    for d, t in daily:
        if t is None:
            days.append({"date": d.isoformat(), "tmax_c": None, "status": "missing"})
            cur = _close(cur, events)
            continue
        hist = [v for dd, v in history if v is not None and abs((dd.timetuple().tm_yday - d.timetuple().tm_yday + 183) % 366 - 183) <= 7]
        normal = float(np.mean(hist)) if len(hist) >= 15 * 20 else None
        imd = imd_classify(t, normal, region)
        p90 = calendar_percentile(history, d)
        e: dict[str, Any] = {"date": d.isoformat(), "tmax_c": round(t, 1), "normal_c": None if normal is None else round(normal, 1), "imd": imd,
                             "p90_c": None if p90["value"] is None else round(p90["value"], 1),
                             "above_p90": None if p90["value"] is None else t > p90["value"],
                             "kind": "forecast" if forecast_from and d >= forecast_from else "observed_or_analysis"}
        if forecast_from and d >= forecast_from:
            e["lead_days"] = (d - forecast_from).days
        if rh_mean and d in rh_mean:
            e["heat_index_c_at_tmax"] = round(heat_index_c(t, rh_mean[d]), 1)
            wb = wet_bulb_stull_c(t, rh_mean[d])
            e["wet_bulb_c_at_tmax"] = round(wb["value_c"], 1) if wb["within_validity"] else None
            e["note"] = "Heat index and wet-bulb use daily-mean RH with Tmax: an approximation that overstates coincident humidity."
        days.append(e)
        if e["above_p90"]:
            cur.append(e)
        else:
            cur = _close(cur, events)
    _close(cur, events)
    imd_runs = _imd_runs(days)
    return {"engine": ENGINE, "region": region, "days": days, "percentile_events": events, "imd_runs": imd_runs,
            "normal_source": normal_source,
            "limitations": ["Normals are computed from the supplied reference series (model reanalysis unless station data are supplied); IMD uses station normals.",
                            "IMD declaration requires ≥ 2 stations in a sub-division; a single point is evaluated here.",
                            "Exposure of assets to heat does not imply equipment failure; no failure probabilities are produced."]}


def _close(cur: list, events: list) -> list:
    if len(cur) >= 3:
        events.append({"start": cur[0]["date"], "end": cur[-1]["date"], "days": len(cur), "peak_tmax_c": max(x["tmax_c"] for x in cur),
                       "definition": "≥ 3 consecutive days above calendar-day 90th percentile (Perkins & Alexander 2013)"})
    return []


def _imd_runs(days: list[dict]) -> list[dict]:
    runs, cur = [], []
    for d in days:
        if d.get("imd", {}).get("class") in ("heat_wave", "severe_heat_wave"):
            if cur and date.fromisoformat(d["date"]) - date.fromisoformat(cur[-1]["date"]) != timedelta(days=1):
                cur = _flush(cur, runs)
            cur.append(d)
        else:
            cur = _flush(cur, runs)
    _flush(cur, runs)
    return runs


def _flush(cur: list, runs: list) -> list:
    if len(cur) >= 2:
        runs.append({"start": cur[0]["date"], "end": cur[-1]["date"], "days": len(cur),
                     "max_class": "severe_heat_wave" if any(x["imd"]["class"] == "severe_heat_wave" for x in cur) else "heat_wave",
                     "note": "IMD criteria met at this location on ≥ 2 consecutive days (single-location indicator, not an IMD declaration)"})
    return []
