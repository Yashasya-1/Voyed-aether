#!/usr/bin/env python
"""AETHER-ATM-001 forecast post-processing experiment (2 m temperature, 10 m wind speed, 2 m relative humidity, 6-h precipitation).

Forecasts: Open-Meteo Previous-Runs API (archived GFS by lead day: d0 = most recent run, dN = run issued N
days earlier). Observations: NOAA ISD-Lite hourly station data (independent of the model), read from NOAA's Open Data
Dissemination bucket on AWS. ISD is superseded with no update after 24 Aug 2025, so the default periods end there:
train 2024, validation Jan–Mar 2025, test Apr–Aug 2025 (pre-monsoon and monsoon onset: a seasonal shift from
validation that the test result includes).
Only information available at the issue time is used for each forecast; persistence uses the observation
N days before the valid time.

Splits (time-ordered, 3-day embargo):  train ≤ train_end < validation ≤ val_end < test
Spatial generalisation: test stations are excluded from training entirely.
Skill is claimed for a lead bucket only if validation shows a 95 % day-block-bootstrap improvement over
BOTH raw NWP and persistence (atmosphere.supported_leads); the test period is reported once.

Variables (forecast ↔ independent station observation, both in SI units)
  temperature  temperature_2m (°C)          ↔ ISD-Lite air temperature (°C)
  wind         wind_speed_10m (m/s)         ↔ ISD-Lite wind speed (m/s, nominal 10 m mast)
  rh           relative_humidity_2m (%)     ↔ RH from ISD-Lite temperature and dew point (Magnus, Alduchov & Eskridge 1996)
  precip6h     Σ precipitation over 6 h (mm) ↔ ISD-Lite 6-h liquid precipitation at 00/06/12/18 UTC
Methods: raw NWP, persistence, station climatology (training period), mean bias correction, linear MOS, ridge, random
forest, gradient boosting, and gradient-boosting quantile regression (10–90 % interval). "Extreme" = observation above
the station's training-period 95th percentile (5th for RH is not used; RH extremes are both tails and not reported).

Usage: python scripts/experiments/atm001_postprocessing.py [--variables temperature wind rh precip6h]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engines"), str(Path(__file__).parent)]

import _plots as plots  # noqa: E402
from aether_engines.earth_ai import atmosphere as atm  # noqa: E402
from aether_engines.earth_ai.experiments import Experiment, peak_rss_mb  # noqa: E402
from aether_ingest import research_datasets as rd  # noqa: E402

STATIONS_TRAIN = ["VIDP", "VABB", "VOMM", "VECC", "VAAH", "VOHS"]
STATIONS_TEST = ["VIJP", "VOBL"]
LEADS = {"d0": 0, "d1": 1, "d2": 2, "d3": 3}
VARIABLES = {"temperature": {"om": "temperature_2m", "unit": "°C"}, "wind": {"om": "wind_speed_10m", "unit": "m/s"},
             "rh": {"om": "relative_humidity_2m", "unit": "%"}, "precip6h": {"om": "precipitation", "unit": "mm/6 h"}}


def rh_magnus(t_c: float, td_c: float) -> float:
    """Relative humidity (%) from temperature and dew point — Magnus form, Alduchov & Eskridge (1996) coefficients."""
    a, b = 17.625, 243.04
    return float(100.0 * np.exp(a * td_c / (b + td_c)) / np.exp(a * t_c / (b + t_c)))


def collect(icao: str, start: date, end: date, variables: list[str], exp: Experiment) -> dict:
    st = rd.isd_station(icao)
    obs: dict[str, dict] = {v: {} for v in variables}
    for y in range(start.year, end.year + 1):
        for r in rd.isd_lite(st["usaf"], st["wban"], y):
            if r["time"].minute != 0:
                continue
            t = np.datetime64(r["time"].replace(tzinfo=None), "h")
            if "temperature" in obs and r["air_temperature_c"] is not None:
                obs["temperature"][t] = r["air_temperature_c"]
            if "wind" in obs and r["wind_speed_ms"] is not None:
                obs["wind"][t] = r["wind_speed_ms"]
            if "rh" in obs and r["air_temperature_c"] is not None and r["dew_point_c"] is not None and r["dew_point_c"] <= r["air_temperature_c"] + 0.5:
                obs["rh"][t] = min(100.0, rh_magnus(r["air_temperature_c"], r["dew_point_c"]))
            if "precip6h" in obs and r["precip_6h_mm"] is not None and int(str(t)[-2:]) % 6 == 0:
                obs["precip6h"][t] = r["precip_6h_mm"]
    fc: dict[str, dict] = {v: {} for v in variables}
    om_vars = tuple(dict.fromkeys(VARIABLES[v]["om"] for v in variables))
    cur = start
    body = {}
    while cur <= end:                      # chunk requests by ~3 months
        nxt = min(end, cur + timedelta(days=90))
        body = rd.om_previous_runs(st["lat"], st["lon"], cur.isoformat(), nxt.isoformat(), variable=om_vars)
        t = np.array([np.datetime64(x) for x in body["time"]], "datetime64[h]")
        for v in variables:
            name = VARIABLES[v]["om"]
            for k, d in LEADS.items():
                col = body["columns"].get(name if d == 0 else f"{name}_previous_day{d}") or []
                vals = np.array([np.nan if x is None else x for x in col], float)
                if v == "precip6h":            # 6-h accumulation ending at the synoptic hour, from the SAME run/lead column
                    for i in range(5, len(t)):
                        if int(str(t[i])[-2:]) % 6 == 0:
                            w = vals[i - 5:i + 1]
                            if np.isfinite(w).all():
                                fc[v][(k, t[i])] = float(w.sum())
                else:
                    for ti, x in zip(t, vals, strict=False):
                        if np.isfinite(x):
                            fc[v][(k, ti)] = float(x)
        cur = nxt + timedelta(days=1)
    exp.log(f"{icao}: " + ", ".join(f"{v} {len(obs[v])} obs/{len(fc[v])} fc" for v in variables)
            + f"; grid elev {body.get('grid_elevation')} vs station {st['elev_m']}")
    return {"station": st, "obs": obs, "fc": fc}


def pairs(data: dict[str, dict], var: str, lead: str) -> atm.PairedSet:
    rows = []
    d = LEADS[lead]
    for icao, s in data.items():
        o_all = s["obs"][var]
        for (k, t), v in s["fc"][var].items():
            if k != lead:
                continue
            o = o_all.get(t, np.nan)
            p = o_all.get(t - np.timedelta64(24 * max(d, 1), "h"), np.nan)
            rows.append((t - np.timedelta64(24 * d, "h"), t, icao, v, o, p))
    rows.sort(key=lambda r: (r[1], r[2]))
    a = list(zip(*rows, strict=True)) if rows else [[]] * 6
    n = len(rows)
    return atm.PairedSet(np.array(a[0], "datetime64[h]"), np.array(a[1], "datetime64[h]"), np.full(n, lead), np.array(a[2]),
                         np.array(a[3], float), np.array(a[4], float), np.array(a[5], float))


def by_station(pred: dict, ps: atm.PairedSet) -> dict:
    out = {}
    for st in np.unique(ps.station):
        m = (ps.station == st) & np.isfinite(ps.observed)
        out[str(st)] = {k: float(np.nanmean(np.abs(pred[k][m] - ps.observed[m]))) for k in ("raw", "bias_corrected", "linear_mos", "gbm_mos")
                        if m.any() and np.isfinite(pred[k][m]).any()}
        out[str(st)]["n"] = int(m.sum())
    return out


def alignment_diagnostic(data: dict[str, dict], var: str, max_lag_h: int = 6) -> dict:
    """Timing check (added after the first live run showed raw-NWP RH errors far above persistence): correlate the most
    recent-run forecast with observations of the same station shifted by −6…+6 h, after removing each station's hour-of-day
    mean. A best lag other than 0 would indicate a time-zone or accumulation-window misalignment."""
    out = {}
    for icao, s in data.items():
        o, f = s["obs"][var], {t: v for (k, t), v in s["fc"][var].items() if k == "d0"}
        if len(o) < 500 or len(f) < 500:
            continue
        corr = {}
        for lag in range(-max_lag_h, max_lag_h + 1):
            pairs_ = [(f[t], o[t + np.timedelta64(lag, "h")]) for t in f if t + np.timedelta64(lag, "h") in o]
            if len(pairs_) < 500:
                continue
            a = np.array(pairs_, float)
            corr[lag] = float(np.corrcoef(a[:, 0], a[:, 1])[0, 1])
        if corr:
            best = max(corr, key=corr.get)
            out[icao] = {"best_lag_h": int(best), "corr_at_best": round(corr[best], 4), "corr_at_0": round(corr.get(0, float("nan")), 4)}
    return {"per_station": out, "note": "lag > 0 means the observation that best matches a forecast hour is later than that hour"}


def run_variable(exp: Experiment, data: dict[str, dict], var: str, train_end: date, val_end: date, test_stations: list[str]) -> dict:
    emb = np.timedelta64(3, "D")
    te, ve = np.datetime64(train_end), np.datetime64(val_end)
    results, val_eval = {}, {}
    for lead in LEADS:
        ps = pairs(data, var, lead)
        if len(ps) == 0:
            results[lead] = {"status": "no data"}
            continue
        in_test_st = np.isin(ps.station, test_stations)
        tr = ps.subset((ps.valid < te) & ~in_test_st)
        va = ps.subset((ps.valid >= te + emb) & (ps.valid < ve) & ~in_test_st)
        tt_same = ps.subset((ps.valid >= ve + emb) & ~in_test_st)
        tt_new = ps.subset((ps.valid >= ve + emb) & in_test_st)
        try:
            pp_ = atm.PostProcessor(exp.seed).fit(tr)
        except ValueError as exc:
            results[lead] = {"status": "abstained", "reason": str(exc)}
            continue
        # extremes: observation above the station's TRAINING-period 95th percentile (no test information used)
        p95 = {st: float(np.nanpercentile(tr.observed[tr.station == st], 95)) for st in np.unique(tr.station) if np.isfinite(tr.observed[tr.station == st]).sum() > 50}
        ev_val = atm.evaluate(pp_.predict(va), va, seed=exp.seed) if len(va) else {"n": 0}
        val_eval[lead] = ev_val
        pred_same = pp_.predict(tt_same) if len(tt_same) else None
        ext = np.array([o > p95.get(s, np.inf) for s, o in zip(tt_same.station, tt_same.observed, strict=True)]) if len(tt_same) else np.zeros(0, bool)
        results[lead] = {"n_train": pp_.n_train, "validation": ev_val,
                         "test_same_stations_later_period": atm.evaluate(pred_same, tt_same, seed=exp.seed) if len(tt_same) else None,
                         "test_same_stations_by_station_mae": by_station(pred_same, tt_same) if len(tt_same) else None,
                         "test_extremes_above_training_p95": atm.evaluate({k: v[ext] for k, v in pred_same.items()}, tt_same.subset(ext), block_days=False)
                         if var != "rh" and ext.sum() >= 30 else {"status": "fewer than 30 extreme pairs" if var != "rh" else "not reported for RH"},
                         "test_unseen_stations": atm.evaluate(pp_.predict(tt_new), tt_new, seed=exp.seed) if len(tt_new) else None}
    support = {m: atm.supported_leads(val_eval, m) for m in atm.POSTPROCESSORS}
    return {"unit": VARIABLES[var]["unit"], "by_lead": results, "supported_leads": support}


def figures(exp: Experiment, var: str, res: dict) -> None:
    results = res["by_lead"]
    methods = ("raw", "persistence", "climatology", "bias_corrected", "linear_mos", "ridge_mos", "rf_mos", "gbm_mos")
    leads = [k for k in LEADS if (results.get(k) or {}).get("test_same_stations_later_period")]
    if leads:
        series = {m: [results[k]["test_same_stations_later_period"].get(m, {}).get("mae") for k in leads] for m in methods}
        plots.line(leads, {m: [x if x is not None else np.nan for x in v] for m, v in series.items()}, "lead bucket", f"MAE ({res['unit']})",
                   f"{var}: MAE by lead — test period, training stations", exp.dir / "plots" / f"atm001_{var}_mae_by_lead.png")
    leads2 = [k for k in LEADS if (results.get(k) or {}).get("test_unseen_stations")]
    if leads2:
        s2 = {m: [results[k]["test_unseen_stations"].get(m, {}).get("mae", np.nan) for k in leads2] for m in ("raw", "persistence", "bias_corrected", "linear_mos", "gbm_mos")}
        plots.line(leads2, s2, "lead bucket", f"MAE ({res['unit']})", f"{var}: MAE by lead — unseen stations", exp.dir / "plots" / f"atm001_{var}_mae_unseen_stations.png")


def persistence_obs_only(data: dict[str, dict], val_end: date) -> dict:
    ve = np.datetime64(val_end) + np.timedelta64(3, "D")
    pers = {}
    for icao, s in data.items():
        o_ = s["obs"]["temperature"] if "temperature" in s["obs"] else next(iter(s["obs"].values()))
        t = np.array(sorted(o_), "datetime64[h]")
        o = np.array([o_[x] for x in t])
        pers[icao] = {str(k): v for k, v in atm.persistence_by_lead(t[t >= ve], o[t >= ve], [1, 3, 6, 12, 24, 48, 72]).items()}
    return pers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "experiments" / "runs"))
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--train-end", default="2024-12-31")
    ap.add_argument("--val-end", default="2025-03-31")
    ap.add_argument("--end", default=min(date.today() - timedelta(days=10), date.fromisoformat(rd.ISD_LITE_LAST_DATE) - timedelta(days=1)).isoformat())
    ap.add_argument("--stations", nargs="*", default=STATIONS_TRAIN + STATIONS_TEST)
    ap.add_argument("--test-stations", nargs="*", default=STATIONS_TEST)
    ap.add_argument("--variables", nargs="*", default=list(VARIABLES), choices=list(VARIABLES))
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    cfg = {k: getattr(a, k) for k in ("start", "train_end", "val_end", "end", "stations", "test_stations", "variables")} | {
        "engine": atm.ENGINE, "forecast_source": "Open-Meteo Previous Runs API, GFS (gfs_seamless), SI units",
        "observation_source": "NOAA ISD-Lite (NODD s3://noaa-isd-pds; NCEI fallback)"}
    exp = Experiment(a.out, "atm001_postprocessing", cfg, a.seed)
    data, failed = {}, {}
    with exp.stage("download"):
        for icao in a.stations:
            for attempt in range(3):   # transient TLS/connect timeouts lost 4 of 8 stations in the first live run
                try:
                    data[icao] = collect(icao, date.fromisoformat(a.start), date.fromisoformat(a.end), a.variables, exp)
                    failed.pop(icao, None)
                    break
                except (httpx.TransportError, TimeoutError) as exc:
                    failed[icao] = f"{type(exc).__name__}: {exc}"[:300]
                    exp.log(f"{icao}: network error on attempt {attempt + 1}/3 ({type(exc).__name__}); retrying in {30 * (attempt + 1)} s")
                    time.sleep(30 * (attempt + 1))
                except Exception as exc:  # noqa: BLE001 — a missing station is reported, not hidden
                    failed[icao] = f"{type(exc).__name__}: {exc}"[:300]
                    break
    exp.record("stations", {k: v["station"] for k, v in data.items()})
    exp.record("stations_failed", failed)
    exp.record("data_coverage", {k: {v: {"obs_hours": len(d["obs"][v]), "forecast_values": len(d["fc"][v])} for v in a.variables} for k, d in data.items()})
    if len(data) < 2:
        exp.record("error", "fewer than two stations retrieved")
        exp.finish()
        print(json.dumps({"run": str(exp.dir), "status": "blocked", "failed": failed}, indent=1))
        raise SystemExit(2)
    out = {}
    with exp.stage("fit_evaluate"):
        for var in a.variables:
            out[var] = run_variable(exp, data, var, date.fromisoformat(a.train_end), date.fromisoformat(a.val_end), a.test_stations)
    out["persistence_only_test_period"] = persistence_obs_only(data, date.fromisoformat(a.val_end))
    out["timing_alignment"] = {var: alignment_diagnostic(data, var) for var in a.variables if var != "precip6h"}
    exp.record("results", out)
    with exp.stage("figures"):
        for var in a.variables:
            figures(exp, var, out[var])
    exp.record("peak_rss_mb", round(peak_rss_mb(), 1))
    exp.finish()
    print(json.dumps({"run": str(exp.dir), "supported": {v: {m: out[v]["supported_leads"][m]["supported"] for m in ("linear_mos", "gbm_mos")} for v in a.variables}}, indent=1))
    _ = datetime


if __name__ == "__main__":
    main()
