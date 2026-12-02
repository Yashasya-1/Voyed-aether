from datetime import UTC, datetime, timedelta

import pytest
from aether_engines.space_weather import classify_kp, parse_swpc_kp, summarise_kp


@pytest.mark.parametrize("kp,expected", [
    (0.0, None), (3.67, None), (4.67, None),          # 5- is below G1 under the floor convention
    (5.0, "G1"), (5.33, "G1"), (6.0, "G2"), (7.0, "G3"),
    (7.67, "G3"), (8.0, "G4"), (8.67, "G4"),          # 9- is G4 per NOAA scale
    (9.0, "G5"),
])
def test_g_scale_thresholds(kp, expected):
    assert classify_kp(kp)[0] == expected


@pytest.mark.parametrize("bad", [-0.1, 9.5, float("nan"), float("inf")])
def test_out_of_range_rejected(bad):
    with pytest.raises(ValueError):
        classify_kp(bad)


def test_parse_current_object_format():
    payload = [
        {"time_tag": "2026-11-25T00:00:00", "Kp": 3.00, "a_running": 15, "station_count": 8},
        {"time_tag": "2026-11-25T03:00:00", "Kp": 2.33, "a_running": 9, "station_count": 8},
    ]
    r = parse_swpc_kp(payload)
    assert r.rejected == 0 and len(r.records) == 2
    assert r.records[0].time_tag == datetime(2026, 11, 25, tzinfo=UTC)
    assert r.records[1].kp == pytest.approx(2.33)


def test_parse_legacy_array_format():
    payload = [["time_tag", "Kp", "a_running", "station_count"],
               ["2024-05-10 18:00:00.000", "8.67", "300", "8"],
               ["2024-05-10 21:00:00.000", "9.00", "400", "8"]]
    r = parse_swpc_kp(payload)
    assert [x.g_scale for x in r.records] == ["G4", "G5"]


def test_invalid_rows_rejected_not_repaired():
    payload = [{"time_tag": "2026-11-25T00:00:00", "Kp": 3},
               {"time_tag": "2026-11-25T03:00:00", "Kp": None},
               {"time_tag": "garbage", "Kp": 2},
               {"time_tag": "2026-11-25T06:00:00", "Kp": 12},
               {"time_tag": "2026-11-25T00:00:00", "Kp": 4}]  # duplicate
    r = parse_swpc_kp(payload)
    assert len(r.records) == 1 and r.rejected == 4


def test_empty_payload_raises():
    with pytest.raises(ValueError):
        parse_swpc_kp([])


def test_summary_uses_only_supplied_records():
    now = datetime(2026, 12, 2, 12, tzinfo=UTC)
    recs = parse_swpc_kp([{"time_tag": (now - timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%S"), "Kp": kp}
                          for h, kp in [(30, 7.0), (9, 5.33), (3, 2.0)]]).records
    s = summarise_kp(recs, now=now)
    assert s["latest"]["kp"] == 2.0 and s["latest"]["g_scale"] is None
    assert s["max_24h"]["kp"] == pytest.approx(5.33)  # the Kp 7 interval is >24 h old
    assert s["storm_intervals_24h"] == 1
    assert summarise_kp([])["latest"] is None
