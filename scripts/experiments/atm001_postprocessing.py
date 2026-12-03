#!/usr/bin/env python
"""AETHER-ATM-001 forecast post-processing experiment (2 m air temperature).

Forecasts: Open-Meteo Previous-Runs API (archived GFS by lead day: d0 = most recent run, dN = run issued N
days earlier). Observations: NOAA NCEI ISD-Lite hourly station data (independent of the model).
Only information available at the issue time is used for each forecast; persistence uses the observation
N days before the valid time.

Splits (time-ordered, 3-day embargo):  train ≤ train_end < validation ≤ val_end < test
Spatial generalisation: test stations are excluded from training entirely.
Skill is claimed for a lead bucket only if validation shows a 95 % day-block-bootstrap improvement over
BOTH raw NWP and persistence (atmosphere.supported_leads); the test period is reported once.

Usage: python scripts/experiments/atm001_postprocessing.py
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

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


def collect(icao: str, start: date, end: date, exp: Experiment) -> dict:
    st = rd.isd_station(icao)
    obs = {}
    for y in range(start.year, end.year + 1):
        for r in rd.isd_lite(st["usaf"], st["wban"], y):
            if r["air_temperature_c"] is not None and r["time"].minute == 0:
                obs[np.datetime64(r["time"].replace(tzinfo=None), "h")] = r["air_temperature_c"]
    fc = {}
    cur = start
    while cur <= end:                      # chunk requests by ~3 months
        nxt = min(end, cur + timedelta(days=90))
        body = rd.om_previous_runs(st["lat"], st["lon"], cur.isoformat(), nxt.isoformat())
        t = np.array([np.datetime64(x) for x in body["time"]], "datetime64[h]")
        for k, d in LEADS.items():
            col = body["columns"]["temperature_2m" if d == 0 else f"temperature_2m_previous_day{d}"] or []
            for ti, v in zip(t, col, strict=False):
                if v is not None:
                    fc[(k, ti)] = v
        cur = nxt + timedelta(days=1)
    exp.log(f"{icao}: {len(obs)} obs hours, {len(fc)} forecast values; grid elev {body.get('grid_elevation')} vs station {st['elev_m']}")
    return {"station": st, "obs": obs, "fc": fc}


def pairs(data: dict[str, dict], lead: str) -> atm.PairedSet:
    rows = []
    d = LEADS[lead]
    for icao, s in data.items():
        for (k, t), v in s["fc"].items():
            if k != lead:
                continue
            o = s["obs"].get(t, np.nan)
            p = s["obs"].get(t - np.timedelta64(24 * max(d, 1), "h"), np.nan)
            rows.append((t - np.timedelta64(24 * d, "h"), t, icao, v, o, p))
    rows.sort(key=lambda r: (r[1], r[2]))
    a = list(zip(*rows, strict=True)) if rows else [[]] * 6
    n = len(rows)
    return atm.PairedSet(np.array(a[0], "datetime64[h]"), np.array(a[1], "datetime64[h]"), np.full(n, lead), np.array(a[2]),
                         np.array(a[3], float), np.array(a[4], float), np.array(a[5], float))


def run(exp: Experiment, data: dict[str, dict], train_end: date, val_end: date, test_stations: list[str]) -> dict:
    emb = np.timedelta64(3, "D")
    te, ve = np.datetime64(train_end), np.datetime64(val_end)
    results, val_eval = {}, {}
    for lead in LEADS:
        ps = pairs(data, lead)
        if len(ps) == 0:
            results[lead] = {"status": "no data"}
            continue
        in_test_st = np.isin(ps.station, test_stations)
        tr = ps.subset((ps.valid < te) & ~in_test_st)
        va = ps.subset((ps.valid >= te + emb) & (ps.valid < ve) & ~in_test_st)
        tt_same = ps.subset((ps.valid >= ve + emb) & ~in_test_st)
        tt_new = ps.subset((ps.valid >= ve + emb) & in_test_st)
        try:
            pp = atm.PostProcessor(exp.seed).fit(tr)
        except ValueError as exc:
            results[lead] = {"status": "abstained", "reason": str(exc)}
            continue
        ev_val = atm.evaluate(pp.predict(va), va, seed=exp.seed)
        val_eval[lead] = ev_val
        results[lead] = {"n_train": pp.n_train, "validation": ev_val,
                         "test_same_stations_later_period": atm.evaluate(pp.predict(tt_same), tt_same, seed=exp.seed) if len(tt_same) else None,
                         "test_unseen_stations": atm.evaluate(pp.predict(tt_new), tt_new, seed=exp.seed) if len(tt_new) else None}
    support = {m: atm.supported_leads(val_eval, m) for m in ("linear_mos", "gbm_mos", "bias_corrected")}
    # persistence-only baseline at short leads (observations only)
    pers = {}
    for icao, s in data.items():
        t = np.array(sorted(s["obs"]), "datetime64[h]")
        o = np.array([s["obs"][x] for x in t])
        pers[icao] = {str(k): v for k, v in atm.persistence_by_lead(t[t >= ve + emb], o[t >= ve + emb], [1, 3, 6, 12, 24, 48, 72]).items()}
    out = {"by_lead": results, "supported_leads": support, "persistence_only_test_period": pers}
    exp.record("results", out)
    with exp.stage("figures"):
        leads = [k for k in LEADS if results.get(k, {}).get("test_same_stations_later_period")]
        series = {m: [results[k]["test_same_stations_later_period"][m]["mae"] for k in leads] for m in ("raw", "persistence", "climatology", "bias_corrected", "linear_mos", "gbm_mos")}
        plots.line(leads, series, "lead bucket", "MAE (°C)", "2 m temperature MAE by lead — test period, training stations", exp.dir / "plots" / "atm001_mae_by_lead.png")
        leads2 = [k for k in LEADS if results.get(k, {}).get("test_unseen_stations")]
        if leads2:
            s2 = {m: [results[k]["test_unseen_stations"][m]["mae"] for k in leads2] for m in ("raw", "persistence", "bias_corrected", "linear_mos", "gbm_mos")}
            plots.line(leads2, s2, "lead bucket", "MAE (°C)", "MAE by lead — unseen stations", exp.dir / "plots" / "atm001_mae_unseen_stations.png")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "experiments" / "runs"))
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--train-end", default="2025-03-31")
    ap.add_argument("--val-end", default="2025-09-30")
    ap.add_argument("--end", default=(date.today() - timedelta(days=10)).isoformat())
    ap.add_argument("--stations", nargs="*", default=STATIONS_TRAIN + STATIONS_TEST)
    ap.add_argument("--test-stations", nargs="*", default=STATIONS_TEST)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    cfg = {k: getattr(a, k) for k in ("start", "train_end", "val_end", "end", "stations", "test_stations")} | {"engine": atm.ENGINE,
           "forecast_source": "Open-Meteo Previous Runs API, GFS (gfs_seamless)", "observation_source": "NOAA NCEI ISD-Lite"}
    exp = Experiment(a.out, "atm001_postprocessing", cfg, a.seed)
    data, failed = {}, {}
    with exp.stage("download"):
        for icao in a.stations:
            try:
                data[icao] = collect(icao, date.fromisoformat(a.start), date.fromisoformat(a.end), exp)
            except Exception as exc:  # noqa: BLE001 — a missing station is reported, not hidden
                failed[icao] = f"{type(exc).__name__}: {exc}"[:300]
    exp.record("stations", {k: v["station"] for k, v in data.items()})
    exp.record("stations_failed", failed)
    if len(data) < 2:
        exp.record("error", "fewer than two stations retrieved")
        exp.finish()
        print(json.dumps({"run": str(exp.dir), "status": "blocked", "failed": failed}, indent=1))
        raise SystemExit(2)
    with exp.stage("fit_evaluate"):
        out = run(exp, data, date.fromisoformat(a.train_end), date.fromisoformat(a.val_end), a.test_stations)
    exp.record("peak_rss_mb", round(peak_rss_mb(), 1))
    exp.finish()
    print(json.dumps({"run": str(exp.dir), "supported": {k: v["supported"] for k, v in out["supported_leads"].items()}}, indent=1))
    _ = datetime


if __name__ == "__main__":
    main()
