"""AETHER-ENV-001 — initial environmental intelligence engine (daily point series).

Flags conditions *requiring further investigation*. A statistical anomaly is not declared a hazard, and no
confidence percentages are produced. Each detection carries its method, threshold, supporting values,
sources, data quality and limitations.

Methods (all deterministic, CPU-only):
  extreme_heat           Tmax above the seasonal 90th percentile (±7-day window of a ≥10-year reference) on ≥3
                         consecutive days (CTX90pct-style; Perkins & Alexander 2013). Separately reports whether IMD's
                         plains heat-wave criteria are met (Tmax ≥ 40 °C and departure from normal ≥ 4.5 °C, or Tmax ≥ 45 °C).
  heavy_precipitation    IMD 24-h categories: heavy 64.5–115.5 mm, very heavy 115.6–204.4 mm, extremely heavy ≥ 204.5 mm;
                         plus the reference 95th percentile of wet days (≥ 1 mm).
  strong_wind            Daily maximum ≥ 13.9 m/s (Beaufort 7, near gale) or ≥ 17.2 m/s (Beaufort 8, gale); plus seasonal p99.
  abnormal_pressure      |standardized seasonal anomaly| ≥ 2.5 of daily surface / MSL pressure.
  thermal_anomaly        Satellite active-fire detections (FIRMS) in the area/period, if supplied.
  trend                  Theil–Sen slope of annual means (≥ 10 years).
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any

import numpy as np

from . import stats

ENGINE_ID, ENGINE_VERSION = "AETHER-ENV-001", "0.2.0"
MIN_REFERENCE_YEARS = 10
IMD_HEAVY = ((204.5, "extremely heavy"), (115.6, "very heavy"), (64.5, "heavy"))
Daily = Sequence[tuple[date, float | None]]


def _event(event_type: str, loc: dict, start: date, end: date, method: str, threshold: dict, measurements: dict,
           sources: list[str], quality: dict, limitations: list[str], level: str | None = None) -> dict[str, Any]:
    h = hashlib.sha1(f"{ENGINE_ID}|{event_type}|{loc}|{start}|{level}".encode(), usedforsecurity=False).hexdigest()[:10]
    return {"event_id": f"ENV-{start:%Y%m%d}-{event_type}-{h}", "engine": ENGINE_ID, "engine_version": ENGINE_VERSION,
            "event_type": event_type, "level": level, "location": loc, "observation_period": {"start": start.isoformat(), "end": end.isoformat()},
            "detection_methodology": method, "threshold": threshold, "supporting_measurements": measurements, "source_datasets": sources,
            "data_quality": quality, "scientific_limitations": limitations, "interpretation": "Condition flagged for further investigation; not a confirmed hazard."}


def _quality(series: Daily, history: Daily, exclude: set[int]) -> dict:
    d = stats.describe([v for _, v in series])
    return {"analysis_missing_pct": d["missing_pct"], "analysis_days": d["n"], "reference_years": stats.reference_years(history, exclude)}


def _consecutive(flags: list[tuple[date, bool]], min_len: int) -> list[list[date]]:
    runs, cur = [], []
    for d, f in flags:
        if f and (not cur or d - cur[-1] == timedelta(days=1)):
            cur.append(d)
        else:
            if len(cur) >= min_len:
                runs.append(cur)
            cur = [d] if f else []
    if len(cur) >= min_len:
        runs.append(cur)
    return runs


def detect_extreme_heat(tmax: Daily, history: Daily, loc: dict, sources: list[str], india_plains: bool = False) -> list[dict]:
    excl = {d.year for d, _ in tmax}
    q = _quality(tmax, history, excl)
    if q["reference_years"] < MIN_REFERENCE_YEARS:
        return [_abstain("extreme_heat", loc, tmax, q, sources)]
    flags, info = [], {}
    for d, v in tmax:
        if v is None:
            flags.append((d, False))
            continue
        ref = stats.seasonal_reference(history, d, 7, excl)
        p90, normal = float(np.percentile(ref, 90)), float(ref.mean())
        info[d] = {"tmax_degC": v, "p90_degC": round(p90, 2), "normal_degC": round(normal, 2), "departure_degC": round(v - normal, 2)}
        flags.append((d, v > p90))
    out = []
    for run in _consecutive(flags, 3):
        days = [info[d] for d in run]
        peak = max(days, key=lambda x: x["tmax_degC"])
        imd = [d for d in run if info[d]["tmax_degC"] >= 45 or (info[d]["tmax_degC"] >= 40 and info[d]["departure_degC"] >= 4.5)]
        meas = {"days": len(run), "peak_tmax_degC": peak["tmax_degC"], "peak_departure_degC": peak["departure_degC"], "daily": {d.isoformat(): info[d] for d in run}}
        if india_plains:
            meas["imd_plains_criterion_days"] = [d.isoformat() for d in imd]
        out.append(_event("extreme_heat", loc, run[0], run[-1],
                          "Tmax > seasonal 90th percentile (±7-day window, reference years excluding analysis year) for ≥3 consecutive days",
                          {"percentile": 90, "window_days": 7, "min_consecutive_days": 3,
                           **({"imd_plains": "Tmax ≥ 40 °C and departure ≥ 4.5 °C, or Tmax ≥ 45 °C"} if india_plains else {})},
                          meas, sources, q,
                          ["Grid-cell reanalysis/model temperature can differ from station values by several °C (urban heat, elevation).",
                           "Percentile thresholds describe rarity, not physiological or infrastructure impact."]))
    return out


def detect_heavy_precipitation(precip: Daily, history: Daily, loc: dict, sources: list[str]) -> list[dict]:
    excl = {d.year for d, _ in precip}
    q = _quality(precip, history, excl)
    wet = np.array([v for d, v in history if v is not None and v >= 1.0 and d.year not in excl])
    p95 = float(np.percentile(wet, 95)) if wet.size >= 100 else None
    out = []
    for d, v in precip:
        if v is None:
            continue
        cat = next((label for th, label in IMD_HEAVY if v >= th), None)
        above_p95 = p95 is not None and v > p95
        if cat or above_p95:
            out.append(_event("heavy_precipitation", loc, d, d, "IMD 24-hour rainfall categories; reference wet-day 95th percentile",
                              {"imd_heavy_mm": 64.5, "imd_very_heavy_mm": 115.6, "imd_extremely_heavy_mm": 204.5, "wet_day_p95_mm": p95},
                              {"precipitation_mm": v, "imd_category": cat, "above_wet_day_p95": above_p95}, sources, q,
                              ["Gridded precipitation underestimates local extremes; IMD categories are defined for station 24-h totals (03 UTC–03 UTC), "
                               "while these totals are UTC calendar days."], level=cat or "above wet-day p95"))
    return out


def detect_strong_wind(wind_max: Daily, history: Daily, loc: dict, sources: list[str]) -> list[dict]:
    excl = {d.year for d, _ in wind_max}
    q = _quality(wind_max, history, excl)
    out = []
    for d, v in wind_max:
        if v is None:
            continue
        ref = stats.seasonal_reference(history, d, 7, excl)
        p99 = float(np.percentile(ref, 99)) if ref.size >= 30 else None
        level = "gale (≥17.2 m/s)" if v >= 17.2 else "near gale (≥13.9 m/s)" if v >= 13.9 else None
        if level or (p99 is not None and v > p99):
            out.append(_event("strong_wind", loc, d, d, "Beaufort thresholds on daily maximum 10-m wind; seasonal 99th percentile",
                              {"near_gale_m_s": 13.9, "gale_m_s": 17.2, "seasonal_p99_m_s": p99}, {"wind_max_m_s": v}, sources, q,
                              ["Daily maximum of hourly-mean wind, not gusts; gusts can be 1.3–1.6× higher."], level=level or "above seasonal p99"))
    return out


def detect_abnormal_pressure(pressure: Daily, history: Daily, loc: dict, sources: list[str], threshold: float = 2.5) -> list[dict]:
    excl = {d.year for d, _ in pressure}
    q = _quality(pressure, history, excl)
    if q["reference_years"] < MIN_REFERENCE_YEARS:
        return [_abstain("abnormal_pressure", loc, pressure, q, sources)]
    out = []
    for d, v in pressure:
        if v is None:
            continue
        ref = stats.seasonal_reference(history, d, 7, excl)
        z = stats.standardized_anomaly(v, ref)
        if z is not None and abs(z) >= threshold:
            out.append(_event("abnormal_pressure", loc, d, d, "Standardized seasonal anomaly of daily pressure",
                              {"abs_z": threshold, "window_days": 7}, {"pressure_hPa": v, "z": round(z, 2), "reference_mean_hPa": round(float(ref.mean()), 2)},
                              sources, q, ["Pressure anomalies indicate synoptic systems; they are not hazards by themselves."],
                              level="low" if z < 0 else "high"))
    return out


def summarise_fires(detections: list[dict], loc: dict, start: date, end: date, sources: list[str]) -> list[dict]:
    if not detections:
        return []
    frp = [x["frp_MW"] for x in detections if x.get("frp_MW") is not None]
    return [_event("thermal_anomaly", loc, start, end, "Count of satellite active-fire/thermal-anomaly detections (FIRMS)", {"min_detections": 1},
                   {"detections": len(detections), "total_frp_MW": round(sum(frp), 1) if frp else None,
                    "max_frp_MW": max(frp) if frp else None}, sources, {"detections_without_frp": len(detections) - len(frp)},
                   ["Thermal anomalies include non-fire heat sources (industry, flares); cloud cover hides fires."])]


def _abstain(event_type: str, loc: dict, series: Daily, q: dict, sources: list[str]) -> dict:
    s = series[0][0] if series else date.today()
    e = series[-1][0] if series else s
    return {"event_type": event_type, "status": "insufficient_reference", "location": loc,
            "observation_period": {"start": s.isoformat(), "end": e.isoformat()}, "data_quality": q, "source_datasets": sources,
            "message": f"At least {MIN_REFERENCE_YEARS} reference years are required; {q['reference_years']} available. No determination made."}


def annual_trend(history: Daily, variable: str) -> dict:
    by_year: dict[int, list[float]] = {}
    for d, v in history:
        if v is not None:
            by_year.setdefault(d.year, []).append(v)
    full = {y: float(np.mean(v)) for y, v in by_year.items() if len(v) >= 330}  # ≥90% complete years only
    years = sorted(full)
    return {"variable": variable, "years_used": len(years), **stats.trend([date(y, 7, 1) for y in years], [full[y] for y in years], per="decade")}


def analyse(location: dict, analysis: dict[str, Daily], history: dict[str, Daily], sources: list[str],
            fires: list[dict] | None = None, india_plains: bool = False) -> dict[str, Any]:
    """analysis/history: variable -> [(date, value)] daily series (same source, same units)."""
    det: list[dict] = []
    if "air_temperature_2m_max" in analysis:
        det += detect_extreme_heat(analysis["air_temperature_2m_max"], history.get("air_temperature_2m_max", []), location, sources, india_plains)
    if "precipitation" in analysis:
        det += detect_heavy_precipitation(analysis["precipitation"], history.get("precipitation", []), location, sources)
    for wv in ("wind_speed_10m_max", "wind_gusts_10m"):
        if wv in analysis:
            det += detect_strong_wind(analysis[wv], history.get(wv, []), location, sources)
            break
    for pv in ("surface_pressure", "pressure_msl"):
        if pv in analysis:
            det += detect_abnormal_pressure(analysis[pv], history.get(pv, []), location, sources)
            break
    if fires is not None:
        any_series = next(iter(analysis.values()), [])
        if any_series:
            det += summarise_fires(fires, location, any_series[0][0], any_series[-1][0], ["nasa-firms"])
    summaries = {v: stats.describe([x for _, x in s]) for v, s in analysis.items()}
    trends = {v: annual_trend(h, v) for v, h in history.items() if v in ("air_temperature_2m", "air_temperature_2m_max", "precipitation")}
    return {"engine": ENGINE_ID, "version": ENGINE_VERSION, "location": location, "statistics": summaries, "trends": trends,
            "detections": [d for d in det if d.get("status") != "insufficient_reference"],
            "abstentions": [d for d in det if d.get("status") == "insufficient_reference"],
            "notes": ["Detections are conditions requiring further investigation, not confirmed hazards.",
                      "No confidence percentages are produced; thresholds and supporting values are listed for each detection."]}
