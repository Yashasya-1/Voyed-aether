"""Offline SOFTWARE tests of the Phase 4.5 heatwave and wildfire validation scripts with SYNTHETIC inputs.
They prove the bookkeeping (spell matching, day-level contingency, cluster/burned-area matching, distance check)
is correct on constructed cases; they are not validation results."""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name):
    sys.path.insert(0, str(ROOT / "scripts" / "experiments"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "experiments" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _hourly(day: date, tmax: float) -> list[dict]:
    return [{"time": datetime(day.year, day.month, day.day, h, tzinfo=UTC), "air_temperature_c": tmax - abs(h - 9) * 0.8} for h in range(0, 24, 3)]


def test_heatwave_validation_bookkeeping(monkeypatch):
    mod = _load("htw001_validation")

    def isd_lite(usaf, wban, year):
        out, d = [], date(year, 1, 1)
        while d.year == year:
            doy = d.timetuple().tm_yday
            normal = 30 + 10 * np.sin(np.pi * (doy - 30) / 200)        # ≈ 40 °C in late May
            t = normal
            if year == 2024 and date(2024, 5, 18) <= d <= date(2024, 5, 24):
                t = normal + 7.0                                         # synthetic severe spell inside the reference window
            if year == 2024 and date(2024, 6, 5) <= d <= date(2024, 6, 7):
                t = normal + 5.0                                         # synthetic spell OUTSIDE any reference spell
            out += _hourly(d, t)
            d += timedelta(days=1)
        return out

    monkeypatch.setattr(mod.rd, "isd_station", lambda icao: {"usaf": "1", "wban": "2", "icao": icao})
    monkeypatch.setattr(mod.rd, "isd_lite", isd_lite)
    exp = mod.Experiment(Path(pytest.importorskip("tempfile").mkdtemp()), "htw_t", {}, 0)
    r = mod.evaluate_station("VIDP", mod.collect("VIDP", exp))           # Haryana-Chandigarh-Delhi: 17–28 May 2024
    sp = r["per_spell"][0]
    assert sp["hit_any_day"] and sp["hit_run_ge2_days"] and sp["detected_days"] == 7
    assert sp["onset_error_days"] == 1 and sp["end_error_days"] == -4
    dl = r["day_level"]
    assert dl["tp"] == 7 and dl["fn"] == 12 - 7 and dl["fp"] == 3
    assert len(r["unreferenced_runs"]) == 1 and r["unreferenced_runs"][0]["start"] == "2024-06-05"
    assert r["normal_years"] == 30 and r["days_without_normal"] == 0


def test_heatwave_daily_tmax_requires_afternoon_reports():
    mod = _load("htw001_validation")
    d = date(2024, 5, 20)
    night_only = [{"time": datetime(2024, 5, 20, h, tzinfo=UTC), "air_temperature_c": 30.0} for h in (0, 1, 2, 3, 15, 18, 21)]
    assert mod.daily_tmax(night_only) == {}
    assert mod.daily_tmax(_hourly(d, 44.0))[d] == pytest.approx(44.0)


def test_wildfire_validation_matching(monkeypatch, tmp_path):
    mod = _load("fir001_validation")
    bbox = (78.0, 29.0, 78.2, 29.2)
    tr_f, shape_f = mod.grid(bbox, mod.FIRE_RES)
    tr_b, shape_b = mod.grid(bbox, mod.BA_RES)

    def search(coll, b, s, e, limit=100):
        if coll == "modis-14A1-061":
            return [{"id": "MOD14A1.A2024097", "properties": {"start_datetime": "2024-04-06T00:00:00Z"}, "assets": {"FireMask": {"href": "fm"}}}]
        return [{"id": "MCD64A1", "properties": {"start_datetime": "2024-04-01T00:00:00Z"}, "assets": {"Burn_Date": {"href": "bd"}}}]

    def onto(href, tr, shape, dst_crs="EPSG:4326", resampling="nearest", src_nodata=None, band=1):
        a = np.zeros(shape, np.float32)
        if href == "fm" and band == 2:                                   # 7 April: two fires
            a[5, 5] = 9                                                  # near the burn scar below
            a[15, 15] = 8                                                # far from any burn → unconfirmed
        if href == "bd":
            a[8:12, 8:12] = 100                                          # DOY 100 = 9 April, ~1 km² scar near fire 1
            a[2:5, 34:37] = 101                                          # second scar, ~15 km from any detection
        return a

    monkeypatch.setattr(mod.rd, "pc_search", search)
    monkeypatch.setattr(mod.rd, "pc_signed", lambda h, c: h)
    monkeypatch.setattr(mod.rd, "band_count", lambda h: 8)
    monkeypatch.setattr(mod.rd, "read_onto_grid", onto)
    exp = mod.Experiment(tmp_path, "fir_t", {}, 0)
    dets = mod.active_fires(bbox, date(2024, 4, 1), date(2024, 4, 30), exp)
    assert len(dets) == 2 and all(d["time"].date() == date(2024, 4, 7) for d in dets)
    clusters = mod.fir.cluster_detections(dets, eps_m=1500)
    burn, tr = mod.burned_area(bbox, date(2024, 4, 1), date(2024, 4, 30), exp)
    conf, patches = mod.match(clusters, burn, tr)
    assert sorted(conf) == [False, True]
    assert patches["n"] == 2 and sum(v["seen_by_engine"] for v in patches["by_size"].values()) == 1
    lon, lat = np.array([78.3]), np.array([29.4])
    assert mod.hav(78.0, 29.0, lon, lat)[0] == pytest.approx(mod.fir.haversine_m(78.0, 29.0, 78.3, 29.4), rel=1e-9)
    dc = mod.distance_check(200)
    assert dc["max_relative_error"] < 0.006           # sphere vs ellipsoid: ≤ ~0.55 % (≤ 8 m at 1.5 km)
