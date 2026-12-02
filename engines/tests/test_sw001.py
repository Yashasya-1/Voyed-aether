import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from aether_engines.space_weather import sw001
from aether_engines.space_weather.scales import dst_storm_category, flare_class, r_scale, s_scale

FX = Path(__file__).parent / "fixtures"
T0 = datetime(2024, 5, 10, tzinfo=UTC)


@pytest.mark.parametrize("flux,level", [(9.9e-6, None), (1e-5, "R1"), (5e-5, "R2"), (1e-4, "R3"), (1e-3, "R4"), (2e-3, "R5"), (3e-3, "R5")])
def test_r_scale_official_thresholds(flux, level):
    assert r_scale(flux)[0] == level


@pytest.mark.parametrize("pfu,level", [(9.99, None), (10, "S1"), (100, "S2"), (1e3, "S3"), (1e4, "S4"), (1e5, "S5")])
def test_s_scale_official_thresholds(pfu, level):
    assert s_scale(pfu)[0] == level


@pytest.mark.parametrize("flux,cls", [(3.104e-7, "B3.1"), (1.2e-4, "X1.2"), (5.0e-5, "M5.0"), (2.5e-6, "C2.5")])
def test_flare_class(flux, cls):
    assert flare_class(flux) == cls


def test_dst_categories():
    assert dst_storm_category(-406).startswith("intense (super-storm")
    assert dst_storm_category(-120).startswith("intense")
    assert dst_storm_category(-60).startswith("moderate")
    assert dst_storm_category(-10).startswith("no storm")


def test_demo_d_may_2024_against_official_records():
    """Historical validation: GFZ definitive Kp (transcribed real values) for 10–12 May 2024.
    Official record: NOAA SWPC reported the storm reached G5 (Extreme) on 10 May 2024."""
    g = json.loads((FX / "gfz_kp_2024-05-10_12.json").read_text())
    kp = [(datetime.fromisoformat(t.replace("Z", "+00:00")), v) for t, v in zip(g["datetime"], g["Kp"], strict=True)]
    res = sw001.analyse(kp=kp, kp_source="gfz-kp", kp_status="definitive")
    storms = [d for d in res["detections"] if d["event_type"] == "geomagnetic_storm"]
    assert storms[0]["level"] == "G5"
    assert storms[0]["start"] == "2024-05-10T15:00:00+00:00"           # first Kp ≥ 5 interval (7.667 → G3)
    assert storms[0]["supporting_measurements"]["peak_kp"] == 9.0
    assert "confidence" not in json.dumps(res).lower().replace("no confidence percentages", "")


def test_sustained_bz_gonzalez():
    bz = [(T0 + timedelta(minutes=i), -12.0 if 10 <= i <= 200 else 2.0) for i in range(300)]
    det = sw001.detect_southward_bz(bz, "test (SIMULATED series)")
    assert len(det) == 1 and det[0].level.startswith("intense") and det[0].measurements["min_bz_nT"] == -12.0


def test_short_bz_dip_not_flagged():
    bz = [(T0 + timedelta(minutes=i), -15.0 if 10 <= i <= 60 else 1.0) for i in range(300)]
    assert sw001.detect_southward_bz(bz, "SIMULATED") == []


def test_gap_splits_runs_no_interpolation():
    bz = [(T0 + timedelta(minutes=i), -12.0) for i in range(0, 100)] + [(T0 + timedelta(minutes=i), -12.0) for i in range(160, 260)]
    assert sw001.detect_southward_bz(bz, "SIMULATED") == []  # neither half lasts 3 h; the 60-min gap is not bridged


def test_high_speed_wind():
    sp = [(T0 + timedelta(minutes=i), 720.0 if i < 120 else 400.0) for i in range(200)]
    d = sw001.detect_high_speed_wind(sp, "SIMULATED")
    assert d[0].level.startswith("high") and "not an official" in d[0].methodology


def test_official_flare_list_preferred():
    flares = [{"begin_time": "2024-05-14T16:46:00+00:00", "max_time": "2024-05-14T16:51:00+00:00", "end_time": "2024-05-14T17:02:00+00:00",
               "max_class": "X8.7", "max_xrlong_w_m2": 8.7e-4, "satellite": 16}]
    d = sw001.detect_radio_blackouts([], "noaa-swpc", flares)
    assert d[0].level == "R3" and d[0].official


def test_missing_inputs_reported():
    res = sw001.analyse(kp=[(T0, 2.0)], kp_source="x")
    assert set(res["inputs_missing"]) >= {"xray", "protons", "imf_bz", "dst"}
