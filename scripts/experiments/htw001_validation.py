#!/usr/bin/env python
"""AETHER-HTW-001 heatwave DETECTION validation against heat-wave spells documented by the India Meteorological
Department (IMD) in its 2024 press releases.

What is compared
  Engine: heatwave.analyse() applied to station Tmax derived from NOAA ISD-Lite hourly observations, with station
          normals computed from the same station's 1991–2020 ISD-Lite record (≥ 20 years required by the engine).
  Reference: sub-division heat-wave spells stated as *observed* ("have been prevailing … since …") in IMD press
          releases (REFERENCE below — dates and URLs). Forecast/warning statements are NOT used as reference.

What this is NOT
  * Not forecasting skill (no forecasts are evaluated).
  * Not fully independent: IMD's declarations rest on IMD station observations, and ISD-Lite carries the SYNOP/METAR
    reports of some of the same stations. The comparison tests whether the engine's implementation of the IMD
    criteria, applied to one station, reproduces IMD's sub-division declarations — not an independent measurement.
  * Hourly maxima underestimate the true daily maximum (thermometer Tmax); departures are therefore conservative.
  * IMD uses its own station normals; ISD-Lite 1991–2020 normals differ (period and data gaps).
  * IMD declares a sub-division heat wave when ≥ 2 stations meet the criteria; one station may legitimately miss it.
  * The reference lists only spells documented in the cited releases: a detection outside them is reported as
    "unreferenced", not proven false.

Usage: python scripts/experiments/htw001_validation.py
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engines"), str(Path(__file__).parent)]

import _plots as plots  # noqa: E402
from aether_engines.earth_ai import heatwave as htw  # noqa: E402
from aether_engines.earth_ai.experiments import Experiment, peak_rss_mb  # noqa: E402
from aether_ingest import research_datasets as rd  # noqa: E402

PR = "https://mausam.imd.gov.in/Forecast/marquee_data/Press%20Release%20{}.pdf"
IPR = "https://internal.imd.gov.in/press_release/{}.pdf"
# Observed spells by IMD meteorological sub-division (inclusive dates). "end" is the last date the cited release confirms
# as observed; spells may have continued beyond it.
REFERENCE = [
    {"subdivision": "Haryana-Chandigarh-Delhi", "start": "2024-05-17", "end": "2024-05-28", "sources": [PR.format("29-05-2024")]},
    {"subdivision": "East Rajasthan", "start": "2024-05-17", "end": "2024-05-28", "sources": [PR.format("29-05-2024")],
     "note": "release states Rajasthan (both sub-divisions)"},
    {"subdivision": "West Rajasthan", "start": "2024-05-08", "end": "2024-05-08", "sources": [IPR.format("20240509_pr_2988")]},
    {"subdivision": "West Rajasthan", "start": "2024-05-17", "end": "2024-05-28", "sources": [PR.format("29-05-2024")]},
    {"subdivision": "Gujarat Region", "start": "2024-05-15", "end": "2024-05-27", "sources": [PR.format("19-05-2024"), IPR.format("20240528_pr_3025")]},
    {"subdivision": "West Madhya Pradesh", "start": "2024-05-18", "end": "2024-05-27", "sources": [IPR.format("20240528_pr_3025")]},
    {"subdivision": "West Uttar Pradesh", "start": "2024-05-18", "end": "2024-05-27", "sources": [IPR.format("20240528_pr_3025")]},
    {"subdivision": "Odisha", "start": "2024-04-15", "end": "2024-05-02", "sources": [PR.format("03-05-2024")]},
    {"subdivision": "Gangetic West Bengal", "start": "2024-04-17", "end": "2024-05-02", "sources": [PR.format("03-05-2024")]},
    {"subdivision": "Bihar", "start": "2024-04-26", "end": "2024-05-02", "sources": [PR.format("03-05-2024")]},
]
STATIONS = {"VIDP": "Haryana-Chandigarh-Delhi", "VIJP": "East Rajasthan", "VIJO": "West Rajasthan", "VIBK": "West Rajasthan",
            "VAAH": "Gujarat Region", "VABP": "West Madhya Pradesh", "VIAG": "West Uttar Pradesh", "VEBS": "Odisha",
            "VECC": "Gangetic West Bengal", "VEPT": "Bihar"}
SEASON = (date(2024, 4, 1), date(2024, 6, 15))
NORMALS = (1991, 2020)
MIN_HOURS, AFTERNOON_UTC = 6, range(6, 13)          # ≥ 6 hourly reports including ≥ 1 between 06 and 12 UTC (11:30–17:30 IST)


def daily_tmax(records: list[dict]) -> dict[date, float]:
    by_day: dict[date, list[tuple[int, float]]] = defaultdict(list)
    for r in records:
        if r["air_temperature_c"] is None:
            continue
        t = r["time"]
        by_day[t.date()].append((t.hour, r["air_temperature_c"]))   # UTC day ≈ IST day for afternoon maxima
    out = {}
    for d, v in by_day.items():
        if len(v) >= MIN_HOURS and any(h in AFTERNOON_UTC for h, _ in v):
            out[d] = max(x for _, x in v)
    return out


def collect(icao: str, exp: Experiment) -> dict:
    st = rd.isd_station(icao)
    hist, season = {}, {}
    for y in list(range(NORMALS[0], NORMALS[1] + 1)) + [SEASON[0].year]:
        recs = rd.isd_lite(st["usaf"], st["wban"], y)
        (season if y == SEASON[0].year else hist).update(daily_tmax(recs))
    years = len({d.year for d in hist})
    exp.log(f"{icao}: normals {len(hist)} days over {years} years; season {sum(1 for d in season if SEASON[0] <= d <= SEASON[1])} days")
    return {"station": st, "history": hist, "season": season, "normal_years": years}


def spells_for(subdivision: str) -> list[dict]:
    return [s | {"start_d": date.fromisoformat(s["start"]), "end_d": date.fromisoformat(s["end"])} for s in REFERENCE if s["subdivision"] == subdivision]


def evaluate_station(icao: str, d: dict) -> dict:
    sub = STATIONS[icao]
    daily, cur = [], SEASON[0]
    while cur <= SEASON[1]:
        daily.append((cur, d["season"].get(cur)))
        cur += timedelta(days=1)
    res = htw.analyse(daily, sorted(d["history"].items()), "plains", normal_source="NOAA ISD-Lite station record 1991–2020 (hourly maxima)")
    hw_days = {date.fromisoformat(x["date"]) for x in res["days"] if (x.get("imd") or {}).get("class") in ("heat_wave", "severe_heat_wave")}
    insufficient = sum(1 for x in res["days"] if (x.get("imd") or {}).get("status") == "insufficient_information")
    missing = sum(1 for x in res["days"] if x.get("status") == "missing")
    spells = spells_for(sub)
    ref_days = {s["start_d"] + timedelta(days=i) for s in spells for i in range((s["end_d"] - s["start_d"]).days + 1)}
    obs_days = {x for x, t in daily if t is not None}
    tp, fp, fn = len(hw_days & ref_days), len(hw_days - ref_days), len((ref_days & obs_days) - hw_days)
    per_spell = []
    for s in spells:
        days_ = [s["start_d"] + timedelta(days=i) for i in range((s["end_d"] - s["start_d"]).days + 1)]
        win = {x for x in days_} | {s["start_d"] - timedelta(days=1), s["end_d"] + timedelta(days=1)}
        det = sorted(hw_days & win)
        runs = [r for r in res["imd_runs"] if date.fromisoformat(r["end"]) >= s["start_d"] - timedelta(days=1) and date.fromisoformat(r["start"]) <= s["end_d"] + timedelta(days=1)]
        tmax_in = [d["season"][x] for x in days_ if x in d["season"]]
        per_spell.append({"spell": f"{s['start']}..{s['end']}", "reference_days": len(days_), "observed_days": sum(1 for x in days_ if x in obs_days),
                          "detected_days": len([x for x in det if s["start_d"] <= x <= s["end_d"]]),
                          "hit_any_day": bool(det), "hit_run_ge2_days": bool(runs),
                          "onset_error_days": (det[0] - s["start_d"]).days if det else None,
                          "end_error_days": (det[-1] - s["end_d"]).days if det else None,
                          "station_tmax_max_c": round(max(tmax_in), 1) if tmax_in else None, "sources": s["sources"]})
    unref = [r for r in res["imd_runs"] if not any(date.fromisoformat(r["end"]) >= s["start_d"] - timedelta(days=1)
                                                    and date.fromisoformat(r["start"]) <= s["end_d"] + timedelta(days=1) for s in spells)]
    return {"subdivision": sub, "normal_years": d["normal_years"], "season_days_missing": missing, "days_without_normal": insufficient,
            "day_level": {"tp": tp, "fp": fp, "fn": fn, "pod": tp / (tp + fn) if tp + fn else None, "far": fp / (tp + fp) if tp + fp else None,
                          "csi": tp / (tp + fp + fn) if tp + fp + fn else None},
            "per_spell": per_spell, "unreferenced_runs": unref, "percentile_events": res["percentile_events"],
            "series": [(x["date"], x.get("tmax_c"), x.get("normal_c")) for x in res["days"]]}


MIN_NORMAL_YEARS, MIN_SEASON_COVERAGE = 20, 0.8


def summarise(out: dict, failed: dict) -> dict:
    """Pooled scores for all evaluated stations, and for the quality-filtered set (≥ 20 normal years — the engine's
    requirement — and ≥ 80 % of season days observed). Both are reported; the filtered set is the headline."""
    season_len = (SEASON[1] - SEASON[0]).days + 1

    def pooled(keys):
        sp = [p for k in keys for p in out[k]["per_spell"]]
        tot = {m: sum(out[k]["day_level"][m] for k in keys) for m in ("tp", "fp", "fn")}
        return {"stations": sorted(keys), "station_spell_pairs": len(sp), "hit_any_day": sum(p["hit_any_day"] for p in sp),
                "hit_run_ge2_days": sum(p["hit_run_ge2_days"] for p in sp), **tot,
                "pod": tot["tp"] / (tot["tp"] + tot["fn"]) if tot["tp"] + tot["fn"] else None,
                "far": tot["fp"] / (tot["tp"] + tot["fp"]) if tot["tp"] + tot["fp"] else None,
                "unreferenced_runs": sum(len(out[k]["unreferenced_runs"]) for k in keys)}
    ok = [k for k, v in out.items() if v["normal_years"] >= MIN_NORMAL_YEARS and (season_len - v["season_days_missing"]) / season_len >= MIN_SEASON_COVERAGE]
    excluded = {k: f"normal years {v['normal_years']}, season days missing {v['season_days_missing']}" for k, v in out.items() if k not in ok}
    allp = pooled(list(out))
    return {"stations_evaluated": len(out), "stations_failed": failed, "station_spell_pairs": allp["station_spell_pairs"],
            "hit_any_day": allp["hit_any_day"], "hit_run_ge2_days": allp["hit_run_ge2_days"],
            "day_level_pooled": {k: allp[k] for k in ("tp", "fp", "fn", "pod", "far")}, "unreferenced_runs": allp["unreferenced_runs"],
            "quality_filtered": pooled(ok) | {"excluded": excluded, "rule": f">= {MIN_NORMAL_YEARS} normal years and >= {int(MIN_SEASON_COVERAGE * 100)} % season coverage"}}


def resummarise(run_dir: str) -> None:
    m = json.loads((Path(run_dir) / "metrics.json").read_text())
    m["summary"] = summarise(m["stations"], m["summary"].get("stations_failed", {}))
    (Path(run_dir) / "metrics.json").write_text(json.dumps(m, indent=1))
    print(json.dumps(m["summary"], indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "experiments" / "runs"))
    ap.add_argument("--stations", nargs="*", default=list(STATIONS))
    ap.add_argument("--resummarise", metavar="RUN_DIR", help="recompute the summary of an existing run (no download)")
    a = ap.parse_args()
    if a.resummarise:
        resummarise(a.resummarise)
        return
    exp = Experiment(a.out, "htw001_validation", {"stations": a.stations, "season": [str(x) for x in SEASON], "normals": NORMALS,
                                                  "reference": REFERENCE, "engine": htw.ENGINE}, 0)
    out, failed = {}, {}
    with exp.stage("download_evaluate"):
        for icao in a.stations:
            try:
                out[icao] = evaluate_station(icao, collect(icao, exp))
            except Exception as exc:  # noqa: BLE001 — a missing station is reported, not hidden
                failed[icao] = f"{type(exc).__name__}: {exc}"[:300]
    summary = summarise(out, failed)
    exp.record("summary", summary)
    exp.record("stations", out)
    with exp.stage("figures"):
        for icao, v in out.items():
            s = v["series"]
            plots.line([x[0][5:] for x in s], {"Tmax (ISD hourly max)": [np.nan if x[1] is None else x[1] for x in s],
                                               "normal (ISD 1991–2020)": [np.nan if x[2] is None else x[2] for x in s]},
                       "date (2024)", "°C", f"{icao} — {v['subdivision']}; IMD spells: " + ", ".join(p["spell"] for p in v["per_spell"]),
                       exp.dir / "plots" / f"htw001_{icao}.png")
    exp.record("peak_rss_mb", round(peak_rss_mb(), 1))
    exp.finish()
    print(json.dumps({"run": str(exp.dir), **{k: summary[k] for k in ("stations_evaluated", "station_spell_pairs", "hit_any_day", "hit_run_ge2_days")}}, indent=1))
    if not out:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
